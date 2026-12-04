use http_body_util::{BodyExt, Full, Limited};
use hyper::body::{Bytes, Incoming};
use hyper::header::{CACHE_CONTROL, CONNECTION, CONTENT_ENCODING, CONTENT_TYPE};
use hyper::server::conn::http1;
use hyper::service::service_fn;
use hyper::{Method, Request, Response, StatusCode};
use hyper_util::rt::TokioIo;
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::HashMap;
use std::convert::Infallible;
use std::fs::File;
use std::hash::Hash;
use std::io::{self, Read, Write};
use std::net::SocketAddr;
use std::path::{Path, PathBuf};
use std::process::Stdio;
use std::sync::{Arc, Mutex, Weak};
use std::time::Duration;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::TcpListener;
use tokio::process::Command;
use tokio::sync::{OwnedSemaphorePermit, Semaphore};
use tokio::time::{MissedTickBehavior, interval, timeout};
use tokio_rustls::TlsAcceptor;

use super::enrollment::{AuthenticatedPeer, Enrollments, MembershipError};
use super::state::{DEFAULT_REPLAY_CAPACITY, MAX_REPLAY_CAPACITY, ReceiverState, StateError};
use super::tls;
use super::{MAX_IPC_BYTES, MAX_MESSAGE_BYTES, Operation, PROFILE};

const MAX_CONNECTIONS: usize = 16;
const DEFAULT_SENDER_CONNECTIONS: usize = 4;
const DEFAULT_HANDSHAKES_PER_IP: usize = 8;
const DEFAULT_HANDSHAKE_TIMEOUT_MS: u64 = 5_000;
const MIN_HANDSHAKE_TIMEOUT_MS: u64 = 250;
const MAX_HANDSHAKE_TIMEOUT_MS: u64 = 10_000;
const CONNECTION_TIMEOUT: Duration = Duration::from_secs(20);
const REFUSAL_TIMEOUT: Duration = Duration::from_secs(1);
const HANDLER_TIMEOUT: Duration = Duration::from_secs(10);

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Configuration {
    profile: String,
    listen: SocketAddr,
    local_did: String,
    local_uri: String,
    certificate_chain: PathBuf,
    private_key: PathBuf,
    enrollment_file: PathBuf,
    state_db: PathBuf,
    #[serde(default)]
    require_leaf_pins: bool,
    #[serde(default = "default_replay_capacity")]
    replay_capacity: u32,
    sender_replay_capacity: Option<u32>,
    #[serde(default = "default_sender_connection_limit")]
    sender_connection_limit: usize,
    #[serde(default = "default_handshake_ip_limit")]
    handshake_ip_limit: usize,
    #[serde(default = "default_handshake_timeout_ms")]
    handshake_timeout_ms: u64,
    handler: Handler,
}

fn default_replay_capacity() -> u32 {
    DEFAULT_REPLAY_CAPACITY
}

fn default_sender_connection_limit() -> usize {
    DEFAULT_SENDER_CONNECTIONS
}

fn default_handshake_ip_limit() -> usize {
    DEFAULT_HANDSHAKES_PER_IP
}

fn default_handshake_timeout_ms() -> u64 {
    DEFAULT_HANDSHAKE_TIMEOUT_MS
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Handler {
    executable: PathBuf,
    #[serde(default)]
    args: Vec<String>,
    #[serde(default)]
    include_transport_evidence: bool,
}

struct Receiver {
    local_did: String,
    handler: Handler,
    enrollments: Arc<Enrollments>,
    state: Arc<ReceiverState>,
    sender_connections: ConnectionSlots<String>,
}

struct ConnectionSlots<K> {
    limit: usize,
    active: Mutex<HashMap<K, Weak<Semaphore>>>,
}

impl<K: Eq + Hash> ConnectionSlots<K> {
    fn new(limit: usize) -> Self {
        Self {
            limit,
            active: Mutex::new(HashMap::new()),
        }
    }

    fn try_acquire(&self, key: K) -> Option<OwnedSemaphorePermit> {
        let mut active = self.active.lock().ok()?;
        if let Some(slots) = active.get(&key).and_then(Weak::upgrade) {
            return slots.try_acquire_owned().ok();
        }
        active.retain(|_, slots| slots.strong_count() != 0);
        let slots = Arc::new(Semaphore::new(self.limit));
        active.insert(key, Arc::downgrade(&slots));
        slots.try_acquire_owned().ok()
    }
}

#[derive(Serialize)]
struct Admission<'a> {
    profile: &'static str,
    sender_did: &'a str,
    workload_uri: &'a str,
    recipient_did: &'a str,
    message_id: &'a str,
    enrollment_revision: u64,
    #[serde(skip_serializing_if = "Option::is_none")]
    transport_evidence: Option<tls::Observation>,
    body: &'a Value,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
struct RecoveryRequest {
    profile: String,
    message_id: String,
    #[serde(rename = "nexusSenderDID")]
    sender_did: String,
    #[serde(rename = "nexusRecipientDID")]
    recipient_did: String,
}

pub(super) async fn serve(path: &Path) -> io::Result<()> {
    let config = load_configuration(path).map_err(io::Error::other)?;
    let sender_replay_capacity = config
        .sender_replay_capacity
        .unwrap_or_else(|| config.replay_capacity.div_ceil(2));
    let state = Arc::new(
        ReceiverState::open(
            &config.state_db,
            &config.local_did,
            &config.local_uri,
            config.replay_capacity,
            sender_replay_capacity,
        )
        .map_err(|_| io::Error::other("receiver_state_unavailable"))?,
    );
    let (tls_config, enrollments) = tls::server_config(
        &config.local_uri,
        &config.certificate_chain,
        &config.private_key,
        config.enrollment_file,
        state.clone(),
        config.require_leaf_pins,
    )
    .map_err(io::Error::other)?;
    let listener = TcpListener::bind(config.listen).await?;
    {
        let mut stdout = io::stdout().lock();
        writeln!(
            stdout,
            "{}",
            serde_json::json!({
                "status": "listening", "profile": PROFILE, "address": listener.local_addr()?.to_string(),
                "connection_limit": MAX_CONNECTIONS, "sender_connection_limit": config.sender_connection_limit,
                "handshake_ip_limit": config.handshake_ip_limit, "handshake_timeout_ms": config.handshake_timeout_ms,
                "replay_capacity": config.replay_capacity, "sender_replay_capacity": sender_replay_capacity,
            })
        )?;
        stdout.flush()?;
    }

    let acceptor = TlsAcceptor::from(tls_config);
    let handshake_slots = ConnectionSlots::new(config.handshake_ip_limit);
    let handshake_budget = Duration::from_millis(config.handshake_timeout_ms);
    let receiver = Arc::new(Receiver {
        local_did: config.local_did,
        handler: config.handler,
        enrollments,
        state,
        sender_connections: ConnectionSlots::new(config.sender_connection_limit),
    });
    let publisher = receiver.enrollments.clone();
    tokio::spawn(async move {
        let mut ticks = interval(Duration::from_secs(1));
        ticks.set_missed_tick_behavior(MissedTickBehavior::Skip);
        loop {
            ticks.tick().await;
            let _ = publisher.refresh();
        }
    });
    let capacity = Arc::new(Semaphore::new(MAX_CONNECTIONS));
    loop {
        let (socket, address) = match listener.accept().await {
            Ok(accepted) => accepted,
            Err(error)
                if matches!(
                    error.kind(),
                    io::ErrorKind::Interrupted | io::ErrorKind::ConnectionAborted
                ) =>
            {
                continue;
            }
            Err(error) => return Err(error),
        };
        let Ok(slot) = capacity.clone().try_acquire_owned() else {
            continue;
        };
        let Some(handshake_slot) = handshake_slots.try_acquire(address.ip().to_canonical()) else {
            continue;
        };
        let acceptor = acceptor.clone();
        let receiver = receiver.clone();
        tokio::spawn(async move {
            let _slot = slot;
            let _ = timeout(CONNECTION_TIMEOUT, async move {
                let completed = timeout(handshake_budget, acceptor.accept(socket)).await;
                drop(handshake_slot);
                let Ok(Ok(stream)) = completed else {
                    return;
                };
                let Ok(peer) = receiver.enrollments.authenticated_peer(stream.get_ref().1) else {
                    return;
                };
                let Ok(evidence) = receiver
                    .handler
                    .include_transport_evidence
                    .then(|| {
                        tls::Observation::from_verified(stream.get_ref().1, tls::Direction::Inbound)
                    })
                    .transpose()
                else {
                    return;
                };
                let _sender_slot = receiver
                    .sender_connections
                    .try_acquire(peer.agent_did.clone());
                let congested = _sender_slot.is_none();
                let service = service_fn(|request| async {
                    let reply = if congested {
                        problem_response(
                            StatusCode::TOO_MANY_REQUESTS,
                            "sender_concurrency_exhausted",
                        )
                    } else {
                        receiver.receive(&peer, evidence, request).await
                    };
                    Ok::<_, Infallible>(reply)
                });
                let connection = http1::Builder::new()
                    .keep_alive(false)
                    .max_buf_size(32 * 1024)
                    .serve_connection(TokioIo::new(stream), service);
                if congested {
                    // Refused connections can exchange headers briefly, with no body admission.
                    let _ = timeout(REFUSAL_TIMEOUT, connection).await;
                } else {
                    let _ = connection.await;
                }
            })
            .await;
        });
    }
}

pub(super) fn init_state(path: &Path) -> io::Result<()> {
    let config = load_configuration(path).map_err(io::Error::other)?;
    ReceiverState::initialize(&config.state_db, &config.local_did, &config.local_uri)
        .map_err(|_| io::Error::other("receiver_state_initialization_failed"))
}

fn load_configuration(path: &Path) -> Result<Configuration, &'static str> {
    if !path.is_absolute() {
        return Err("invalid_configuration");
    }
    let mut data = Vec::new();
    File::open(path)
        .map_err(|_| "invalid_configuration")?
        .take((MAX_IPC_BYTES + 1) as u64)
        .read_to_end(&mut data)
        .map_err(|_| "invalid_configuration")?;
    if data.len() > MAX_IPC_BYTES {
        return Err("invalid_configuration");
    }
    let config: Configuration =
        serde_json::from_slice(&data).map_err(|_| "invalid_configuration")?;
    if config.profile != PROFILE
        || !tls::valid_did(&config.local_did)
        || !tls::valid_workload_uri(&config.local_uri)
        || !config.state_db.is_absolute()
        || !(1..=MAX_REPLAY_CAPACITY).contains(&config.replay_capacity)
        || config
            .sender_replay_capacity
            .is_some_and(|limit| !(1..=config.replay_capacity).contains(&limit))
        || !(1..=MAX_CONNECTIONS).contains(&config.sender_connection_limit)
        || !(1..=MAX_CONNECTIONS).contains(&config.handshake_ip_limit)
        || !(MIN_HANDSHAKE_TIMEOUT_MS..=MAX_HANDSHAKE_TIMEOUT_MS)
            .contains(&config.handshake_timeout_ms)
        || !config.handler.executable.is_absolute()
    {
        return Err("invalid_configuration");
    }
    Ok(config)
}

impl Receiver {
    async fn receive(
        &self,
        peer: &AuthenticatedPeer,
        evidence: Option<tls::Observation>,
        request: Request<Incoming>,
    ) -> Response<Full<Bytes>> {
        match self.handle(peer, evidence, request).await {
            Ok((operation, reply)) => response(StatusCode::OK, operation.media_type(), reply),
            Err((status, code)) => problem_response(status, code),
        }
    }

    async fn handle(
        &self,
        peer: &AuthenticatedPeer,
        evidence: Option<tls::Observation>,
        request: Request<Incoming>,
    ) -> Result<(Operation, Bytes), (StatusCode, &'static str)> {
        if request.uri().authority().is_some()
            || request.uri().scheme().is_some()
            || request.uri().query().is_some()
        {
            return Err((StatusCode::NOT_FOUND, "route_not_enrolled"));
        }
        let operation = Operation::from_path(request.uri().path())
            .ok_or((StatusCode::NOT_FOUND, "route_not_enrolled"))?;
        if request.method() != Method::POST {
            return Err((StatusCode::METHOD_NOT_ALLOWED, "unsupported_method"));
        }
        let mut versions = request.headers().get_all("A2A-Version").iter();
        if versions.next().and_then(|value| value.to_str().ok()) != Some("1.0")
            || versions.next().is_some()
        {
            return Err((StatusCode::BAD_REQUEST, "unsupported_a2a_version"));
        }
        if !operation.accepts_media(request.headers())
            || request.headers().contains_key(CONTENT_ENCODING)
        {
            return Err((StatusCode::UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type"));
        }
        let bytes = Limited::new(request.into_body(), MAX_MESSAGE_BYTES)
            .collect()
            .await
            .map_err(|_| (StatusCode::PAYLOAD_TOO_LARGE, "body_rejected"))?
            .to_bytes();
        let reply = match operation {
            Operation::SendMessage => {
                let body = serde_json::from_slice(&bytes)
                    .map_err(|_| (StatusCode::BAD_REQUEST, "invalid_message"))?;
                self.admit(peer, evidence, body).await?
            }
            Operation::CheckAdmission | Operation::FenceAdmission => {
                let query = serde_json::from_slice(&bytes)
                    .map_err(|_| (StatusCode::BAD_REQUEST, "invalid_message"))?;
                self.reconcile(peer, query, operation == Operation::FenceAdmission)?
            }
        };
        Ok((operation, reply))
    }

    async fn admit(
        &self,
        peer: &AuthenticatedPeer,
        evidence: Option<tls::Observation>,
        body: Value,
    ) -> Result<Bytes, (StatusCode, &'static str)> {
        let message = &body["message"];
        let message_id = message["messageId"]
            .as_str()
            .filter(|id| !id.is_empty())
            .ok_or((StatusCode::BAD_REQUEST, "invalid_message"))?;
        if !message["parts"]
            .as_array()
            .is_some_and(|parts| !parts.is_empty() && parts.iter().all(Value::is_object))
        {
            return Err((StatusCode::BAD_REQUEST, "invalid_message"));
        }
        let metadata = &message["metadata"];
        // A2A uses ROLE_USER for the request side. Admit legacy experimental senders as well.
        if !matches!(message["role"].as_str(), Some("ROLE_USER" | "ROLE_AGENT"))
            || metadata["nexusSenderDID"].as_str() != Some(peer.agent_did.as_str())
            || metadata["nexusRecipientDID"].as_str() != Some(self.local_did.as_str())
        {
            return Err((StatusCode::FORBIDDEN, "enrollment_mismatch"));
        }

        let revision = self
            .enrollments
            .authorize(peer)
            .map_err(membership_refusal)?;
        self.state
            .reserve(revision, &peer.agent_did, message_id)
            .map_err(state_refusal)?;
        // File and database operations can outlast the enrollment lease or a revocation.
        let revision = self
            .enrollments
            .authorize(peer)
            .map_err(membership_refusal)?;
        let admission = Admission {
            profile: PROFILE,
            sender_did: &peer.agent_did,
            workload_uri: &peer.workload_uri,
            recipient_did: &self.local_did,
            message_id,
            enrollment_revision: revision.number,
            transport_evidence: evidence,
            body: &body,
        };
        match timeout(HANDLER_TIMEOUT, self.handler.dispatch(admission)).await {
            Ok(Ok(reply)) => {
                self.enrollments
                    .authorize(peer)
                    .map_err(membership_refusal)?;
                Ok(reply)
            }
            Ok(Err(_)) => Err((StatusCode::BAD_GATEWAY, "handler_failed")),
            Err(_) => Err((StatusCode::GATEWAY_TIMEOUT, "handler_timeout")),
        }
    }

    fn reconcile(
        &self,
        peer: &AuthenticatedPeer,
        query: RecoveryRequest,
        fence: bool,
    ) -> Result<Bytes, (StatusCode, &'static str)> {
        if query.profile != PROFILE || query.message_id.is_empty() {
            return Err((StatusCode::BAD_REQUEST, "invalid_message"));
        }
        if query.sender_did != peer.agent_did || query.recipient_did != self.local_did {
            return Err((StatusCode::FORBIDDEN, "enrollment_mismatch"));
        }
        let revision = self
            .enrollments
            .authorize(peer)
            .map_err(membership_refusal)?;
        let status = self
            .state
            .reconcile(revision, &peer.agent_did, &query.message_id, fence)
            .map_err(state_refusal)?;
        self.enrollments
            .authorize(peer)
            .map_err(membership_refusal)?;
        Ok(Bytes::from(
            serde_json::json!({
                "profile": PROFILE,
                "messageId": query.message_id,
                "nexusRecipientDID": self.local_did,
                "nexusSenderDID": peer.agent_did,
                "admission": status,
                "enrollmentRevision": revision.number,
            })
            .to_string(),
        ))
    }
}

fn membership_refusal(error: MembershipError) -> (StatusCode, &'static str) {
    match error {
        MembershipError::Changed => (StatusCode::FORBIDDEN, "enrollment_changed"),
        MembershipError::Unavailable => (StatusCode::SERVICE_UNAVAILABLE, "enrollment_unavailable"),
    }
}

fn state_refusal(error: StateError) -> (StatusCode, &'static str) {
    match error {
        StateError::AlreadyAdmitted => (StatusCode::CONFLICT, "message_already_admitted"),
        StateError::AlreadyFenced => (StatusCode::CONFLICT, "message_fenced"),
        StateError::CapacityReached => {
            (StatusCode::SERVICE_UNAVAILABLE, "replay_capacity_exhausted")
        }
        StateError::SenderCapacityReached => (
            StatusCode::TOO_MANY_REQUESTS,
            "sender_replay_capacity_exhausted",
        ),
        StateError::FloorChanged => membership_refusal(MembershipError::Unavailable),
        StateError::Unavailable => (
            StatusCode::SERVICE_UNAVAILABLE,
            "receiver_state_unavailable",
        ),
    }
}

impl Handler {
    async fn dispatch(&self, admission: Admission<'_>) -> io::Result<Bytes> {
        let input = serde_json::to_vec(&admission)?;
        if input.len() > MAX_IPC_BYTES {
            return Err(io::Error::other("handler_resource_limit"));
        }
        let mut child = Command::new(&self.executable)
            .args(&self.args)
            .kill_on_drop(true)
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()?;
        let mut stdin = child
            .stdin
            .take()
            .ok_or_else(|| io::Error::other("handler_stdin"))?;
        let mut stdout = child
            .stdout
            .take()
            .ok_or_else(|| io::Error::other("handler_stdout"))?
            .take((MAX_MESSAGE_BYTES + 1) as u64);
        let mut result = Vec::new();
        tokio::try_join!(
            async move {
                stdin.write_all(&input).await?;
                stdin.shutdown().await
            },
            stdout.read_to_end(&mut result)
        )?;
        if result.len() > MAX_MESSAGE_BYTES || !child.wait().await?.success() {
            return Err(io::Error::other("handler_failed"));
        }
        let body: Value = serde_json::from_slice(&result)?;
        if !body.is_object() {
            return Err(io::Error::other("invalid_handler_response"));
        }
        let reply = serde_json::to_vec(&body)?;
        if reply.len() > MAX_MESSAGE_BYTES {
            return Err(io::Error::other("handler_resource_limit"));
        }
        Ok(Bytes::from(reply))
    }
}

fn problem_response(status: StatusCode, code: &'static str) -> Response<Full<Bytes>> {
    let body = serde_json::json!({
        "type": "about:blank", "status": status.as_u16(),
        "title": status.canonical_reason().unwrap_or("Request rejected"), "code": code,
    });
    response(
        status,
        "application/problem+json",
        Bytes::from(body.to_string()),
    )
}

fn response(status: StatusCode, media_type: &'static str, body: Bytes) -> Response<Full<Bytes>> {
    let mut builder = Response::builder()
        .status(status)
        .header(CONTENT_TYPE, media_type)
        .header(CACHE_CONTROL, "no-store")
        .header(CONNECTION, "close");
    if status == StatusCode::METHOD_NOT_ALLOWED {
        builder = builder.header(hyper::header::ALLOW, "POST");
    }
    builder
        .body(Full::new(body))
        .expect("static HTTP response headers")
}

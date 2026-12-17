use http_body_util::{BodyExt, Full, Limited};
use hyper::body::{Bytes, Incoming};
use hyper::header::{ACCEPT, ACCEPT_ENCODING, CONTENT_TYPE, HOST};
use hyper::{Method, Request, Uri};
use hyper_util::rt::TokioIo;
use rustls::RootCertStore;
use rustls::pki_types::ServerName;
use serde::{Deserialize, Serialize, de::DeserializeOwned};
use serde_json::Value;
use std::io::{self, Read};
use std::path::PathBuf;
use std::sync::Arc;
use std::time::Duration;
use tokio::net::TcpStream;
use tokio_rustls::TlsConnector;

mod credentials;
mod enrollment;
mod receive;
mod sender;
mod state;
mod tls;

const PROFILE: &str = "nexus-a2a-pq/1";
const A2A_MEDIA_TYPE: &str = "application/a2a+json";
const JSON_MEDIA_TYPE: &str = "application/json";
const SEND_PATH: &str = "/message:send";
const CHECK_PATH: &str = "/nexus/message-admission:check";
const FENCE_PATH: &str = "/nexus/message-admission:fence";
const MAX_IPC_BYTES: usize = 2 * 1024 * 1024;
const MAX_MESSAGE_BYTES: usize = 1024 * 1024;

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Exchange {
    profile: String,
    #[serde(default)]
    operation: Operation,
    #[serde(default)]
    collect_evidence: bool,
    endpoint: String,
    peer_uri: String,
    #[serde(default)]
    leaf_sha384: credentials::LeafPins,
    trust_bundle: Option<PathBuf>,
    local_uri: String,
    certificate_chain: PathBuf,
    private_key: PathBuf,
    body: Value,
}

#[derive(Clone, Copy, Default, Deserialize, PartialEq, Eq)]
#[serde(rename_all = "snake_case")]
enum Operation {
    #[default]
    SendMessage,
    CheckAdmission,
    FenceAdmission,
}

impl Operation {
    fn from_path(path: &str) -> Option<Self> {
        match path {
            SEND_PATH => Some(Self::SendMessage),
            CHECK_PATH => Some(Self::CheckAdmission),
            FENCE_PATH => Some(Self::FenceAdmission),
            _ => None,
        }
    }

    fn path(self, endpoint_path: &str) -> Result<String, &'static str> {
        let suffix = match self {
            Self::SendMessage => return Ok(endpoint_path.to_owned()),
            Self::CheckAdmission => CHECK_PATH,
            Self::FenceAdmission => FENCE_PATH,
        };
        let base = endpoint_path
            .strip_suffix(SEND_PATH)
            .ok_or("admission_recovery_unsupported")?;
        Ok(format!("{base}{suffix}"))
    }

    fn media_type(self) -> &'static str {
        match self {
            Self::SendMessage => A2A_MEDIA_TYPE,
            Self::CheckAdmission | Self::FenceAdmission => JSON_MEDIA_TYPE,
        }
    }

    fn accepts_media(self, headers: &hyper::HeaderMap) -> bool {
        let mut values = headers.get_all(CONTENT_TYPE).iter();
        let mime = values
            .next()
            .and_then(|value| value.to_str().ok())
            .and_then(|value| value.split(';').next())
            .map(str::trim);
        values.next().is_none()
            && mime.is_some_and(|mime| {
                mime.eq_ignore_ascii_case(self.media_type())
                    || (self == Self::SendMessage && mime.eq_ignore_ascii_case(JSON_MEDIA_TYPE))
            })
    }

    fn identity_fields(self, body: &Value) -> &Value {
        match self {
            Self::SendMessage => &body["message"]["metadata"],
            Self::CheckAdmission | Self::FenceAdmission => body,
        }
    }
}

#[derive(Serialize)]
#[serde(tag = "status", rename_all = "snake_case")]
enum Reply {
    Ok {
        profile: &'static str,
        #[serde(flatten)]
        result: ExchangeResult,
    },
    Rejected {
        code: &'static str,
    },
}

#[derive(Serialize)]
struct ExchangeResult {
    body: Value,
    #[serde(skip_serializing_if = "Option::is_none")]
    transport_evidence: Option<tls::Observation>,
}

#[tokio::main(flavor = "current_thread")]
async fn main() -> io::Result<()> {
    let args: Vec<_> = std::env::args_os().skip(1).collect();
    match args.as_slice() {
        [] => send_from_stdin().await,
        [mode, config] if mode == "send" => send_enrolled(&PathBuf::from(config)).await,
        [mode, config] if mode == "init-sender" => sender::initialize(&PathBuf::from(config)),
        [mode, config, snapshot] if mode == "publish-sender" => {
            sender::publish(&PathBuf::from(config), &PathBuf::from(snapshot))
        }
        [mode, config] if mode == "serve" => receive::serve(&PathBuf::from(config)).await,
        [mode, config] if mode == "init-state" => receive::init_state(&PathBuf::from(config)),
        _ => Err(io::Error::other(
            "usage: nexus-pq-transport [serve|init-state|send|init-sender /absolute/config.json] or publish-sender /absolute/config.json /absolute/snapshot.json",
        )),
    }
}

async fn send_from_stdin() -> io::Result<()> {
    let result = match read_exchange::<Exchange>() {
        Ok(request) => static_exchange(request).await,
        Err(code) => Err(code),
    };
    write_reply(result)
}

async fn static_exchange(request: Exchange) -> Result<ExchangeResult, &'static str> {
    let bundle = request
        .trust_bundle
        .as_deref()
        .ok_or("invalid_configuration")?;
    let roots = tls::load_roots(bundle)?;
    timed_exchange(request, roots, None).await
}

async fn send_enrolled(config: &std::path::Path) -> io::Result<()> {
    match read_exchange().and_then(|request| sender::prepare(config, request)) {
        Ok((request, issuer_pem, gate)) => {
            let result = match tls::roots_from_pem(&issuer_pem) {
                Ok(roots) => timed_exchange(request, roots, Some(gate.clone())).await,
                Err(code) => Err(code),
            };
            match gate.while_current(|| write_reply(result)) {
                Ok(written) => written,
                Err(code) => write_reply(Err(code)),
            }
        }
        Err(code) => write_reply(Err(code)),
    }
}

fn write_reply(result: Result<ExchangeResult, &'static str>) -> io::Result<()> {
    let reply = match result {
        Ok(result) => Reply::Ok {
            profile: PROFILE,
            result,
        },
        Err(code) => Reply::Rejected { code },
    };
    serde_json::to_writer(io::stdout().lock(), &reply).map_err(io::Error::other)
}

fn read_exchange<T: DeserializeOwned>() -> Result<T, &'static str> {
    let mut data = Vec::new();
    io::stdin()
        .lock()
        .take((MAX_IPC_BYTES + 1) as u64)
        .read_to_end(&mut data)
        .map_err(|_| "invalid_configuration")?;
    if data.len() > MAX_IPC_BYTES {
        return Err("message_too_large");
    }
    serde_json::from_slice(&data).map_err(|_| "invalid_configuration")
}

async fn timed_exchange(
    request: Exchange,
    roots: RootCertStore,
    gate: Option<Arc<sender::Gate>>,
) -> Result<ExchangeResult, &'static str> {
    tokio::time::timeout(Duration::from_secs(120), exchange(request, roots, gate))
        .await
        .unwrap_or(Err("transport_timeout"))
}

async fn exchange(
    request: Exchange,
    roots: RootCertStore,
    gate: Option<Arc<sender::Gate>>,
) -> Result<ExchangeResult, &'static str> {
    if request.profile != PROFILE
        || !request.body.is_object()
        || (request.collect_evidence && request.operation == Operation::FenceAdmission)
    {
        return Err("invalid_configuration");
    }
    let body = serde_json::to_vec(&request.body).map_err(|_| "invalid_message")?;
    if body.len() > MAX_MESSAGE_BYTES {
        return Err("message_too_large");
    }
    let uri = outbound_uri(&request.endpoint)?;
    let operation = request.operation;
    let path = operation.path(uri.path())?;
    let authority = uri.authority().ok_or("invalid_configuration")?;
    let host = authority.host();
    let host = host
        .strip_prefix('[')
        .and_then(|host| host.strip_suffix(']'))
        .unwrap_or(host);
    let port = authority.port_u16().unwrap_or(443);
    let name = ServerName::try_from(host.to_owned()).map_err(|_| "invalid_configuration")?;
    let (config, client_auth) = tls::client_config(&request, roots)?;
    let connector = TlsConnector::from(config);
    if let Some(gate) = &gate {
        gate.while_current(|| ())?;
    }
    let socket = TcpStream::connect((host, port))
        .await
        .map_err(|_| "peer_unreachable")?;
    let stream = connector
        .connect(name, socket)
        .await
        .map_err(|_| "handshake_rejected")?;
    tls::verify_peer(stream.get_ref().1, &request.peer_uri, &request.leaf_sha384)?;
    if !client_auth.selected() {
        return Err("handshake_rejected");
    }
    let transport_evidence = request
        .collect_evidence
        .then(|| tls::Observation::from_verified(stream.get_ref().1, tls::Direction::Outbound))
        .transpose()?;
    if let Some(gate) = &gate {
        gate.while_current(|| ())?;
    }

    let request = Request::builder()
        .method(Method::POST)
        .uri(path)
        .header(HOST, authority.as_str())
        .header(CONTENT_TYPE, operation.media_type())
        .header(ACCEPT, operation.media_type())
        .header(ACCEPT_ENCODING, "identity")
        .header("A2A-Version", "1.0")
        .body(Full::new(Bytes::from(body)))
        .map_err(|_| "invalid_configuration")?;
    let (mut sender, connection) = hyper::client::conn::http1::Builder::new()
        .max_buf_size(32 * 1024)
        .handshake(TokioIo::new(sender::ProtectedIo::new(stream, gate)))
        .await
        .map_err(|_| "response_rejected")?;
    tokio::spawn(connection);
    let response = sender
        .send_request(request)
        .await
        .map_err(|_| "response_rejected")?;
    if !response.status().is_success() {
        if operation != Operation::SendMessage && matches!(response.status().as_u16(), 404 | 405) {
            return Err("admission_recovery_unsupported");
        }
        return Err(peer_rejection(response).await);
    }
    if !operation.accepts_media(response.headers()) {
        return Err("response_rejected");
    }
    let bytes = Limited::new(response.into_body(), MAX_MESSAGE_BYTES)
        .collect()
        .await
        .map_err(|_| "response_rejected")?
        .to_bytes();
    let body: Value = serde_json::from_slice(&bytes).map_err(|_| "response_rejected")?;
    if !body.is_object() {
        return Err("response_rejected");
    }
    Ok(ExchangeResult {
        body,
        transport_evidence,
    })
}

fn outbound_uri(endpoint: &str) -> Result<Uri, &'static str> {
    let uri = endpoint
        .parse::<Uri>()
        .map_err(|_| "invalid_configuration")?;
    let authority = uri.authority().ok_or("invalid_configuration")?;
    if uri.scheme_str() != Some("https")
        || authority.as_str().contains('@')
        || uri.query().is_some()
        || endpoint.contains('#')
        || authority.port_u16() == Some(0)
    {
        return Err("invalid_configuration");
    }
    Ok(uri)
}

async fn peer_rejection(response: hyper::Response<Incoming>) -> &'static str {
    let status = response.status().as_u16();
    let mime = response
        .headers()
        .get(CONTENT_TYPE)
        .and_then(|value| value.to_str().ok());
    if !matches!(status, 403 | 409 | 429 | 502 | 503 | 504)
        || mime != Some("application/problem+json")
    {
        return "response_rejected";
    }
    let Ok(body) = Limited::new(response.into_body(), 4096).collect().await else {
        return "response_rejected";
    };
    let Ok(problem) = serde_json::from_slice::<Value>(&body.to_bytes()) else {
        return "response_rejected";
    };
    match (status, problem["code"].as_str()) {
        (403, Some("enrollment_changed")) => "enrollment_changed",
        (403, Some("enrollment_mismatch")) => "enrollment_mismatch",
        (409, Some("message_already_admitted")) => "message_already_admitted",
        (409, Some("message_fenced")) => "message_fenced",
        (429, Some("sender_concurrency_exhausted")) => "sender_concurrency_exhausted",
        (429, Some("sender_replay_capacity_exhausted")) => "sender_replay_capacity_exhausted",
        (502, Some("handler_failed")) => "handler_failed",
        (503, Some("enrollment_unavailable")) => "enrollment_unavailable",
        (503, Some("receiver_state_unavailable")) => "receiver_state_unavailable",
        (503, Some("replay_capacity_exhausted")) => "replay_capacity_exhausted",
        (504, Some("handler_timeout")) => "handler_timeout",
        _ => "response_rejected",
    }
}

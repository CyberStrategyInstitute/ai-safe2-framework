use aws_lc_rs::digest::{Context, SHA384};
use rusqlite::{Connection, OptionalExtension, TransactionBehavior, params};
use rustls::pki_types::UnixTime;
use serde::Deserialize;
use std::collections::HashMap;
use std::fs::File;
use std::io::{self, Read, Write};
use std::path::{Path, PathBuf};
use std::pin::Pin;
use std::sync::{
    Arc, Mutex, OnceLock,
    atomic::{AtomicBool, Ordering},
};
use std::task::{Context as TaskContext, Poll};
use tokio::io::{AsyncRead, AsyncWrite, ReadBuf};

use super::credentials::LeafPins;
use super::state::{create_connection, fingerprint_hex, hash_field, open_connection};
use super::{Exchange, MAX_IPC_BYTES, Operation, PROFILE, outbound_uri, tls};

const APPLICATION_ID: i32 = 0x4e585053; // NXPS
const SCHEMA_VERSION: i32 = 2;
const MAX_LEASE_SECONDS: u64 = 300;
const MAX_ROUTES: usize = 1024;
const MAX_BUNDLE_BYTES: usize = 256 * 1024;
const MAX_TOTAL_BUNDLE_BYTES: usize = 8 * 1024 * 1024;
const UNAVAILABLE: &str = "sender_enrollment_unavailable";
const CHANGED: &str = "recipient_enrollment_changed";
const INTERRUPTED: &str = "sender_enrollment_interrupted";

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Settings {
    profile: String,
    local_did: String,
    local_uri: String,
    certificate_chain: PathBuf,
    private_key: PathBuf,
    state_db: PathBuf,
    #[serde(default)]
    require_leaf_pins: bool,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct Publication {
    revision: u64,
    valid_until_unix: u64,
    peers: Vec<PublishedRoute>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
struct PublishedRoute {
    name: String,
    agent_did: String,
    workload_uri: String,
    endpoint: String,
    trust_bundle: PathBuf,
    #[serde(default)]
    leaf_sha384: LeafPins,
}

struct VerifiedRoute {
    definition: PublishedRoute,
    issuer_pem: Vec<u8>,
    fingerprint: [u8; 48],
}

struct StoredRoute {
    did: String,
    peer_uri: String,
    endpoint: String,
    issuer_pem: Vec<u8>,
    generation: Vec<u8>,
    leaf_pins: Option<Vec<u8>>,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub(super) struct Request {
    profile: String,
    #[serde(default)]
    operation: Operation,
    #[serde(default)]
    collect_evidence: bool,
    peer_name: String,
    body: serde_json::Value,
}

pub(super) struct Gate {
    state: Mutex<Connection>,
    route: String,
    generation: Vec<u8>,
    bytes_started: AtomicBool,
    failure: OnceLock<&'static str>,
}

pub(super) struct ProtectedIo<T> {
    io: T,
    gate: Option<Arc<Gate>>,
}

pub(super) fn initialize(path: &Path) -> io::Result<()> {
    let settings = load_settings(path).map_err(io::Error::other)?;
    let mut connection =
        create_connection(&settings.state_db).map_err(|_| io::Error::other(UNAVAILABLE))?;
    let tx = connection
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(state_error)?;
    tx.execute_batch(
        "CREATE TABLE sender (
            id INTEGER PRIMARY KEY CHECK(id = 1),
            did TEXT NOT NULL,
            uri TEXT NOT NULL,
            revision BLOB CHECK(length(revision) = 8),
            fingerprint BLOB CHECK(length(fingerprint) = 48),
            applied_at INTEGER NOT NULL DEFAULT 0,
            valid_until INTEGER NOT NULL DEFAULT 0,
            CHECK((revision IS NULL) = (fingerprint IS NULL))
        ) STRICT;
        CREATE TABLE route (
            name TEXT PRIMARY KEY,
            did TEXT NOT NULL,
            uri TEXT NOT NULL,
            endpoint TEXT NOT NULL,
            issuer_pem BLOB NOT NULL,
            fingerprint BLOB NOT NULL CHECK(length(fingerprint) = 48),
            generation BLOB NOT NULL CHECK(length(generation) = 8),
            leaf_pins BLOB
        ) STRICT, WITHOUT ROWID;",
    )
    .map_err(state_error)?;
    tx.execute(
        "INSERT INTO sender (id, did, uri) VALUES (1, ?1, ?2)",
        (&settings.local_did, &settings.local_uri),
    )
    .map_err(state_error)?;
    tx.pragma_update(None, "application_id", APPLICATION_ID)
        .map_err(state_error)?;
    tx.pragma_update(None, "user_version", SCHEMA_VERSION)
        .map_err(state_error)?;
    tx.commit().map_err(state_error)
}

pub(super) fn publish(settings_path: &Path, publication_path: &Path) -> io::Result<()> {
    let settings = load_settings(settings_path).map_err(io::Error::other)?;
    let encoded = read_file(publication_path, MAX_IPC_BYTES).map_err(io::Error::other)?;
    let input: Publication =
        serde_json::from_slice(&encoded).map_err(|_| io::Error::other("invalid_configuration"))?;
    if input.revision == 0 || input.peers.len() > MAX_ROUTES {
        return Err(io::Error::other("invalid_configuration"));
    }
    let routes =
        verify_routes(input.peers, settings.require_leaf_pins).map_err(io::Error::other)?;
    let mut digest = Context::new(&SHA384);
    digest.update(b"nexus-a2a-pq/1 sender enrollment");
    hash_field(&mut digest, &encoded);
    let mut names: Vec<_> = routes.keys().collect();
    names.sort_unstable();
    for name in names {
        hash_field(&mut digest, &routes[name].fingerprint);
    }
    let digest = digest.finish();
    let fingerprint = digest.as_ref();
    let revision = input.revision.to_be_bytes();
    let mut connection = open_state(&settings).map_err(io::Error::other)?;
    let tx = connection
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(state_error)?;
    let now = UnixTime::now().as_secs();
    if !valid_lease(now, input.valid_until_unix) {
        return Err(io::Error::other(UNAVAILABLE));
    }
    let current: (Option<Vec<u8>>, Option<Vec<u8>>) = tx
        .query_row(
            "SELECT revision, fingerprint FROM sender WHERE id = 1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .map_err(state_error)?;
    let applied_at = match current {
        (Some(prior), Some(previous_fingerprint))
            if prior.as_slice() == revision && previous_fingerprint == fingerprint =>
        {
            validate_freshness(&tx).map_err(io::Error::other)?
        }
        (Some(prior), _) if prior.as_slice() >= revision.as_slice() => {
            return Err(io::Error::other(UNAVAILABLE));
        }
        _ => {
            update_routes(&tx, &routes, &revision).map_err(state_error)?;
            let applied_epoch = i64::try_from(now).map_err(|_| io::Error::other(UNAVAILABLE))?;
            let expires_epoch =
                i64::try_from(input.valid_until_unix).map_err(|_| io::Error::other(UNAVAILABLE))?;
            tx.execute(
                "UPDATE sender SET revision = ?1, fingerprint = ?2, applied_at = ?3,
                 valid_until = ?4 WHERE id = 1",
                params![
                    revision.as_slice(),
                    fingerprint,
                    applied_epoch,
                    expires_epoch
                ],
            )
            .map_err(state_error)?;
            now
        }
    };
    tx.commit().map_err(state_error)?;
    let acknowledgement = serde_json::json!({
        "status": "sender_enrollment_applied",
        "profile": PROFILE,
        "publication_sha384": fingerprint_hex(aws_lc_rs::digest::digest(&SHA384, &encoded).as_ref()),
        "enrollment_sha384": fingerprint_hex(fingerprint),
        "sender_did": settings.local_did,
        "sender_workload_uri": settings.local_uri,
        "revision": input.revision,
        "applied_at_unix": applied_at,
        "acknowledged_at_unix": UnixTime::now().as_secs(),
        "valid_until_unix": input.valid_until_unix,
    });
    let mut stdout = io::stdout().lock();
    serde_json::to_writer(&mut stdout, &acknowledgement).map_err(io::Error::other)?;
    stdout.write_all(b"\n")
}

fn verify_routes(
    routes: Vec<PublishedRoute>,
    require_leaf_pins: bool,
) -> Result<HashMap<String, VerifiedRoute>, &'static str> {
    let mut verified = HashMap::new();
    let mut total_bytes = 0;
    for definition in routes {
        if !valid_name(&definition.name)
            || !tls::valid_did(&definition.agent_did)
            || !tls::valid_workload_uri(&definition.workload_uri)
            || verified.contains_key(&definition.name)
            || (require_leaf_pins && !definition.leaf_sha384.configured())
        {
            return Err("invalid_configuration");
        }
        outbound_uri(&definition.endpoint)?;
        let issuer_pem = read_file(&definition.trust_bundle, MAX_BUNDLE_BYTES)?;
        total_bytes += issuer_pem.len();
        if total_bytes > MAX_TOTAL_BUNDLE_BYTES {
            return Err("invalid_configuration");
        }
        tls::roots_from_pem(&issuer_pem)?;
        let mut digest = Context::new(&SHA384);
        digest.update(b"nexus-a2a-pq/1 sender route");
        for field in [
            &definition.name,
            &definition.agent_did,
            &definition.workload_uri,
            &definition.endpoint,
        ] {
            hash_field(&mut digest, field.as_bytes());
        }
        hash_field(&mut digest, &issuer_pem);
        if let Some(pins) = definition.leaf_sha384.stored() {
            hash_field(&mut digest, pins);
        }
        let mut fingerprint = [0; 48];
        fingerprint.copy_from_slice(digest.finish().as_ref());
        verified.insert(
            definition.name.clone(),
            VerifiedRoute {
                definition,
                issuer_pem,
                fingerprint,
            },
        );
    }
    Ok(verified)
}

fn update_routes(
    tx: &Connection,
    routes: &HashMap<String, VerifiedRoute>,
    revision: &[u8],
) -> rusqlite::Result<()> {
    let mut existing = tx.prepare("SELECT name FROM route")?;
    let names: Vec<String> = existing
        .query_map([], |row| row.get(0))?
        .collect::<Result<_, _>>()?;
    for name in names {
        if !routes.contains_key(&name) {
            tx.execute("DELETE FROM route WHERE name = ?1", [name])?;
        }
    }
    let mut update = tx.prepare(
        "INSERT INTO route (name, did, uri, endpoint, issuer_pem, fingerprint, generation, leaf_pins)
         VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)
         ON CONFLICT(name) DO UPDATE SET did = excluded.did, uri = excluded.uri,
            endpoint = excluded.endpoint, issuer_pem = excluded.issuer_pem,
            fingerprint = excluded.fingerprint, generation = excluded.generation,
            leaf_pins = excluded.leaf_pins
         WHERE route.fingerprint != excluded.fingerprint",
    )?;
    for route in routes.values() {
        let definition = &route.definition;
        update.execute(params![
            definition.name,
            definition.agent_did,
            definition.workload_uri,
            definition.endpoint,
            route.issuer_pem,
            route.fingerprint.as_slice(),
            revision,
            definition.leaf_sha384.stored(),
        ])?;
    }
    Ok(())
}

pub(super) fn prepare(
    path: &Path,
    request: Request,
) -> Result<(Exchange, Vec<u8>, Arc<Gate>), &'static str> {
    let settings = load_settings(path)?;
    if request.profile != PROFILE || !valid_name(&request.peer_name) {
        return Err("invalid_configuration");
    }
    let metadata = request.operation.identity_fields(&request.body);
    if metadata["nexusSenderDID"].as_str() != Some(&settings.local_did) {
        return Err("sender_mismatch");
    }
    let mut state = open_state(&settings)?;
    let tx = state.transaction().map_err(|_| UNAVAILABLE)?;
    validate_freshness(&tx)?;
    let route = tx
        .query_row(
            "SELECT did, uri, endpoint, issuer_pem, generation, leaf_pins
             FROM route WHERE name = ?1",
            [&request.peer_name],
            |row| {
                Ok(StoredRoute {
                    did: row.get(0)?,
                    peer_uri: row.get(1)?,
                    endpoint: row.get(2)?,
                    issuer_pem: row.get(3)?,
                    generation: row.get(4)?,
                    leaf_pins: row.get(5)?,
                })
            },
        )
        .optional()
        .map_err(|_| UNAVAILABLE)?
        .ok_or(CHANGED)?;
    if metadata["nexusRecipientDID"].as_str() != Some(route.did.as_str()) {
        return Err("recipient_mismatch");
    }
    let leaf_sha384 = LeafPins::from_storage(route.leaf_pins).ok_or(UNAVAILABLE)?;
    if settings.require_leaf_pins && !leaf_sha384.configured() {
        return Err(UNAVAILABLE);
    }
    tx.commit().map_err(|_| UNAVAILABLE)?;
    let gate = Arc::new(Gate {
        state: Mutex::new(state),
        route: request.peer_name,
        generation: route.generation,
        bytes_started: AtomicBool::new(false),
        failure: OnceLock::new(),
    });
    let exchange = Exchange {
        profile: request.profile,
        operation: request.operation,
        collect_evidence: request.collect_evidence,
        endpoint: route.endpoint,
        peer_uri: route.peer_uri,
        leaf_sha384,
        trust_bundle: None,
        local_uri: settings.local_uri,
        certificate_chain: settings.certificate_chain,
        private_key: settings.private_key,
        body: request.body,
    };
    Ok((exchange, route.issuer_pem, gate))
}

fn load_settings(path: &Path) -> Result<Settings, &'static str> {
    let encoded = read_file(path, MAX_IPC_BYTES)?;
    let settings: Settings =
        serde_json::from_slice(&encoded).map_err(|_| "invalid_configuration")?;
    if settings.profile != PROFILE
        || !tls::valid_did(&settings.local_did)
        || !tls::valid_workload_uri(&settings.local_uri)
        || !settings.certificate_chain.is_absolute()
        || !settings.private_key.is_absolute()
        || !settings.state_db.is_absolute()
    {
        return Err("invalid_configuration");
    }
    Ok(settings)
}

fn open_state(settings: &Settings) -> Result<Connection, &'static str> {
    let mut connection = open_connection(&settings.state_db).map_err(|_| UNAVAILABLE)?;
    let application: i32 = connection
        .pragma_query_value(None, "application_id", |row| row.get(0))
        .map_err(|_| UNAVAILABLE)?;
    if application != APPLICATION_ID {
        return Err(UNAVAILABLE);
    }
    let bound: bool = connection
        .query_row(
            "SELECT did = ?1 AND uri = ?2 FROM sender WHERE id = 1",
            (&settings.local_did, &settings.local_uri),
            |row| row.get(0),
        )
        .map_err(|_| UNAVAILABLE)?;
    if !bound {
        return Err(UNAVAILABLE);
    }
    migrate(&mut connection)?;
    Ok(connection)
}

fn migrate(connection: &mut Connection) -> Result<(), &'static str> {
    let version = |db: &Connection| -> Result<i32, &'static str> {
        db.pragma_query_value(None, "user_version", |row| row.get(0))
            .map_err(|_| UNAVAILABLE)
    };
    match version(connection)? {
        SCHEMA_VERSION => return Ok(()),
        1 => {}
        _ => return Err(UNAVAILABLE),
    }
    let tx = connection
        .transaction_with_behavior(TransactionBehavior::Immediate)
        .map_err(|_| UNAVAILABLE)?;
    match version(&tx)? {
        1 => {
            tx.execute_batch("ALTER TABLE route ADD COLUMN leaf_pins BLOB;")
                .map_err(|_| UNAVAILABLE)?;
            tx.pragma_update(None, "user_version", SCHEMA_VERSION)
                .map_err(|_| UNAVAILABLE)?;
        }
        SCHEMA_VERSION => {}
        _ => return Err(UNAVAILABLE),
    }
    tx.commit().map_err(|_| UNAVAILABLE)
}
fn validate_freshness(tx: &Connection) -> Result<u64, &'static str> {
    let (applied_at, valid_until): (i64, i64) = tx
        .query_row(
            "SELECT applied_at, valid_until FROM sender WHERE id = 1",
            [],
            |row| Ok((row.get(0)?, row.get(1)?)),
        )
        .map_err(|_| UNAVAILABLE)?;
    let applied_at = u64::try_from(applied_at).map_err(|_| UNAVAILABLE)?;
    let valid_until = u64::try_from(valid_until).map_err(|_| UNAVAILABLE)?;
    let now = UnixTime::now().as_secs();
    if applied_at == 0 || now < applied_at || !valid_lease(now, valid_until) {
        return Err(UNAVAILABLE);
    }
    Ok(applied_at)
}

fn valid_lease(now: u64, valid_until: u64) -> bool {
    (1..=MAX_LEASE_SECONDS).contains(&valid_until.saturating_sub(now))
}

fn read_file(path: &Path, limit: usize) -> Result<Vec<u8>, &'static str> {
    if !path.is_absolute() {
        return Err("invalid_configuration");
    }
    let mut data = Vec::new();
    File::open(path)
        .map_err(|_| "invalid_configuration")?
        .take((limit + 1) as u64)
        .read_to_end(&mut data)
        .map_err(|_| "invalid_configuration")?;
    if data.len() > limit {
        return Err("invalid_configuration");
    }
    Ok(data)
}

fn valid_name(name: &str) -> bool {
    !name.is_empty()
        && name.len() <= 128
        && name
            .bytes()
            .all(|byte| byte.is_ascii_alphanumeric() || matches!(byte, b'-' | b'_' | b'.'))
}

fn state_error(_: rusqlite::Error) -> io::Error {
    io::Error::other(UNAVAILABLE)
}

impl Gate {
    pub(super) fn while_current<T>(&self, action: impl FnOnce() -> T) -> Result<T, &'static str> {
        if let Some(code) = self.failure.get() {
            return Err(code);
        }
        let result = (|| {
            let mut connection = self.state.lock().map_err(|_| UNAVAILABLE)?;
            let tx = connection.transaction().map_err(|_| UNAVAILABLE)?;
            validate_freshness(&tx)?;
            let current: bool = tx
                .query_row(
                    "SELECT EXISTS(SELECT 1 FROM route WHERE name = ?1 AND generation = ?2)",
                    (&self.route, &self.generation),
                    |row| row.get(0),
                )
                .map_err(|_| UNAVAILABLE)?;
            if !current {
                return Err(CHANGED);
            }
            // Keep the SQLite read lock across this synchronous write poll or reply release.
            // A publisher cannot commit its cutoff until the lock is released.
            let value = action();
            drop(tx);
            Ok(value)
        })();
        result.map_err(|reason| {
            *self.failure.get_or_init(|| {
                if self.bytes_started.load(Ordering::Relaxed) {
                    INTERRUPTED
                } else {
                    reason
                }
            })
        })
    }
}

impl<T> ProtectedIo<T> {
    pub(super) fn new(io: T, gate: Option<Arc<Gate>>) -> Self {
        Self { io, gate }
    }
}

impl<T: AsyncRead + Unpin> AsyncRead for ProtectedIo<T> {
    fn poll_read(
        self: Pin<&mut Self>,
        cx: &mut TaskContext<'_>,
        buffer: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        let this = self.get_mut();
        guarded_poll(this.gate.as_deref(), || {
            Pin::new(&mut this.io).poll_read(cx, buffer)
        })
    }
}

impl<T: AsyncWrite + Unpin> AsyncWrite for ProtectedIo<T> {
    fn poll_write(
        self: Pin<&mut Self>,
        cx: &mut TaskContext<'_>,
        buffer: &[u8],
    ) -> Poll<io::Result<usize>> {
        let this = self.get_mut();
        guarded_poll(this.gate.as_deref(), || {
            if let Some(gate) = this.gate.as_ref().filter(|_| !buffer.is_empty()) {
                gate.bytes_started.store(true, Ordering::Relaxed);
            }
            Pin::new(&mut this.io).poll_write(cx, buffer)
        })
    }

    fn poll_flush(self: Pin<&mut Self>, cx: &mut TaskContext<'_>) -> Poll<io::Result<()>> {
        let this = self.get_mut();
        guarded_poll(this.gate.as_deref(), || {
            Pin::new(&mut this.io).poll_flush(cx)
        })
    }

    fn poll_shutdown(self: Pin<&mut Self>, cx: &mut TaskContext<'_>) -> Poll<io::Result<()>> {
        let this = self.get_mut();
        guarded_poll(this.gate.as_deref(), || {
            Pin::new(&mut this.io).poll_shutdown(cx)
        })
    }
}

fn guarded_poll<T>(
    gate: Option<&Gate>,
    action: impl FnOnce() -> Poll<io::Result<T>>,
) -> Poll<io::Result<T>> {
    match gate {
        Some(gate) => gate.while_current(action).unwrap_or_else(|code| {
            Poll::Ready(Err(io::Error::new(io::ErrorKind::PermissionDenied, code)))
        }),
        None => action(),
    }
}

use aws_lc_rs::digest::{Context, Digest, SHA384};
use rusqlite::{Connection, OpenFlags, OptionalExtension, TransactionBehavior};
use serde::Serialize;
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Mutex;
use std::time::Duration;

const APPLICATION_ID: i32 = 0x4e585051; // NXPQ
const SCHEMA_VERSION: i32 = 3;
const FINGERPRINT_BYTES: usize = 48;
pub(super) const DEFAULT_REPLAY_CAPACITY: u32 = 100_000;
pub(super) const MAX_REPLAY_CAPACITY: u32 = 1_000_000;

const CREATE_SENDER_COUNTS: &str = "CREATE TABLE sender_admission_count (
    sender_key BLOB PRIMARY KEY CHECK(length(sender_key) = 48),
    recorded INTEGER NOT NULL CHECK(recorded > 0)
) STRICT, WITHOUT ROWID;";

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct EnrollmentRevision {
    pub number: u64,
    pub fingerprint: [u8; FINGERPRINT_BYTES],
}

#[derive(Debug)]
pub(super) struct ReceiverState {
    connection: Mutex<Connection>,
    capacity: u32,
    sender_capacity: u32,
}

#[derive(Debug)]
pub(super) enum StateError {
    Unavailable,
    FloorChanged,
    AlreadyAdmitted,
    AlreadyFenced,
    CapacityReached,
    SenderCapacityReached,
}

#[derive(Clone, Copy, Serialize)]
#[serde(rename_all = "snake_case")]
pub(super) enum AdmissionStatus {
    NotRecorded,
    Admitted,
    Fenced,
}

impl From<rusqlite::Error> for StateError {
    fn from(_: rusqlite::Error) -> Self {
        Self::Unavailable
    }
}

impl ReceiverState {
    pub(super) fn initialize(path: &Path, did: &str, uri: &str) -> Result<(), StateError> {
        let mut connection = create_connection(path)?;
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        tx.execute_batch(
            "CREATE TABLE receiver (
                id INTEGER PRIMARY KEY CHECK(id = 1),
                did TEXT NOT NULL,
                uri TEXT NOT NULL,
                revision BLOB CHECK(length(revision) = 8),
                fingerprint BLOB CHECK(length(fingerprint) = 48),
                admitted INTEGER NOT NULL DEFAULT 0 CHECK(admitted >= 0),
                CHECK((revision IS NULL) = (fingerprint IS NULL))
            ) STRICT;
            CREATE TABLE admitted_message (
                message_key BLOB PRIMARY KEY CHECK(length(message_key) = 48),
                disposition INTEGER NOT NULL DEFAULT 1 CHECK(disposition IN (1, 2))
            ) STRICT, WITHOUT ROWID;",
        )?;
        tx.execute_batch(CREATE_SENDER_COUNTS)?;
        tx.execute(
            "INSERT INTO receiver (id, did, uri) VALUES (1, ?1, ?2)",
            (did, uri),
        )?;
        tx.pragma_update(None, "application_id", APPLICATION_ID)?;
        tx.pragma_update(None, "user_version", SCHEMA_VERSION)?;
        tx.commit()?;
        Ok(())
    }

    pub(super) fn open(
        path: &Path,
        did: &str,
        uri: &str,
        capacity: u32,
        sender_capacity: u32,
    ) -> Result<Self, StateError> {
        let mut connection = open_connection(path)?;
        let application_id: i32 =
            connection.pragma_query_value(None, "application_id", |row| row.get(0))?;
        if application_id != APPLICATION_ID {
            return Err(StateError::Unavailable);
        }
        let matches_identity: bool = connection.query_row(
            "SELECT did = ?1 AND uri = ?2 FROM receiver WHERE id = 1",
            (did, uri),
            |row| row.get(0),
        )?;
        if !matches_identity {
            return Err(StateError::Unavailable);
        }
        migrate(&mut connection)?;
        Ok(Self {
            connection: Mutex::new(connection),
            capacity,
            sender_capacity,
        })
    }

    pub(super) fn record_enrollment(&self, revision: EnrollmentRevision) -> Result<(), StateError> {
        let mut connection = self
            .connection
            .lock()
            .map_err(|_| StateError::Unavailable)?;
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        if let Some(current) = floor(&tx)? {
            if current == revision {
                return Ok(());
            }
            if current.number >= revision.number {
                return Err(StateError::FloorChanged);
            }
        }
        tx.execute(
            "UPDATE receiver SET revision = ?1, fingerprint = ?2 WHERE id = 1",
            (
                &revision.number.to_be_bytes()[..],
                &revision.fingerprint[..],
            ),
        )?;
        tx.commit()?;
        Ok(())
    }

    pub(super) fn check_floor(&self, revision: EnrollmentRevision) -> Result<(), StateError> {
        let connection = self
            .connection
            .lock()
            .map_err(|_| StateError::Unavailable)?;
        require_floor(&connection, revision)
    }

    pub(super) fn reserve(
        &self,
        revision: EnrollmentRevision,
        sender_did: &str,
        message_id: &str,
    ) -> Result<(), StateError> {
        let key = admission_key(sender_did, message_id);
        let mut connection = self
            .connection
            .lock()
            .map_err(|_| StateError::Unavailable)?;
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        require_floor(&tx, revision)?;
        match admission_status(&tx, key.as_ref())? {
            AdmissionStatus::Admitted => return Err(StateError::AlreadyAdmitted),
            AdmissionStatus::Fenced => return Err(StateError::AlreadyFenced),
            AdmissionStatus::NotRecorded => {
                self.write_admission(&tx, key.as_ref(), sender_did, 1)?
            }
        }
        tx.commit()?;
        Ok(())
    }

    pub(super) fn reconcile(
        &self,
        revision: EnrollmentRevision,
        sender_did: &str,
        message_id: &str,
        fence: bool,
    ) -> Result<AdmissionStatus, StateError> {
        let key = admission_key(sender_did, message_id);
        let mut connection = self
            .connection
            .lock()
            .map_err(|_| StateError::Unavailable)?;
        let behavior = if fence {
            TransactionBehavior::Immediate
        } else {
            TransactionBehavior::Deferred
        };
        let tx = connection.transaction_with_behavior(behavior)?;
        require_floor(&tx, revision)?;
        let mut status = admission_status(&tx, key.as_ref())?;
        if fence && matches!(status, AdmissionStatus::NotRecorded) {
            self.write_admission(&tx, key.as_ref(), sender_did, 2)?;
            status = AdmissionStatus::Fenced;
        }
        tx.commit()?;
        Ok(status)
    }

    fn write_admission(
        &self,
        tx: &Connection,
        key: &[u8],
        sender_did: &str,
        disposition: i32,
    ) -> Result<(), StateError> {
        let recorded = tx.execute(
            "UPDATE receiver SET admitted = admitted + 1 WHERE id = 1 AND admitted < ?1",
            [self.capacity],
        )?;
        if recorded == 0 {
            return Err(StateError::CapacityReached);
        }
        let sender = sender_key(sender_did);
        let added = tx.execute(
            "INSERT INTO sender_admission_count (sender_key, recorded) VALUES (?1, 1)
             ON CONFLICT(sender_key) DO UPDATE SET recorded = recorded + 1 WHERE recorded < ?2",
            (sender.as_ref(), self.sender_capacity),
        )?;
        if added == 0 {
            return Err(StateError::SenderCapacityReached);
        }
        tx.execute(
            "INSERT INTO admitted_message (message_key, disposition) VALUES (?1, ?2)",
            (key, disposition),
        )?;
        Ok(())
    }
}

fn migrate(connection: &mut Connection) -> Result<(), StateError> {
    let version = |db: &Connection| -> rusqlite::Result<i32> {
        db.pragma_query_value(None, "user_version", |row| row.get(0))
    };
    match version(connection)? {
        SCHEMA_VERSION => return Ok(()),
        1 | 2 => {}
        _ => return Err(StateError::Unavailable),
    }
    let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
    match version(&tx)? {
        1 => {
            tx.execute_batch(
                "ALTER TABLE admitted_message ADD COLUMN disposition INTEGER NOT NULL DEFAULT 1
                 CHECK(disposition IN (1, 2));",
            )?;
        }
        2 => {}
        SCHEMA_VERSION => return Ok(()),
        _ => return Err(StateError::Unavailable),
    }
    tx.execute_batch(CREATE_SENDER_COUNTS)?;
    tx.pragma_update(None, "user_version", SCHEMA_VERSION)?;
    tx.commit()?;
    Ok(())
}

fn admission_key(sender_did: &str, message_id: &str) -> Digest {
    let mut digest = Context::new(&SHA384);
    digest.update(b"nexus-a2a-pq/1 admitted message");
    hash_field(&mut digest, sender_did.as_bytes());
    hash_field(&mut digest, message_id.as_bytes());
    digest.finish()
}

fn sender_key(sender_did: &str) -> Digest {
    let mut digest = Context::new(&SHA384);
    digest.update(b"nexus-a2a-pq/1 sender admission count");
    hash_field(&mut digest, sender_did.as_bytes());
    digest.finish()
}

fn admission_status(tx: &Connection, key: &[u8]) -> Result<AdmissionStatus, StateError> {
    let value: Option<i32> = tx
        .query_row(
            "SELECT disposition FROM admitted_message WHERE message_key = ?1",
            [key],
            |row| row.get(0),
        )
        .optional()?;
    match value {
        None => Ok(AdmissionStatus::NotRecorded),
        Some(1) => Ok(AdmissionStatus::Admitted),
        Some(2) => Ok(AdmissionStatus::Fenced),
        Some(_) => Err(StateError::Unavailable),
    }
}

pub(super) fn create_connection(path: &Path) -> Result<Connection, StateError> {
    let mut options = OpenOptions::new();
    options.write(true).create_new(true);
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        options.mode(0o600);
    }
    options.open(path).map_err(|_| StateError::Unavailable)?;
    open_connection(path)
}

pub(super) fn open_connection(path: &Path) -> Result<Connection, StateError> {
    let connection = Connection::open_with_flags(
        path,
        OpenFlags::SQLITE_OPEN_READ_WRITE
            | OpenFlags::SQLITE_OPEN_NO_MUTEX
            | OpenFlags::SQLITE_OPEN_NOFOLLOW,
    )?;
    connection.busy_timeout(Duration::from_millis(250))?;
    connection.pragma_update(None, "trusted_schema", false)?;
    connection.pragma_update(None, "synchronous", "EXTRA")?;
    let journal: String = connection.pragma_query_value(None, "journal_mode", |row| row.get(0))?;
    if !journal.eq_ignore_ascii_case("delete") {
        return Err(StateError::Unavailable);
    }
    Ok(connection)
}

fn floor(connection: &Connection) -> Result<Option<EnrollmentRevision>, StateError> {
    let (number, fingerprint): (Option<Vec<u8>>, Option<Vec<u8>>) = connection.query_row(
        "SELECT revision, fingerprint FROM receiver WHERE id = 1",
        [],
        |row| Ok((row.get(0)?, row.get(1)?)),
    )?;
    match (number, fingerprint) {
        (None, None) => Ok(None),
        (Some(number), Some(fingerprint)) => Ok(Some(EnrollmentRevision {
            number: u64::from_be_bytes(number.try_into().map_err(|_| StateError::Unavailable)?),
            fingerprint: fingerprint
                .try_into()
                .map_err(|_| StateError::Unavailable)?,
        })),
        _ => Err(StateError::Unavailable),
    }
}

fn require_floor(connection: &Connection, revision: EnrollmentRevision) -> Result<(), StateError> {
    if floor(connection)? != Some(revision) {
        return Err(StateError::FloorChanged);
    }
    Ok(())
}

pub(super) fn hash_field(digest: &mut Context, bytes: &[u8]) {
    digest.update(&(bytes.len() as u64).to_be_bytes());
    digest.update(bytes);
}

pub(super) fn fingerprint_hex(bytes: &[u8]) -> String {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let mut text = String::with_capacity(bytes.len() * 2);
    for byte in bytes {
        text.push(char::from(HEX[usize::from(byte >> 4)]));
        text.push(char::from(HEX[usize::from(byte & 0x0f)]));
    }
    text
}

use aws_lc_rs::digest::{Context, SHA384};
use rusqlite::{Connection, OpenFlags, TransactionBehavior};
use std::fs::OpenOptions;
use std::path::Path;
use std::sync::Mutex;
use std::time::Duration;

const APPLICATION_ID: i32 = 0x4e585051; // NXPQ
const SCHEMA_VERSION: i32 = 1;
const FINGERPRINT_BYTES: usize = 48;
pub(super) const DEFAULT_REPLAY_CAPACITY: u32 = 100_000;
pub(super) const MAX_REPLAY_CAPACITY: u32 = 1_000_000;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub(super) struct EnrollmentRevision {
    pub number: u64,
    pub fingerprint: [u8; FINGERPRINT_BYTES],
}

#[derive(Debug)]
pub(super) struct ReceiverState {
    connection: Mutex<Connection>,
    capacity: u32,
}

#[derive(Debug)]
pub(super) enum StateError {
    Unavailable,
    FloorChanged,
    AlreadyAdmitted,
    CapacityReached,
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
                message_key BLOB PRIMARY KEY CHECK(length(message_key) = 48)
            ) STRICT, WITHOUT ROWID;",
        )?;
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
    ) -> Result<Self, StateError> {
        let connection = open_connection(path)?;
        let application_id: i32 =
            connection.pragma_query_value(None, "application_id", |row| row.get(0))?;
        let schema_version: i32 =
            connection.pragma_query_value(None, "user_version", |row| row.get(0))?;
        if (application_id, schema_version) != (APPLICATION_ID, SCHEMA_VERSION) {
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
        Ok(Self {
            connection: Mutex::new(connection),
            capacity,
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
        let mut digest = Context::new(&SHA384);
        digest.update(b"nexus-a2a-pq/1 admitted message");
        hash_field(&mut digest, sender_did.as_bytes());
        hash_field(&mut digest, message_id.as_bytes());
        let digest = digest.finish();
        let key = digest.as_ref();

        let mut connection = self
            .connection
            .lock()
            .map_err(|_| StateError::Unavailable)?;
        let tx = connection.transaction_with_behavior(TransactionBehavior::Immediate)?;
        require_floor(&tx, revision)?;
        let exists: bool = tx.query_row(
            "SELECT EXISTS(SELECT 1 FROM admitted_message WHERE message_key = ?1)",
            [key],
            |row| row.get(0),
        )?;
        if exists {
            return Err(StateError::AlreadyAdmitted);
        }
        let admitted = tx.execute(
            "UPDATE receiver SET admitted = admitted + 1 WHERE id = 1 AND admitted < ?1",
            [self.capacity],
        )?;
        if admitted == 0 {
            return Err(StateError::CapacityReached);
        }
        tx.execute("INSERT INTO admitted_message VALUES (?1)", [key])?;
        tx.commit()?;
        Ok(())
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

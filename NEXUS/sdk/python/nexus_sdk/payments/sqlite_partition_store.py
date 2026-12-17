"""Durable Shared Budget Authority stores backed by SQLite (standard library only).

`SQLiteAtomicPartitionStore` implements the same `allocate` contract as
`InMemoryAtomicPartitionStore`. `SQLitePartitionBudgetLedger` implements the
same reserve, commit (settle), release, lookup and remaining-budget operations
as `PartitionBudgetLedger`. Both keep their state in one SQLite file, so a
process restart, or a second process opening the same file, sees every prior
allocation and reservation. Each mutation runs in a `BEGIN IMMEDIATE`
transaction, so concurrent writers serialize and cannot overspend.

The ledger can also record a content intent hash (see
`nexus_sdk.tool_mandate.content_intent_hash`) and the mandate digest a
reservation cites. A partial unique index allows one settled reservation per
content intent per partition: paying twice for the same answer is refused by
the database itself, not only by a Python check.

Amounts are integers in the unit the partition issuer fixed. Payment flows use
minor units; metered tool calls governed by a tool mandate use micro-units.
The `*_minor` names are kept for interface parity with the in-memory ledger.

Assurance is REFERENCE: a single SQLite file on one host. Operators still own
protected storage, backup, replication, access control and an availability
decision before treating it as a deployment authority.
"""

from __future__ import annotations

import json
import sqlite3
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path

from nexus_sdk.payments.execution_plane import ComponentAssurance
from nexus_sdk.payments.objects import parse_ts, utcnow
from nexus_sdk.payments.shared_budget import (
    BudgetPartition,
    BudgetPartitionAuthenticator,
    BudgetPartitionConflictError,
    BudgetPartitionUnavailableError,
    PartitionAllocation,
    PartitionReservation,
)

__all__ = [
    "DuplicateContentIntentError",
    "SQLiteAtomicPartitionStore",
    "SQLitePartitionBudgetLedger",
]

_HEX64 = frozenset("0123456789abcdef")


class DuplicateContentIntentError(BudgetPartitionConflictError):
    """The same content intent is already settled or in flight in this partition."""

    def __init__(self, reason_code: str, message: str, existing: PartitionReservation) -> None:
        super().__init__(message)
        self.reason_code = reason_code
        self.existing = existing


def _digest_or_empty(value: str, name: str) -> str:
    if value and (len(value) != 64 or not set(value) <= _HEX64):
        raise ValueError(f"{name} must be empty or 64 lower-case hex characters")
    return value


class _SQLiteFile:
    """Connection and transaction handling shared by both stores."""

    def __init__(self, path: str | Path, busy_timeout_ms: int) -> None:
        if busy_timeout_ms < 1:
            raise ValueError("busy_timeout_ms must be positive")
        self.path = str(Path(path).resolve())
        self.busy_timeout_ms = busy_timeout_ms
        self.available = True
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path, timeout=self.busy_timeout_ms / 1000, isolation_level=None
        )
        connection.row_factory = sqlite3.Row
        connection.execute(f"PRAGMA busy_timeout = {self.busy_timeout_ms:d}")
        return connection

    def _initialize(self, script: str) -> None:
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("PRAGMA synchronous = FULL")
            connection.executescript(script)
        finally:
            connection.close()

    @contextmanager
    def _transaction(self) -> Iterator[sqlite3.Connection]:
        if not self.available:
            raise BudgetPartitionUnavailableError("durable budget store is unavailable")
        try:
            connection = self._connect()
        except sqlite3.Error as exc:
            raise BudgetPartitionUnavailableError("durable budget store cannot be opened") from exc
        try:
            connection.execute("PRAGMA synchronous = FULL")
            connection.execute("BEGIN IMMEDIATE")
            yield connection
            connection.execute("COMMIT")
        except sqlite3.OperationalError as exc:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise BudgetPartitionUnavailableError(
                "durable budget store did not complete the transaction"
            ) from exc
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()


class SQLiteAtomicPartitionStore(_SQLiteFile):
    """Durable parent-budget allocator with the `AtomicPartitionStore` contract."""

    human_name = "Durable Partition Allocator"
    technical_name = "SQLiteAtomicPartitionStore"
    assurance = ComponentAssurance.REFERENCE

    def __init__(self, path: str | Path, *, busy_timeout_ms: int = 5000) -> None:
        super().__init__(path, busy_timeout_ms)
        self._initialize(
            """
            CREATE TABLE IF NOT EXISTS partition_parents (
                parent_scope_id TEXT NOT NULL,
                currency TEXT NOT NULL,
                parent_ceiling_minor INTEGER NOT NULL CHECK (parent_ceiling_minor >= 0),
                sequence INTEGER NOT NULL CHECK (sequence >= 0),
                PRIMARY KEY (parent_scope_id, currency)
            );
            CREATE TABLE IF NOT EXISTS partition_allocations (
                parent_scope_id TEXT NOT NULL,
                currency TEXT NOT NULL,
                decision_point_id TEXT NOT NULL,
                partition_ceiling_minor INTEGER NOT NULL CHECK (partition_ceiling_minor > 0),
                sequence INTEGER NOT NULL,
                PRIMARY KEY (parent_scope_id, currency, decision_point_id)
            );
            """
        )

    def allocate(
        self,
        *,
        parent_scope_id: str,
        decision_point_id: str,
        currency: str,
        parent_ceiling_minor: int,
        partition_ceiling_minor: int,
    ) -> PartitionAllocation:
        if not self.available:
            raise BudgetPartitionUnavailableError(
                "shared budget allocation authority is unavailable"
            )
        if (
            not parent_scope_id
            or not decision_point_id
            or not currency
            or isinstance(parent_ceiling_minor, bool)
            or isinstance(partition_ceiling_minor, bool)
            or not isinstance(parent_ceiling_minor, int)
            or not isinstance(partition_ceiling_minor, int)
            or parent_ceiling_minor < 0
            or partition_ceiling_minor <= 0
        ):
            raise ValueError("complete positive budget allocation fields are required")
        with self._transaction() as connection:
            parent = connection.execute(
                "SELECT parent_ceiling_minor, sequence FROM partition_parents "
                "WHERE parent_scope_id = ? AND currency = ?",
                (parent_scope_id, currency),
            ).fetchone()
            if parent is not None and parent["parent_ceiling_minor"] != parent_ceiling_minor:
                raise BudgetPartitionConflictError(
                    "parent budget ceiling changed after partition allocation began"
                )
            if connection.execute(
                "SELECT 1 FROM partition_allocations WHERE parent_scope_id = ? "
                "AND currency = ? AND decision_point_id = ?",
                (parent_scope_id, currency, decision_point_id),
            ).fetchone():
                raise BudgetPartitionConflictError(
                    "decision point already has a partition for this parent and currency"
                )
            allocated = connection.execute(
                "SELECT COALESCE(SUM(partition_ceiling_minor), 0) AS total "
                "FROM partition_allocations WHERE parent_scope_id = ? AND currency = ?",
                (parent_scope_id, currency),
            ).fetchone()["total"]
            if allocated + partition_ceiling_minor > parent_ceiling_minor:
                raise BudgetPartitionConflictError(
                    "partition allocation would exceed the parent budget"
                )
            sequence = (parent["sequence"] if parent is not None else 0) + 1
            connection.execute(
                "INSERT INTO partition_parents(parent_scope_id, currency, "
                "parent_ceiling_minor, sequence) VALUES (?, ?, ?, ?) "
                "ON CONFLICT(parent_scope_id, currency) DO UPDATE SET sequence = excluded.sequence",
                (parent_scope_id, currency, parent_ceiling_minor, sequence),
            )
            connection.execute(
                "INSERT INTO partition_allocations(parent_scope_id, currency, "
                "decision_point_id, partition_ceiling_minor, sequence) VALUES (?, ?, ?, ?, ?)",
                (parent_scope_id, currency, decision_point_id, partition_ceiling_minor, sequence),
            )
            return PartitionAllocation(
                sequence=sequence,
                allocated_total_minor=allocated + partition_ceiling_minor,
            )


class SQLitePartitionBudgetLedger(_SQLiteFile):
    """Durable ledger for one signed partition, with the `PartitionBudgetLedger` contract."""

    human_name = "Durable Partition Budget Ledger"
    technical_name = "SQLitePartitionBudgetLedger"
    assurance = ComponentAssurance.REFERENCE

    def __init__(self, path: str | Path, *, partition: BudgetPartition,
                 decision_point_id: str,
                 authenticator: BudgetPartitionAuthenticator,
                 now: datetime | None = None,
                 busy_timeout_ms: int = 5000) -> None:
        super().__init__(path, busy_timeout_ms)
        self._now = (lambda: now) if now is not None else utcnow
        evaluated_at = self._now()
        issued_at = parse_ts(partition.issued_at)
        expires_at = parse_ts(partition.expires_at)
        if not authenticator.verify(partition):
            raise BudgetPartitionConflictError("budget partition proof is invalid")
        if partition.decision_point_id != decision_point_id:
            raise BudgetPartitionConflictError(
                "budget partition is bound to another decision point"
            )
        if (
            issued_at is None
            or expires_at is None
            or evaluated_at.tzinfo is None
            or issued_at.tzinfo is None
            or expires_at.tzinfo is None
            or issued_at > evaluated_at
            or expires_at <= evaluated_at
        ):
            raise BudgetPartitionConflictError("budget partition is not currently valid")
        self.partition = partition
        self.decision_point_id = decision_point_id
        self.authenticator = authenticator
        self._initialize(
            """
            CREATE TABLE IF NOT EXISTS ledger_partitions (
                partition_id TEXT PRIMARY KEY,
                partition_digest TEXT NOT NULL,
                partition_json TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS ledger_reservations (
                reservation_id TEXT PRIMARY KEY,
                partition_id TEXT NOT NULL REFERENCES ledger_partitions(partition_id),
                transaction_intent_id TEXT NOT NULL,
                amount_minor INTEGER NOT NULL CHECK (amount_minor >= 0),
                currency TEXT NOT NULL,
                created_at TEXT NOT NULL,
                status TEXT NOT NULL CHECK (status IN ('reserved', 'committed', 'released')),
                settlement_id TEXT NOT NULL DEFAULT '',
                release_reason TEXT NOT NULL DEFAULT '',
                content_intent_hash TEXT NOT NULL DEFAULT '',
                mandate_sha256 TEXT NOT NULL DEFAULT '',
                UNIQUE (partition_id, transaction_intent_id)
            );
            CREATE UNIQUE INDEX IF NOT EXISTS ledger_one_settlement_per_content_intent
                ON ledger_reservations(partition_id, content_intent_hash)
                WHERE status = 'committed' AND content_intent_hash != '';
            CREATE UNIQUE INDEX IF NOT EXISTS ledger_unique_settlement_id
                ON ledger_reservations(settlement_id) WHERE settlement_id != '';
            CREATE INDEX IF NOT EXISTS ledger_content_intent_lookup
                ON ledger_reservations(partition_id, content_intent_hash);
            """
        )
        partition_json = json.dumps(partition.to_dict(), sort_keys=True, separators=(",", ":"))
        with self._transaction() as connection:
            existing = connection.execute(
                "SELECT partition_digest FROM ledger_partitions WHERE partition_id = ?",
                (partition.partition_id,),
            ).fetchone()
            if existing is None:
                connection.execute(
                    "INSERT INTO ledger_partitions(partition_id, partition_digest, partition_json) "
                    "VALUES (?, ?, ?)",
                    (partition.partition_id, partition.partition_digest, partition_json),
                )
            elif existing["partition_digest"] != partition.partition_digest:
                raise BudgetPartitionConflictError(
                    "stored partition terms differ from the presented partition"
                )

    @staticmethod
    def _row(row: sqlite3.Row) -> PartitionReservation:
        return PartitionReservation(
            reservation_id=row["reservation_id"],
            partition_id=row["partition_id"],
            transaction_intent_id=row["transaction_intent_id"],
            amount_minor=row["amount_minor"],
            currency=row["currency"],
            created_at=row["created_at"],
            status=row["status"],
            settlement_id=row["settlement_id"],
            release_reason=row["release_reason"],
            content_intent_hash=row["content_intent_hash"],
            mandate_sha256=row["mandate_sha256"],
        )

    def reserve(self, *, transaction_intent_id: str, amount_minor: int,
                currency: str, now: datetime | None = None,
                content_intent_hash: str = "",
                mandate_sha256: str = "") -> PartitionReservation:
        if not self.available:
            raise BudgetPartitionUnavailableError("partition budget ledger is unavailable")
        if (not transaction_intent_id or isinstance(amount_minor, bool)
                or not isinstance(amount_minor, int) or amount_minor < 0
                or currency != self.partition.currency):
            raise ValueError("valid intent, amount, and partition currency are required")
        content_intent_hash = _digest_or_empty(content_intent_hash, "content_intent_hash")
        mandate_sha256 = _digest_or_empty(mandate_sha256, "mandate_sha256")
        evaluated_at = now or self._now()
        expiry = parse_ts(self.partition.expires_at)
        if (
            expiry is None
            or expiry.tzinfo is None
            or evaluated_at.tzinfo is None
            or expiry <= evaluated_at
        ):
            raise BudgetPartitionConflictError("budget partition has expired")
        partition_id = self.partition.partition_id
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM ledger_reservations WHERE partition_id = ? "
                "AND transaction_intent_id = ?",
                (partition_id, transaction_intent_id),
            ).fetchone()
            if row is not None:
                existing = self._row(row)
                if (existing.amount_minor != amount_minor or existing.currency != currency
                        or existing.content_intent_hash != content_intent_hash
                        or existing.mandate_sha256 != mandate_sha256):
                    raise BudgetPartitionConflictError(
                        "transaction intent was replayed with different budget terms"
                    )
                if existing.status == "released":
                    raise BudgetPartitionConflictError(
                        "released transaction intent cannot reserve budget again"
                    )
                return existing
            if content_intent_hash:
                duplicate = connection.execute(
                    "SELECT * FROM ledger_reservations WHERE partition_id = ? "
                    "AND content_intent_hash = ? AND status IN ('committed', 'reserved') "
                    "ORDER BY status = 'committed' DESC LIMIT 1",
                    (partition_id, content_intent_hash),
                ).fetchone()
                if duplicate is not None:
                    prior = self._row(duplicate)
                    if prior.status == "committed":
                        raise DuplicateContentIntentError(
                            "DUPLICATE_SETTLED",
                            "this content intent is already settled; read back the earlier result",
                            prior,
                        )
                    raise DuplicateContentIntentError(
                        "DUPLICATE_IN_FLIGHT",
                        "this content intent already has an open reservation",
                        prior,
                    )
            exposure = connection.execute(
                "SELECT COALESCE(SUM(amount_minor), 0) AS total FROM ledger_reservations "
                "WHERE partition_id = ? AND status IN ('reserved', 'committed')",
                (partition_id,),
            ).fetchone()["total"]
            if exposure + amount_minor > self.partition.ceiling_minor:
                raise BudgetPartitionConflictError("partition budget would be exceeded")
            reservation = PartitionReservation(
                reservation_id="bpr_" + uuid.uuid4().hex[:24],
                partition_id=partition_id,
                transaction_intent_id=transaction_intent_id,
                amount_minor=amount_minor,
                currency=currency,
                created_at=evaluated_at.isoformat(),
                content_intent_hash=content_intent_hash,
                mandate_sha256=mandate_sha256,
            )
            connection.execute(
                "INSERT INTO ledger_reservations(reservation_id, partition_id, "
                "transaction_intent_id, amount_minor, currency, created_at, status, "
                "content_intent_hash, mandate_sha256) VALUES (?, ?, ?, ?, ?, ?, 'reserved', ?, ?)",
                (reservation.reservation_id, partition_id, transaction_intent_id,
                 amount_minor, currency, reservation.created_at,
                 content_intent_hash, mandate_sha256),
            )
            return reservation

    def commit(self, reservation_id: str, *, settlement_id: str) -> PartitionReservation:
        """Settle a reservation. One settlement per content intent per partition."""
        if not self.available:
            raise BudgetPartitionUnavailableError("partition budget ledger is unavailable")
        if not settlement_id:
            raise ValueError("settlement_id is required")
        with self._transaction() as connection:
            current = self._reservable(connection, reservation_id, "reservable")
            if current.content_intent_hash:
                settled = connection.execute(
                    "SELECT * FROM ledger_reservations WHERE partition_id = ? "
                    "AND content_intent_hash = ? AND status = 'committed'",
                    (current.partition_id, current.content_intent_hash),
                ).fetchone()
                if settled is not None:
                    raise DuplicateContentIntentError(
                        "DUPLICATE_SETTLED",
                        "this content intent is already settled; release this reservation",
                        self._row(settled),
                    )
            try:
                connection.execute(
                    "UPDATE ledger_reservations SET status = 'committed', settlement_id = ? "
                    "WHERE reservation_id = ? AND status = 'reserved'",
                    (settlement_id, reservation_id),
                )
            except sqlite3.IntegrityError as exc:
                raise BudgetPartitionConflictError(
                    "settlement conflicts with an existing settlement record"
                ) from exc
            return PartitionReservation(**{**current.to_dict(), "status": "committed",
                                           "settlement_id": settlement_id})

    settle = commit

    def release(self, reservation_id: str, *, reason: str) -> PartitionReservation:
        if not self.available:
            raise BudgetPartitionUnavailableError("partition budget ledger is unavailable")
        if not reason:
            raise ValueError("release reason is required")
        with self._transaction() as connection:
            current = self._reservable(connection, reservation_id, "releasable")
            connection.execute(
                "UPDATE ledger_reservations SET status = 'released', release_reason = ? "
                "WHERE reservation_id = ? AND status = 'reserved'",
                (reason, reservation_id),
            )
            return PartitionReservation(**{**current.to_dict(), "status": "released",
                                           "release_reason": reason})

    def _reservable(self, connection: sqlite3.Connection, reservation_id: str,
                    word: str) -> PartitionReservation:
        row = connection.execute(
            "SELECT * FROM ledger_reservations WHERE reservation_id = ? AND partition_id = ?",
            (reservation_id, self.partition.partition_id),
        ).fetchone()
        if row is None or row["status"] != "reserved":
            raise BudgetPartitionConflictError(
                f"budget reservation is missing or no longer {word}"
            )
        return self._row(row)

    def reservation_for_intent(
        self, transaction_intent_id: str
    ) -> PartitionReservation | None:
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM ledger_reservations WHERE partition_id = ? "
                "AND transaction_intent_id = ?",
                (self.partition.partition_id, transaction_intent_id),
            ).fetchone()
            return self._row(row) if row is not None else None

    def settled_for_content_intent(
        self, content_intent_hash: str
    ) -> PartitionReservation | None:
        """Return the settled reservation for a content intent, if one exists."""
        if not content_intent_hash:
            return None
        with self._transaction() as connection:
            row = connection.execute(
                "SELECT * FROM ledger_reservations WHERE partition_id = ? "
                "AND content_intent_hash = ? AND status = 'committed'",
                (self.partition.partition_id, content_intent_hash),
            ).fetchone()
            return self._row(row) if row is not None else None

    @property
    def remaining_minor(self) -> int:
        with self._transaction() as connection:
            exposure = connection.execute(
                "SELECT COALESCE(SUM(amount_minor), 0) AS total FROM ledger_reservations "
                "WHERE partition_id = ? AND status IN ('reserved', 'committed')",
                (self.partition.partition_id,),
            ).fetchone()["total"]
            return self.partition.ceiling_minor - exposure

    @property
    def calls_used(self) -> int:
        """Reserved plus settled reservations, for mandate call counting."""
        with self._transaction() as connection:
            return connection.execute(
                "SELECT COUNT(*) AS used FROM ledger_reservations "
                "WHERE partition_id = ? AND status IN ('reserved', 'committed')",
                (self.partition.partition_id,),
            ).fetchone()["used"]

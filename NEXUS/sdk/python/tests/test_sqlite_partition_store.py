"""Durable Shared Budget Authority: restart, concurrency and duplicate-settlement tests.

All identifiers and amounts are synthetic.
"""

import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone

import pytest
from nexus_sdk.payments.execution_plane import ExecutionRecord, ExecutionState
from nexus_sdk.payments.shared_budget import (
    BudgetPartitionConflictError,
    BudgetPartitionIssuer,
    BudgetPartitionUnavailableError,
    InMemoryAtomicPartitionStore,
    InProcessHMACTestBudgetAuthenticator,
    PartitionedCoordinatorStateStore,
)
from nexus_sdk.payments.sqlite_partition_store import (
    DuplicateContentIntentError,
    SQLiteAtomicPartitionStore,
    SQLitePartitionBudgetLedger,
)
from nexus_sdk.payments.sqlite_state import SQLiteGatewayStateStore
from nexus_sdk.tool_mandate import content_intent_hash

NOW = datetime(2026, 12, 17, 12, 0, tzinfo=timezone.utc)
KEY = b"durable-budget-test-key"
AUTH = InProcessHMACTestBudgetAuthenticator(KEY)


def issue(store, *, holder="decision-point-a", ceiling=60_000, parent=100_000):
    issuer = BudgetPartitionIssuer(store=store, authenticator=AUTH)
    return issuer.issue(
        parent_scope_id="mandate-root-1",
        decision_point_id=holder,
        currency="USD",
        parent_ceiling_minor=parent,
        partition_ceiling_minor=ceiling,
        expires_at=(NOW + timedelta(hours=1)).isoformat(),
        now=NOW,
    )


def ledger_for(path, partition, holder="decision-point-a"):
    return SQLitePartitionBudgetLedger(
        path, partition=partition, decision_point_id=holder, authenticator=AUTH, now=NOW
    )


def test_allocation_contract_matches_in_memory_store(tmp_path):
    durable = SQLiteAtomicPartitionStore(tmp_path / "budget.db")
    memory = InMemoryAtomicPartitionStore()
    for store in (durable, memory):
        first = store.allocate(parent_scope_id="p", decision_point_id="a", currency="USD",
                               parent_ceiling_minor=10, partition_ceiling_minor=6)
        second = store.allocate(parent_scope_id="p", decision_point_id="b", currency="USD",
                                parent_ceiling_minor=10, partition_ceiling_minor=4)
        assert (first.sequence, first.allocated_total_minor) == (1, 6)
        assert (second.sequence, second.allocated_total_minor) == (2, 10)
        with pytest.raises(BudgetPartitionConflictError, match="exceed the parent"):
            store.allocate(parent_scope_id="p", decision_point_id="c", currency="USD",
                           parent_ceiling_minor=10, partition_ceiling_minor=1)
        with pytest.raises(BudgetPartitionConflictError, match="ceiling changed"):
            store.allocate(parent_scope_id="p", decision_point_id="d", currency="USD",
                           parent_ceiling_minor=99, partition_ceiling_minor=1)
        with pytest.raises(BudgetPartitionConflictError, match="already has a partition"):
            store.allocate(parent_scope_id="p", decision_point_id="a", currency="USD",
                           parent_ceiling_minor=10, partition_ceiling_minor=1)
        with pytest.raises(ValueError):
            store.allocate(parent_scope_id="p", decision_point_id="e", currency="USD",
                           parent_ceiling_minor=10, partition_ceiling_minor=0)


def test_allocations_survive_restart(tmp_path):
    path = tmp_path / "budget.db"
    issue(SQLiteAtomicPartitionStore(path), holder="decision-point-a", ceiling=60_000)
    restarted = SQLiteAtomicPartitionStore(path)
    with pytest.raises(BudgetPartitionConflictError, match="already has a partition"):
        issue(restarted, holder="decision-point-a", ceiling=1)
    with pytest.raises(BudgetPartitionConflictError, match="exceed the parent"):
        issue(restarted, holder="decision-point-b", ceiling=40_001)
    second = issue(restarted, holder="decision-point-b", ceiling=40_000)
    assert second.allocation_sequence == 2
    assert second.allocated_total_minor == 100_000


def test_concurrent_allocators_on_one_file_never_overallocate(tmp_path):
    path = tmp_path / "budget.db"
    stores = [SQLiteAtomicPartitionStore(path) for _ in range(4)]

    def attempt(index):
        try:
            return issue(stores[index % 4], holder=f"decision-point-{index}", ceiling=30_000)
        except BudgetPartitionConflictError:
            return None

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(12)))
    assert sum(result is not None for result in results) == 3


def test_reservations_survive_restart_and_still_block_overspend(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path))
    first = ledger_for(path, partition)
    first.reserve(transaction_intent_id="call-1", amount_minor=50_000, currency="USD")
    del first  # simulated process exit; nothing is held in memory

    restarted = ledger_for(path, partition)
    assert restarted.remaining_minor == 10_000
    with pytest.raises(BudgetPartitionConflictError, match="would be exceeded"):
        restarted.reserve(transaction_intent_id="call-2", amount_minor=10_001, currency="USD")
    replay = restarted.reserve(transaction_intent_id="call-1", amount_minor=50_000, currency="USD")
    assert replay.status == "reserved"
    with pytest.raises(BudgetPartitionConflictError, match="different budget terms"):
        restarted.reserve(transaction_intent_id="call-1", amount_minor=1, currency="USD")


def test_settled_content_intent_cannot_be_paid_twice_after_restart(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path))
    intent = content_intent_hash("tool-broker.run:job:company.search", {"domain": "example.com"})
    same_intent = content_intent_hash("tool-broker.run:job:company.search", {"domain": "example.com"})
    assert intent == same_intent
    ledger = ledger_for(path, partition)
    reservation = ledger.reserve(transaction_intent_id="call-1", amount_minor=8_000,
                                 currency="USD", content_intent_hash=intent,
                                 mandate_sha256="ab" * 32)
    settled = ledger.settle(reservation.reservation_id, settlement_id="receipt-1")
    assert settled.status == "committed"
    assert settled.mandate_sha256 == "ab" * 32

    restarted = ledger_for(path, partition)
    assert restarted.settled_for_content_intent(intent).settlement_id == "receipt-1"
    with pytest.raises(DuplicateContentIntentError) as caught:
        restarted.reserve(transaction_intent_id="call-2", amount_minor=8_000,
                          currency="USD", content_intent_hash=intent)
    assert caught.value.reason_code == "DUPLICATE_SETTLED"
    assert caught.value.existing.settlement_id == "receipt-1"
    other = content_intent_hash("tool-broker.run:job:company.search", {"domain": "example.org"})
    assert restarted.reserve(transaction_intent_id="call-3", amount_minor=8_000,
                             currency="USD", content_intent_hash=other).status == "reserved"


def test_in_flight_duplicate_is_refused_until_released(tmp_path):
    path = tmp_path / "budget.db"
    ledger = ledger_for(path, issue(SQLiteAtomicPartitionStore(path)))
    intent = content_intent_hash("page-reader.fetch", {"url": "https://example.com/a"})
    first = ledger.reserve(transaction_intent_id="call-1", amount_minor=1_000,
                           currency="USD", content_intent_hash=intent)
    with pytest.raises(DuplicateContentIntentError) as caught:
        ledger.reserve(transaction_intent_id="call-2", amount_minor=1_000,
                       currency="USD", content_intent_hash=intent)
    assert caught.value.reason_code == "DUPLICATE_IN_FLIGHT"
    ledger.release(first.reservation_id, reason="provider miss, nothing charged")
    retry = ledger.reserve(transaction_intent_id="call-2", amount_minor=1_000,
                           currency="USD", content_intent_hash=intent)
    assert retry.status == "reserved"


def test_database_index_refuses_a_second_settlement_for_one_content_intent(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path))
    ledger = ledger_for(path, partition)
    intent = "cd" * 32
    first = ledger.reserve(transaction_intent_id="call-1", amount_minor=1_000,
                           currency="USD", content_intent_hash=intent)
    # Simulate a writer that bypassed the Python check (for example an older
    # build) and left a second open reservation for the same content intent.
    with sqlite3.connect(path) as raw:
        raw.execute(
            "INSERT INTO ledger_reservations(reservation_id, partition_id, transaction_intent_id, "
            "amount_minor, currency, created_at, status, content_intent_hash) "
            "VALUES ('bpr_bypass', ?, 'call-bypass', 1000, 'USD', ?, 'reserved', ?)",
            (partition.partition_id, NOW.isoformat(), intent),
        )
    ledger.commit(first.reservation_id, settlement_id="receipt-1")
    with pytest.raises(DuplicateContentIntentError, match="already settled"):
        ledger.commit("bpr_bypass", settlement_id="receipt-2")
    with sqlite3.connect(path) as raw, pytest.raises(sqlite3.IntegrityError):
        raw.execute("UPDATE ledger_reservations SET status = 'committed', settlement_id = 'x' "
                    "WHERE reservation_id = 'bpr_bypass'")


def test_concurrent_reservers_on_one_file_never_exceed_the_ceiling(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path), ceiling=10_000)
    ledgers = [ledger_for(path, partition) for _ in range(3)]
    barrier = threading.Barrier(8)

    def attempt(index):
        barrier.wait() if index < 8 else None
        try:
            ledgers[index % 3].reserve(transaction_intent_id=f"call-{index}",
                                       amount_minor=1_500, currency="USD")
            return True
        except BudgetPartitionConflictError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(16)))
    assert results.count(True) == 6
    assert ledgers[0].remaining_minor == 1_000


def test_presented_partition_must_match_stored_terms(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path))
    ledger_for(path, partition)
    other_key = InProcessHMACTestBudgetAuthenticator(b"other-test-key", authenticator_id=AUTH.authenticator_id)
    forged_issuer = BudgetPartitionIssuer(store=InMemoryAtomicPartitionStore(), authenticator=other_key)
    forged = forged_issuer.issue(
        parent_scope_id="mandate-root-1", decision_point_id="decision-point-a", currency="USD",
        parent_ceiling_minor=100_000, partition_ceiling_minor=99_000,
        expires_at=(NOW + timedelta(hours=1)).isoformat(), now=NOW,
    )
    from dataclasses import replace
    reused_id = replace(forged, partition_id=partition.partition_id)
    reused_id = replace(reused_id, proof=other_key.seal(reused_id))
    with pytest.raises(BudgetPartitionConflictError, match="differ"):
        SQLitePartitionBudgetLedger(path, partition=reused_id, decision_point_id="decision-point-a",
                                    authenticator=other_key, now=NOW)
    with pytest.raises(BudgetPartitionConflictError, match="proof is invalid"):
        SQLitePartitionBudgetLedger(path, partition=replace(partition, ceiling_minor=1),
                                    decision_point_id="decision-point-a", authenticator=AUTH, now=NOW)


def test_invalid_digests_and_unavailable_store_fail_closed(tmp_path):
    path = tmp_path / "budget.db"
    store = SQLiteAtomicPartitionStore(path)
    ledger = ledger_for(path, issue(store))
    with pytest.raises(ValueError, match="content_intent_hash"):
        ledger.reserve(transaction_intent_id="c", amount_minor=1, currency="USD",
                       content_intent_hash="not-a-digest")
    with pytest.raises(ValueError):
        ledger.reserve(transaction_intent_id="c", amount_minor=1, currency="EUR")
    ledger.available = False
    with pytest.raises(BudgetPartitionUnavailableError):
        ledger.reserve(transaction_intent_id="c", amount_minor=1, currency="USD")
    store.available = False
    with pytest.raises(BudgetPartitionUnavailableError):
        issue(store, holder="decision-point-b", ceiling=1)


def test_expired_partition_refuses_new_reservations(tmp_path):
    path = tmp_path / "budget.db"
    ledger = ledger_for(path, issue(SQLiteAtomicPartitionStore(path)))
    with pytest.raises(BudgetPartitionConflictError, match="expired"):
        ledger.reserve(transaction_intent_id="late", amount_minor=1, currency="USD",
                       now=NOW + timedelta(hours=2))


def test_durable_ledger_backs_the_partitioned_coordinator(tmp_path):
    path = tmp_path / "budget.db"
    partition = issue(SQLiteAtomicPartitionStore(path))
    ledger = ledger_for(path, partition)
    state = PartitionedCoordinatorStateStore(
        state=SQLiteGatewayStateStore(tmp_path / "gateway.db"), budget=ledger
    )
    initial = ExecutionRecord(
        execution_id="exec-1", transaction_intent_id="intent-1",
        canonical_digest="sha256:canonical-1", idempotency_key="idem-1",
        authority_grant_id="mandate-root-1", revocation_epoch=0,
    )
    state.create(initial)
    accepted = initial.transition(ExecutionState.POLICY_ACCEPTED)
    assert state.compare_and_swap(expected=initial, updated=accepted)
    reserved = state.reserve_execution(
        accepted, amount_minor=20_000, currency="USD",
        ceilings_minor={partition.partition_id: partition.ceiling_minor},
    )
    credentialed = reserved.transition(ExecutionState.CREDENTIAL_RELEASED, authorization_id="auth-1")
    assert state.compare_and_swap(expected=reserved, updated=credentialed)
    submitted = credentialed.transition(ExecutionState.SUBMITTED)
    assert state.compare_and_swap(expected=credentialed, updated=submitted)
    settled = submitted.transition(ExecutionState.SETTLED, settlement_id="settlement-1")
    assert state.settle_execution(expected=submitted, updated=settled)
    restarted = ledger_for(path, partition)
    record = restarted.reservation_for_intent("intent-1")
    assert record.status == "committed" and record.settlement_id == "settlement-1"
    assert restarted.remaining_minor == 40_000
    assert restarted.calls_used == 1

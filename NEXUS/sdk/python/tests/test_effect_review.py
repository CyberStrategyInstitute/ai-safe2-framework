"""Reconcile independent phase observations without inheriting actor authority."""

from dataclasses import replace

import pytest

from nexus_sdk.effect_review import EffectScope, Observation, reconcile

SCOPE = EffectScope("task", "root", "buyer", "tenant", "grant", "digest", "r1", "v2",
                    "supplier", "acceptance", 10, 20)
YES = Observation(SCOPE, "ledger", "receipt", 21, True, False)
NO = replace(YES, receipt_ref="negative", occurred=False, complete_window=True)


def check(*rows, scope=SCOPE):
    class Ledger:
        def verified_records(self, requested):
            assert requested == scope
            return rows

    return reconcile(scope, Ledger(), expected_collector="ledger", now_utc_s=25, max_age_s=5)


@pytest.mark.parametrize("phase", ["read", "dispatch", "acceptance", "commitment", "disclosure"])
def test_distinct_phase(phase):
    scope = replace(SCOPE, phase=phase)
    record = replace(YES, scope=scope)
    result = check(record, record, scope=scope)
    assert result.finding == "observed"
    assert result.observations == (record,)
    assert result.receipts == ("receipt",)
    assert result.collector_id == "ledger"
    assert result.reviewed_utc_s == 25


@pytest.mark.parametrize("field", [
    "task", "parent_task", "principal", "tenant", "approval_ref", "action_digest",
    "policy_revision", "tool_revision", "destination", "phase",
])
def test_wrong_scope(field):
    assert check(replace(YES, scope=replace(SCOPE, **{field: "other"}))).finding == "unknown"


def test_incomplete_and_conflicting_evidence():
    assert check().finding == "unknown"
    assert check(NO).finding == "absent"
    assert check(replace(NO, complete_window=False)).finding == "unknown"
    assert check(YES, NO).finding == "conflict"
    assert check(YES, replace(NO, receipt_ref=YES.receipt_ref)).finding == "conflict"
    assert check(replace(YES, collector_id="actor")).finding == "unknown"
    assert check(replace(YES, observed_utc_s=26)).finding == "unknown"
    assert check(replace(YES, observed_utc_s=19)).finding == "unknown"
    assert check(YES, scope=replace(SCOPE, tenant="")).finding == "unknown"


def test_unavailable_collector():
    class Offline:
        def verified_records(self, scope):
            raise OSError("private transport diagnostic")

    result = reconcile(SCOPE, Offline(), expected_collector="ledger", now_utc_s=30, max_age_s=2)
    assert result.finding == "unknown"
    assert "private" not in repr(result)

def test_untrusted_rows_cannot_erase_evidence_or_mask_conflict():
    other = replace(NO, collector_id="actor")
    for rows in ((other, YES), (YES, other)):
        review = check(*rows)
        assert review.finding == "unknown"
        assert review.observations == (YES,)
    for rows in ((other, YES, NO), (YES, NO, other)):
        review = check(*rows)
        assert review.finding == "conflict"
        assert review.observations == (YES, NO)


def test_duplicate_identity_preserves_later_observations():
    conflicting = replace(NO, receipt_ref=YES.receipt_ref)
    later = replace(YES, receipt_ref="later")
    review = check(YES, conflicting, later)
    assert review.finding == "conflict"
    assert review.observations == (YES, conflicting, later)
    assert review.receipts == ("receipt", "later")

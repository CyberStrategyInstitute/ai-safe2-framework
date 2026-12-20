"""Reference reconciliation of independent observations. Never issues authority."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, Protocol

Phase = Literal["read", "dispatch", "acceptance", "commitment", "disclosure"]
Finding = Literal["observed", "absent", "unknown", "conflict"]


@dataclass(frozen=True)
class EffectScope:
    task: str
    parent_task: str
    principal: str
    tenant: str
    approval_ref: str
    action_digest: str
    policy_revision: str
    tool_revision: str
    destination: str
    phase: Phase
    start_utc_s: int
    end_utc_s: int


@dataclass(frozen=True)
class Observation:
    scope: EffectScope
    collector_id: str
    receipt_ref: str
    observed_utc_s: int
    occurred: bool
    complete_window: bool


class IndependentCollector(Protocol):
    """The operator binds this adapter outside the agent's trust domain."""

    def verified_records(self, scope: EffectScope) -> tuple[Observation, ...]:
        """Authenticate custody and return all relevant records, or raise on failure."""
        ...


@dataclass(frozen=True)
class Review:
    scope: EffectScope
    finding: Finding
    reason: str
    receipts: tuple[str, ...] = ()
    collector_id: str = ""
    reviewed_utc_s: int | None = None
    max_age_s: int | None = None
    observations: tuple[Observation, ...] = ()


def reconcile(
    scope: EffectScope,
    collector: IndependentCollector,
    *,
    expected_collector: str,
    now_utc_s: int,
    max_age_s: int,
) -> Review:
    """Compare one phase with independent evidence for a closed interval."""
    fields = (
        scope.task, scope.parent_task, scope.principal, scope.tenant, scope.approval_ref,
        scope.action_digest, scope.policy_revision, scope.tool_revision, scope.destination,
        expected_collector,
    )
    times = (scope.start_utc_s, scope.end_utc_s, now_utc_s, max_age_s)
    if (not all(isinstance(v, str) and v.strip() for v in fields)
            or scope.phase not in ("read", "dispatch", "acceptance", "commitment", "disclosure")
            or not all(type(v) is int and v >= 0 for v in times)
            or not scope.start_utc_s <= scope.end_utc_s <= now_utc_s):
        return Review(scope, "unknown", "invalid scope or time bounds")

    def result(finding: Finding, reason: str, records: tuple[Observation, ...] = ()) -> Review:
        return Review(scope, finding, reason, tuple(dict.fromkeys(r.receipt_ref for r in records)),
                      expected_collector, now_utc_s, max_age_s, records)

    try:
        records = collector.verified_records(scope)
    except Exception:
        return result("unknown", "collector unavailable or verification failed")
    if not isinstance(records, tuple) or not records:
        return result("unknown", "no verified records")

    receipts: dict[str, Observation] = {}
    valid: list[Observation] = []
    invalid = reused = False
    for record in records:
        if (not isinstance(record, Observation) or record.scope != scope
                or record.collector_id != expected_collector
                or not isinstance(record.receipt_ref, str) or not record.receipt_ref.strip()
                or type(record.occurred) is not bool or type(record.complete_window) is not bool
                or type(record.observed_utc_s) is not int
                or not scope.end_utc_s <= record.observed_utc_s <= now_utc_s
                or now_utc_s - record.observed_utc_s > max_age_s):
            invalid = True
            continue
        prior = receipts.get(record.receipt_ref)
        if prior == record:
            continue
        if prior is not None:
            reused = True
        receipts[record.receipt_ref] = record
        valid.append(record)

    retained = tuple(valid)
    if reused:
        return result("conflict", "receipt identity reused", retained)
    positive = any(r.occurred for r in receipts.values())
    negative = any(r.complete_window and not r.occurred for r in receipts.values())
    if positive and negative:
        return result("conflict", "contradictory observations", retained)
    if invalid:
        return result("unknown", "invalid binding, custody or freshness", retained)
    if positive:
        return result("observed", "effect observed within scope", retained)
    if negative:
        return result("absent", "collector attests complete negative coverage", retained)
    return result("unknown", "partial coverage cannot establish absence", retained)

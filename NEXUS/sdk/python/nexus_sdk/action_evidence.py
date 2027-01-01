"""Correlate one delegated read with a host decision and independent evidence."""

from __future__ import annotations

import hashlib
import re
from dataclasses import asdict, dataclass, field, replace
from enum import Enum
from typing import ClassVar

from nexus_sdk.delegated_operation import (
    AuthenticatedDelegationContext,
    DelegatedOperationVerifier,
    DelegatedRead,
    DelegationReason,
    DelegationStatus,
)
from nexus_sdk.effect_review import (
    EffectScope,
    Finding,
    IndependentCollector,
    Observation,
    reconcile,
)
from nexus_sdk.wire_json import MAX_SAFE_INTEGER, canonical_json

PROFILE = "nexus-agent-action-evidence/1"
_SHA256 = re.compile(r"[a-f0-9]{64}")
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:@/-]{0,191}")
_MAX_REQUEST_BYTES = 16_384
_MAX_OBSERVATIONS = 256


def _is_digest(value: object) -> bool:
    return isinstance(value, str) and _SHA256.fullmatch(value) is not None


def _is_epoch(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= MAX_SAFE_INTEGER


def _digest_record(value: object) -> str:
    return hashlib.sha256(canonical_json(value)).hexdigest()


def operation_digest(operation: DelegatedRead) -> str:
    """Digest the exact signed operation terms."""
    return _digest_record(asdict(operation))


class DelegationFinding(str, Enum):
    VERIFIED = "verified"
    REFUSED = "refused"
    UNAVAILABLE = "unavailable"
    MISMATCH = "mismatch"
    MISSING = "missing"


class ActionDecision(str, Enum):
    ALLOWED = "allowed"
    DENIED = "denied"
    HELD = "held"
    MISMATCH = "mismatch"
    MISSING = "missing"


@dataclass(frozen=True, slots=True, repr=False)
class ActionBinding:
    """Operator-selected scope and the digest of the exact compact delegation."""

    scope: EffectScope
    workspace_id: str
    recipient_id: str
    attempt_id: str
    request_sha256: str

    def __post_init__(self) -> None:
        scope = self.scope
        ids = (
            scope.task, scope.parent_task, scope.principal, scope.tenant, scope.approval_ref,
            scope.policy_revision, scope.tool_revision, scope.destination, self.workspace_id,
            self.recipient_id, self.attempt_id,
        )
        if (
            not all(isinstance(value, str) and _IDENTIFIER.fullmatch(value) for value in ids)
            or not _is_digest(self.request_sha256)
            or not _is_digest(scope.action_digest)
            or scope.phase != "read"
            or not _is_epoch(scope.start_utc_s)
            or not _is_epoch(scope.end_utc_s)
            or scope.start_utc_s > scope.end_utc_s
        ):
            raise ValueError("Invalid action binding")

    @property
    def sha256(self) -> str:
        return _digest_record({"profile": PROFILE, "binding": asdict(self)})

    @property
    def observation_scope(self) -> EffectScope:
        """Bind observations to this read attempt, including its reviewed scope."""
        return replace(self.scope, action_digest=self.sha256)


@dataclass(frozen=True, slots=True)
class DelegatedAttempt:
    """Ingress observation for later review from operator-controlled custody."""

    binding_sha256: str = field(repr=False)
    finding: DelegationFinding
    reason: DelegationReason | None = None


def observe_delegated_action(
    binding: ActionBinding,
    verifier: DelegatedOperationVerifier,
    token: bytes,
    *,
    context: AuthenticatedDelegationContext,
    cael_message: bytes,
) -> DelegatedAttempt:
    """Capture one verification attempt during ingress while its trust is current."""
    binding_sha256 = binding.sha256
    mismatch = DelegatedAttempt(binding_sha256, DelegationFinding.MISMATCH)
    scope = binding.scope
    if (
        not isinstance(token, bytes)
        or not 0 < len(token) <= _MAX_REQUEST_BYTES
        or hashlib.sha256(token).hexdigest() != binding.request_sha256
        or (context.tenant_id, context.workspace_id, context.recipient_id)
        != (scope.tenant, binding.workspace_id, binding.recipient_id)
    ):
        return mismatch
    verification = verifier.verify(token, context=context, cael_message=cael_message)
    if verification.status is not DelegationStatus.VERIFIED:
        return DelegatedAttempt(binding_sha256, DelegationFinding(verification.status.value), verification.reason)
    verified = verification.verified
    if verified is None:
        return mismatch
    terms = verified.terms
    if (
        verified.request_sha256 != binding.request_sha256
        or verified.verified_at > scope.start_utc_s
        or terms.identity.principal_id != scope.principal
        or terms.lineage.task_id != scope.task
        or terms.operation.destination_id != scope.destination
        or operation_digest(terms.operation) != scope.action_digest
    ):
        return mismatch
    return DelegatedAttempt(binding_sha256, DelegationFinding.VERIFIED)


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    """A reference read from the host's authoritative execution-decision store."""

    binding_sha256: str = field(repr=False)
    decision: ActionDecision
    record_sha256: str = field(repr=False)
    decided_at: int

    def __post_init__(self) -> None:
        if (
            not _is_digest(self.binding_sha256)
            or not _is_digest(self.record_sha256)
            or not isinstance(self.decision, ActionDecision)
            or self.decision in (ActionDecision.MISMATCH, ActionDecision.MISSING)
            or not _is_epoch(self.decided_at)
        ):
            raise ValueError("Invalid action decision record")


@dataclass(frozen=True, slots=True)
class ActionEvidence:
    """Redacted review with separate delegation, decision and effect outcomes."""

    binding_sha256: str = field(repr=False)
    delegation: DelegationFinding
    delegation_reason: DelegationReason | None
    decision: ActionDecision
    decision_record_sha256: str | None = field(repr=False)
    effect: Finding
    effect_records_sha256: str | None = field(repr=False)
    reviewed_at: int
    max_age_s: int
    profile: ClassVar[str] = PROFILE

    def __bool__(self) -> bool:
        raise TypeError("Review delegation, decision and effect separately")

    def to_wire(self) -> bytes:
        """Export canonical JSON with digests; protect underlying records separately."""
        return canonical_json({"profile": self.profile, **asdict(self)})


@dataclass(frozen=True, slots=True)
class _BoundedCollector:
    collector: IndependentCollector

    def verified_records(self, scope: EffectScope) -> tuple[Observation, ...]:
        records = self.collector.verified_records(scope)
        if not isinstance(records, tuple) or len(records) > _MAX_OBSERVATIONS:
            raise ValueError("Invalid action observation batch")
        return tuple(
            replace(record, receipt_ref="")
            if isinstance(record, Observation) and isinstance(record.receipt_ref, str)
            and (len(record.receipt_ref) > 512 or not record.receipt_ref.isascii())
            else record
            for record in records
        )


def review_agent_action(
    binding: ActionBinding,
    collector: IndependentCollector,
    *,
    expected_collector: str,
    now_utc_s: int,
    max_age_s: int,
    attempt: DelegatedAttempt | None = None,
    decision: DecisionRecord | None = None,
) -> ActionEvidence:
    """Review a closed interval using records from separately controlled sources."""
    if (
        not _is_epoch(now_utc_s)
        or not _is_epoch(max_age_s)
        or now_utc_s < binding.scope.end_utc_s
        or not isinstance(expected_collector, str)
        or not _IDENTIFIER.fullmatch(expected_collector)
    ):
        raise ValueError("Invalid action review time or collector")
    binding_sha256 = binding.sha256
    if attempt is None:
        attempt = DelegatedAttempt(binding_sha256, DelegationFinding.MISSING)
    elif attempt.binding_sha256 != binding_sha256:
        attempt = DelegatedAttempt(binding_sha256, DelegationFinding.MISMATCH)
    if decision is None:
        verdict, decision_sha256 = ActionDecision.MISSING, None
    elif decision.binding_sha256 != binding_sha256 or decision.decided_at > binding.scope.start_utc_s:
        verdict, decision_sha256 = ActionDecision.MISMATCH, None
    else:
        verdict, decision_sha256 = decision.decision, decision.record_sha256

    effects = reconcile(
        binding.observation_scope, _BoundedCollector(collector), expected_collector=expected_collector,
        now_utc_s=now_utc_s, max_age_s=max_age_s,
    )
    effect_digest = None
    if effects.observations:
        observations = sorted({
            (row.receipt_ref, row.observed_utc_s, row.occurred, row.complete_window)
            for row in effects.observations
        })
        effect_digest = _digest_record({
            "binding_sha256": binding_sha256, "collector_id": expected_collector, "observations": observations,
        })
    return ActionEvidence(
        binding_sha256, attempt.finding, attempt.reason, verdict, decision_sha256,
        effects.finding, effect_digest, now_utc_s, max_age_s,
    )

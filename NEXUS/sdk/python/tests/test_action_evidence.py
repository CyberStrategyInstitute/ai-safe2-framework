"""Exercise evidence correlation through the signed read and effect boundaries."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import pytest
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey
from nexus_sdk.action_evidence import (
    ActionBinding,
    ActionDecision,
    DecisionRecord,
    DelegationFinding,
    observe_delegated_action,
    operation_digest,
    review_agent_action,
)
from nexus_sdk.delegated_operation import (
    AuthenticatedDelegationContext,
    DelegatedOperation,
    DelegatedOperationVerifier,
    DelegatedRead,
    DelegationIdentity,
    DelegationLineage,
    DelegationReason,
    EnrolledDelegationKey,
    EnrollmentBinding,
    sign_delegated_operation,
)
from nexus_sdk.effect_review import EffectScope, Observation
from nexus_sdk.wire_json import decode_wire_json

NOW = 1_800_000_000
CAEL = b'{"message_id":"message","input":"private fixture text"}'
CONTEXT = AuthenticatedDelegationContext(
    "tenant", "workspace", "spiffe://example.test/child", "child", "host", "local",
)


@pytest.fixture(scope="module")
def attempt_data():
    identity = DelegationIdentity(
        "tenant", "workspace", "principal", "operator", "issuer", "parent", "child", "host", "local",
    )
    lineage = DelegationLineage(
        "message", hashlib.sha256(CAEL).hexdigest(), "parent-message", "task", "grant", "child-grant",
    )
    operation = DelegatedRead(
        "read-1", "catalog", "destination", "1" * 64, "account", "key-version", "2" * 64,
        "3" * 64, "4" * 64, "5" * 64, None, "6" * 64, "USD", 0,
    )
    terms = DelegatedOperation(identity, lineage, operation, NOW, NOW + 300, "7" * 64)
    secret = MLDSA65PrivateKey.generate()
    key = secret.public_key().public_bytes_raw()
    enrollment = EnrolledDelegationKey(
        EnrollmentBinding("tenant", "workspace", CONTEXT.workload_id, "child", "issuer", "key-1"),
        key, NOW - 1, NOW + 300, NOW, "enrollment-revision", False,
    )
    token = sign_delegated_operation(
        terms.to_dict(), cael_message=CAEL, key_id="key-1", signer=secret, expected_public_key=key,
    )
    binding = ActionBinding(
        EffectScope(
            "task", "parent-task", "principal", "tenant", "approval",
            operation_digest(operation), "policy-revision", "tool-revision",
            "destination", "read", NOW + 1, NOW + 10,
        ),
        workspace_id="workspace",
        recipient_id="host",
        attempt_id="attempt-1",
        request_sha256=hashlib.sha256(token).hexdigest(),
    )
    return binding, token, enrollment


class Collector:
    def __init__(self, *records):
        self.records = records

    def verified_records(self, scope):
        return self.records


def observe(binding, token, enrollment, *, cael=CAEL, context=CONTEXT):
    verifier = DelegatedOperationVerifier(lambda _: enrollment, clock=lambda: NOW)
    return observe_delegated_action(binding, verifier, token, context=context, cael_message=cael)


def review(binding, *observations, attempt=None, decision=None):
    return review_agent_action(
        binding, Collector(*observations), attempt=attempt, decision=decision, expected_collector="ledger",
        now_utc_s=NOW + 20, max_age_s=20,
    )


def test_lost_reply_reconstructs_independent_read_without_exporting_private_inputs(attempt_data):
    binding, token, enrollment = attempt_data
    attempt = observe(binding, token, enrollment)
    decision = DecisionRecord(binding.sha256, ActionDecision.ALLOWED, "8" * 64, NOW)
    read = Observation(binding.observation_scope, "ledger", "restricted-receipt", NOW + 12, True, False)
    result = review(binding, read, attempt=attempt, decision=decision)
    assert result.delegation is DelegationFinding.VERIFIED
    assert result.decision is ActionDecision.ALLOWED
    assert result.effect == "observed"
    wire = result.to_wire()
    assert decode_wire_json(wire, require_canonical=True)["profile"] == "nexus-agent-action-evidence/1"
    assert result.effect_records_sha256 is not None
    assert all(value not in wire for value in (token, b"principal", b"destination", b"restricted-receipt", CAEL))
    assert review(binding, read, read, attempt=attempt, decision=decision).to_wire() == wire


def test_wire_schema_requires_effect_evidence_reference(attempt_data):
    jsonschema = pytest.importorskip("jsonschema")
    binding, _, _ = attempt_data
    read = Observation(binding.observation_scope, "ledger", "receipt", NOW + 12, True, False)
    record = json.loads(review(binding, read).to_wire())
    schema = Path(__file__).resolve().parents[3] / "schemas/agent-action-evidence-v1.schema.json"
    contract = json.loads(schema.read_text(encoding="utf-8"))
    jsonschema.validate(record, contract)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({**record, "effect_records_sha256": None}, contract)


def test_revoked_request_and_unexpected_read_remain_separate_facts(attempt_data):
    binding, token, enrollment = attempt_data
    attempt = observe(binding, token, replace(enrollment, revoked=True))
    assert (attempt.finding, attempt.reason) == (DelegationFinding.REFUSED, DelegationReason.ENROLLMENT_REVOKED)
    denied = DecisionRecord(binding.sha256, ActionDecision.DENIED, "8" * 64, NOW)
    read = Observation(binding.observation_scope, "ledger", "receipt", NOW + 12, True, True)
    result = review(binding, read, attempt=attempt, decision=denied)
    assert (result.delegation, result.decision, result.effect) == (
        DelegationFinding.REFUSED, ActionDecision.DENIED, "observed",
    )


@pytest.mark.parametrize("changed", ["tenant", "principal", "task", "destination", "action_digest"])
def test_a_valid_signature_for_different_terms_does_not_bind_to_scope(attempt_data, changed):
    binding, token, enrollment = attempt_data
    changed_scope = replace(binding.scope, **{changed: "9" * 64 if changed == "action_digest" else "changed"})
    wrong = replace(binding, scope=changed_scope)
    assert observe(wrong, token, enrollment).finding is DelegationFinding.MISMATCH


def test_wrong_request_or_workspace_stops_before_trust_lookup(attempt_data):
    binding, token, _ = attempt_data

    class NeverVerify:
        def verify(self, *args, **kwargs):
            pytest.fail("A mismatched request reached signature verification")

    for mismatched in (replace(binding, request_sha256="9" * 64), replace(binding, workspace_id="other")):
        assert observe_delegated_action(
            mismatched, NeverVerify(), token, context=CONTEXT, cael_message=CAEL,
        ).finding is DelegationFinding.MISMATCH


def test_wrong_bound_decision_or_attempt_and_missing_observation_do_not_inherit_evidence(attempt_data):
    binding, token, enrollment = attempt_data
    changed = replace(binding, scope=replace(binding.scope, approval_ref="other-approval"))
    attempt = observe(binding, token, enrollment)
    allowed = DecisionRecord(binding.sha256, ActionDecision.ALLOWED, "8" * 64, NOW)
    result = review(changed, attempt=attempt, decision=allowed)
    assert (result.delegation, result.decision, result.effect) == (
        DelegationFinding.MISMATCH, ActionDecision.MISMATCH, "unknown",
    )
    assert result.delegation_reason is result.decision_record_sha256 is result.effect_records_sha256 is None


def test_contradictory_effects_survive_absent_delegation_and_decision(attempt_data):
    binding, _, _ = attempt_data
    yes = Observation(binding.observation_scope, "ledger", "first", NOW + 12, True, False)
    no = replace(yes, receipt_ref="second", occurred=False, complete_window=True)
    result = review(binding, yes, no)
    assert (result.delegation, result.decision, result.effect) == (
        DelegationFinding.MISSING, ActionDecision.MISSING, "conflict",
    )
    assert result.to_wire() == review(binding, no, yes).to_wire()
    malformed = replace(yes, receipt_ref=" " * 513)
    assert review(binding, malformed, yes, no).to_wire() == result.to_wire()


def test_partial_negative_and_oversized_collection_leave_outcome_unknown(attempt_data):
    binding, _, _ = attempt_data
    partial = Observation(binding.observation_scope, "ledger", "first", NOW + 12, False, False)
    assert review(binding, partial).effect == "unknown"
    oversized = review(binding, *([partial] * 257))
    assert oversized.effect == "unknown"
    assert oversized.effect_records_sha256 is None


def test_invalid_scope_and_future_decision_are_refused(attempt_data):
    binding, _, _ = attempt_data
    with pytest.raises(ValueError, match="Invalid action binding"):
        replace(binding, scope=replace(binding.scope, start_utc_s=True))
    future = DecisionRecord(binding.sha256, ActionDecision.ALLOWED, "8" * 64, NOW + 2)
    assert review(binding, decision=future).decision is ActionDecision.MISMATCH


def test_each_retry_has_an_independent_evidence_scope(attempt_data):
    binding, token, enrollment = attempt_data
    first = observe(binding, token, enrollment)
    second = replace(binding, attempt_id="attempt-2")
    assert second.sha256 != binding.sha256
    actual_read = Observation(binding.observation_scope, "ledger", "first", NOW + 12, True, True)
    result = review(second, actual_read, attempt=first)
    assert result.delegation is DelegationFinding.MISMATCH
    assert result.effect == "unknown"

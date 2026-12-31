"""Signed delegation acceptance tests with ephemeral enrolled identities."""
import base64
import hashlib
from dataclasses import FrozenInstanceError, replace

import pytest
from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PrivateKey
from nexus_sdk.delegated_operation import (
    PROFILE,
    AuthenticatedDelegationContext,
    DelegatedOperation,
    DelegatedOperationVerifier,
    DelegationError,
    DelegationReason,
    DelegationStatus,
    EnrolledDelegationKey,
    EnrollmentBinding,
    sign_delegated_operation,
)
from nexus_sdk.wire_json import canonical_json

_NOW = 1_800_000_000
_CAEL = b'{\n  "budget": 5.0, "message_id": "message-example"\n}'
_HEADER = {"typ": "nexus-delegated-operation+jws", "alg": "ML-DSA-65", "kid": "key-1"}
_CONTEXT = AuthenticatedDelegationContext(
    "tenant", "workspace", "spiffe://example.test/workload", "child", "gateway", "staging",
)
_BINDING = EnrollmentBinding("tenant", "workspace", _CONTEXT.workload_id, "child", "issuer", "key-1")


def _encode(raw):
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def _decode(segment):
    return base64.urlsafe_b64decode(segment + b"=" * (-len(segment) % 4))


@pytest.fixture
def payload():
    return {
        "profile": PROFILE, "purpose": "delegated-read",
        "identity": {
            "tenant_id": "tenant", "workspace_id": "workspace", "principal_id": "principal",
            "operator_id": "operator", "issuer_id": "issuer", "parent_agent_id": "parent",
            "child_agent_id": "child", "recipient_id": "gateway", "audience": "staging",
        },
        "lineage": {
            "message_id": "message-example", "message_sha256": hashlib.sha256(_CAEL).hexdigest(),
            "parent_message_id": "parent-message", "task_id": "task",
            "parent_grant_id": "parent-grant", "child_grant_id": "child-grant",
        },
        "operation": {
            "operation_id": "operation", "tool_id": "search", "destination_id": "catalog-entry",
            "account_id": "account", "credential_version": "revision", "review_id": None,
            "destination_sha256": "1" * 64, "catalog_sha256": "2" * 64, "recipe_sha256": "3" * 64,
            "input_sha256": "4" * 64, "goal_sha256": "5" * 64, "quote_sha256": "6" * 64,
            "currency": "USD", "ceiling_micros": 0,
        },
        "issued_at": _NOW, "expires_at": _NOW + 300, "challenge": "7" * 64,
    }


@pytest.fixture(scope="module")
def signer():
    return MLDSA65PrivateKey.generate()


@pytest.fixture
def enrollment(signer):
    return EnrolledDelegationKey(
        _BINDING, signer.public_key().public_bytes_raw(), _NOW - 1, _NOW + 300, _NOW, "trust-1", False,
    )


@pytest.fixture
def token(payload, signer, enrollment):
    return sign_delegated_operation(
        payload, cael_message=_CAEL, key_id="key-1", signer=signer,
        expected_public_key=enrollment.public_key,
    )


def _verify(token, resolver, *, now=_NOW, context=_CONTEXT, message=_CAEL):
    return DelegatedOperationVerifier(resolver, clock=lambda: now).verify(
        token, context=context, cael_message=message,
    )


def test_success_binds_caller_message_key_and_exact_request(token, payload, enrollment):
    def resolve(binding):
        assert binding == _BINDING
        return enrollment

    answer = _verify(token, resolve)
    assert answer.status is DelegationStatus.VERIFIED
    evidence = answer.verified
    assert evidence is not None
    assert evidence.terms.to_dict() == payload
    assert evidence.enrollment_revision == "trust-1"
    assert evidence.key_id == "key-1"
    assert evidence.verified_at == _NOW
    assert evidence.request_sha256 == hashlib.sha256(token).hexdigest()

    payload["operation"]["ceiling_micros"] = 7
    evidence.terms.to_dict()["identity"]["tenant_id"] = "changed"
    assert evidence.terms.operation.ceiling_micros == 0
    assert evidence.terms.identity.tenant_id == "tenant"
    with pytest.raises(FrozenInstanceError):
        evidence.terms.identity.tenant_id = "changed"
    with pytest.raises(TypeError):
        bool(answer)
    assert "tenant" not in repr(evidence) and token.decode() not in repr(answer)


@pytest.mark.parametrize("name", ["tenant_id", "workspace_id", "child_agent_id", "recipient_id", "audience"])
def test_signed_identity_is_compared_before_trust_lookup(token, name):
    def must_not_resolve(_binding):
        pytest.fail("Caller mismatch reached enrollment lookup")

    answer = _verify(token, must_not_resolve, context=replace(_CONTEXT, **{name: "other"}))
    assert (answer.status, answer.reason, answer.verified) == (
        DelegationStatus.REFUSED, DelegationReason.CALLER_MISMATCH, None,
    )


@pytest.mark.parametrize("message", [_CAEL + b" ", b"", b"\xff", b"x" * 65537])
def test_requires_exact_bounded_utf8_cael_bytes(token, message):
    def must_not_resolve(_binding):
        pytest.fail("Message mismatch reached enrollment lookup")

    assert _verify(token, must_not_resolve, message=message).reason is DelegationReason.MESSAGE_MISMATCH


@pytest.mark.parametrize("bad", [
    lambda h, p, s: b"x" * 16385,
    lambda h, p, s: b".".join((h + b"=", p, s)),
    lambda h, p, s: b".".join((h, b"", s)),
    lambda h, p, s: b".".join((h, p, s, b"extra")),
    lambda h, p, s: b".".join((h, p, s[:-1])),
    lambda h, p, s: b".".join((_encode(b" " + _decode(h)), p, s)),
    lambda h, p, s: b".".join((_encode(b'{"typ":"x","typ":"x"}'), p, s)),
    lambda h, p, s: b".".join((_encode(canonical_json({**_HEADER, "jku": "unused"})), p, s)),
    lambda h, p, s: b".".join((_encode(canonical_json({**_HEADER, "alg": "Ed25519"})), p, s)),
    lambda h, p, s: b".".join((_encode(canonical_json({**_HEADER, "kid": "key-1\n"})), p, s)),
    lambda h, p, s: b".".join((h, _encode(b'{"profile":"x","profile":"x"}'), s)),
    lambda h, p, s: b".".join((h, _encode(b"x" * 8193), s)),
])
def test_malformed_requests_stop_before_enrollment(token, bad):
    def must_not_resolve(_binding):
        pytest.fail("Malformed input reached enrollment lookup")

    answer = _verify(bad(*token.split(b".")), must_not_resolve)
    assert answer.reason is DelegationReason.MALFORMED


def test_base64url_pad_bits_cannot_alias_payload(payload, signer, enrollment):
    alphabet = b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
    for length in (1, 2, 3):
        payload["identity"]["principal_id"] = "p" * length
        token = sign_delegated_operation(
            payload, cael_message=_CAEL, key_id="key-1", signer=signer,
            expected_public_key=enrollment.public_key,
        )
        header, segment, signature = token.split(b".")
        if len(segment) % 4:
            break
    alias = segment[:-1] + bytes([alphabet[alphabet.index(segment[-1]) + 1]])
    assert _decode(alias) == _decode(segment)
    assert _verify(b".".join((header, alias, signature)), lambda _: enrollment).reason is (
        DelegationReason.MALFORMED
    )


@pytest.mark.parametrize("group, name, value", [
    ("identity", "issuer_id", "issuer-2"),
    ("lineage", "parent_grant_id", "grant-2"),
    ("operation", "account_id", "account-2"),
    ("operation", "credential_version", "replacement"),
    ("operation", "destination_id", "new-route"),
    ("operation", "input_sha256", "a" * 64),
    ("operation", "review_id", "substitute-review"),
    ("operation", "quote_sha256", "b" * 64),
    ("operation", "ceiling_micros", 100),
])
def test_mutation_of_signed_terms_is_refused(token, payload, enrollment, group, name, value):
    header, _, signature = token.split(b".")
    payload[group][name] = value
    result = _verify(
        b".".join((header, _encode(canonical_json(payload)), signature)), lambda _: enrollment,
    )
    expected = DelegationReason.ENROLLMENT_MISMATCH if name == "issuer_id" else DelegationReason.INVALID_SIGNATURE
    assert result.reason is expected


@pytest.mark.parametrize("name, value", [
    ("ceiling_micros", True), ("ceiling_micros", -1), ("ceiling_micros", 1.5),
    ("ceiling_micros", 2**53), ("review_id", ""), ("currency", "EUR"),
    ("destination_sha256", "A" * 64), ("active", True),
])
def test_closed_terms_refuse_invalid_values(payload, name, value):
    payload["operation"][name] = value
    with pytest.raises(DelegationError, match="malformed"):
        DelegatedOperation.from_dict(payload)


@pytest.mark.parametrize("window", [(-1, 30), (0, 0), (1, 0), (0, 301), (True, 30)])
def test_payload_time_bounds_are_checked_before_signing(payload, window):
    issued, expires = window
    payload["issued_at"] = issued if issued is True or issued == -1 else _NOW + issued
    payload["expires_at"] = _NOW + expires
    with pytest.raises(DelegationError, match="malformed"):
        DelegatedOperation.from_dict(payload)


@pytest.mark.parametrize("now", [_NOW - 1, _NOW + 300])
def test_verifier_enforces_half_open_request_window(token, enrollment, now):
    assert _verify(token, lambda _: enrollment, now=now).reason is DelegationReason.REQUEST_INACTIVE


@pytest.mark.parametrize("changes, reason, status", [
    ({"revoked": True}, DelegationReason.ENROLLMENT_REVOKED, DelegationStatus.REFUSED),
    ({"valid_from": _NOW + 1}, DelegationReason.ENROLLMENT_INACTIVE, DelegationStatus.REFUSED),
    ({"valid_until": _NOW}, DelegationReason.ENROLLMENT_INACTIVE, DelegationStatus.REFUSED),
    ({"observed_at": _NOW - 31}, DelegationReason.ENROLLMENT_STALE, DelegationStatus.UNAVAILABLE),
    ({"observed_at": _NOW + 1}, DelegationReason.ENROLLMENT_STALE, DelegationStatus.UNAVAILABLE),
    ({"revision": ""}, DelegationReason.TRUST_UNAVAILABLE, DelegationStatus.UNAVAILABLE),
    ({"algorithm": "Ed25519"}, DelegationReason.ENROLLMENT_MISMATCH, DelegationStatus.REFUSED),
    ({"binding": replace(_BINDING, tenant_id="other")}, DelegationReason.ENROLLMENT_MISMATCH, DelegationStatus.REFUSED),
    ({"binding": replace(_BINDING, workload_id="other")}, DelegationReason.ENROLLMENT_MISMATCH, DelegationStatus.REFUSED),
    ({"public_key": b""}, DelegationReason.TRUST_UNAVAILABLE, DelegationStatus.UNAVAILABLE),
])
def test_enrollment_is_bound_current_and_active(token, enrollment, changes, reason, status):
    answer = _verify(token, lambda _: replace(enrollment, **changes))
    assert (answer.status, answer.reason, answer.verified) == (status, reason, None)


def test_rotation_uses_distinct_key_ids_and_checks_revocation_on_repeat(token, payload, enrollment):
    next_key = MLDSA65PrivateKey.generate()
    next_record = replace(
        enrollment, binding=replace(_BINDING, key_id="key-2"),
        public_key=next_key.public_key().public_bytes_raw(), revision="trust-2",
    )
    store = {enrollment.binding: enrollment, next_record.binding: next_record}
    verifier = DelegatedOperationVerifier(store.get, clock=lambda: _NOW)
    rotated_token = sign_delegated_operation(
        payload, cael_message=_CAEL, key_id="key-2", signer=next_key,
        expected_public_key=next_record.public_key,
    )
    assert verifier.verify(token, context=_CONTEXT, cael_message=_CAEL).status is DelegationStatus.VERIFIED
    assert verifier.verify(rotated_token, context=_CONTEXT, cael_message=_CAEL).status is DelegationStatus.VERIFIED
    store[enrollment.binding] = replace(enrollment, revoked=True)
    assert verifier.verify(token, context=_CONTEXT, cael_message=_CAEL).reason is DelegationReason.ENROLLMENT_REVOKED
    assert verifier.verify(rotated_token, context=_CONTEXT, cael_message=_CAEL).status is DelegationStatus.VERIFIED


def test_unknown_enrollment_outage_and_recovery_have_distinct_results(token, enrollment):
    def outage(_binding):
        raise OSError("private provider detail")

    absent = _verify(token, lambda _: None)
    assert (absent.status, absent.reason) == (
        DelegationStatus.REFUSED, DelegationReason.ENROLLMENT_UNKNOWN,
    )
    bad_record = _verify(token, lambda _: {"error": "private provider detail"})
    for answer in (_verify(token, outage), bad_record):
        assert (answer.status, answer.reason, answer.verified) == (
            DelegationStatus.UNAVAILABLE, DelegationReason.TRUST_UNAVAILABLE, None,
        )
        assert "private provider detail" not in repr(answer)
    assert _verify(token, lambda _: enrollment).status is DelegationStatus.VERIFIED


def test_rechecks_time_after_lookup(token, enrollment):
    def verify_with_clock(values):
        clock = iter(values)
        return DelegatedOperationVerifier(lambda _: enrollment, clock=clock.__next__).verify(
            token, context=_CONTEXT, cael_message=_CAEL,
        )

    assert verify_with_clock([_NOW, _NOW + 300]).reason is DelegationReason.REQUEST_INACTIVE
    assert verify_with_clock([_NOW, _NOW - 1]).reason is DelegationReason.CLOCK_UNAVAILABLE
    assert verify_with_clock([_NOW, _NOW + 30]).status is DelegationStatus.VERIFIED


def test_signer_wrong_key_and_provider_failure_are_refused(payload, enrollment):
    def sign(signer):
        return sign_delegated_operation(
            payload, cael_message=_CAEL, key_id="key-1", signer=signer,
            expected_public_key=enrollment.public_key,
        )

    class OfflineSigner:
        def sign(self, _data):
            raise TimeoutError("private signing provider detail")

    with pytest.raises(DelegationError, match="invalid_signature"):
        sign(MLDSA65PrivateKey.generate())
    with pytest.raises(DelegationError, match="^signer_unavailable$") as exc:
        sign(OfflineSigner())
    assert exc.value.__suppress_context__


def test_backend_unavailable_fails_closed(token, payload, enrollment, monkeypatch):
    import sys

    monkeypatch.setitem(sys.modules, "cryptography.hazmat.primitives.asymmetric.mldsa", None)
    answer = _verify(token, lambda _: enrollment)
    assert (answer.status, answer.reason, answer.verified) == (
        DelegationStatus.UNAVAILABLE, DelegationReason.BACKEND_UNAVAILABLE, None,
    )

    class UnusedSigner:
        def sign(self, _data):
            pytest.fail("The SDK called the signer before the verifier was available")

    with pytest.raises(DelegationError, match="^backend_unavailable$"):
        sign_delegated_operation(
            payload, cael_message=_CAEL, key_id="key-1", signer=UnusedSigner(),
            expected_public_key=enrollment.public_key,
        )

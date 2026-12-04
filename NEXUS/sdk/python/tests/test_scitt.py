from __future__ import annotations

import json

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from nexus_sdk.payments.execution_plane import ComponentAssurance
from nexus_sdk.payments.scitt import (
    COSE_HEADER_RECEIPTS,
    NEXUS_PTR_MEDIA_TYPE,
    Ed25519SCITTSigner,
    Ed25519SCITTVerifier,
    SCITTError,
    SCITTSignedStatementIssuer,
    SCITTStatementVerifier,
    _CBORTag,
    _Decoder,
    _encode,
    _signature_structure,
)


@pytest.fixture
def scitt() -> tuple[SCITTSignedStatementIssuer, SCITTStatementVerifier]:
    private_key = Ed25519PrivateKey.generate()
    signer = Ed25519SCITTSigner(private_key, assurance=ComponentAssurance.REFERENCE)
    verifier = Ed25519SCITTVerifier(
        private_key.public_key(), assurance=ComponentAssurance.REFERENCE
    )
    issuer = SCITTSignedStatementIssuer(
        issuer="https://nexus.example/issuers/payment-gateway",
        key_id=b"nexus-test-key-1",
        signer=signer,
    )
    statement_verifier = SCITTStatementVerifier(
        trusted_issuers={(issuer.issuer, issuer.key_id): verifier}
    )
    return issuer, statement_verifier


def _payload() -> dict[str, object]:
    return {
        "receipt_id": "ptr_123",
        "decision": "allow",
        "canonical_digest": "a" * 64,
        "settlement_state": "settled",
    }


def test_issues_and_verifies_rfc9943_signed_statement(scitt) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())

    result = verifier.verify(
        statement.encoded,
        expected_subject="urn:nexus:payment:ptr_123",
        expected_payload_type=NEXUS_PTR_MEDIA_TYPE,
    )

    assert result.statement_valid is True
    assert result.issuer == issuer.issuer
    assert result.subject == "urn:nexus:payment:ptr_123"
    assert result.key_id == issuer.key_id
    assert json.loads(result.payload) == _payload()
    assert result.receipts_present == 0
    assert result.receipts_verified is False


def test_output_is_deterministic_for_same_key_identity_and_payload(scitt) -> None:
    issuer, _ = scitt
    first = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())
    second = issuer.issue(
        subject="urn:nexus:payment:ptr_123", statement=dict(reversed(_payload().items()))
    )

    assert first.encoded == second.encoded


@pytest.mark.parametrize("index", [-1, -10, -30])
def test_tampering_fails_signature_verification(scitt, index: int) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())
    tampered = bytearray(statement.encoded)
    tampered[index] ^= 1

    assert verifier.verify(bytes(tampered)).statement_valid is False


def test_wrong_trust_key_fails_verification(scitt) -> None:
    issuer, _ = scitt
    wrong_key = Ed25519PrivateKey.generate()
    verifier = SCITTStatementVerifier(
        trusted_issuers={
            (issuer.issuer, issuer.key_id): Ed25519SCITTVerifier(
                wrong_key.public_key(), assurance=ComponentAssurance.REFERENCE
            )
        }
    )
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())

    result = verifier.verify(statement.encoded)

    assert result.statement_valid is False
    assert "issuer signature is invalid" in result.problems


def test_expected_subject_binding_is_enforced(scitt) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())

    result = verifier.verify(statement.encoded, expected_subject="urn:nexus:payment:ptr_other")

    assert result.statement_valid is False
    assert "subject does not match expected artifact" in result.problems


def test_expected_content_type_binding_is_enforced(scitt) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())

    result = verifier.verify(statement.encoded, expected_payload_type="application/json")

    assert result.statement_valid is False
    assert "content type does not match expected profile" in result.problems


def test_receipt_presence_is_not_reported_as_receipt_verification(scitt) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())
    decoded = _Decoder(statement.encoded).decode()
    assert isinstance(decoded, _CBORTag)
    decoded.value[1][COSE_HEADER_RECEIPTS] = [b"not-a-verified-rfc9942-receipt"]
    transparent_statement = _encode(decoded)

    result = verifier.verify(transparent_statement)

    assert result.statement_valid is True
    assert result.receipts_present == 1
    assert result.receipts_verified is False


def test_noncanonical_cbor_is_rejected(scitt) -> None:
    _, verifier = scitt

    result = verifier.verify(b"\xd8\x12\x84\x58\x00\xa0\x40\x40")

    assert result.statement_valid is False
    assert any("non-canonical" in problem for problem in result.problems)


def test_trailing_bytes_are_rejected(scitt) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())

    result = verifier.verify(statement.encoded + b"\x00")

    assert result.statement_valid is False
    assert "trailing bytes after CBOR object" in result.problems


@pytest.mark.parametrize(
    "critical, valid",
    [([15], True), ([], False), ([99], False), ([15, 15], False), ([True], False)],
)
def test_signed_statement_enforces_critical_headers(scitt, critical, valid) -> None:
    issuer, verifier = scitt
    statement = issuer.issue(subject="urn:nexus:payment:ptr_123", statement=_payload())
    decoded = _Decoder(statement.encoded).decode()
    headers = _Decoder(decoded.value[0]).decode()
    headers[2] = critical
    decoded.value[0] = _encode(headers)
    decoded.value[3] = issuer.signer.sign(_signature_structure(decoded.value[0], decoded.value[2]))

    result = verifier.verify(_encode(decoded))

    assert result.statement_valid is valid


def test_oversized_cbor_collection_is_rejected_before_allocation(scitt) -> None:
    _, verifier = scitt

    result = verifier.verify(b"\xd2\x99\x10\x01")

    assert result.statement_valid is False
    assert "CBOR collection item limit exceeded" in result.problems


def test_payload_size_is_bounded() -> None:
    private_key = Ed25519PrivateKey.generate()
    issuer = SCITTSignedStatementIssuer(
        issuer="https://nexus.example/issuer",
        key_id=b"key",
        signer=Ed25519SCITTSigner(private_key, assurance=ComponentAssurance.REFERENCE),
        max_payload_bytes=16,
    )

    with pytest.raises(SCITTError, match="size limit"):
        issuer.issue(subject="urn:nexus:payment:ptr_123", statement={"value": "too large"})


def test_nonfinite_json_is_rejected(scitt) -> None:
    issuer, _ = scitt

    with pytest.raises(SCITTError, match="canonical JSON"):
        issuer.issue(subject="urn:nexus:payment:ptr_123", statement={"amount": float("nan")})


def test_unbound_signer_and_verifier_are_rejected() -> None:
    private_key = Ed25519PrivateKey.generate()

    with pytest.raises(SCITTError, match="unbound"):
        Ed25519SCITTSigner(private_key, assurance=ComponentAssurance.UNBOUND)
    with pytest.raises(SCITTError, match="unbound"):
        Ed25519SCITTVerifier(private_key.public_key(), assurance=ComponentAssurance.UNBOUND)

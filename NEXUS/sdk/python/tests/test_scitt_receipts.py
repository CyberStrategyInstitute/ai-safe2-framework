from __future__ import annotations

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from nexus_sdk.payments.execution_plane import ComponentAssurance
from nexus_sdk.payments.scitt import (
    COSE_HEADER_RECEIPTS,
    Ed25519SCITTSigner,
    Ed25519SCITTVerifier,
    SCITTError,
    SCITTSignedStatementIssuer,
    SCITTStatementVerifier,
    _CBORTag,
    _Decoder,
    _encode,
)
from nexus_sdk.payments.scitt_receipts import (
    RFC9162TransparencyService,
    SCITTReceiptVerifier,
    _inclusion_path,
    _root_from_inclusion,
    _tree_hash,
)


@pytest.fixture
def transparency_stack():
    issuer_key = Ed25519PrivateKey.generate()
    issuer = SCITTSignedStatementIssuer(
        issuer="https://nexus.example/issuers/gateway",
        key_id=b"issuer-key",
        signer=Ed25519SCITTSigner(issuer_key, assurance=ComponentAssurance.REFERENCE),
    )
    statement_verifier = SCITTStatementVerifier(
        trusted_issuers={
            (issuer.issuer, issuer.key_id): Ed25519SCITTVerifier(
                issuer_key.public_key(), assurance=ComponentAssurance.REFERENCE
            )
        }
    )
    service_key = Ed25519PrivateKey.generate()
    service = RFC9162TransparencyService(
        service="https://transparency.example/logs/payments",
        key_id=b"log-key-1",
        signer=Ed25519SCITTSigner(service_key, assurance=ComponentAssurance.REFERENCE),
        statement_verifier=statement_verifier,
    )
    receipt_verifier = SCITTReceiptVerifier(
        trusted_services={
            (service.service, service.key_id): Ed25519SCITTVerifier(
                service_key.public_key(), assurance=ComponentAssurance.REFERENCE
            )
        }
    )
    return issuer, statement_verifier, service, receipt_verifier


def _issue(issuer, number: int = 1):
    return issuer.issue(
        subject=f"urn:nexus:payment:ptr_{number}",
        statement={"receipt_id": f"ptr_{number}", "decision": "allow"},
    )


def _receipt_from(transparent_statement: bytes) -> bytes:
    decoded = _Decoder(transparent_statement).decode()
    assert isinstance(decoded, _CBORTag)
    return decoded.value[1][COSE_HEADER_RECEIPTS][0]


def test_registers_attaches_and_verifies_inclusion_receipt(transparency_stack) -> None:
    issuer, statement_verifier, service, receipt_verifier = transparency_stack
    statement = _issue(issuer)

    transparent = service.register_and_attach(statement.encoded)
    statement_result = statement_verifier.verify(transparent)
    receipt_result = receipt_verifier.verify(
        signed_statement=transparent,
        receipt=_receipt_from(transparent),
        expected_subject=statement.subject,
    )

    assert statement_result.statement_valid is True
    assert statement_result.receipts_present == 1
    assert statement_result.receipts_verified is False
    assert receipt_result.verified is True
    assert receipt_result.tree_size == 1
    assert receipt_result.leaf_index == 0
    assert receipt_result.subject == statement.subject
    assert receipt_verifier.verify_attached(transparent)[0].verified is True


def test_multi_entry_merkle_paths_verify(transparency_stack) -> None:
    issuer, _, service, receipt_verifier = transparency_stack

    for number in range(1, 9):
        statement = _issue(issuer, number)
        transparent = service.register_and_attach(statement.encoded)
        result = receipt_verifier.verify(
            signed_statement=transparent, receipt=_receipt_from(transparent)
        )
        assert result.verified is True
        assert result.tree_size == number
        assert result.leaf_index == number - 1


def test_receipt_does_not_verify_for_another_statement(transparency_stack) -> None:
    issuer, _, service, receipt_verifier = transparency_stack
    first = service.register_and_attach(_issue(issuer, 1).encoded)
    second = _issue(issuer, 2)

    result = receipt_verifier.verify(
        signed_statement=second.encoded, receipt=_receipt_from(first)
    )

    assert result.verified is False
    assert "receipt subject does not match signed statement" in result.problems


def test_tampered_inclusion_proof_fails(transparency_stack) -> None:
    issuer, _, service, receipt_verifier = transparency_stack
    service.register(_issue(issuer, 1).encoded)
    transparent = service.register_and_attach(_issue(issuer, 2).encoded)
    receipt = _receipt_from(transparent)
    decoded = _Decoder(receipt).decode()
    assert isinstance(decoded, _CBORTag)
    proof_bytes = decoded.value[1][396][-1][0]
    proof = _Decoder(proof_bytes).decode()
    proof[2][0] = b"x" * 32
    decoded.value[1][396][-1][0] = _encode(proof)

    result = receipt_verifier.verify(
        signed_statement=transparent, receipt=_encode(decoded)
    )

    assert result.verified is False
    assert "receipt signature or inclusion proof is invalid" in result.problems


def test_untrusted_service_key_fails(transparency_stack) -> None:
    issuer, _, service, _ = transparency_stack
    transparent = service.register_and_attach(_issue(issuer).encoded)
    wrong_key = Ed25519PrivateKey.generate()
    verifier = SCITTReceiptVerifier(
        trusted_services={
            (service.service, service.key_id): Ed25519SCITTVerifier(
                wrong_key.public_key(), assurance=ComponentAssurance.REFERENCE
            )
        }
    )

    result = verifier.verify(
        signed_statement=transparent, receipt=_receipt_from(transparent)
    )

    assert result.verified is False
    assert "receipt signature or inclusion proof is invalid" in result.problems


def test_registration_rejects_invalid_statement(transparency_stack) -> None:
    issuer, _, service, _ = transparency_stack
    statement = bytearray(_issue(issuer).encoded)
    statement[-1] ^= 1

    with pytest.raises(SCITTError, match="rejected invalid"):
        service.register(bytes(statement))


def test_receipt_limits_must_be_positive() -> None:
    with pytest.raises(SCITTError, match="positive"):
        SCITTReceiptVerifier(trusted_services={}, max_tree_size=0)


def test_attached_verification_refuses_missing_receipts(transparency_stack) -> None:
    issuer, _, _, receipt_verifier = transparency_stack

    with pytest.raises(SCITTError, match="no attached receipts"):
        receipt_verifier.verify_attached(_issue(issuer).encoded)


def test_rfc9162_proofs_cover_every_leaf_position() -> None:
    for tree_size in range(1, 33):
        entries = [f"entry-{index}".encode() for index in range(tree_size)]
        expected_root = _tree_hash(entries)
        for leaf_index, entry in enumerate(entries):
            assert _root_from_inclusion(
                entry,
                tree_size=tree_size,
                leaf_index=leaf_index,
                path=_inclusion_path(entries, leaf_index),
            ) == expected_root


def test_rfc9162_proof_rejects_trailing_hashes() -> None:
    with pytest.raises(SCITTError, match="trailing hashes"):
        _root_from_inclusion(
            b"entry", tree_size=1, leaf_index=0, path=[b"x" * 32]
        )

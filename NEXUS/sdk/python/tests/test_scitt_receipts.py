from __future__ import annotations

import hashlib

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from nexus_sdk.payments import scitt_receipts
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
    _signature_structure,
)
from nexus_sdk.payments.scitt_receipts import (
    COSE_HEADER_VDP,
    RFC9162_INCLUSION_PROOF,
    RFC9162TransparencyService,
    SCITTReceiptVerifier,
    _leaf_hash,
    _root_from_inclusion,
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


def _reference_tree_hash(entries: list[bytes]) -> bytes:
    # Direct RFC 9162 recursion provides an oracle independent of the frontier.
    if len(entries) == 1:
        return hashlib.sha256(b"\x00" + entries[0]).digest()
    split = 1 << ((len(entries) - 1).bit_length() - 1)
    left = _reference_tree_hash(entries[:split])
    right = _reference_tree_hash(entries[split:])
    return hashlib.sha256(b"\x01" + left + right).digest()


def _reference_inclusion_path(entries: list[bytes], index: int) -> list[bytes]:
    if len(entries) == 1:
        return []
    split = 1 << ((len(entries) - 1).bit_length() - 1)
    if index < split:
        return _reference_inclusion_path(entries[:split], index) + [
            _reference_tree_hash(entries[split:])
        ]
    return _reference_inclusion_path(entries[split:], index - split) + [
        _reference_tree_hash(entries[:split])
    ]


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


@pytest.mark.parametrize("critical, valid", [([395], True), ([], False), ([99], False)])
def test_receipt_enforces_critical_headers(transparency_stack, critical, valid) -> None:
    issuer, _, service, verifier = transparency_stack
    statement = _issue(issuer).encoded
    decoded = _Decoder(service.register(statement)).decode()
    headers = _Decoder(decoded.value[0]).decode()
    headers[2] = critical
    decoded.value[0] = _encode(headers)
    decoded.value[3] = service.signer.sign(
        _signature_structure(decoded.value[0], _reference_tree_hash([statement]))
    )

    assert verifier.verify(signed_statement=statement, receipt=_encode(decoded)).verified is valid


def test_statement_byte_limit_precedes_decoding(transparency_stack) -> None:
    _, statement_verifier, service, _ = transparency_stack
    statement_verifier.max_statement_bytes = 4
    verifier = SCITTReceiptVerifier(trusted_services={}, max_statement_bytes=4)
    oversized = bytes(5)

    with pytest.raises(SCITTError, match="statement exceeds configured size limit"):
        service.register(oversized)
    with pytest.raises(SCITTError, match="statement exceeds configured size limit"):
        verifier.verify_attached(oversized)
    result = verifier.verify(signed_statement=oversized, receipt=b"receipt")
    assert result.problems == ("statement exceeds configured size limit",)


def test_attached_receipt_cap_applies_before_registration(transparency_stack) -> None:
    issuer, _, service, verifier = transparency_stack
    service.max_attached_receipts = 1
    statement = _issue(issuer).encoded
    transparent = service.register_and_attach(statement)

    with pytest.raises(SCITTError, match="attached receipt limit"):
        service.register_and_attach(transparent)

    result = verifier.verify(signed_statement=statement, receipt=service.register(statement))
    assert result.verified and result.tree_size == 2
    decoded = _Decoder(transparent).decode()
    decoded.value[1][COSE_HEADER_RECEIPTS] *= 2
    limited = SCITTReceiptVerifier(
        trusted_services=verifier.trusted_services, max_attached_receipts=1
    )
    with pytest.raises(SCITTError, match="attached receipt limit"):
        limited.verify_attached(_encode(decoded))


def test_reference_service_does_not_inherit_deployment_assurance(transparency_stack) -> None:
    _, _, service, _ = transparency_stack
    service.signer.assurance = ComponentAssurance.DEPLOYMENT

    assert service.assurance is ComponentAssurance.REFERENCE


def test_attached_verification_reuses_the_statement_parse(transparency_stack, monkeypatch) -> None:
    issuer, _, service, verifier = transparency_stack
    statement = _issue(issuer).encoded
    first = service.register_and_attach(statement)
    second = service.register_and_attach(first)
    parse_statement = scitt_receipts._signed_entry
    parsed = []

    def record_parse(encoded, **limits):
        parsed.append(encoded)
        return parse_statement(encoded, **limits)

    monkeypatch.setattr(scitt_receipts, "_signed_entry", record_parse)

    results = verifier.verify_attached(second)
    assert [result.tree_size for result in results if result.verified] == [1, 2]
    assert parsed == [second]


def test_oversized_attachment_output_leaves_log_unchanged(transparency_stack) -> None:
    issuer, statement_verifier, service, verifier = transparency_stack
    statement = _issue(issuer).encoded
    statement_verifier.max_statement_bytes = len(statement)

    with pytest.raises(SCITTError, match="statement exceeds configured size limit"):
        service.register_and_attach(statement)

    result = verifier.verify(signed_statement=statement, receipt=service.register(statement))
    assert result.verified and result.tree_size == 1


@pytest.mark.parametrize("method", ["register", "register_and_attach"])
def test_registration_enforces_original_statement_profile(transparency_stack, method) -> None:
    issuer, statement_verifier, service, verifier = transparency_stack
    statement = _issue(issuer).encoded
    envelope = _Decoder(statement).decode()
    envelope.value[1]["unrecognized-metadata"] = "fixture"
    outside_profile = _encode(envelope)
    assert not statement_verifier.verify(outside_profile).statement_valid

    with pytest.raises(SCITTError, match="rejected invalid signed statement"):
        getattr(service, method)(outside_profile)

    result = verifier.verify(signed_statement=statement, receipt=service.register(statement))
    assert result.verified and result.tree_size == 1


def test_registration_hashes_each_statement_once(transparency_stack, monkeypatch) -> None:
    issuer, _, service, _ = transparency_stack
    original_hash = scitt_receipts._leaf_hash
    leaf_calls = 0

    def count_leaf(entry):
        nonlocal leaf_calls
        leaf_calls += 1
        return original_hash(entry)

    monkeypatch.setattr(scitt_receipts, "_leaf_hash", count_leaf)
    for number in range(1, 66):
        service.register(_issue(issuer, number).encoded)

    assert leaf_calls == 65


def test_cached_frontier_preserves_roots_and_proofs(transparency_stack) -> None:
    issuer, _, service, verifier = transparency_stack
    entries = []
    for size in range(1, 130):
        entry = _issue(issuer, size).encoded
        entries.append(entry)
        receipt = service.register(entry)
        envelope = _Decoder(receipt).decode()
        proof = envelope.value[1][COSE_HEADER_VDP][RFC9162_INCLUSION_PROOF][0]
        assert _Decoder(proof).decode() == [
            size,
            size - 1,
            _reference_inclusion_path(entries, size - 1),
        ]
        result = verifier.verify(signed_statement=entry, receipt=receipt)
        assert result.verified and result.root_hash == _reference_tree_hash(entries)


def test_failed_signing_preserves_cached_subtrees(transparency_stack, monkeypatch) -> None:
    issuer, _, service, verifier = transparency_stack
    entries = [_issue(issuer, number).encoded for number in range(1, 9)]
    for entry in entries[:-1]:
        service.register(entry)

    def unavailable(_message):
        raise SCITTError("test signer unavailable")

    with monkeypatch.context() as patch:
        patch.setattr(service.signer, "sign", unavailable)
        with pytest.raises(SCITTError, match="test signer unavailable"):
            service.register(entries[-1])

    result = verifier.verify(signed_statement=entries[-1], receipt=service.register(entries[-1]))
    assert result.verified and result.tree_size == 8
    assert result.root_hash == _reference_tree_hash(entries)


def test_rfc9162_proofs_cover_every_leaf_position() -> None:
    for tree_size in range(1, 33):
        entries = [f"entry-{index}".encode() for index in range(tree_size)]
        expected_root = _reference_tree_hash(entries)
        for leaf_index, entry in enumerate(entries):
            assert _root_from_inclusion(
                _leaf_hash(entry),
                tree_size=tree_size,
                leaf_index=leaf_index,
                path=_reference_inclusion_path(entries, leaf_index),
            ) == expected_root


def test_rfc9162_proof_rejects_trailing_hashes() -> None:
    with pytest.raises(SCITTError, match="trailing hashes"):
        _root_from_inclusion(
            _leaf_hash(b"entry"), tree_size=1, leaf_index=0, path=[b"x" * 32]
        )

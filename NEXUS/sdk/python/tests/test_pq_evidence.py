"""Verify transport inventory proof with two algorithms and independent keys."""

import base64
import json
import os
import subprocess
from dataclasses import replace
from pathlib import Path

import pytest
from nexus_sdk.pq_channel import ProtectedTransportEvidence
from nexus_sdk.pq_evidence import (
    TransportEvidenceError,
    sign_transport_inventory,
    verify_transport_inventory,
)


def generate_signing_keys():
    mldsa = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.mldsa")
    ed25519 = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    return mldsa.MLDSA65PrivateKey.generate(), ed25519.Ed25519PrivateKey.generate()


@pytest.fixture(scope="module")
def signing_keys():
    return generate_signing_keys()


@pytest.fixture
def observation():
    return ProtectedTransportEvidence(
        "outbound",
        "TLS 1.3",
        "X25519MLKEM768",
        "TLS_AES_256_GCM_SHA384",
        "http/1.1",
        "full",
        "ML-DSA-65",
    )


def b64(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def decoded(value: str) -> bytes:
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def sign(observation, keys):
    return sign_transport_inventory(
        observation, scope="record-a", mldsa65=keys[0], ed25519=keys[1]
    )


def verify(record, keys, *, scope="record-a"):
    verify_transport_inventory(
        record.artifact, record.jws, expected_scope=scope,
        mldsa65=keys[0].public_key(), ed25519=keys[1].public_key(),
    )


def test_transport_proof_authenticates_exact_retained_bytes_and_scope(observation, signing_keys):
    record = sign(observation, signing_keys)
    verify(record, signing_keys)
    assert record.artifact == observation.to_cyclonedx_bytes()
    assert b"X25519MLKEM768" in record.artifact
    document = json.loads(record.jws)
    assert set(document) == {"signatures"}
    document["signatures"].reverse()
    verify(replace(record, jws=json.dumps(document).encode()), signing_keys)
    with pytest.raises(TransportEvidenceError):
        verify(replace(record, artifact=record.artifact + b"\n"), signing_keys)
    with pytest.raises(TransportEvidenceError):
        verify(record, signing_keys, scope="record-b")


@pytest.mark.parametrize("change", ["stripped", "duplicate", "injected_key", "injected_payload",
                                    "bad_pq_signature", "bad_classical_signature",
                                    "missing_critical_header", "alternate_algorithm"])
def test_transport_proof_requires_two_exact_signatures(observation, signing_keys, change):
    record = sign(observation, signing_keys)
    document = json.loads(record.jws)
    pq, classical = document["signatures"]
    if change == "stripped":
        document["signatures"] = [pq]
    elif change == "duplicate":
        document["signatures"] = [pq, pq]
    elif change == "injected_key":
        pq["header"] = {"jwk": {"kty": "AKP"}}
    elif change == "injected_payload":
        document["payload"] = b64(record.artifact)
    elif change in {"missing_critical_header", "alternate_algorithm"}:
        header = json.loads(decoded(pq["protected"]))
        if change == "missing_critical_header":
            del header["crit"]
        else:
            header["alg"] = "none"
        pq["protected"] = b64(json.dumps(header).encode())
    else:
        target = pq if change == "bad_pq_signature" else classical
        raw = decoded(target["signature"])
        target["signature"] = b64(bytes([raw[0] ^ 1]) + raw[1:])
    with pytest.raises(TransportEvidenceError):
        verify(replace(record, jws=json.dumps(document).encode()), signing_keys)


def test_transport_proof_rejects_duplicate_json_labels(observation, signing_keys):
    record = sign(observation, signing_keys)
    with pytest.raises(TransportEvidenceError, match="Duplicate JSON field"):
        verify(replace(record, jws=b'{"signatures":[],' + record.jws[1:]), signing_keys)


def test_signer_rotation_rejects_old_and_mixed_key_pairs(observation, signing_keys):
    old = sign(observation, signing_keys)
    new_keys = generate_signing_keys()
    new = sign(observation, new_keys)
    verify(new, new_keys)
    with pytest.raises(TransportEvidenceError):
        verify(old, new_keys)
    with pytest.raises(TransportEvidenceError):
        verify(new, (new_keys[0], signing_keys[1]))
    mixed = json.loads(new.jws)
    mixed["signatures"][1] = json.loads(old.jws)["signatures"][1]
    with pytest.raises(TransportEvidenceError):
        verify(replace(new, jws=json.dumps(mixed).encode()), new_keys)


def test_unusable_signer_cannot_issue_a_partial_proof(observation, signing_keys):
    class Stub:
        def public_key(self):
            return signing_keys[0].public_key()

        def sign(self, data):
            return bytes(3309)

    with pytest.raises(TransportEvidenceError):
        sign_transport_inventory(
            observation, scope="record-a", mldsa65=Stub(), ed25519=signing_keys[1]
        )


def test_stock_openssl_interoperates_with_both_jws_signatures(
    observation, signing_keys, tmp_path
):
    openssl = os.environ.get("NEXUS_PQ_TEST_OPENSSL")
    if not openssl:
        pytest.skip("set NEXUS_PQ_TEST_OPENSSL to verify with stock OpenSSL")
    from cryptography.hazmat.primitives import serialization

    record = sign(observation, signing_keys)
    payload = b64(record.artifact)
    document = json.loads(record.jws)
    for index, (signature, private_key) in enumerate(
        zip(document["signatures"], signing_keys, strict=True)
    ):
        public_file, private_file = (tmp_path / f"public-{index}.pem", tmp_path / f"key-{index}.pem")
        public_file.write_bytes(private_key.public_key().public_bytes(
            serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo,
        ))
        private_file.write_bytes(private_key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ))
        signing_input, signature_file = tmp_path / "input.bin", tmp_path / "signature.bin"
        signing_input.write_bytes(f"{signature['protected']}.{payload}".encode("ascii"))
        signature_file.write_bytes(decoded(signature["signature"]))
        command = [Path(openssl), "pkeyutl", "-rawin", "-in", signing_input]
        subprocess.run(
            [*command, "-verify", "-pubin", "-inkey", public_file, "-sigfile", signature_file],
            check=True, capture_output=True, timeout=10,
        )
        subprocess.run(
            [*command, "-sign", "-inkey", private_file, "-out", signature_file],
            check=True, capture_output=True, timeout=10,
        )
        signature["signature"] = b64(signature_file.read_bytes())
    verify(replace(record, jws=json.dumps(document).encode()), signing_keys)

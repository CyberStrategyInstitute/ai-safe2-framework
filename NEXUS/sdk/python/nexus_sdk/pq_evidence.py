"""Detached dual-signature records for retained NEXUS transport inventory."""

from __future__ import annotations

import base64
import hashlib
import json
import re
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

from nexus_sdk.pq_channel import ProtectedTransportEvidence

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey

_CONTEXT = "https://cyberstrategyinstitute.com/nexus/transport-inventory/v1"
_CONTENT_TYPE = "application/vnd.cyclonedx+json"
_MAX_PROOF_BYTES = 16 * 1024
_MAX_ARTIFACT_BYTES = 1024 * 1024
_SIGNATURE_LENGTH = {"ML-DSA-65": 3309, "Ed25519": 64}


class TransportEvidenceError(ValueError):
    """The transport inventory proof could not be issued or verified."""


class EvidenceSigningKey(Protocol):
    """A local or external signer exposing its exact public key."""

    def public_key(self) -> MLDSA65PublicKey | Ed25519PublicKey: ...

    def sign(self, data: bytes) -> bytes: ...


@dataclass(frozen=True)
class SignedTransportInventory:
    """Exact CBOM bytes and detached JWS signatures for separate storage."""

    artifact: bytes = field(repr=False)
    jws: bytes = field(repr=False)


def _public_keys(mldsa65, ed25519) -> dict:
    try:
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
        from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey
    except ImportError:
        raise TransportEvidenceError("Install the SDK's pq-evidence extra") from None
    if not isinstance(mldsa65, MLDSA65PublicKey) or not isinstance(ed25519, Ed25519PublicKey):
        raise TransportEvidenceError("Provide pinned ML-DSA-65 and Ed25519 public keys")
    return {"ML-DSA-65": mldsa65, "Ed25519": ed25519}


def _b64(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


def _unb64(encoded: object) -> bytes:
    if not isinstance(encoded, str) or not re.fullmatch(r"[A-Za-z0-9_-]+", encoded):
        raise TransportEvidenceError("Invalid base64url in transport proof")
    try:
        raw = base64.urlsafe_b64decode(encoded + "=" * (-len(encoded) % 4))
    except ValueError:
        raise TransportEvidenceError("Invalid base64url in transport proof") from None
    if _b64(raw) != encoded:
        raise TransportEvidenceError("Noncanonical base64url in transport proof")
    return raw


def _json_bytes(value: dict) -> bytes:
    return json.dumps(value, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _strict_object(raw: bytes) -> dict:
    def unique_fields(pairs: list) -> dict:
        contents = dict(pairs)
        if len(contents) != len(pairs):
            raise TransportEvidenceError("Duplicate JSON field in transport proof")
        return contents

    try:
        document = json.loads(raw.decode("utf-8"), object_pairs_hook=unique_fields)
    except TransportEvidenceError:
        raise
    except (ValueError, RecursionError):
        raise TransportEvidenceError("Invalid JSON in transport proof") from None
    if not isinstance(document, dict):
        raise TransportEvidenceError("Expected a JSON object in the transport proof")
    return document


def _headers(scope: str, keys: dict) -> dict[str, dict]:
    if not isinstance(scope, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}", scope):
        raise TransportEvidenceError("Supply an opaque, expected inventory scope")
    mldsa = keys["ML-DSA-65"].public_bytes_raw()
    edwards = keys["Ed25519"].public_bytes_raw()
    pair = hashlib.sha384(b"NEXUS transport inventory keys/1\0" + mldsa + edwards).hexdigest()
    context = {"scope": scope, "key_pair_sha384": pair}
    return {
        algorithm: {
            "alg": algorithm,
            "cty": _CONTENT_TYPE,
            "kid": hashlib.sha384(key.public_bytes_raw()).hexdigest(),
            "crit": [_CONTEXT],
            _CONTEXT: context,
        }
        for algorithm, key in keys.items()
    }


def _payload(artifact: bytes) -> str:
    if not isinstance(artifact, bytes) or not 0 < len(artifact) <= _MAX_ARTIFACT_BYTES:
        raise TransportEvidenceError("Supply the exact retained transport inventory bytes")
    return _b64(artifact)


def sign_transport_inventory(
    evidence: ProtectedTransportEvidence,
    *,
    scope: str,
    mldsa65: EvidenceSigningKey,
    ed25519: EvidenceSigningKey,
) -> SignedTransportInventory:
    """Sign a local observation with both keys and verify the resulting record."""
    keys = _public_keys(mldsa65.public_key(), ed25519.public_key())
    headers = _headers(scope, keys)
    artifact = evidence.to_cyclonedx_bytes()
    payload = _payload(artifact)
    signatures = []
    for algorithm, signer in (("ML-DSA-65", mldsa65), ("Ed25519", ed25519)):
        protected = _b64(_json_bytes(headers[algorithm]))
        signature = signer.sign(f"{protected}.{payload}".encode("ascii"))
        if not isinstance(signature, bytes) or len(signature) != _SIGNATURE_LENGTH[algorithm]:
            raise TransportEvidenceError("The signing provider returned an invalid signature")
        signatures.append({"protected": protected, "signature": _b64(signature)})
    proof = _json_bytes({"signatures": signatures})
    verify_transport_inventory(
        artifact, proof, expected_scope=scope, mldsa65=keys["ML-DSA-65"], ed25519=keys["Ed25519"]
    )
    return SignedTransportInventory(artifact, proof)


def verify_transport_inventory(
    artifact: bytes,
    jws: bytes,
    *,
    expected_scope: str,
    mldsa65: MLDSA65PublicKey,
    ed25519: Ed25519PublicKey,
) -> None:
    """Require both valid signatures for the caller's pinned pair and expected scope."""
    if not isinstance(jws, bytes) or not 0 < len(jws) <= _MAX_PROOF_BYTES:
        raise TransportEvidenceError("Invalid transport proof size")
    keys = _public_keys(mldsa65, ed25519)
    from cryptography.exceptions import InvalidSignature, UnsupportedAlgorithm

    headers = _headers(expected_scope, keys)
    payload = _payload(artifact)
    document = _strict_object(jws)
    signatures = document.get("signatures")
    if set(document) != {"signatures"} or not isinstance(signatures, list) or len(signatures) != 2:
        raise TransportEvidenceError("Expected two detached transport signatures")
    for item in signatures:
        if not isinstance(item, dict) or set(item) != {"protected", "signature"}:
            raise TransportEvidenceError("Unexpected transport signature fields")
        protected = item["protected"]
        header = _strict_object(_unb64(protected))
        algorithm = header.get("alg")
        if (
            not isinstance(algorithm, str)
            or algorithm not in keys
            or header != headers[algorithm]
        ):
            raise TransportEvidenceError("Unexpected algorithm, scope or signing key pair")
        signature = _unb64(item["signature"])
        if len(signature) != _SIGNATURE_LENGTH[algorithm]:
            raise TransportEvidenceError("Invalid transport signature size")
        try:
            keys.pop(algorithm).verify(signature, f"{protected}.{payload}".encode("ascii"))
        except (InvalidSignature, UnsupportedAlgorithm):
            raise TransportEvidenceError("Transport signature verification failed") from None

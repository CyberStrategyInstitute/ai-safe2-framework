"""RFC 9942 inclusion receipts for RFC 9943 NEXUS statements.

The reference service is deliberately in-memory. It demonstrates registration,
receipt attachment, and independent verification, but it is not a durable or
public transparency service.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Protocol

from nexus_sdk.payments.execution_plane import ComponentAssurance
from nexus_sdk.payments.scitt import (
    COSE_ALG_EDDSA,
    COSE_HEADER_ALG,
    COSE_HEADER_CWT_CLAIMS,
    COSE_HEADER_KID,
    COSE_HEADER_RECEIPTS,
    COSE_SIGN1_TAG,
    CWT_CLAIM_ISSUER,
    CWT_CLAIM_SUBJECT,
    SCITTError,
    SCITTSignatureVerifier,
    SCITTSigner,
    SCITTStatementVerifier,
    _CBORTag,
    _Decoder,
    _encode,
    _signature_structure,
)

__all__ = [
    "RFC9162TransparencyService",
    "SCITTReceiptVerificationResult",
    "SCITTReceiptVerifier",
    "TransparencyRegistrationClient",
]

COSE_HEADER_VDS = 395
COSE_HEADER_VDP = 396
RFC9162_SHA256 = 1
RFC9162_INCLUSION_PROOF = -1


class TransparencyRegistrationClient(Protocol):
    """Registration boundary for an external transparency service adapter."""

    assurance: ComponentAssurance

    def register(self, signed_statement: bytes) -> bytes: ...


@dataclass(frozen=True)
class SCITTReceiptVerificationResult:
    """Result of verifying one receipt against one registered statement."""

    verified: bool
    service: str | None
    subject: str | None
    key_id: bytes | None
    tree_size: int | None
    leaf_index: int | None
    root_hash: bytes | None
    problems: tuple[str, ...]


def _leaf_hash(entry: bytes) -> bytes:
    return hashlib.sha256(b"\x00" + entry).digest()


def _node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def _split(size: int) -> int:
    if size <= 1:
        raise SCITTError("Merkle subtree must contain at least two entries")
    return 1 << ((size - 1).bit_length() - 1)


def _tree_hash(entries: list[bytes]) -> bytes:
    if not entries:
        return hashlib.sha256(b"").digest()
    if len(entries) == 1:
        return _leaf_hash(entries[0])
    split = _split(len(entries))
    return _node_hash(_tree_hash(entries[:split]), _tree_hash(entries[split:]))


def _inclusion_path(entries: list[bytes], index: int) -> list[bytes]:
    if not 0 <= index < len(entries):
        raise SCITTError("leaf index is outside the transparency log")
    if len(entries) == 1:
        return []
    split = _split(len(entries))
    if index < split:
        return _inclusion_path(entries[:split], index) + [_tree_hash(entries[split:])]
    return _inclusion_path(entries[split:], index - split) + [_tree_hash(entries[:split])]


def _root_from_inclusion(
    entry: bytes, *, tree_size: int, leaf_index: int, path: list[bytes]
) -> bytes:
    if tree_size <= 0 or not 0 <= leaf_index < tree_size:
        raise SCITTError("inclusion proof has invalid tree coordinates")
    root = _leaf_hash(entry)
    fn = leaf_index
    sn = tree_size - 1
    for sibling in path:
        if sn == 0:
            raise SCITTError("inclusion proof path has trailing hashes")
        if not isinstance(sibling, bytes) or len(sibling) != 32:
            raise SCITTError("inclusion path contains an invalid SHA-256 hash")
        if fn & 1 or fn == sn:
            root = _node_hash(sibling, root)
            while fn and not (fn & 1):
                fn >>= 1
                sn >>= 1
        else:
            root = _node_hash(root, sibling)
        fn >>= 1
        sn >>= 1
    if sn != 0:
        raise SCITTError("inclusion proof path is incomplete")
    return root


def _signed_entry(encoded: bytes) -> tuple[bytes, str]:
    decoded = _Decoder(encoded).decode()
    if not isinstance(decoded, _CBORTag) or decoded.tag != COSE_SIGN1_TAG:
        raise SCITTError("statement is not tagged COSE_Sign1")
    if not isinstance(decoded.value, list) or len(decoded.value) != 4:
        raise SCITTError("COSE_Sign1 must contain four elements")
    protected, unprotected, payload, signature = decoded.value
    if not isinstance(unprotected, dict):
        raise SCITTError("unprotected header must be a map")
    receipts = unprotected.get(COSE_HEADER_RECEIPTS)
    if receipts is not None and (
        not isinstance(receipts, list) or not all(isinstance(item, bytes) for item in receipts)
    ):
        raise SCITTError("SCITT receipts header is malformed")
    protected_map = _Decoder(protected).decode()
    claims = protected_map.get(COSE_HEADER_CWT_CLAIMS) if isinstance(protected_map, dict) else None
    subject = claims.get(CWT_CLAIM_SUBJECT) if isinstance(claims, dict) else None
    if not isinstance(subject, str) or not subject:
        raise SCITTError("protected subject claim is missing")
    return _encode(_CBORTag(COSE_SIGN1_TAG, [protected, {}, payload, signature])), subject


class RFC9162TransparencyService:
    """Transparency Registration Service (`RFC9162TransparencyService`)."""

    human_name = "Transparency Registration Service"
    technical_name = "RFC9162TransparencyService"

    def __init__(
        self,
        *,
        service: str,
        key_id: bytes,
        signer: SCITTSigner,
        statement_verifier: SCITTStatementVerifier,
        max_entries: int = 100_000,
    ) -> None:
        if not service or not isinstance(service, str):
            raise SCITTError("transparency service identity is required")
        if not key_id or not isinstance(key_id, bytes):
            raise SCITTError("transparency service key_id must be non-empty bytes")
        if signer.algorithm != COSE_ALG_EDDSA or signer.assurance is ComponentAssurance.UNBOUND:
            raise SCITTError("transparency service signer must be bound EdDSA")
        if max_entries <= 0:
            raise SCITTError("max_entries must be positive")
        self.service = service
        self.key_id = key_id
        self.signer = signer
        self.statement_verifier = statement_verifier
        self.max_entries = max_entries
        self._entries: list[bytes] = []

    @property
    def assurance(self) -> ComponentAssurance:
        return self.signer.assurance

    def register(self, signed_statement: bytes) -> bytes:
        entry, subject = _signed_entry(signed_statement)
        verified = self.statement_verifier.verify(entry, expected_subject=subject)
        if not verified.statement_valid:
            raise SCITTError("transparency service rejected invalid signed statement")
        if len(self._entries) >= self.max_entries:
            raise SCITTError("transparency service entry limit reached")
        self._entries.append(entry)
        leaf_index = len(self._entries) - 1
        tree_size = len(self._entries)
        path = _inclusion_path(self._entries, leaf_index)
        root = _tree_hash(self._entries)
        protected = _encode(
            {
                COSE_HEADER_ALG: COSE_ALG_EDDSA,
                COSE_HEADER_KID: self.key_id,
                COSE_HEADER_VDS: RFC9162_SHA256,
                COSE_HEADER_CWT_CLAIMS: {
                    CWT_CLAIM_ISSUER: self.service,
                    CWT_CLAIM_SUBJECT: subject,
                },
            }
        )
        proof = _encode([tree_size, leaf_index, path])
        unprotected = {COSE_HEADER_VDP: {RFC9162_INCLUSION_PROOF: [proof]}}
        signature = self.signer.sign(_signature_structure(protected, root))
        return _encode(_CBORTag(COSE_SIGN1_TAG, [protected, unprotected, None, signature]))

    def register_and_attach(self, signed_statement: bytes) -> bytes:
        receipt = self.register(signed_statement)
        decoded = _Decoder(signed_statement).decode()
        if not isinstance(decoded, _CBORTag) or not isinstance(decoded.value, list):
            raise SCITTError("statement is not tagged COSE_Sign1")
        unprotected = decoded.value[1]
        if not isinstance(unprotected, dict):
            raise SCITTError("unprotected header must be a map")
        existing = unprotected.get(COSE_HEADER_RECEIPTS, [])
        if not isinstance(existing, list) or not all(isinstance(item, bytes) for item in existing):
            raise SCITTError("SCITT receipts header is malformed")
        unprotected[COSE_HEADER_RECEIPTS] = [*existing, receipt]
        return _encode(decoded)


class SCITTReceiptVerifier:
    """Transparency Receipt Verifier (`SCITTReceiptVerifier`)."""

    human_name = "Transparency Receipt Verifier"
    technical_name = "SCITTReceiptVerifier"

    def __init__(
        self,
        *,
        trusted_services: dict[tuple[str, bytes], SCITTSignatureVerifier],
        max_receipt_bytes: int = 262_144,
        max_tree_size: int = 10_000_000,
    ) -> None:
        if max_receipt_bytes <= 0 or max_tree_size <= 0:
            raise SCITTError("receipt limits must be positive")
        self.trusted_services = dict(trusted_services)
        self.max_receipt_bytes = max_receipt_bytes
        self.max_tree_size = max_tree_size

    def verify(
        self,
        *,
        signed_statement: bytes,
        receipt: bytes,
        expected_subject: str | None = None,
    ) -> SCITTReceiptVerificationResult:
        problems: list[str] = []
        service = subject = None
        key_id = root = None
        tree_size = leaf_index = None
        try:
            entry, statement_subject = _signed_entry(signed_statement)
            if expected_subject is not None and statement_subject != expected_subject:
                raise SCITTError("statement subject does not match expected artifact")
            if not isinstance(receipt, bytes) or not receipt or len(receipt) > self.max_receipt_bytes:
                raise SCITTError("receipt is empty or exceeds configured size limit")
            decoded = _Decoder(receipt).decode()
            if _encode(decoded) != receipt:
                raise SCITTError("receipt is not deterministically encoded CBOR")
            if not isinstance(decoded, _CBORTag) or decoded.tag != COSE_SIGN1_TAG:
                raise SCITTError("receipt is not tagged COSE_Sign1")
            if not isinstance(decoded.value, list) or len(decoded.value) != 4:
                raise SCITTError("receipt COSE_Sign1 must contain four elements")
            protected, unprotected, payload, signature = decoded.value
            if payload is not None:
                raise SCITTError("RFC 9162 receipt payload must be detached")
            if not isinstance(signature, bytes) or len(signature) != 64:
                raise SCITTError("receipt signature is invalid")
            protected_map = _Decoder(protected).decode()
            if _encode(protected_map) != protected or not isinstance(protected_map, dict):
                raise SCITTError("receipt protected header is not canonical")
            if protected_map.get(COSE_HEADER_ALG) != COSE_ALG_EDDSA:
                problems.append("unsupported receipt signature algorithm")
            if protected_map.get(COSE_HEADER_VDS) != RFC9162_SHA256:
                problems.append("unsupported receipt VDS algorithm")
            key_value = protected_map.get(COSE_HEADER_KID)
            key_id = key_value if isinstance(key_value, bytes) and key_value else None
            claims = protected_map.get(COSE_HEADER_CWT_CLAIMS)
            if isinstance(claims, dict):
                service_value = claims.get(CWT_CLAIM_ISSUER)
                subject_value = claims.get(CWT_CLAIM_SUBJECT)
                service = service_value if isinstance(service_value, str) and service_value else None
                subject = subject_value if isinstance(subject_value, str) and subject_value else None
            if not service or not key_id:
                problems.append("receipt service identity or key identifier is missing")
            if subject != statement_subject:
                problems.append("receipt subject does not match signed statement")
            proofs = unprotected.get(COSE_HEADER_VDP) if isinstance(unprotected, dict) else None
            inclusion = proofs.get(RFC9162_INCLUSION_PROOF) if isinstance(proofs, dict) else None
            if not isinstance(inclusion, list) or len(inclusion) != 1 or not isinstance(inclusion[0], bytes):
                raise SCITTError("receipt must contain exactly one inclusion proof")
            proof = _Decoder(inclusion[0]).decode()
            if _encode(proof) != inclusion[0] or not isinstance(proof, list) or len(proof) != 3:
                raise SCITTError("inclusion proof is malformed or non-canonical")
            tree_size, leaf_index, path = proof
            if not isinstance(tree_size, int) or isinstance(tree_size, bool) or tree_size > self.max_tree_size:
                raise SCITTError("receipt tree size is invalid or exceeds configured limit")
            if not isinstance(leaf_index, int) or isinstance(leaf_index, bool) or not isinstance(path, list):
                raise SCITTError("receipt inclusion coordinates are malformed")
            root = _root_from_inclusion(entry, tree_size=tree_size, leaf_index=leaf_index, path=path)
            verifier = self.trusted_services.get((service, key_id)) if service and key_id else None
            if verifier is None:
                problems.append("transparency service and key identifier are not trusted")
            elif verifier.assurance is ComponentAssurance.UNBOUND:
                problems.append("transparency service verifier is unbound")
            elif verifier.algorithm != COSE_ALG_EDDSA:
                problems.append("transparency service verifier algorithm does not match receipt")
            elif not verifier.verify(_signature_structure(protected, root), signature):
                problems.append("receipt signature or inclusion proof is invalid")
        except SCITTError as exc:
            problems.append(str(exc))
        return SCITTReceiptVerificationResult(
            verified=not problems,
            service=service,
            subject=subject,
            key_id=key_id,
            tree_size=tree_size,
            leaf_index=leaf_index,
            root_hash=root,
            problems=tuple(problems),
        )

    def verify_attached(
        self,
        transparent_statement: bytes,
        *,
        expected_subject: str | None = None,
    ) -> tuple[SCITTReceiptVerificationResult, ...]:
        """Verify every attached receipt without treating absence as success."""

        decoded = _Decoder(transparent_statement).decode()
        if not isinstance(decoded, _CBORTag) or decoded.tag != COSE_SIGN1_TAG:
            raise SCITTError("statement is not tagged COSE_Sign1")
        if not isinstance(decoded.value, list) or len(decoded.value) != 4:
            raise SCITTError("COSE_Sign1 must contain four elements")
        unprotected = decoded.value[1]
        receipts = unprotected.get(COSE_HEADER_RECEIPTS) if isinstance(unprotected, dict) else None
        if not isinstance(receipts, list) or not receipts:
            raise SCITTError("transparent statement has no attached receipts")
        if not all(isinstance(receipt, bytes) for receipt in receipts):
            raise SCITTError("SCITT receipts header is malformed")
        return tuple(
            self.verify(
                signed_statement=transparent_statement,
                receipt=receipt,
                expected_subject=expected_subject,
            )
            for receipt in receipts
        )

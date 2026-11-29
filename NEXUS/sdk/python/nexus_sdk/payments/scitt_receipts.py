"""RFC 9942 inclusion receipts for RFC 9943 NEXUS statements.

The reference service is deliberately in-memory. It demonstrates registration,
receipt attachment, and independent verification, but it is not a durable or
public transparency service.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from threading import Lock
from typing import Any, Protocol

from nexus_sdk.payments.execution_plane import ComponentAssurance
from nexus_sdk.payments.scitt import (
    _DEFAULT_MAX_STATEMENT_BYTES,
    _STATEMENT_HEADERS,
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
    _check_statement_bytes,
    _Decoder,
    _encode,
    _protected_headers,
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
_DEFAULT_MAX_ATTACHED_RECEIPTS = 16
_RECEIPT_HEADERS = frozenset(
    {COSE_HEADER_ALG, COSE_HEADER_KID, COSE_HEADER_VDS, COSE_HEADER_CWT_CLAIMS}
)


class TransparencyRegistrationClient(Protocol):
    """Registration boundary for an external transparency service adapter."""

    @property
    def assurance(self) -> ComponentAssurance: ...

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


@dataclass(frozen=True)
class _MerkleFrontier:
    """RFC 9162 complete subtree roots, ordered from largest to smallest."""

    size: int = 0
    subtrees: tuple[bytes, ...] = ()

    def append(self, leaf_hash: bytes) -> tuple[_MerkleFrontier, bytes, list[bytes]]:
        """Compute the next frontier, root, and proof for the new rightmost leaf."""

        path = list(reversed(self.subtrees))
        joined = leaf_hash
        merge_count = 0
        remaining_size = self.size
        # Each trailing 1 in the old size identifies an equal-sized left subtree.
        while remaining_size & 1:
            joined = _node_hash(path[merge_count], joined)
            remaining_size >>= 1
            merge_count += 1

        keep = len(self.subtrees) - merge_count
        frontier = _MerkleFrontier(self.size + 1, (*self.subtrees[:keep], joined))
        root = joined
        for sibling in path[merge_count:]:
            root = _node_hash(sibling, root)
        return frontier, root, path


def _root_from_inclusion(
    leaf_hash: bytes, *, tree_size: int, leaf_index: int, path: list[bytes]
) -> bytes:
    if tree_size <= 0 or not 0 <= leaf_index < tree_size:
        raise SCITTError("inclusion proof has invalid tree coordinates")
    root = leaf_hash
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


@dataclass(frozen=True)
class _StatementEntry:
    envelope: list[Any]
    receipts: list[bytes]
    entry: bytes
    subject: str


def _signed_entry(encoded: bytes, *, max_bytes: int, max_receipts: int) -> _StatementEntry:
    _check_statement_bytes(encoded, max_bytes)
    decoded = _Decoder(encoded).decode()
    if not isinstance(decoded, _CBORTag) or decoded.tag != COSE_SIGN1_TAG:
        raise SCITTError("statement is not tagged COSE_Sign1")
    if not isinstance(decoded.value, list) or len(decoded.value) != 4:
        raise SCITTError("COSE_Sign1 must contain four elements")
    protected, unprotected, payload, signature = decoded.value
    protected_map = _protected_headers(protected, unprotected, understood=_STATEMENT_HEADERS)
    receipts = unprotected.get(COSE_HEADER_RECEIPTS, [])
    if not isinstance(receipts, list) or not all(isinstance(item, bytes) for item in receipts):
        raise SCITTError("SCITT receipts header is malformed")
    if len(receipts) > max_receipts:
        raise SCITTError("statement exceeds configured attached receipt limit")
    if payload is not None and not isinstance(payload, bytes):
        raise SCITTError("statement payload must be bytes or detached")
    if not isinstance(signature, bytes) or not signature:
        raise SCITTError("statement signature must be non-empty bytes")
    claims = protected_map.get(COSE_HEADER_CWT_CLAIMS)
    subject = claims.get(CWT_CLAIM_SUBJECT) if isinstance(claims, dict) else None
    if not isinstance(subject, str) or not subject:
        raise SCITTError("protected subject claim is missing")
    entry = _encode(_CBORTag(COSE_SIGN1_TAG, [protected, {}, payload, signature]))
    return _StatementEntry(decoded.value, receipts, entry, subject)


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
        max_attached_receipts: int = _DEFAULT_MAX_ATTACHED_RECEIPTS,
    ) -> None:
        if not service or not isinstance(service, str):
            raise SCITTError("transparency service identity is required")
        if not key_id or not isinstance(key_id, bytes):
            raise SCITTError("transparency service key_id must be non-empty bytes")
        if signer.algorithm != COSE_ALG_EDDSA or signer.assurance is ComponentAssurance.UNBOUND:
            raise SCITTError("transparency service signer must be bound EdDSA")
        if max_entries <= 0 or max_attached_receipts <= 0:
            raise SCITTError("entry and attached receipt limits must be positive")
        self.service = service
        self.key_id = key_id
        self.signer = signer
        self.statement_verifier = statement_verifier
        self.max_entries = max_entries
        self.max_attached_receipts = max_attached_receipts
        self._tree = _MerkleFrontier()
        self._lock = Lock()

    @property
    def assurance(self) -> ComponentAssurance:
        return ComponentAssurance.REFERENCE

    def register(self, signed_statement: bytes) -> bytes:
        return self._register(signed_statement, attach=False)

    def register_and_attach(self, signed_statement: bytes) -> bytes:
        return self._register(signed_statement, attach=True)

    def _register(self, signed_statement: bytes, *, attach: bool) -> bytes:
        max_bytes = self.statement_verifier.max_statement_bytes
        _check_statement_bytes(signed_statement, max_bytes)
        verified = self.statement_verifier.verify(signed_statement)
        if not verified.statement_valid:
            raise SCITTError("transparency service rejected invalid signed statement")
        statement = _signed_entry(
            signed_statement, max_bytes=max_bytes, max_receipts=self.max_attached_receipts
        )
        if attach and len(statement.receipts) >= self.max_attached_receipts:
            raise SCITTError("statement exceeds configured attached receipt limit")
        leaf = _leaf_hash(statement.entry)
        with self._lock:
            if self._tree.size >= self.max_entries:
                raise SCITTError("transparency service entry limit reached")
            tree, root, path = self._tree.append(leaf)
            result = self._issue_receipt(
                tree_size=tree.size, root=root, path=path, subject=statement.subject
            )
            if attach:
                statement.envelope[1][COSE_HEADER_RECEIPTS] = [*statement.receipts, result]
                result = _encode(_CBORTag(COSE_SIGN1_TAG, statement.envelope))
                _check_statement_bytes(result, max_bytes)
            self._tree = tree
        return result

    def _issue_receipt(
        self, *, tree_size: int, root: bytes, path: list[bytes], subject: str
    ) -> bytes:
        leaf_index = tree_size - 1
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
        max_statement_bytes: int = _DEFAULT_MAX_STATEMENT_BYTES,
        max_attached_receipts: int = _DEFAULT_MAX_ATTACHED_RECEIPTS,
    ) -> None:
        if min(max_receipt_bytes, max_tree_size, max_statement_bytes, max_attached_receipts) <= 0:
            raise SCITTError("receipt limits must be positive")
        self.trusted_services = dict(trusted_services)
        self.max_receipt_bytes = max_receipt_bytes
        self.max_tree_size = max_tree_size
        self.max_statement_bytes = max_statement_bytes
        self.max_attached_receipts = max_attached_receipts

    def verify(
        self,
        *,
        signed_statement: bytes,
        receipt: bytes,
        expected_subject: str | None = None,
    ) -> SCITTReceiptVerificationResult:
        try:
            statement = _signed_entry(
                signed_statement,
                max_bytes=self.max_statement_bytes,
                max_receipts=self.max_attached_receipts,
            )
        except SCITTError as exc:
            return SCITTReceiptVerificationResult(
                False, None, None, None, None, None, None, (str(exc),)
            )
        return self._verify_receipt(
            receipt,
            leaf_hash=_leaf_hash(statement.entry),
            statement_subject=statement.subject,
            expected_subject=expected_subject,
        )

    def _verify_receipt(
        self,
        receipt: bytes,
        *,
        leaf_hash: bytes,
        statement_subject: str,
        expected_subject: str | None,
    ) -> SCITTReceiptVerificationResult:
        problems: list[str] = []
        service = subject = None
        key_id = root = None
        tree_size = leaf_index = None
        try:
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
            protected_map = _protected_headers(protected, unprotected, understood=_RECEIPT_HEADERS)
            if protected_map.get(COSE_HEADER_ALG) != COSE_ALG_EDDSA:
                problems.append("unsupported receipt signature algorithm")
            vds = protected_map.get(COSE_HEADER_VDS)
            if type(vds) is not int or vds != RFC9162_SHA256:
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
            root = _root_from_inclusion(
                leaf_hash, tree_size=tree_size, leaf_index=leaf_index, path=path
            )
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

        statement = _signed_entry(
            transparent_statement,
            max_bytes=self.max_statement_bytes,
            max_receipts=self.max_attached_receipts,
        )
        if not statement.receipts:
            raise SCITTError("transparent statement has no attached receipts")
        leaf_hash = _leaf_hash(statement.entry)
        return tuple(
            self._verify_receipt(
                receipt,
                leaf_hash=leaf_hash,
                statement_subject=statement.subject,
                expected_subject=expected_subject,
            )
            for receipt in statement.receipts
        )

"""RFC 9943 Signed Statements for NEXUS payment evidence.

The Transparency Statement Issuer emits a standards-shaped COSE_Sign1 object.
It does not operate a transparency service and does not manufacture an RFC 9942
receipt. Registration and receipt verification remain separate deployment
boundaries.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from nexus_sdk.payments.execution_plane import ComponentAssurance

__all__ = [
    "Ed25519SCITTSigner",
    "Ed25519SCITTVerifier",
    "SCITTError",
    "SCITTSignatureVerifier",
    "SCITTSigner",
    "SCITTSignedStatement",
    "SCITTSignedStatementIssuer",
    "SCITTStatementVerifier",
    "SCITTVerificationResult",
]

COSE_SIGN1_TAG = 18
COSE_HEADER_ALG = 1
COSE_HEADER_CRIT = 2
COSE_HEADER_CONTENT_TYPE = 3
COSE_HEADER_KID = 4
COSE_HEADER_CWT_CLAIMS = 15
CWT_CLAIM_ISSUER = 1
CWT_CLAIM_SUBJECT = 2
COSE_ALG_EDDSA = -8
COSE_HEADER_RECEIPTS = 394
SCITT_MEDIA_TYPE = "application/scitt-statement+cose"
NEXUS_PTR_MEDIA_TYPE = "application/vnd.nexus.payment-receipt+json"
_DEFAULT_MAX_STATEMENT_BYTES = 1_200_000
_STATEMENT_HEADERS = frozenset(
    {COSE_HEADER_ALG, COSE_HEADER_CONTENT_TYPE, COSE_HEADER_KID, COSE_HEADER_CWT_CLAIMS}
)


class SCITTError(ValueError):
    """A statement could not be issued or verified safely."""


class SCITTSigner(Protocol):
    """Protected signing boundary used by the statement issuer."""

    assurance: ComponentAssurance
    algorithm: int

    def sign(self, message: bytes) -> bytes: ...


class SCITTSignatureVerifier(Protocol):
    """Independent signature-verification boundary."""

    assurance: ComponentAssurance
    algorithm: int

    def verify(self, message: bytes, signature: bytes) -> bool: ...


def _head(major: int, value: int) -> bytes:
    if value < 0:
        raise SCITTError("CBOR length cannot be negative")
    if value < 24:
        return bytes([(major << 5) | value])
    if value <= 0xFF:
        return bytes([(major << 5) | 24, value])
    if value <= 0xFFFF:
        return bytes([(major << 5) | 25]) + value.to_bytes(2, "big")
    if value <= 0xFFFFFFFF:
        return bytes([(major << 5) | 26]) + value.to_bytes(4, "big")
    if value <= 0xFFFFFFFFFFFFFFFF:
        return bytes([(major << 5) | 27]) + value.to_bytes(8, "big")
    raise SCITTError("CBOR integer exceeds 64-bit range")


def _encode(value: Any) -> bytes:
    """Encode the bounded CBOR subset used by RFC 9943 statements."""

    if isinstance(value, bool):
        return b"\xf5" if value else b"\xf4"
    if value is None:
        return b"\xf6"
    if isinstance(value, int):
        return _head(0, value) if value >= 0 else _head(1, -1 - value)
    if isinstance(value, bytes):
        return _head(2, len(value)) + value
    if isinstance(value, str):
        encoded = value.encode("utf-8")
        return _head(3, len(encoded)) + encoded
    if isinstance(value, (list, tuple)):
        return _head(4, len(value)) + b"".join(_encode(item) for item in value)
    if isinstance(value, Mapping):
        pairs = [(_encode(key), _encode(item)) for key, item in value.items()]
        pairs.sort(key=lambda pair: (len(pair[0]), pair[0]))
        return _head(5, len(pairs)) + b"".join(key + item for key, item in pairs)
    if isinstance(value, _CBORTag):
        return _head(6, value.tag) + _encode(value.value)
    raise SCITTError(f"unsupported CBOR value type: {type(value).__name__}")


@dataclass(frozen=True)
class _CBORTag:
    tag: int
    value: Any


class _Decoder:
    def __init__(self, data: bytes, *, max_depth: int = 12, max_items: int = 4096) -> None:
        self.data = data
        self.offset = 0
        self.max_depth = max_depth
        self.max_items = max_items

    def decode(self) -> Any:
        value = self._item(0)
        if self.offset != len(self.data):
            raise SCITTError("trailing bytes after CBOR object")
        return value

    def _read(self, count: int) -> bytes:
        end = self.offset + count
        if end > len(self.data):
            raise SCITTError("truncated CBOR object")
        value = self.data[self.offset : end]
        self.offset = end
        return value

    def _argument(self, additional: int) -> int:
        if additional < 24:
            return additional
        widths = {24: 1, 25: 2, 26: 4, 27: 8}
        width = widths.get(additional)
        if width is None:
            raise SCITTError("indefinite or reserved CBOR form is not accepted")
        value = int.from_bytes(self._read(width), "big")
        minimum = {1: 24, 2: 0x100, 4: 0x10000, 8: 0x100000000}[width]
        if value < minimum:
            raise SCITTError("non-canonical CBOR integer or length")
        return value

    def _item(self, depth: int) -> Any:
        if depth > self.max_depth:
            raise SCITTError("CBOR nesting limit exceeded")
        initial = self._read(1)[0]
        major, additional = initial >> 5, initial & 0x1F
        if major == 7:
            simple = {20: False, 21: True, 22: None}
            if additional in simple:
                return simple[additional]
            raise SCITTError("unsupported CBOR simple or floating-point value")
        argument = self._argument(additional)
        if major == 0:
            return argument
        if major == 1:
            return -1 - argument
        if major == 2:
            return self._read(argument)
        if major == 3:
            try:
                return self._read(argument).decode("utf-8")
            except UnicodeDecodeError as exc:
                raise SCITTError("CBOR text is not valid UTF-8") from exc
        if major == 4:
            if argument > self.max_items:
                raise SCITTError("CBOR collection item limit exceeded")
            return [self._item(depth + 1) for _ in range(argument)]
        if major == 5:
            if argument > self.max_items:
                raise SCITTError("CBOR collection item limit exceeded")
            result: dict[Any, Any] = {}
            for _ in range(argument):
                key = self._item(depth + 1)
                if not isinstance(key, (int, str, bytes)):
                    raise SCITTError("unsupported CBOR map key")
                if key in result:
                    raise SCITTError("duplicate CBOR map key")
                result[key] = self._item(depth + 1)
            return result
        if major == 6:
            return _CBORTag(argument, self._item(depth + 1))
        raise SCITTError("unsupported CBOR major type")


def _signature_structure(protected: bytes, payload: bytes) -> bytes:
    return _encode(["Signature1", protected, b"", payload])


def _protected_headers(
    encoded: object, unprotected: object, *, understood: frozenset[int]
) -> dict[int | str, Any]:
    if not isinstance(encoded, bytes) or not encoded:
        raise SCITTError("protected header is required")
    headers = _Decoder(encoded).decode()
    if not isinstance(headers, dict) or _encode(headers) != encoded:
        raise SCITTError("protected header is not a deterministic CBOR map")
    if not isinstance(unprotected, dict):
        raise SCITTError("unprotected header must be a map")
    if any(type(label) not in (int, str) for label in (*headers, *unprotected)):
        raise SCITTError("COSE header labels must be integers or strings")
    if COSE_HEADER_CRIT in unprotected:
        raise SCITTError("COSE critical header must be protected")
    if headers.keys() & unprotected.keys():
        raise SCITTError("COSE header labels overlap across protected and unprotected headers")
    if COSE_HEADER_CRIT in headers:
        critical = headers[COSE_HEADER_CRIT]
        if not isinstance(critical, list) or not critical or any(
            type(label) not in (int, str) for label in critical
        ):
            raise SCITTError("COSE critical header must list at least one valid label")
        if len(set(critical)) != len(critical):
            raise SCITTError("COSE critical header contains duplicate labels")
        if any(label not in understood or label not in headers for label in critical):
            raise SCITTError("COSE critical header names an unsupported or missing parameter")
    return headers


def _check_statement_bytes(encoded: bytes, limit: int) -> None:
    if not isinstance(encoded, bytes) or not encoded:
        raise SCITTError("statement must be non-empty bytes")
    if len(encoded) > limit:
        raise SCITTError("statement exceeds configured size limit")


def _canonical_json(value: Mapping[str, Any]) -> bytes:
    try:
        return json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise SCITTError("statement payload is not canonical JSON data") from exc


@dataclass(frozen=True)
class SCITTSignedStatement:
    """An RFC 9943 Signed Statement and its inspectable identity."""

    encoded: bytes
    issuer: str
    subject: str
    key_id: bytes
    payload_type: str

    @property
    def media_type(self) -> str:
        return SCITT_MEDIA_TYPE


@dataclass(frozen=True)
class SCITTVerificationResult:
    """Separate issuer authenticity from transparency registration evidence."""

    statement_valid: bool
    issuer: str | None
    subject: str | None
    key_id: bytes | None
    payload_type: str | None
    payload: bytes | None
    receipts_present: int
    receipts_verified: bool
    problems: tuple[str, ...]


class Ed25519SCITTSigner:
    """Ed25519 signing adapter. Keep its private key outside the agent process."""

    algorithm = COSE_ALG_EDDSA

    def __init__(self, private_key: object, *, assurance: ComponentAssurance) -> None:
        if assurance is ComponentAssurance.UNBOUND:
            raise SCITTError("SCITT signer cannot be unbound")
        self._private_key = private_key
        self.assurance = assurance

    def sign(self, message: bytes) -> bytes:
        sign = getattr(self._private_key, "sign", None)
        if not callable(sign):
            raise SCITTError("Ed25519 private key does not provide sign()")
        signature = sign(message)
        if not isinstance(signature, bytes) or len(signature) != 64:
            raise SCITTError("Ed25519 signer returned an invalid signature")
        return signature


class Ed25519SCITTVerifier:
    """Ed25519 public-key verification adapter."""

    algorithm = COSE_ALG_EDDSA

    def __init__(self, public_key: object, *, assurance: ComponentAssurance) -> None:
        if assurance is ComponentAssurance.UNBOUND:
            raise SCITTError("SCITT verifier cannot be unbound")
        self._public_key = public_key
        self.assurance = assurance

    def verify(self, message: bytes, signature: bytes) -> bool:
        verify = getattr(self._public_key, "verify", None)
        if not callable(verify):
            return False
        try:
            verify(signature, message)
        except Exception:
            return False
        return True


class SCITTSignedStatementIssuer:
    """Transparency Statement Issuer (`SCITTSignedStatementIssuer`)."""

    human_name = "Transparency Statement Issuer"
    technical_name = "SCITTSignedStatementIssuer"

    def __init__(
        self,
        *,
        issuer: str,
        key_id: bytes,
        signer: SCITTSigner,
        max_payload_bytes: int = 1_048_576,
    ) -> None:
        if not issuer or not isinstance(issuer, str):
            raise SCITTError("issuer is required")
        if not key_id or not isinstance(key_id, bytes):
            raise SCITTError("key_id must be non-empty bytes")
        if signer.algorithm != COSE_ALG_EDDSA:
            raise SCITTError("RFC 9943 profile requires EdDSA for this issuer")
        if signer.assurance is ComponentAssurance.UNBOUND:
            raise SCITTError("statement signer is unbound")
        if max_payload_bytes <= 0:
            raise SCITTError("max_payload_bytes must be positive")
        self.issuer = issuer
        self.key_id = key_id
        self.signer = signer
        self.max_payload_bytes = max_payload_bytes

    @property
    def assurance(self) -> ComponentAssurance:
        """Expose the bound signing assurance to deployment readiness checks."""

        return self.signer.assurance

    def issue(
        self,
        *,
        subject: str,
        statement: Mapping[str, Any],
        payload_type: str = NEXUS_PTR_MEDIA_TYPE,
    ) -> SCITTSignedStatement:
        if not subject or not isinstance(subject, str):
            raise SCITTError("subject is required")
        if not payload_type or not isinstance(payload_type, str):
            raise SCITTError("payload_type is required")
        payload = _canonical_json(statement)
        if len(payload) > self.max_payload_bytes:
            raise SCITTError("statement payload exceeds configured size limit")
        protected_map = {
            COSE_HEADER_ALG: COSE_ALG_EDDSA,
            COSE_HEADER_CONTENT_TYPE: payload_type,
            COSE_HEADER_KID: self.key_id,
            COSE_HEADER_CWT_CLAIMS: {
                CWT_CLAIM_ISSUER: self.issuer,
                CWT_CLAIM_SUBJECT: subject,
            },
        }
        protected = _encode(protected_map)
        signature = self.signer.sign(_signature_structure(protected, payload))
        encoded = _encode(_CBORTag(COSE_SIGN1_TAG, [protected, {}, payload, signature]))
        return SCITTSignedStatement(
            encoded=encoded,
            issuer=self.issuer,
            subject=subject,
            key_id=self.key_id,
            payload_type=payload_type,
        )


class SCITTStatementVerifier:
    """Verify one Signed Statement without overstating transparency evidence."""

    human_name = "Transparency Statement Verifier"
    technical_name = "SCITTStatementVerifier"

    def __init__(
        self,
        *,
        trusted_issuers: Mapping[tuple[str, bytes], SCITTSignatureVerifier],
        max_statement_bytes: int = _DEFAULT_MAX_STATEMENT_BYTES,
        max_payload_bytes: int = 1_048_576,
    ) -> None:
        if max_statement_bytes <= 0 or max_payload_bytes <= 0:
            raise SCITTError("statement and payload size limits must be positive")
        self.trusted_issuers = dict(trusted_issuers)
        self.max_statement_bytes = max_statement_bytes
        self.max_payload_bytes = max_payload_bytes

    def verify(
        self,
        encoded: bytes,
        *,
        expected_subject: str | None = None,
        expected_payload_type: str | None = None,
    ) -> SCITTVerificationResult:
        problems: list[str] = []
        issuer: str | None = None
        subject: str | None = None
        key_id: bytes | None = None
        payload_type: str | None = None
        payload: bytes | None = None
        receipts_present = 0
        try:
            _check_statement_bytes(encoded, self.max_statement_bytes)
            decoded = _Decoder(encoded).decode()
            if _encode(decoded) != encoded:
                raise SCITTError("statement is not deterministically encoded CBOR")
            if not isinstance(decoded, _CBORTag) or decoded.tag != COSE_SIGN1_TAG:
                raise SCITTError("statement is not tagged COSE_Sign1")
            envelope = decoded.value
            if not isinstance(envelope, list) or len(envelope) != 4:
                raise SCITTError("COSE_Sign1 must contain four elements")
            protected, unprotected, payload, signature = envelope
            if not isinstance(payload, bytes):
                raise SCITTError("embedded statement payload is required")
            if len(payload) > self.max_payload_bytes:
                raise SCITTError("statement payload exceeds configured size limit")
            if not isinstance(signature, bytes) or len(signature) != 64:
                raise SCITTError("Ed25519 signature is invalid")
            protected_map = _protected_headers(protected, unprotected, understood=_STATEMENT_HEADERS)
            if protected_map.get(COSE_HEADER_ALG) != COSE_ALG_EDDSA:
                problems.append("unsupported or missing signature algorithm")
            payload_type = protected_map.get(COSE_HEADER_CONTENT_TYPE)
            key_id = protected_map.get(COSE_HEADER_KID)
            claims = protected_map.get(COSE_HEADER_CWT_CLAIMS)
            if not isinstance(payload_type, str) or not payload_type:
                problems.append("protected content type is missing")
                payload_type = None
            if not isinstance(key_id, bytes) or not key_id:
                problems.append("protected key identifier is missing")
                key_id = None
            if not isinstance(claims, dict):
                problems.append("protected CWT claims are missing")
            else:
                issuer_value = claims.get(CWT_CLAIM_ISSUER)
                subject_value = claims.get(CWT_CLAIM_SUBJECT)
                if isinstance(issuer_value, str) and issuer_value:
                    issuer = issuer_value
                else:
                    problems.append("protected issuer claim is missing")
                if isinstance(subject_value, str) and subject_value:
                    subject = subject_value
                else:
                    problems.append("protected subject claim is missing")
            if expected_subject is not None and subject != expected_subject:
                problems.append("subject does not match expected artifact")
            if expected_payload_type is not None and payload_type != expected_payload_type:
                problems.append("content type does not match expected profile")
            receipts = unprotected.get(COSE_HEADER_RECEIPTS, [])
            if receipts:
                if not isinstance(receipts, list) or not all(
                    isinstance(item, bytes) for item in receipts
                ):
                    problems.append("SCITT receipts header is malformed")
                else:
                    receipts_present = len(receipts)
            unexpected = set(unprotected).difference({COSE_HEADER_RECEIPTS})
            if unexpected:
                problems.append("unrecognized unprotected headers are not accepted")
            verifier = self.trusted_issuers.get((issuer, key_id)) if issuer and key_id else None
            if verifier is None:
                problems.append("issuer and key identifier are not trusted")
            elif verifier.assurance is ComponentAssurance.UNBOUND:
                problems.append("issuer verifier is unbound")
            elif verifier.algorithm != COSE_ALG_EDDSA:
                problems.append("issuer verifier algorithm does not match statement")
            elif not verifier.verify(_signature_structure(protected, payload), signature):
                problems.append("issuer signature is invalid")
        except SCITTError as exc:
            problems.append(str(exc))
        return SCITTVerificationResult(
            statement_valid=not problems,
            issuer=issuer,
            subject=subject,
            key_id=key_id,
            payload_type=payload_type,
            payload=payload,
            receipts_present=receipts_present,
            receipts_verified=False,
            problems=tuple(problems),
        )

"""Signed Delegation Profile for one bounded read.

Verification checks signed terms and the enrolled caller at a point in time.
The host still owns grant evaluation, reservations, and dispatch.
"""

from __future__ import annotations

import base64
import hashlib
import re
import time
from collections.abc import Callable, Mapping
from dataclasses import asdict, dataclass, field, fields
from enum import Enum
from typing import TYPE_CHECKING, Any, ClassVar, Protocol, TypeVar

from nexus_sdk.wire_json import (
    MAX_SAFE_INTEGER,
    MAX_WIRE_BYTES,
    WireJSONError,
    canonical_json,
    decode_wire_json,
)

if TYPE_CHECKING:
    from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey

PROFILE = "nexus-delegated-operation/1"
_PURPOSE = "delegated-read"
_TYPE = "nexus-delegated-operation+jws"
_ALGORITHM = "ML-DSA-65"
_MAX_TOKEN_BYTES = 16 * 1024
_MAX_HEADER_BYTES = 1024
_MAX_PAYLOAD_BYTES = 8 * 1024
_MAX_LIFETIME_SECONDS = 300
_PUBLIC_KEY_BYTES = 1952
_SIGNATURE_BYTES = 3309
_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@-]{0,191}")
_HEX_32 = re.compile(r"[0-9a-f]{64}")
_BASE64URL = re.compile(rb"[A-Za-z0-9_-]+")


class DelegationReason(str, Enum):
    MALFORMED = "malformed"
    CALLER_MISMATCH = "caller_mismatch"
    MESSAGE_MISMATCH = "message_mismatch"
    REQUEST_INACTIVE = "request_inactive"
    ENROLLMENT_UNKNOWN = "enrollment_unknown"
    ENROLLMENT_MISMATCH = "enrollment_mismatch"
    ENROLLMENT_REVOKED = "enrollment_revoked"
    ENROLLMENT_INACTIVE = "enrollment_inactive"
    ENROLLMENT_STALE = "enrollment_stale"
    INVALID_SIGNATURE = "invalid_signature"
    TRUST_UNAVAILABLE = "trust_unavailable"
    CLOCK_UNAVAILABLE = "clock_unavailable"
    BACKEND_UNAVAILABLE = "backend_unavailable"
    SIGNER_UNAVAILABLE = "signer_unavailable"


class DelegationError(ValueError):
    """A stable, redacted failure reason for request construction or signing."""

    def __init__(self, reason: DelegationReason) -> None:
        super().__init__(reason.value)
        self.reason = reason


class _Unavailable(DelegationError):
    pass


@dataclass(frozen=True, repr=False, slots=True)
class DelegationIdentity:
    tenant_id: str
    workspace_id: str
    principal_id: str
    operator_id: str
    issuer_id: str
    parent_agent_id: str
    child_agent_id: str
    recipient_id: str
    audience: str


@dataclass(frozen=True, repr=False, slots=True)
class DelegationLineage:
    message_id: str
    message_sha256: str
    parent_message_id: str
    task_id: str
    parent_grant_id: str
    child_grant_id: str


@dataclass(frozen=True, repr=False, slots=True)
class DelegatedRead:
    operation_id: str
    tool_id: str
    destination_id: str
    destination_sha256: str
    account_id: str
    credential_version: str
    catalog_sha256: str
    recipe_sha256: str
    input_sha256: str
    goal_sha256: str
    review_id: str | None
    quote_sha256: str
    currency: str
    ceiling_micros: int


_Record = TypeVar("_Record", DelegationIdentity, DelegationLineage, DelegatedRead)


def _closed_object(value: object, names: set[str]) -> Mapping[str, object]:
    if not isinstance(value, Mapping) or len(value) != len(names) or set(value) != names:
        raise DelegationError(DelegationReason.MALFORMED)
    return value


def _is_identifier(value: object) -> bool:
    return isinstance(value, str) and _IDENTIFIER.fullmatch(value) is not None


def _is_uint(value: object) -> bool:
    return type(value) is int and 0 <= value <= MAX_SAFE_INTEGER


def _digest(value: object) -> str:
    if not isinstance(value, str) or _HEX_32.fullmatch(value) is None:
        raise DelegationError(DelegationReason.MALFORMED)
    return value


def _identifier_record(
    cls: type[_Record], value: object, **validators: Callable[[object], bool]
) -> _Record:
    """A closed record whose fields are identifiers unless explicitly specified."""
    record = _closed_object(value, {item.name for item in fields(cls)})
    values: dict[str, Any] = dict(record)
    for name, item in values.items():
        if not validators.get(name, _is_identifier)(item):
            raise DelegationError(DelegationReason.MALFORMED)
    return cls(**values)


def _is_digest(value: object) -> bool:
    return isinstance(value, str) and _HEX_32.fullmatch(value) is not None


@dataclass(frozen=True, repr=False, slots=True)
class DelegatedOperation:
    """Immutable signed terms. Application authority comes from current host state."""

    identity: DelegationIdentity
    lineage: DelegationLineage
    operation: DelegatedRead
    issued_at: int
    expires_at: int
    challenge: str
    profile: ClassVar[str] = PROFILE
    purpose: ClassVar[str] = _PURPOSE

    @classmethod
    def from_dict(cls, payload: Mapping[str, object]) -> DelegatedOperation:
        root = _closed_object(
            payload,
            {"profile", "purpose", "identity", "lineage", "operation",
             "issued_at", "expires_at", "challenge"},
        )
        if root["profile"] != PROFILE or root["purpose"] != _PURPOSE:
            raise DelegationError(DelegationReason.MALFORMED)
        issued_at, expires_at = root["issued_at"], root["expires_at"]
        if (
            type(issued_at) is not int
            or type(expires_at) is not int
            or not 0 <= issued_at < expires_at <= MAX_SAFE_INTEGER
            or expires_at - issued_at > _MAX_LIFETIME_SECONDS
        ):
            raise DelegationError(DelegationReason.MALFORMED)
        return cls(
            identity=_identifier_record(DelegationIdentity, root["identity"]),
            lineage=_identifier_record(DelegationLineage, root["lineage"], message_sha256=_is_digest),
            operation=_identifier_record(
                DelegatedRead,
                root["operation"],
                destination_sha256=_is_digest,
                catalog_sha256=_is_digest,
                recipe_sha256=_is_digest,
                input_sha256=_is_digest,
                goal_sha256=_is_digest,
                quote_sha256=_is_digest,
                review_id=lambda value: value is None or _is_identifier(value),
                currency=lambda value: value == "USD",
                ceiling_micros=_is_uint,
            ),
            issued_at=issued_at,
            expires_at=expires_at,
            challenge=_digest(root["challenge"]),
        )

    def to_dict(self) -> dict[str, object]:
        """Export a separate dictionary. Limit access to these signed terms."""
        return {"profile": self.profile, "purpose": self.purpose, **asdict(self)}


@dataclass(frozen=True, repr=False, slots=True)
class AuthenticatedDelegationContext:
    """Values provided by authenticated ingress and local deployment configuration."""

    tenant_id: str
    workspace_id: str
    workload_id: str
    child_agent_id: str
    recipient_id: str
    audience: str


@dataclass(frozen=True, repr=False, slots=True)
class EnrollmentBinding:
    tenant_id: str
    workspace_id: str
    workload_id: str
    child_agent_id: str
    issuer_id: str
    key_id: str


@dataclass(frozen=True, repr=False, slots=True)
class EnrolledDelegationKey:
    """One verifier-owned key and its current enrollment observation."""

    binding: EnrollmentBinding
    public_key: bytes
    valid_from: int
    valid_until: int
    observed_at: int
    revision: str
    revoked: bool
    algorithm: str = _ALGORITHM


class DelegationEnrollmentResolver(Protocol):
    """Return one enrollment or None for absent or ambiguous enrollment.

    Raise on an unavailable source. observed_at is the trust observation time,
    including on cache hits. The resolver owns timeouts for external calls.
    Treat issuer and key IDs as opaque selectors in the configured trust store.
    They are still unverified while the resolver is running.
    """

    def __call__(self, binding: EnrollmentBinding) -> EnrolledDelegationKey | None: ...


class DelegationSigningKey(Protocol):
    """An operator-controlled signer using pure ML-DSA-65 with empty context."""

    def sign(self, signing_input: bytes) -> bytes: ...


@dataclass(frozen=True, slots=True)
class VerifiedDelegatedOperation:
    terms: DelegatedOperation = field(repr=False)
    key_id: str = field(repr=False)
    enrollment_revision: str = field(repr=False)
    verified_at: int
    request_sha256: str = field(repr=False)


class DelegationStatus(str, Enum):
    VERIFIED = "verified"
    REFUSED = "refused"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True, slots=True)
class DelegationVerification:
    status: DelegationStatus
    reason: DelegationReason | None = None
    verified: VerifiedDelegatedOperation | None = field(default=None, repr=False)

    def __bool__(self) -> bool:
        raise TypeError("Check verification status explicitly")


def _encode(raw: bytes) -> bytes:
    return base64.urlsafe_b64encode(raw).rstrip(b"=")


def _decode(segment: bytes, max_bytes: int) -> bytes:
    if len(segment) > (max_bytes * 4 + 2) // 3 or _BASE64URL.fullmatch(segment) is None:
        raise DelegationError(DelegationReason.MALFORMED)
    try:
        raw = base64.urlsafe_b64decode(segment + b"=" * (-len(segment) % 4))
    except ValueError:
        raise DelegationError(DelegationReason.MALFORMED) from None
    if len(raw) > max_bytes or _encode(raw) != segment:
        raise DelegationError(DelegationReason.MALFORMED)
    return raw


def _compact_parts(token: bytes) -> tuple[str, DelegatedOperation, bytes, bytes]:
    if not isinstance(token, bytes) or not 0 < len(token) <= _MAX_TOKEN_BYTES:
        raise DelegationError(DelegationReason.MALFORMED)
    segments = token.split(b".", 3)
    if len(segments) != 3:
        raise DelegationError(DelegationReason.MALFORMED)
    protected, payload, signature_segment = segments
    signature = _decode(signature_segment, _SIGNATURE_BYTES)
    if len(signature) != _SIGNATURE_BYTES:
        raise DelegationError(DelegationReason.MALFORMED)
    try:
        header = _closed_object(
            decode_wire_json(_decode(protected, _MAX_HEADER_BYTES), require_canonical=True),
            {"typ", "alg", "kid"},
        )
        key_id = header["kid"]
        if (
            header["typ"] != _TYPE or header["alg"] != _ALGORITHM
            or not isinstance(key_id, str) or not _is_identifier(key_id)
        ):
            raise DelegationError(DelegationReason.MALFORMED)
        terms = DelegatedOperation.from_dict(
            decode_wire_json(_decode(payload, _MAX_PAYLOAD_BYTES), require_canonical=True),
        )
    except WireJSONError:
        raise DelegationError(DelegationReason.MALFORMED) from None
    return key_id, terms, protected + b"." + payload, signature


def _check_message(cael_message: bytes, expected_sha256: str) -> None:
    if not isinstance(cael_message, bytes) or not 0 < len(cael_message) <= MAX_WIRE_BYTES:
        raise DelegationError(DelegationReason.MESSAGE_MISMATCH)
    try:
        cael_message.decode("utf-8")
    except UnicodeDecodeError:
        raise DelegationError(DelegationReason.MESSAGE_MISMATCH) from None
    if hashlib.sha256(cael_message).hexdigest() != expected_sha256:
        raise DelegationError(DelegationReason.MESSAGE_MISMATCH)


def _verification_key(key: bytes) -> MLDSA65PublicKey:
    if not isinstance(key, bytes) or len(key) != _PUBLIC_KEY_BYTES:
        raise _Unavailable(DelegationReason.TRUST_UNAVAILABLE)
    try:
        from cryptography.hazmat.primitives.asymmetric.mldsa import MLDSA65PublicKey
        return MLDSA65PublicKey.from_public_bytes(key)
    except Exception:
        raise _Unavailable(DelegationReason.BACKEND_UNAVAILABLE) from None


def _check_signature(key: MLDSA65PublicKey, data: bytes, signature: bytes) -> None:
    from cryptography.exceptions import InvalidSignature

    try:
        key.verify(signature, data)
    except InvalidSignature:
        raise DelegationError(DelegationReason.INVALID_SIGNATURE) from None
    except Exception:
        raise _Unavailable(DelegationReason.BACKEND_UNAVAILABLE) from None


def sign_delegated_operation(
    payload: Mapping[str, object],
    *,
    cael_message: bytes,
    key_id: str,
    signer: DelegationSigningKey,
    expected_public_key: bytes,
) -> bytes:
    """Sign closed terms and verify the provider output with the pinned public key."""
    if not _is_identifier(key_id):
        raise DelegationError(DelegationReason.MALFORMED)
    terms = DelegatedOperation.from_dict(payload)
    _check_message(cael_message, terms.lineage.message_sha256)
    header = canonical_json({"typ": _TYPE, "alg": _ALGORITHM, "kid": key_id})
    encoded_payload = canonical_json(terms.to_dict())
    data = _encode(header) + b"." + _encode(encoded_payload)
    if (
        len(encoded_payload) > _MAX_PAYLOAD_BYTES
        or len(data) + 1 + (_SIGNATURE_BYTES * 4 + 2) // 3 > _MAX_TOKEN_BYTES
    ):
        raise DelegationError(DelegationReason.MALFORMED)
    key = _verification_key(expected_public_key)
    try:
        signature = signer.sign(data)
    except Exception:
        raise DelegationError(DelegationReason.SIGNER_UNAVAILABLE) from None
    if not isinstance(signature, bytes) or len(signature) != _SIGNATURE_BYTES:
        raise DelegationError(DelegationReason.INVALID_SIGNATURE)
    _check_signature(key, data, signature)
    return data + b"." + _encode(signature)


def _epoch_seconds() -> int:
    return time.time_ns() // 1_000_000_000


def _match_caller(terms: DelegationIdentity, context: AuthenticatedDelegationContext) -> None:
    if not isinstance(context, AuthenticatedDelegationContext) or (
        terms.tenant_id, terms.workspace_id, terms.child_agent_id, terms.recipient_id, terms.audience,
    ) != (
        context.tenant_id, context.workspace_id, context.child_agent_id,
        context.recipient_id, context.audience,
    ) or not _is_identifier(context.workload_id):
        raise DelegationError(DelegationReason.CALLER_MISMATCH)


class DelegatedOperationVerifier:
    """Verify a request at the current trust observation without caching enrollment."""

    def __init__(
        self,
        resolver: DelegationEnrollmentResolver,
        *,
        max_enrollment_age_seconds: int = 30,
        clock: Callable[[], int] = _epoch_seconds,
    ) -> None:
        if (
            type(max_enrollment_age_seconds) is not int
            or not 1 <= max_enrollment_age_seconds <= _MAX_LIFETIME_SECONDS
        ):
            raise ValueError("Enrollment freshness must be between 1 and 300 seconds")
        self._resolver = resolver
        self._clock = clock
        self._max_age = max_enrollment_age_seconds

    def _now(self) -> int:
        try:
            now = self._clock()
        except Exception:
            raise _Unavailable(DelegationReason.CLOCK_UNAVAILABLE) from None
        if type(now) is not int or not 0 <= now <= MAX_SAFE_INTEGER:
            raise _Unavailable(DelegationReason.CLOCK_UNAVAILABLE)
        return now

    def _enrollment(self, binding: EnrollmentBinding) -> EnrolledDelegationKey:
        try:
            record = self._resolver(binding)
        except Exception:
            raise _Unavailable(DelegationReason.TRUST_UNAVAILABLE) from None
        if record is None:
            raise DelegationError(DelegationReason.ENROLLMENT_UNKNOWN)
        if not isinstance(record, EnrolledDelegationKey) or (
            not all(_is_uint(t) for t in (record.valid_from, record.valid_until, record.observed_at))
            or record.valid_from >= record.valid_until
            or not _is_identifier(record.revision)
            or type(record.revoked) is not bool
        ):
            raise _Unavailable(DelegationReason.TRUST_UNAVAILABLE)
        if record.binding != binding or record.algorithm != _ALGORITHM:
            raise DelegationError(DelegationReason.ENROLLMENT_MISMATCH)
        if record.revoked:
            raise DelegationError(DelegationReason.ENROLLMENT_REVOKED)
        return record

    def _verify(
        self, token: bytes, *, context: AuthenticatedDelegationContext, cael_message: bytes,
    ) -> VerifiedDelegatedOperation:
        key_id, terms, data, signature = _compact_parts(token)
        identity = terms.identity
        _match_caller(identity, context)
        _check_message(cael_message, terms.lineage.message_sha256)
        started_at = self._now()
        if not terms.issued_at <= started_at < terms.expires_at:
            raise DelegationError(DelegationReason.REQUEST_INACTIVE)

        binding = EnrollmentBinding(
            identity.tenant_id, identity.workspace_id, context.workload_id, identity.child_agent_id,
            identity.issuer_id, key_id,
        )
        record = self._enrollment(binding)
        _check_signature(_verification_key(record.public_key), data, signature)
        now = self._now()
        if now < started_at:
            raise _Unavailable(DelegationReason.CLOCK_UNAVAILABLE)
        if now >= terms.expires_at:
            raise DelegationError(DelegationReason.REQUEST_INACTIVE)
        if not record.valid_from <= terms.issued_at <= now < record.valid_until:
            raise DelegationError(DelegationReason.ENROLLMENT_INACTIVE)
        if not 0 <= now - record.observed_at <= self._max_age:
            raise _Unavailable(DelegationReason.ENROLLMENT_STALE)
        return VerifiedDelegatedOperation(
            terms=terms,
            key_id=key_id,
            enrollment_revision=record.revision,
            verified_at=now,
            request_sha256=hashlib.sha256(token).hexdigest(),
        )

    def verify(
        self, token: bytes, *, context: AuthenticatedDelegationContext, cael_message: bytes,
    ) -> DelegationVerification:
        """Return verified evidence, refusal, or unavailability. Use status explicitly."""
        try:
            verified = self._verify(token, context=context, cael_message=cael_message)
        except _Unavailable as exc:
            return DelegationVerification(DelegationStatus.UNAVAILABLE, exc.reason)
        except DelegationError as exc:
            return DelegationVerification(DelegationStatus.REFUSED, exc.reason)
        return DelegationVerification(DelegationStatus.VERIFIED, verified=verified)

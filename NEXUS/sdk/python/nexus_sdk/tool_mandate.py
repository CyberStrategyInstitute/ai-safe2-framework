"""
nexus_sdk/tool_mandate.py
Tool Mandate (`nexus-tool-mandate/0.1`): delegated spend authority for metered
tool calls on the agent-to-tool plane.

STATUS: Reference. Experimental contract. Not production assurance.

A tool mandate records what a human issuer approved for an agent that calls
metered tools through a tool broker: which tools or broker jobs, the price
class of each job, a cap per call and a total cap in integer micro-units of
one ISO 4217 currency, an optional call count, a validity window, and the
argument names that must never be sent. Its `sha256` binds every field, so a
reservation or evidence record that cites the digest cites exactly those terms.

What this module decides, deterministically and before any spend:

    evaluate_tool_call(mandate, ...)  -> MandateDecision with reason codes
    find_denied_arguments(args, ...)  -> forbidden argument names present
    content_intent_hash(tool, input)  -> sha256 of "<tool id>|<JCS(input)>"

What it does not decide: whether the issuer was entitled to approve, whether
the approval reference resolves to a real approval, or whether the tool did
what it claimed. Signing the mandate, and verifying the issuer, belong to the
deployment. A valid digest proves byte-level integrity of the terms only.

Grant grammar in `allowed_tools` (additive to exact endpoint identifiers):

    <endpoint id>                      exact match only
    <broker>:job:<job id>              that broker job at any price within caps
    <broker>:job:<job id>:<=<micros>   that broker job when the quoted unit
                                       price is at most <micros>

A call to a job that no grant covers, or above the job's price class, is
denied with SCOPE_OVERFLOW. Amounts are integers; there is no float path.

Canonicalization follows RFC 8785 (JCS) for the JSON subset used here:
objects, arrays, strings, booleans, null and integers within +/-(2**53 - 1).
Floats are rejected rather than serialized, so two implementations cannot
disagree about number formatting.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

__all__ = [
    "MANDATE_SCHEMA",
    "MandateDecision",
    "MandateValidationError",
    "ToolGrant",
    "ToolMandate",
    "canonical_json",
    "content_intent_hash",
    "evaluate_tool_call",
    "find_denied_arguments",
    "parse_tool_grant",
]

MANDATE_SCHEMA = "nexus-tool-mandate/0.1"
MAX_SAFE_INTEGER = 2**53 - 1
_MAX_DEPTH = 32
_MAX_NODES = 10_000

_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/+-]{0,255}$")
_ARG_NAME = re.compile(r"^[A-Za-z0-9_.$-]{1,128}$")
_CURRENCY = re.compile(r"^[A-Z]{3}$")
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_JOB_GRANT = re.compile(
    r"^(?P<broker>[A-Za-z0-9][A-Za-z0-9._-]{0,127}):job:"
    r"(?P<job>[A-Za-z0-9][A-Za-z0-9._-]{0,127})"
    r"(?::<=(?P<price>0|[1-9][0-9]{0,15}))?$"
)
_ALLOWED_FIELDS = frozenset({
    "schema", "mandate_id", "issuer_id", "approval_ref", "currency",
    "per_call_cap_micros", "total_cap_micros", "calls_max", "valid_from",
    "valid_until", "allowed_tools", "denied_args", "sha256",
})
_REQUIRED_FIELDS = frozenset({
    "schema", "mandate_id", "issuer_id", "currency", "per_call_cap_micros",
    "total_cap_micros", "valid_from", "valid_until", "allowed_tools", "sha256",
})


class MandateValidationError(ValueError):
    """A mandate, grant or canonical-JSON input is malformed. Callers fail closed."""


# ── RFC 8785 canonical JSON (integer-only subset) ─────────────────────────────

def _check_canonical(value: Any, depth: int, budget: list[int]) -> None:
    budget[0] += 1
    if budget[0] > _MAX_NODES or depth > _MAX_DEPTH:
        raise MandateValidationError("value is too large or too deep to canonicalize")
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise MandateValidationError("integer exceeds the I-JSON safe range")
        return
    if isinstance(value, float):
        raise MandateValidationError("floats are not canonicalized; use integer units")
    if isinstance(value, str):
        _check_string(value)
        return
    if isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise MandateValidationError("object keys must be strings")
            _check_string(key)
            _check_canonical(item, depth + 1, budget)
        return
    if isinstance(value, (list, tuple)):
        for item in value:
            _check_canonical(item, depth + 1, budget)
        return
    raise MandateValidationError(f"type {type(value).__name__} is not JSON")


def _check_string(value: str) -> None:
    # A lone surrogate has no UTF-8 encoding; RFC 8785 cannot represent it.
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise MandateValidationError("string contains a lone surrogate")


def _serialize(value: Any) -> str:
    if value is None:
        return "null"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, str):
        # json.dumps with ensure_ascii=False matches ECMAScript JSON.stringify for
        # strings: \" \\ \b \f \n \r \t short forms, other controls as \u00xx.
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, Mapping):
        # RFC 8785 3.2.3: sort member names by their UTF-16 code units.
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        return "{" + ",".join(f"{_serialize(k)}:{_serialize(value[k])}" for k in keys) + "}"
    return "[" + ",".join(_serialize(item) for item in value) + "]"


def canonical_json(value: Any) -> bytes:
    """Return RFC 8785 canonical UTF-8 bytes for an integer-only JSON value."""
    _check_canonical(value, 0, [0])
    return _serialize(value).encode("utf-8")


def content_intent_hash(tool_id: str, tool_input: Any) -> str:
    """SHA-256 hex of `tool_id + "|" + JCS(tool_input)`.

    Two calls with the same tool and the same logical input share one content
    intent, regardless of key order or whitespace. A ledger can use it to
    detect that an answer was already paid for.
    """
    if not isinstance(tool_id, str) or not _ID.match(tool_id):
        raise MandateValidationError("tool_id is missing or malformed")
    return hashlib.sha256(tool_id.encode("utf-8") + b"|" + canonical_json(tool_input)).hexdigest()


# ── Grants ────────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class ToolGrant:
    """One parsed entry of `allowed_tools`."""

    raw: str
    endpoint_id: Optional[str] = None
    broker: Optional[str] = None
    job_id: Optional[str] = None
    max_unit_price_micros: Optional[int] = None

    @property
    def is_job_grant(self) -> bool:
        return self.job_id is not None

    @property
    def job_tool_id(self) -> Optional[str]:
        return f"{self.broker}:job:{self.job_id}" if self.is_job_grant else None


def parse_tool_grant(raw: str) -> ToolGrant:
    """Parse one grant. Anything that is not a well-formed grant is rejected."""
    if not isinstance(raw, str) or not raw or raw != raw.strip():
        raise MandateValidationError("grant must be a non-empty string without padding")
    if ":job:" in raw:
        match = _JOB_GRANT.match(raw)
        if match is None:
            raise MandateValidationError(f"malformed job grant: {raw!r}")
        price = match.group("price")
        return ToolGrant(
            raw=raw,
            broker=match.group("broker"),
            job_id=match.group("job"),
            max_unit_price_micros=int(price) if price is not None else None,
        )
    if "<=" in raw or "*" in raw or not _ID.match(raw):
        raise MandateValidationError(f"malformed endpoint grant: {raw!r}")
    return ToolGrant(raw=raw, endpoint_id=raw)


# ── Argument deny-list ────────────────────────────────────────────────────────

def find_denied_arguments(arguments: Any, denied_names: Sequence[str]) -> list[str]:
    """Return the denied argument names present anywhere in `arguments`.

    Presence is enough: a forbidden key with a null, false or empty value is
    still reported, because a provider may treat presence as opt-in. Names are
    compared case-insensitively. Nested objects and arrays are searched, within
    fixed depth and size bounds; exceeding them raises MandateValidationError so
    callers deny rather than skip.
    """
    wanted = {name.casefold(): name for name in denied_names}
    if not wanted:
        return []
    found: set[str] = set()
    visited = 0
    stack: list[tuple[Any, int]] = [(arguments, 0)]
    while stack:
        node, depth = stack.pop()
        visited += 1
        if visited > _MAX_NODES or depth > _MAX_DEPTH:
            raise MandateValidationError("arguments are too large or too deep to inspect")
        if isinstance(node, Mapping):
            for key, value in node.items():
                folded = str(key).casefold()
                if folded in wanted:
                    found.add(wanted[folded])
                stack.append((value, depth + 1))
        elif isinstance(node, (list, tuple)):
            stack.extend((item, depth + 1) for item in node)
    return sorted(found)


# ── Mandate ───────────────────────────────────────────────────────────────────

def _parse_time(value: Any, name: str) -> datetime:
    if not isinstance(value, str):
        raise MandateValidationError(f"{name} must be an RFC 3339 string")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise MandateValidationError(f"{name} is not an RFC 3339 timestamp") from exc
    if parsed.tzinfo is None:
        raise MandateValidationError(f"{name} must carry a UTC offset")
    return parsed


def _micros(values: Mapping[str, Any], name: str) -> int:
    value = values.get(name)
    if isinstance(value, bool) or not isinstance(value, int) or not 0 <= value <= MAX_SAFE_INTEGER:
        raise MandateValidationError(f"{name} must be a non-negative integer of micro-units")
    return value


@dataclass(frozen=True)
class ToolMandate:
    """Validated `nexus-tool-mandate/0.1` object. Build it with `from_dict` or `issue`."""

    mandate_id: str
    issuer_id: str
    currency: str
    per_call_cap_micros: int
    total_cap_micros: int
    valid_from: str
    valid_until: str
    allowed_tools: tuple[str, ...]
    sha256: str
    approval_ref: Optional[str] = None
    calls_max: Optional[int] = None
    denied_args: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def grants(self) -> tuple[ToolGrant, ...]:
        return tuple(parse_tool_grant(raw) for raw in self.allowed_tools)

    def body(self) -> dict:
        """The signed-over content: every field except `sha256`."""
        values: dict[str, Any] = {
            "schema": MANDATE_SCHEMA,
            "mandate_id": self.mandate_id,
            "issuer_id": self.issuer_id,
            "currency": self.currency,
            "per_call_cap_micros": self.per_call_cap_micros,
            "total_cap_micros": self.total_cap_micros,
            "valid_from": self.valid_from,
            "valid_until": self.valid_until,
            "allowed_tools": list(self.allowed_tools),
        }
        if self.approval_ref is not None:
            values["approval_ref"] = self.approval_ref
        if self.calls_max is not None:
            values["calls_max"] = self.calls_max
        if self.denied_args:
            values["denied_args"] = {tool: list(names) for tool, names in self.denied_args.items()}
        return values

    def to_dict(self) -> dict:
        return {**self.body(), "sha256": self.sha256}

    @staticmethod
    def digest(body: Mapping[str, Any]) -> str:
        return hashlib.sha256(canonical_json(dict(body))).hexdigest()

    @classmethod
    def issue(cls, **terms: Any) -> "ToolMandate":
        """Validate terms and compute the digest. Signing remains the issuer's job."""
        body = {"schema": MANDATE_SCHEMA, **terms}
        body.pop("sha256", None)
        return cls.from_dict({**body, "sha256": cls.digest(cls._validated_body(body))})

    @classmethod
    def from_dict(cls, values: Mapping[str, Any]) -> "ToolMandate":
        """Strictly validate a mandate document, including its digest."""
        if not isinstance(values, Mapping):
            raise MandateValidationError("mandate must be a JSON object")
        sha = values.get("sha256")
        if not isinstance(sha, str) or not _SHA256.match(sha):
            raise MandateValidationError("sha256 must be 64 lower-case hex characters")
        body = {key: value for key, value in values.items() if key != "sha256"}
        cls._validated_body(body)
        if cls.digest(body) != sha:
            raise MandateValidationError("sha256 does not match the mandate terms")
        return cls(
            mandate_id=body["mandate_id"],
            issuer_id=body["issuer_id"],
            currency=body["currency"],
            per_call_cap_micros=body["per_call_cap_micros"],
            total_cap_micros=body["total_cap_micros"],
            valid_from=body["valid_from"],
            valid_until=body["valid_until"],
            allowed_tools=tuple(body["allowed_tools"]),
            sha256=sha,
            approval_ref=body.get("approval_ref"),
            calls_max=body.get("calls_max"),
            denied_args={tool: tuple(names) for tool, names in (body.get("denied_args") or {}).items()},
        )

    @staticmethod
    def _validated_body(body: Mapping[str, Any]) -> Mapping[str, Any]:
        unknown = set(body) - _ALLOWED_FIELDS
        if unknown:
            raise MandateValidationError(f"unknown mandate fields: {sorted(unknown)}")
        missing = (_REQUIRED_FIELDS - {"sha256"}) - set(body)
        if missing:
            raise MandateValidationError(f"missing mandate fields: {sorted(missing)}")
        if body["schema"] != MANDATE_SCHEMA:
            raise MandateValidationError(f"schema must be {MANDATE_SCHEMA}")
        for name in ("mandate_id", "issuer_id"):
            if not isinstance(body[name], str) or not _ID.match(body[name]):
                raise MandateValidationError(f"{name} is missing or malformed")
        ref = body.get("approval_ref")
        if ref is not None and (not isinstance(ref, str) or not 1 <= len(ref) <= 512):
            raise MandateValidationError("approval_ref must be a string of 1-512 characters")
        if not isinstance(body["currency"], str) or not _CURRENCY.match(body["currency"]):
            raise MandateValidationError("currency must be an ISO 4217 alphabetic code")
        per_call = _micros(body, "per_call_cap_micros")
        total = _micros(body, "total_cap_micros")
        if per_call > total:
            raise MandateValidationError("per_call_cap_micros cannot exceed total_cap_micros")
        calls = body.get("calls_max")
        if calls is not None and (isinstance(calls, bool) or not isinstance(calls, int) or calls < 1):
            raise MandateValidationError("calls_max must be a positive integer")
        if _parse_time(body["valid_until"], "valid_until") <= _parse_time(body["valid_from"], "valid_from"):
            raise MandateValidationError("valid_until must be later than valid_from")
        tools = body["allowed_tools"]
        if (not isinstance(tools, (list, tuple)) or not tools
                or len(set(tools)) != len(tools) or len(tools) > 256):
            raise MandateValidationError("allowed_tools must be 1-256 unique grants")
        for raw in tools:
            parse_tool_grant(raw)
        denied = body.get("denied_args")
        if denied is not None:
            if not isinstance(denied, Mapping) or len(denied) > 256:
                raise MandateValidationError("denied_args must map tool ids to argument names")
            for tool, names in denied.items():
                if tool != "*" and (not isinstance(tool, str) or not _ID.match(tool)):
                    raise MandateValidationError(f"denied_args key is malformed: {tool!r}")
                if (not isinstance(names, (list, tuple)) or not names or len(set(names)) != len(names)
                        or not all(isinstance(n, str) and _ARG_NAME.match(n) for n in names)):
                    raise MandateValidationError(f"denied_args[{tool!r}] must be unique argument names")
        canonical_json(dict(body))
        return body

    def denied_arguments_for(self, tool_id: str) -> tuple[str, ...]:
        names = list(self.denied_args.get("*", ())) + list(self.denied_args.get(tool_id, ()))
        return tuple(dict.fromkeys(names))


# ── Evaluation ────────────────────────────────────────────────────────────────

@dataclass(frozen=True)
class MandateDecision:
    """Deterministic pre-spend decision. `reason_codes` is empty only when allowed."""

    allowed: bool
    reason_codes: tuple[str, ...]
    mandate_id: str
    mandate_sha256: str
    tool_id: str
    matched_grant: Optional[str] = None
    denied_arguments: tuple[str, ...] = ()
    content_intent_hash: Optional[str] = None

    def to_dict(self) -> dict:
        return {
            "allowed": self.allowed,
            "reason_codes": list(self.reason_codes),
            "mandate_id": self.mandate_id,
            "mandate_sha256": self.mandate_sha256,
            "tool_id": self.tool_id,
            "matched_grant": self.matched_grant,
            "denied_arguments": list(self.denied_arguments),
            "content_intent_hash": self.content_intent_hash,
        }


def _match_grant(mandate: ToolMandate, tool_id: str,
                 price_micros: Optional[int]) -> tuple[Optional[str], list[str]]:
    job = _JOB_GRANT.match(tool_id)
    if job is not None and job.group("price") is not None:
        return None, ["TOOL_ID_INVALID"]
    price_class_exceeded = False
    price_unknown = False
    for grant in mandate.grants:
        if grant.is_job_grant:
            if job is None or grant.job_tool_id != tool_id:
                continue
            if grant.max_unit_price_micros is None:
                return grant.raw, []
            if price_micros is None:
                price_unknown = True
                continue
            if price_micros <= grant.max_unit_price_micros:
                return grant.raw, []
            price_class_exceeded = True
        elif grant.endpoint_id == tool_id:
            return grant.raw, []
    if price_unknown:
        return None, ["PRICE_UNKNOWN"]
    if price_class_exceeded:
        return None, ["SCOPE_OVERFLOW", "PRICE_CLASS_EXCEEDED"]
    return None, ["SCOPE_OVERFLOW", "TOOL_NOT_IN_MANDATE"]


def evaluate_tool_call(
    mandate: ToolMandate,
    *,
    tool_id: str,
    arguments: Any,
    price_micros: Optional[int],
    currency: str,
    now: Optional[datetime] = None,
    spent_micros: int = 0,
    calls_used: int = 0,
) -> MandateDecision:
    """Decide one metered tool call against a mandate before anything is reserved.

    `spent_micros` and `calls_used` must come from the authoritative ledger
    (reserved plus settled), never from the agent. Every failing condition is
    reported, so a denial explains itself completely.
    """
    codes: list[str] = []
    evaluated_at = now or datetime.now(timezone.utc)
    if evaluated_at.tzinfo is None:
        codes.append("CLOCK_INVALID")
    else:
        if evaluated_at < _parse_time(mandate.valid_from, "valid_from"):
            codes.append("MANDATE_NOT_YET_VALID")
        if evaluated_at >= _parse_time(mandate.valid_until, "valid_until"):
            codes.append("MANDATE_EXPIRED")
    if not isinstance(tool_id, str) or not _ID.match(tool_id):
        tool_id = str(tool_id)
        codes.append("TOOL_ID_INVALID")
        matched = None
    else:
        matched, grant_codes = _match_grant(mandate, tool_id, price_micros)
        codes.extend(grant_codes)
    denied: list[str] = []
    intent: Optional[str] = None
    if not isinstance(arguments, Mapping):
        codes.append("ARGUMENTS_INVALID")
    else:
        try:
            denied = find_denied_arguments(arguments, mandate.denied_arguments_for(tool_id))
            if "TOOL_ID_INVALID" not in codes:
                intent = content_intent_hash(tool_id, arguments)
        except MandateValidationError:
            codes.append("ARGUMENTS_INVALID")
        if denied:
            codes.append("ARG_FORBIDDEN")
    if currency != mandate.currency:
        codes.append("CURRENCY_MISMATCH")
    if price_micros is None or isinstance(price_micros, bool) or not isinstance(price_micros, int) \
            or price_micros < 0:
        if "PRICE_UNKNOWN" not in codes:
            codes.append("PRICE_UNKNOWN")
    else:
        if price_micros > mandate.per_call_cap_micros:
            codes.append("PER_CALL_CAP_EXCEEDED")
        if spent_micros < 0 or spent_micros + price_micros > mandate.total_cap_micros:
            codes.append("TOTAL_CAP_EXCEEDED")
    if mandate.calls_max is not None and (calls_used < 0 or calls_used >= mandate.calls_max):
        codes.append("CALLS_EXHAUSTED")
    return MandateDecision(
        allowed=not codes,
        reason_codes=tuple(dict.fromkeys(codes)),
        mandate_id=mandate.mandate_id,
        mandate_sha256=mandate.sha256,
        tool_id=tool_id,
        matched_grant=matched,
        denied_arguments=tuple(denied),
        content_intent_hash=intent,
    )

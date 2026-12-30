"""Bounded UTF-8 JSON and RFC 8785 encoding for the integer-only subset."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

MAX_SAFE_INTEGER = 2**53 - 1
MAX_JSON_DEPTH = 32
MAX_JSON_NODES = 10_000
MAX_WIRE_BYTES = 65_536


class WireJSONError(ValueError):
    """The input cannot be processed under the selected JSON profile."""


def _check_string(value: str) -> None:
    if any(0xD800 <= ord(char) <= 0xDFFF for char in value):
        raise WireJSONError("string contains a lone surrogate")


def _check_value(value: Any, depth: int, budget: list[int]) -> None:
    budget[0] += 1
    if budget[0] > MAX_JSON_NODES or depth > MAX_JSON_DEPTH:
        raise WireJSONError("value is too large or too deep to canonicalize")
    if value is None or isinstance(value, bool):
        return
    if isinstance(value, int):
        if abs(value) > MAX_SAFE_INTEGER:
            raise WireJSONError("integer exceeds the I-JSON safe range")
    elif isinstance(value, float):
        raise WireJSONError("floats are not canonicalized; use integer units")
    elif isinstance(value, str):
        _check_string(value)
    elif isinstance(value, Mapping):
        for key, item in value.items():
            if not isinstance(key, str):
                raise WireJSONError("object keys must be strings")
            _check_string(key)
            _check_value(item, depth + 1, budget)
    elif isinstance(value, (list, tuple)):
        for item in value:
            _check_value(item, depth + 1, budget)
    else:
        raise WireJSONError(f"type {type(value).__name__} is not JSON")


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
        return json.dumps(value, ensure_ascii=False)
    if isinstance(value, Mapping):
        # RFC 8785 orders member names by UTF-16 code units.
        keys = sorted(value, key=lambda key: key.encode("utf-16-be"))
        return "{" + ",".join(f"{_serialize(k)}:{_serialize(value[k])}" for k in keys) + "}"
    return "[" + ",".join(_serialize(item) for item in value) + "]"


def canonical_json(value: Any) -> bytes:
    """Encode a JSON-compatible value using the integer-only JCS subset."""
    _check_value(value, 0, [0])
    return _serialize(value).encode("utf-8")


def _unique_members(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise WireJSONError("duplicate object member")
        result[key] = value
    return result


def _wire_integer(token: str) -> int:
    # Bound conversion before calling int, including on runtimes with a higher limit.
    if len(token.removeprefix("-")) > 16:
        raise WireJSONError("integer exceeds the I-JSON safe range")
    value = int(token)
    if abs(value) > MAX_SAFE_INTEGER:
        raise WireJSONError("integer exceeds the I-JSON safe range")
    return value


def _reject_noninteger(_token: str) -> None:
    raise WireJSONError("non-integer number is outside the wire profile")


def decode_wire_json(data: bytes, *, require_canonical: bool = False) -> Any:
    """Decode at most 64 KiB of UTF-8 JSON, rejecting duplicate members.

    With require_canonical, accept only the exact bytes canonical_json emits.
    The governing schema defines the permitted fields and their meanings.
    """
    if not isinstance(data, bytes) or not 0 < len(data) <= MAX_WIRE_BYTES:
        raise WireJSONError("wire input must be non-empty UTF-8 bytes within 64 KiB")
    try:
        value = json.loads(
            data.decode("utf-8"),
            object_pairs_hook=_unique_members,
            parse_int=_wire_integer,
            parse_float=_reject_noninteger,
            parse_constant=_reject_noninteger,
        )
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise WireJSONError("wire input is malformed UTF-8 JSON or too deeply nested") from None
    _check_value(value, 0, [0])
    if require_canonical and _serialize(value).encode("utf-8") != data:
        raise WireJSONError("wire input is not canonical")
    return value

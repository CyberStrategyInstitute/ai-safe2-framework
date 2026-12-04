"""Strict decoding shared by manifest configuration, artifacts, and responses."""

from __future__ import annotations

import json
import math
from typing import Any


class DuplicateJSONKeyError(ValueError):
    """Raised when any JSON object repeats a key."""


class NonFiniteNumberError(ValueError):
    """Raised for non-finite constants and overflowing floats."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for name, value in pairs:
        if name in fields:
            raise DuplicateJSONKeyError("duplicate JSON key")
        fields[name] = value
    return fields


def finite_float(token: str) -> float:
    number = float(token)
    if not math.isfinite(number):
        raise NonFiniteNumberError("non-finite number")
    return number


def strict_json_loads(value: str | bytes) -> Any:
    """Decode UTF-8 JSON without duplicate keys or non-finite numbers."""
    text = value.decode("utf-8") if isinstance(value, bytes) else value
    return json.loads(text, object_pairs_hook=_unique_object, parse_constant=finite_float, parse_float=finite_float)

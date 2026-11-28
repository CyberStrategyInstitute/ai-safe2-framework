"""Reviewable flag heuristics for `safe2 assess --manifest`, loaded from packaged data."""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from functools import lru_cache
from importlib.resources import files
from typing import Any

from jsonschema import Draft202012Validator
from jsonschema.exceptions import SchemaError
from referencing import Registry
from referencing.exceptions import Unresolvable

HEURISTICS_FILE = "manifest-heuristics-v1.json"
HEURISTICS_SCHEMA = "safe2.manifest-heuristics.v1"
_SCHEMA_FILE = "manifest-heuristics-v1.schema.json"
CATEGORIES = ("spawn", "memory", "send", "money", "write", "exec", "delete")
_CAMEL_BOUNDARY = re.compile(r"(?<=[a-z0-9])(?=[A-Z])")
_NON_ALNUM = re.compile(r"[^A-Za-z0-9]+")


class HeuristicsError(ValueError):
    """Raised when the packaged heuristics are missing or structurally invalid."""


@dataclass(frozen=True)
class Heuristics:
    """Parsed heuristics plus the digest of the exact bytes they came from."""

    digest: str
    data: dict[str, Any]
    exact: dict[str, frozenset[str]]
    tokens: dict[str, frozenset[str]]
    approval_categories: dict[str, str]
    secret_assignment: re.Pattern[str]
    secret_private_key: re.Pattern[str]

    def categorize(self, tool_name: str) -> frozenset[str]:
        """Return the categories a tool name falls into (exact name or any token)."""
        found = {name for name, names in self.exact.items() if tool_name in names}
        name_tokens = tool_tokens(tool_name)
        found.update(name for name, tokens in self.tokens.items() if name_tokens & tokens)
        return frozenset(found)


def tool_tokens(name: str) -> frozenset[str]:
    """Split a tool name into lowercase tokens on punctuation and camelCase boundaries."""
    pieces = _NON_ALNUM.split(_CAMEL_BOUNDARY.sub("_", name))
    return frozenset(piece.lower() for piece in pieces if piece)


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise HeuristicsError("heuristics contain a duplicate JSON key")
        result[key] = value
    return result


@lru_cache(maxsize=1)
def _schema_validator() -> Draft202012Validator:
    try:
        raw = files("safe2.data").joinpath(_SCHEMA_FILE).read_text(encoding="utf-8")
        schema = json.loads(raw, object_pairs_hook=_unique_object)
        Draft202012Validator.check_schema(schema)
    except (OSError, ValueError, SchemaError, RecursionError) as exc:
        raise HeuristicsError("packaged heuristics schema is unreadable or invalid") from exc
    if (
        not isinstance(schema, dict)
        or schema.get("type") != "object"
        or schema.get("additionalProperties") is not False
    ):
        raise HeuristicsError("packaged heuristics schema must define a closed object")
    return Draft202012Validator(schema, registry=Registry())


def parse_heuristics(raw: bytes) -> Heuristics:
    """Validate the heuristics structure; fail closed on anything unexpected."""
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    except HeuristicsError:
        raise
    except (ValueError, RecursionError) as exc:
        raise HeuristicsError("heuristics are not valid UTF-8 JSON") from exc

    try:
        error = next(_schema_validator().iter_errors(data), None)
    except (Unresolvable, RecursionError) as exc:
        raise HeuristicsError("packaged heuristics schema could not be resolved") from exc
    if error is not None:
        # With a closed schema the path contains only declared keys and array indices.
        # The validator's message can include arbitrary keys or values from the rejected data.
        path = list(error.absolute_path)
        label = ".".join(map(str, path)) or "root"
        if path == ["schema_version"]:
            raise HeuristicsError(f"heuristics schema_version must be {HEURISTICS_SCHEMA}")
        if error.validator == "required" and len(path) == 2 and path[0] == "tool_categories":
            raise HeuristicsError(f"{label} must define both exact and tokens")
        raise HeuristicsError(f"invalid heuristics at {label} ({error.validator})")

    categories = data["tool_categories"]
    patterns = data["secret_patterns"]
    try:
        assignment = re.compile(patterns["assignment"])
        private_key = re.compile(patterns["private_key_header"])
    except (re.error, OverflowError, RecursionError) as exc:
        raise HeuristicsError("secret_patterns are not valid regular expressions") from exc
    if assignment.groups < 1:
        raise HeuristicsError("secret_patterns.assignment must capture the assigned value")
    return Heuristics(
        digest=hashlib.sha256(raw).hexdigest(),
        data=data,
        exact={name: frozenset(categories[name]["exact"]) for name in CATEGORIES},
        tokens={name: frozenset(categories[name]["tokens"]) for name in CATEGORIES},
        approval_categories=dict(data["approval_point_categories"]),
        secret_assignment=assignment,
        secret_private_key=private_key,
    )


@lru_cache(maxsize=1)
def load_heuristics() -> Heuristics:
    """Load the packaged heuristics once per process."""
    try:
        raw = files("safe2.data").joinpath(HEURISTICS_FILE).read_bytes()
    except OSError as exc:
        raise HeuristicsError("packaged heuristics are not readable") from exc
    return parse_heuristics(raw)

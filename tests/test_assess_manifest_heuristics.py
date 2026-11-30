"""The flag heuristics live in a data file so a reviewer can read and sign them."""

from __future__ import annotations

import json
from collections.abc import Iterator
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest

from safe2.manifest import heuristics as heuristics_module
from safe2.manifest.collect import count_secret_findings
from safe2.manifest.heuristics import (
    CATEGORIES,
    HeuristicsError,
    load_heuristics,
    parse_heuristics,
    tool_tokens,
)

CASES = {
    "Task": {"spawn"},
    "Agent": {"spawn"},
    "mcp__orchestrator__spawn_worker": {"spawn"},
    "mcp__todo__create_task": set(),  # `task` is an exact name only, never a token
    "mcp__gmail__send_email": {"send"},
    "HTTPSend": {"send"},
    "SMTPMailer": {"send"},
    "mcp__slack__postMessage": {"send"},
    "mcp__slack__read_channel": {"send"},  # conservative: a messaging server is treated as a sender
    "mcp__postgres__query": set(),  # `postgres` is not the token `post`
    "mcp__stripe__create_charge": {"money"},
    "mcp__bank__transfer_funds": {"money"},
    "mcp__memory__store": {"memory"},
    "mcp__mem0__add": {"memory"},
    "Bash": {"exec"},
    "Edit": {"write"},
    "Write": {"write"},
    "mcp__files__delete_file": {"delete"},
    "WebFetch": set(),
    "URLFetch": set(),
    "SQLExec": set(),
    "APICall": set(),
    "Read": set(),
    "Grep": set(),
}


def _packaged_document() -> dict[str, Any]:
    return json.loads(files("safe2.data").joinpath("manifest-heuristics-v1.json").read_bytes())


def _object_fields(
    document: dict[str, Any], parent: tuple[str, ...] = ()
) -> Iterator[tuple[tuple[str, ...], object]]:
    for key, value in document.items():
        path = (*parent, key)
        yield path, value
        if isinstance(value, dict):
            yield from _object_fields(value, path)


FIELDS = dict(_object_fields(_packaged_document()))
OBJECT_PATHS = [(), *(path for path, value in FIELDS.items() if isinstance(value, dict))]
ARRAY_PATHS = [path for path, value in FIELDS.items() if isinstance(value, list)]


def _at(document: dict[str, Any], path: tuple[str, ...]) -> Any:
    for key in path:
        document = document[key]
    return document


def _path_id(path: tuple[str, ...]) -> str:
    return ".".join(path) or "root"


@pytest.mark.parametrize(("tool", "expected"), sorted(CASES.items()))
def test_tool_name_categories(tool: str, expected: set[str]) -> None:
    assert set(load_heuristics().categorize(tool)) == expected


def test_tokenization_splits_punctuation_and_camel_case() -> None:
    assert tool_tokens("mcp__slack__postMessage") == {"mcp", "slack", "post", "message"}
    assert tool_tokens("send-email.v2") == {"send", "email", "v2"}
    assert tool_tokens("WebFetch") == {"web", "fetch"}
    assert tool_tokens("HTTP2Send") == {"http2", "send"}
    assert tool_tokens("HTTP") == {"http"}


@pytest.mark.parametrize(
    ("tool", "expected"),
    [
        ("HTTPSend", {"http", "send"}),
        ("SMTPMailer", {"smtp", "mailer"}),
        ("URLFetch", {"url", "fetch"}),
        ("SQLExec", {"sql", "exec"}),
        ("APICall", {"api", "call"}),
    ],
)
def test_tokenization_splits_acronym_prefix(tool: str, expected: set[str]) -> None:
    assert tool_tokens(tool) == expected


def test_packaged_heuristics_define_every_category_and_every_undetectable_flag() -> None:
    heuristics = load_heuristics()
    assert heuristics.data["status"] == "draft-unreviewed"
    assert set(heuristics.data["tool_categories"]) == set(CATEGORIES)
    assert set(heuristics.data["cannot_detect"]) == {
        "mandate_configured",
        "memory_provenance",
        "budget_ceiling_configured",
    }
    assert set(heuristics.approval_categories) <= {
        "before_write", "before_exec", "before_send", "before_payment", "before_delete",
    }
    assert len(heuristics.digest) == 64


def test_heuristics_fail_closed_when_structurally_invalid() -> None:
    raw = files("safe2.data").joinpath("manifest-heuristics-v1.json").read_bytes()
    document = json.loads(raw)
    parse_heuristics(raw)
    broken = json.loads(raw)
    del broken["tool_categories"]["money"]
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(broken).encode())
    wrong_version = dict(document, schema_version="safe2.manifest-heuristics.v0")
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(wrong_version).encode())
    with pytest.raises(HeuristicsError):
        parse_heuristics(b"not json")
    bad_pattern = json.loads(raw)
    bad_pattern["secret_patterns"]["assignment"] = "(unclosed"
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(bad_pattern).encode())


@pytest.mark.parametrize("missing", ["exact", "tokens"])
def test_a_category_missing_exact_or_tokens_names_the_category_and_key(missing: str) -> None:
    raw = files("safe2.data").joinpath("manifest-heuristics-v1.json").read_bytes()
    broken = json.loads(raw)
    del broken["tool_categories"]["send"][missing]
    with pytest.raises(HeuristicsError, match=r"tool_categories\.send must define both exact and tokens"):
        parse_heuristics(json.dumps(broken).encode())


def test_a_category_that_is_not_an_object_fails_closed_without_crashing() -> None:
    raw = files("safe2.data").joinpath("manifest-heuristics-v1.json").read_bytes()
    broken = json.loads(raw)
    broken["tool_categories"]["send"] = ["exact"]
    with pytest.raises(HeuristicsError, match=r"tool_categories\.send"):
        parse_heuristics(json.dumps(broken).encode())


@pytest.mark.parametrize("path", FIELDS, ids=_path_id)
@pytest.mark.parametrize("damage", ["missing", "wrong-type"])
def test_every_packaged_field_is_required_and_typed(path: tuple[str, ...], damage: str) -> None:
    document = _packaged_document()
    parent = _at(document, path[:-1])
    if damage == "missing":
        del parent[path[-1]]
    else:
        parent[path[-1]] = False
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(document).encode())


@pytest.mark.parametrize("path", ARRAY_PATHS, ids=_path_id)
def test_every_packaged_array_rejects_wrong_item_types(path: tuple[str, ...]) -> None:
    document = _packaged_document()
    _at(document, path).append({})
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(document).encode())


@pytest.mark.parametrize("path", OBJECT_PATHS, ids=_path_id)
def test_every_packaged_object_rejects_unknown_fields(path: tuple[str, ...]) -> None:
    document = _packaged_document()
    _at(document, path)["unknown_field"] = "not in the contract"
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(document).encode())


@pytest.mark.parametrize("raw", [b"", b'{"tool_categories":{"send":'])
def test_heuristics_reject_malformed_json(raw: bytes) -> None:
    with pytest.raises(HeuristicsError):
        parse_heuristics(raw)


def test_heuristics_reject_duplicate_keys() -> None:
    document = json.dumps(_packaged_document())
    broken = document.replace('"permission_mode_order":', '"permission_mode_order": null, "permission_mode_order":', 1)
    with pytest.raises(HeuristicsError):
        parse_heuristics(broken.encode())


@pytest.mark.parametrize("field", ["placeholder_prefixes", "placeholder_words"])
def test_placeholder_strings_cannot_be_empty(field: str) -> None:
    document = _packaged_document()
    document["secret_patterns"][field].append("")
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(document).encode())


def test_secret_assignment_pattern_requires_the_consumed_capture_group() -> None:
    document = _packaged_document()
    document["secret_patterns"]["assignment"] = "no_capture_group"
    with pytest.raises(HeuristicsError):
        parse_heuristics(json.dumps(document).encode())


def test_secret_assignment_match_requires_a_captured_value() -> None:
    document = _packaged_document()
    document["secret_patterns"]["assignment"] = "(present)?missing_group"
    heuristics = parse_heuristics(json.dumps(document).encode())
    with pytest.raises(HeuristicsError):
        count_secret_findings("missing_group", markdown=False, heuristics=heuristics)


def test_validation_error_reports_the_path_without_reflecting_the_bad_value() -> None:
    document = _packaged_document()
    document["unattended"]["ci_markers"]["claude-code"] = [
        {"\n::error::unexpected": "unexpected-value"},
    ]
    with pytest.raises(HeuristicsError, match=r"unattended\.ci_markers\.claude-code\.0") as error:
        parse_heuristics(json.dumps(document).encode())
    assert "unexpected" not in str(error.value)


@pytest.mark.parametrize("damage", ["open-root", "duplicate-key", "non-finite", "bad-reference", "external-reference"])
def test_damaged_packaged_schema_fails_closed_offline(
    damage: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    filename = "manifest-heuristics-v1.schema.json"
    schema = files("safe2.data").joinpath(filename).read_text(encoding="utf-8")
    if damage == "open-root":
        schema = "{}"
    elif damage == "duplicate-key":
        schema = schema.replace('"type": "object"', '"type": "array", "type": "object"', 1)
    elif damage == "non-finite":
        schema = schema.replace("{", '{"unusedKeyword": Infinity, ', 1)
    elif damage == "bad-reference":
        schema = schema.replace('"#/$defs/nonempty_string"', '"#/$defs/missing"', 1)
    else:
        schema = schema.replace('"#/$defs/nonempty_string"', '"https://example.invalid/schema"', 1)

    def deny_network(*_args: object, **_kwargs: object) -> None:
        pytest.fail("heuristics schema validation attempted to retrieve a remote reference")

    document = _packaged_document()
    (tmp_path / filename).write_text(schema, encoding="utf-8")
    monkeypatch.setattr(heuristics_module, "files", lambda _package: tmp_path)
    monkeypatch.setattr("jsonschema.validators.urlopen", deny_network, raising=False)
    heuristics_module._schema_validator.cache_clear()
    try:
        with pytest.raises(HeuristicsError, match="packaged heuristics schema"):
            parse_heuristics(json.dumps(document).encode())
    finally:
        heuristics_module._schema_validator.cache_clear()

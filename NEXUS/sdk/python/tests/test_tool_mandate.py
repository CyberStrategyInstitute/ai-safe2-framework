"""Tool Mandate (nexus-tool-mandate/0.1): canonical JSON, grants, deny-list and caps.

Every mandate, tool id and argument here is synthetic.
"""

import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from nexus_sdk.tool_mandate import (
    MANDATE_SCHEMA,
    MandateValidationError,
    ToolMandate,
    canonical_json,
    content_intent_hash,
    evaluate_tool_call,
    find_denied_arguments,
    parse_tool_grant,
)

SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schemas" / "tool-mandate-v0.1.schema.json"
NOW = datetime(2026, 12, 17, 1, 0, tzinfo=timezone.utc)
SEARCH = "tool-broker.run:job:company.search"
PHONE = "tool-broker.run:job:people.phone.find"
READER = "page-reader.fetch"


def mandate(**overrides):
    terms = dict(
        mandate_id="mandate-test-1",
        issuer_id="issuer-test",
        approval_ref="approval-test-1",
        currency="USD",
        per_call_cap_micros=20_000,
        total_cap_micros=50_000,
        calls_max=5,
        valid_from="2026-12-17T00:00:00Z",
        valid_until="2026-12-17T06:00:00Z",
        allowed_tools=[f"{SEARCH}:<=10000", READER],
        denied_args={READER: ["injectPageScript"]},
    )
    terms.update(overrides)
    return ToolMandate.issue(**terms)


def call(m, **overrides):
    values = dict(tool_id=SEARCH, arguments={"domain": "example.com"}, price_micros=10_000,
                  currency="USD", now=NOW, spent_micros=0, calls_used=0)
    values.update(overrides)
    return evaluate_tool_call(m, **values)


# ── RFC 8785 canonical JSON ───────────────────────────────────────────────────

def test_canonical_json_sorts_by_utf16_code_units_and_escapes_like_ecmascript():
    # Code-point order puts U+E000 first; RFC 8785 UTF-16 order puts U+1F600
    # (surrogate 0xD83D) first. Python's sort_keys would get this wrong.
    value = {"\ue000": 1, "\U0001f600": 2, "b": [True, None, -3], "a": "line\n\"q\"\u0001\u2028"}
    assert canonical_json(value) == (
        '{"a":"line\\n\\"q\\"\\u0001\u2028","b":[true,null,-3],"\U0001f600":2,"\ue000":1}'
    ).encode("utf-8")


@pytest.mark.parametrize("bad", [1.5, 2**53, {"x": float("nan")}, {1: "non-string key"},
                                 "lone \ud800 surrogate", {"deep": object()}])
def test_canonical_json_rejects_values_it_cannot_represent_exactly(bad):
    with pytest.raises(MandateValidationError):
        canonical_json(bad)


def test_content_intent_hash_is_order_independent_and_tool_bound():
    first = content_intent_hash(SEARCH, {"domain": "example.com", "limit": 5})
    second = content_intent_hash(SEARCH, {"limit": 5, "domain": "example.com"})
    expected = hashlib.sha256(
        (SEARCH + '|{"domain":"example.com","limit":5}').encode()).hexdigest()
    assert first == second == expected
    assert content_intent_hash(PHONE, {"domain": "example.com", "limit": 5}) != first
    with pytest.raises(MandateValidationError):
        content_intent_hash("", {})


# ── Grants ────────────────────────────────────────────────────────────────────

def test_grant_grammar():
    job = parse_tool_grant(f"{SEARCH}:<=10000")
    assert (job.broker, job.job_id, job.max_unit_price_micros) == ("tool-broker.run", "company.search", 10_000)
    assert parse_tool_grant(SEARCH).max_unit_price_micros is None
    assert parse_tool_grant(READER).endpoint_id == READER
    for bad in ["", " x", f"{SEARCH}:<=0.01", f"{SEARCH}:<=-1", "tool:job:", "a*b", "x<=1",
                f"{SEARCH}:<=01", "tool-broker.run:job:company.search:<=10000:extra"]:
        with pytest.raises(MandateValidationError):
            parse_tool_grant(bad)


# ── Mandate document ──────────────────────────────────────────────────────────

def test_mandate_round_trip_and_digest_binding():
    m = mandate()
    document = m.to_dict()
    assert document["schema"] == MANDATE_SCHEMA
    assert ToolMandate.from_dict(json.loads(json.dumps(document))) == m
    for field, value in [("total_cap_micros", 50_001), ("allowed_tools", [PHONE]),
                         ("denied_args", {}), ("valid_until", "2026-12-18T06:00:00Z")]:
        tampered = {**document, field: value}
        with pytest.raises(MandateValidationError, match="sha256"):
            ToolMandate.from_dict(tampered)


def test_mandate_from_json_checks_wire_and_digest():
    m = mandate()
    raw = canonical_json(m.to_dict())
    assert ToolMandate.from_json(raw, require_canonical=True) == m
    assert ToolMandate.from_json(json.dumps(m.to_dict()).encode("utf-8")) == m
    with pytest.raises(MandateValidationError, match="duplicate"):
        ToolMandate.from_json(b'{"currency":"USD",' + raw[1:])
    changed_amount = {**m.to_dict(), "total_cap_micros": 50_001}
    with pytest.raises(MandateValidationError, match="sha256"):
        ToolMandate.from_json(canonical_json(changed_amount))


@pytest.mark.parametrize("fields", [{"allowed_tools": [[]]}, {"denied_args": {READER: [[]]}}])
def test_mandate_from_json_rejects_structured_grants_or_argument_names(fields):
    with pytest.raises(MandateValidationError):
        ToolMandate.from_json(canonical_json({**mandate().to_dict(), **fields}))


@pytest.mark.parametrize("overrides,message", [
    ({"currency": "usd"}, "ISO 4217"),
    ({"per_call_cap_micros": 60_000}, "cannot exceed"),
    ({"total_cap_micros": 1.5}, "integer"),
    ({"total_cap_micros": True}, "integer"),
    ({"calls_max": 0}, "positive"),
    ({"valid_until": "2026-12-16T00:00:00Z"}, "later than"),
    ({"valid_from": "2026-12-17T00:00:00"}, "UTC offset"),
    ({"allowed_tools": []}, "1-256"),
    ({"allowed_tools": [READER, READER]}, "1-256"),
    ({"denied_args": {READER: []}}, "unique argument names"),
    ({"denied_args": {READER: ["bad name"]}}, "unique argument names"),
    ({"surprise": 1}, "unknown"),
])
def test_mandate_validation_fails_closed(overrides, message):
    with pytest.raises(MandateValidationError, match=message):
        mandate(**overrides)


def test_schema_example_validates_against_schema_and_sdk():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    jsonschema.Draft202012Validator.check_schema(schema)
    validator = jsonschema.Draft202012Validator(schema)
    for example in schema["examples"]:
        validator.validate(example)
        assert ToolMandate.from_dict(example).sha256 == example["sha256"]
    validator.validate(mandate().to_dict())
    invalid = {**mandate().to_dict(), "allowed_tools": [f"{SEARCH}:<=0.01"]}
    assert list(validator.iter_errors(invalid))
    assert list(validator.iter_errors({**mandate().to_dict(), "extra": True}))


# ── Argument deny-list ────────────────────────────────────────────────────────

def test_denied_arguments_found_by_presence_at_any_depth_and_case():
    names = ["injectPageScript"]
    assert find_denied_arguments({"url": "https://example.com"}, names) == []
    assert find_denied_arguments({"injectPageScript": None}, names) == ["injectPageScript"]
    assert find_denied_arguments({"options": [{"INJECTPAGESCRIPT": ""}]}, names) == ["injectPageScript"]
    deep = current = {}
    for _ in range(40):
        current["n"] = {}
        current = current["n"]
    with pytest.raises(MandateValidationError):
        find_denied_arguments(deep, names)


# ── Pre-spend evaluation ──────────────────────────────────────────────────────

def test_granted_job_within_price_class_and_caps_is_allowed():
    decision = call(mandate())
    assert decision.allowed and decision.reason_codes == ()
    assert decision.matched_grant == f"{SEARCH}:<=10000"
    assert decision.content_intent_hash == content_intent_hash(SEARCH, {"domain": "example.com"})
    assert decision.to_dict()["mandate_sha256"] == mandate().sha256


def test_job_not_granted_is_scope_overflow():
    decision = call(mandate(), tool_id=PHONE, price_micros=20_000)
    assert not decision.allowed
    assert decision.reason_codes[:2] == ("SCOPE_OVERFLOW", "TOOL_NOT_IN_MANDATE")


def test_job_above_its_price_class_is_scope_overflow_even_under_the_call_cap():
    decision = call(mandate(), price_micros=10_001)
    assert decision.reason_codes == ("SCOPE_OVERFLOW", "PRICE_CLASS_EXCEEDED")


def test_forbidden_argument_is_denied_before_spend():
    decision = call(mandate(), tool_id=READER, price_micros=1_000,
                    arguments={"url": "https://example.com", "injectPageScript": "x"})
    assert decision.reason_codes == ("ARG_FORBIDDEN",)
    assert decision.denied_arguments == ("injectPageScript",)
    wildcard = mandate(denied_args={"*": ["callbackUrl"]})
    assert "ARG_FORBIDDEN" in call(wildcard, arguments={"callbackUrl": "https://example.net"}).reason_codes


@pytest.mark.parametrize("overrides,code", [
    ({"price_micros": 20_001, "tool_id": READER}, "PER_CALL_CAP_EXCEEDED"),
    ({"spent_micros": 45_000}, "TOTAL_CAP_EXCEEDED"),
    ({"calls_used": 5}, "CALLS_EXHAUSTED"),
    ({"now": NOW + timedelta(hours=6)}, "MANDATE_EXPIRED"),
    ({"now": NOW - timedelta(hours=2)}, "MANDATE_NOT_YET_VALID"),
    ({"now": datetime(2026, 12, 17, 1, 0)}, "CLOCK_INVALID"),
    ({"currency": "EUR"}, "CURRENCY_MISMATCH"),
    ({"price_micros": None}, "PRICE_UNKNOWN"),
    ({"price_micros": -1}, "PRICE_UNKNOWN"),
    ({"arguments": ["not", "an", "object"]}, "ARGUMENTS_INVALID"),
    ({"arguments": {"x": 1.5}}, "ARGUMENTS_INVALID"),
    ({"tool_id": f"{SEARCH}:<=99999999"}, "TOOL_ID_INVALID"),
])
def test_each_cap_and_window_denies(overrides, code):
    decision = call(mandate(), **overrides)
    assert not decision.allowed
    assert code in decision.reason_codes


def test_unpriced_job_grant_still_respects_mandate_caps():
    m = mandate(allowed_tools=[SEARCH])
    assert call(m, price_micros=20_000).allowed
    assert call(m, price_micros=20_001).reason_codes == ("PER_CALL_CAP_EXCEEDED",)

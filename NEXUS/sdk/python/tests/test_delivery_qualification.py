"""Compare operator-owned sender records with independent receiver ledgers."""

import importlib.util
import json
import sys
from pathlib import Path
from uuid import UUID

import pytest

script = Path(__file__).resolve().parents[3] / "transport/qualification/review_delivery.py"
spec = importlib.util.spec_from_file_location("review_delivery_probe", script)
review_delivery = importlib.util.module_from_spec(spec)
spec.loader.exec_module(review_delivery)

TLS = {
    "protocol": "TLS 1.3",
    "key_exchange_group": "X25519MLKEM768",
    "alpn": "http/1.1",
    "handshake": "full",
    "peer_leaf_public_key": "ML-DSA-65",
    "cipher_suite": "TLS_AES_256_GCM_SHA384",
}


def message_id(number):
    return str(UUID(int=number, version=4))


@pytest.fixture
def deployment():
    cases = []
    sources = {}
    for index, (sender, receiver, expected) in enumerate([
        ("alpha", "beta", "reply"), ("alpha", "gamma", "reply"), ("delta", "beta", "reply"),
        ("delta", "gamma", "reply"), ("retired", "beta", "enrollment_changed"),
        ("alpha", "beta", "message_fenced"),
    ], start=1):
        mid, reply = message_id(index), message_id(index + 32)
        common = {"message_id": mid, "sender_did": f"did:nexus:{sender}", "recipient_did": f"did:nexus:{receiver}"}
        case = {
            **common, "sender_host": f"{sender}-host", "receiver_host": f"{receiver}-host",
            "enrollment_revision": 2, "expect": expected,
        }
        cases.append(case)
        sender_key = (case["sender_host"], "sender")
        receiver_key = (case["receiver_host"], "receiver")
        sender_log = sources.setdefault(sender_key, [])
        ledger = sources.setdefault(receiver_key, [])
        report = {
            **common, "format": "nexus-pq-qualification/1", "profile": "nexus-a2a-pq/1",
            "observed_at_unix_ms": 1_800_000_000_000,
        }
        if expected == "reply":
            sender_log.append({
                **report, "kind": "sender_reply", "reply_message_id": reply,
                "transport": {**TLS, "direction": "outbound"},
            })
            ledger.append({
                **report, "kind": "receiver_dispatch", "reply_message_id": reply,
                "enrollment_revision": 2, "transport": {**TLS, "direction": "inbound"},
            })
        else:
            sender_log.append({
                **report, "kind": "held_request_refused" if expected == "enrollment_changed" else "sender_error",
                "code": expected,
                **({"status": 403} if expected == "enrollment_changed" else {}),
            })
    plan = {"format": "nexus-pq-delivery-plan/1", "cases": cases}
    records = {"format": "nexus-pq-delivery-observations/1", "sources": [
        {"host": host, "role": role, "complete": True, "records": rows}
        for (host, role), rows in sources.items()
    ]}
    return plan, records


def check(plan, records):
    return review_delivery.compare(json.dumps(plan).encode(), json.dumps(records).encode())


def stream(records, host, role):
    return next(s for s in records["sources"] if (s["host"], s["role"]) == (host, role))


def test_multi_sender_multi_receiver_attribution_and_negative_controls(deployment):
    result = check(*deployment)
    assert result["status"] == "passed"
    assert result["counts"] == {"passed": 6, "failed": 0, "inconclusive": 0}
    assert result["declared_cross_host_cases"] == 6
    assert "did:nexus:" not in json.dumps(result)


@pytest.mark.parametrize("field,value", [
    ("reply_message_id", message_id(91)),
    ("enrollment_revision", 1),
    ("sender_did", "did:nexus:unexpected"),
    ("transport", {**TLS, "direction": "inbound", "key_exchange_group": "X25519"}),
])
def test_wrong_receiver_evidence_cannot_qualify(field, value, deployment):
    plan, records = deployment
    stream(records, "beta-host", "receiver")["records"][0][field] = value
    result = check(plan, records)
    assert result["status"] == "failed"
    assert result["cases"][0]["status"] == "failed"


def test_matching_route_with_different_valid_cipher_suites_fails(deployment):
    plan, records = deployment
    receiver_tls = stream(records, "beta-host", "receiver")["records"][0]["transport"]
    receiver_tls["cipher_suite"] = "TLS_AES_128_GCM_SHA256"
    result = check(plan, records)
    assert result["cases"][0]["code"] == "transport_observation_mismatch"


@pytest.mark.parametrize("filename", ["plan", "observations"])
def test_cli_refuses_oversized_input(filename, deployment, tmp_path, monkeypatch, capsys):
    plan, records = deployment
    inputs = {key: tmp_path / f"{key}.json" for key in ("plan", "observations")}
    for key, value in (("plan", plan), ("observations", records)):
        data = json.dumps(value).encode()
        if key == filename:
            data = data.ljust(review_delivery.MAX_WIRE_BYTES + 1)
        inputs[key].write_bytes(data)
    monkeypatch.setattr(sys, "argv", [
        str(script), "--plan", str(inputs["plan"]), "--observations", str(inputs["observations"]),
    ])
    assert review_delivery.main() == 2
    assert json.loads(capsys.readouterr().out)["code"] == "input_unavailable_or_invalid"


def test_duplicate_or_off_target_dispatch_is_failed_even_when_ledger_incomplete(deployment):
    plan, records = deployment
    ledger = stream(records, "beta-host", "receiver")
    other = stream(records, "gamma-host", "receiver")
    other["records"].append(dict(ledger["records"][0]))
    ledger["complete"] = False
    assert check(plan, records)["cases"][0]["code"] == "duplicate_dispatch"
    moved = ledger["records"].pop(0)
    assert moved["message_id"] == other["records"][-1]["message_id"]
    assert check(plan, records)["cases"][0]["code"] == "wrong_source"


def test_missing_or_truncated_ledger_does_not_prove_refusal(deployment):
    plan, records = deployment
    sink = stream(records, "beta-host", "receiver")
    sink["complete"] = False
    result = check(plan, records)
    assert result["status"] == "inconclusive"
    assert result["cases"][-1]["code"] == "receiver_capture_incomplete"
    sink["complete"] = True
    sink["records"].clear()
    assert check(plan, records)["cases"][-1]["code"] == "receiver_positive_control_missing"


def test_timeout_is_inconclusive_and_fenced_dispatch_fails(deployment):
    plan, records = deployment
    sender = stream(records, "alpha-host", "sender")["records"][-1]
    sender["code"] = "transport_timeout"
    assert check(plan, records)["cases"][-1]["code"] == "refusal_unconfirmed"
    beta = stream(records, "beta-host", "receiver")["records"]
    beta.append({**beta[0], "message_id": sender["message_id"]})
    assert check(plan, records)["cases"][-1]["code"] == "unexpected_dispatch"


def test_duplicate_plan_ids_and_unknown_probe_records_reject_input(deployment):
    plan, records = deployment
    sender = stream(records, "alpha-host", "sender")["records"][0]
    sender["message_id"] = message_id(99)
    with pytest.raises(ValueError, match="Unplanned"):
        check(plan, records)
    plan["cases"].append(dict(plan["cases"][0]))
    with pytest.raises(ValueError, match="Duplicate"):
        check(plan, records)

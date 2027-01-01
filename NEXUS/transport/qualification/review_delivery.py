"""Compare protected delivery probe outputs from separately collected endpoints."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path
from uuid import UUID

from nexus_sdk.wire_json import MAX_WIRE_BYTES, decode_wire_json

PLAN = "nexus-pq-delivery-plan/1"
OBSERVATIONS = "nexus-pq-delivery-observations/1"
FORMAT = "nexus-pq-delivery-review/1"
PROBE = "nexus-pq-qualification/1"
PROFILE = "nexus-a2a-pq/1"
_REFUSALS = {"enrollment_changed", "handshake_rejected", "enrollment_mismatch", "message_fenced"}
_FIELDS = {"message_id", "sender_did", "recipient_did"}
_CASE_FIELDS = _FIELDS | {"sender_host", "receiver_host", "enrollment_revision", "expect"}
_SAFE_ID = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:@/-]{0,191}")


def _identifier(value: object) -> bool:
    return isinstance(value, str) and _SAFE_ID.fullmatch(value) is not None


def _uuid(value: object) -> bool:
    if not isinstance(value, str) or len(value) != 36:
        return False
    try:
        return str(UUID(value, version=4)) == value
    except ValueError:
        return False


def _read_plan(data: bytes) -> dict[str, dict]:
    plan = decode_wire_json(data)
    if not isinstance(plan, dict) or set(plan) != {"format", "cases"} or plan["format"] != PLAN:
        raise ValueError("Invalid delivery plan")
    if not isinstance(plan["cases"], list) or not 1 <= len(plan["cases"]) <= 64:
        raise ValueError("A delivery plan requires 1 to 64 cases")
    cases = {}
    for case in plan["cases"]:
        if (
            not isinstance(case, dict)
            or set(case) != _CASE_FIELDS
            or not _uuid(case["message_id"])
            or not all(_identifier(case[name]) for name in ("sender_did", "recipient_did", "sender_host", "receiver_host"))
            or type(case["enrollment_revision"]) is not int
            or case["enrollment_revision"] < 1
            or not isinstance(case["expect"], str)
            or case["expect"] not in _REFUSALS | {"reply"}
        ):
            raise ValueError("Invalid delivery plan case")
        if case["message_id"] in cases:
            raise ValueError("Duplicate planned message ID")
        cases[case["message_id"]] = case
    return cases


def _read_observations(data: bytes, cases: dict[str, dict]) -> tuple[dict, dict]:
    evidence = decode_wire_json(data)
    if (not isinstance(evidence, dict) or set(evidence) != {"format", "sources"}
            or evidence["format"] != OBSERVATIONS or not isinstance(evidence["sources"], list)
            or len(evidence["sources"]) > 128):
        raise ValueError("Invalid delivery observations")
    complete = {}
    by_message = defaultdict(list)
    for source in evidence["sources"]:
        if (
            not isinstance(source, dict)
            or set(source) != {"host", "role", "complete", "records"}
            or not _identifier(source["host"])
            or source["role"] not in ("sender", "receiver")
            or type(source["complete"]) is not bool
            or not isinstance(source["records"], list)
        ):
            raise ValueError("Invalid delivery evidence source")
        key = source["host"], source["role"]
        if key in complete:
            raise ValueError("Duplicate delivery evidence source")
        complete[key] = source["complete"]
        kinds = ("receiver_dispatch",) if key[1] == "receiver" else (
            "sender_reply", "sender_error", "held_request_refused", "probe_incomplete", "held_request_unexpected",
        )
        for row in source["records"]:
            if (not isinstance(row, dict) or row.get("format") != PROBE or row.get("profile") != PROFILE
                    or row.get("kind") not in kinds or not _uuid(row.get("message_id"))
                    or type(row.get("observed_at_unix_ms")) is not int or row["observed_at_unix_ms"] <= 0):
                raise ValueError("Invalid delivery probe record")
            if row["message_id"] not in cases:
                raise ValueError("Unplanned delivery probe record")
            by_message[row["message_id"]].append((key, row))
    return complete, by_message


def _qualified_tls(row: dict, direction: str) -> bool:
    tls = row.get("transport")
    expected = {
        "direction": direction,
        "protocol": "TLS 1.3",
        "key_exchange_group": "X25519MLKEM768",
        "alpn": "http/1.1",
        "handshake": "full",
        "peer_leaf_public_key": "ML-DSA-65",
    }
    return isinstance(tls, dict) and all(tls.get(name) == value for name, value in expected.items()) and (
        tls.get("cipher_suite") in ("TLS_AES_128_GCM_SHA256", "TLS_AES_256_GCM_SHA384", "TLS_CHACHA20_POLY1305_SHA256")
    )


def _assess(case: dict, evidence: list, complete: dict) -> tuple[str, str]:
    sender_key = case["sender_host"], "sender"
    receiver_key = case["receiver_host"], "receiver"
    sends = [row for (_, role), row in evidence if role == "sender"]
    dispatches = [row for (_, role), row in evidence if role == "receiver"]
    if len(dispatches) > 1:
        return "failed", "duplicate_dispatch"
    if any(key not in (sender_key, receiver_key) for key, _ in evidence):
        return "failed", "wrong_source"
    if case["expect"] != "reply" and dispatches:
        return "failed", "unexpected_dispatch"
    if len(sends) > 1:
        return "failed", "duplicate_sender_result"
    if not complete.get(receiver_key):
        return "inconclusive", "receiver_capture_incomplete"
    if not complete.get(sender_key) or not sends:
        return "inconclusive", "sender_capture_incomplete"

    [send] = sends
    if send["kind"] in ("probe_incomplete", "held_request_unexpected"):
        return "inconclusive", "probe_incomplete"
    if any(row.get(name) != case[name] for row in (send, *dispatches) for name in ("sender_did", "recipient_did")):
        return "failed", "route_binding_mismatch"
    if case["expect"] != "reply":
        required_kind = "held_request_refused" if case["expect"] == "enrollment_changed" else "sender_error"
        if send["kind"] == "sender_reply":
            return "failed", "unexpected_reply"
        if (send["kind"] != required_kind or send.get("code") != case["expect"]
                or (required_kind == "held_request_refused" and send.get("status") != 403)):
            return "inconclusive", "refusal_unconfirmed"
        return "passed", "refusal_and_zero_dispatch"
    if send["kind"] != "sender_reply" or not dispatches:
        return "inconclusive", "reply_or_dispatch_missing"
    [dispatch] = dispatches
    reply_id = send.get("reply_message_id")
    if not _uuid(reply_id) or dispatch.get("reply_message_id") != reply_id:
        return "failed", "reply_binding_mismatch"
    if type(dispatch.get("enrollment_revision")) is not int or dispatch["enrollment_revision"] != case["enrollment_revision"]:
        return "failed", "enrollment_revision_mismatch"
    if (not _qualified_tls(send, "outbound") or not _qualified_tls(dispatch, "inbound")
            or send["transport"]["cipher_suite"] != dispatch["transport"]["cipher_suite"]):
        return "failed", "transport_observation_mismatch"
    return "passed", "reply_and_dispatch_verified"


def _receiver(case: dict) -> tuple[str, str, int]:
    return case["receiver_host"], case["recipient_did"], case["enrollment_revision"]


def compare(plan_bytes: bytes, observations_bytes: bytes) -> dict:
    """Compare a bounded test plan with terminal probe records and complete ledgers."""
    cases = _read_plan(plan_bytes)
    complete, by_message = _read_observations(observations_bytes, cases)
    outcomes = {
        mid: _assess(case, by_message[mid], complete)
        for mid, case in cases.items()
    }
    controls = {
        _receiver(case) for mid, case in cases.items()
        if case["expect"] == "reply" and outcomes[mid][0] == "passed"
    }
    results = []
    counts = {"passed": 0, "failed": 0, "inconclusive": 0}
    for mid, case in cases.items():
        status, code = outcomes[mid]
        if code == "refusal_and_zero_dispatch" and _receiver(case) not in controls:
            status, code = "inconclusive", "receiver_positive_control_missing"
        results.append({"message_id": mid, "status": status, "code": code})
        counts[status] += 1
    overall = "failed" if counts["failed"] else "inconclusive" if counts["inconclusive"] else "passed"
    return {
        "format": FORMAT, "profile": PROFILE, "status": overall, "counts": counts,
        "plan_sha256": hashlib.sha256(plan_bytes).hexdigest(),
        "observations_sha256": hashlib.sha256(observations_bytes).hexdigest(),
        "declared_cross_host_cases": sum(case["sender_host"] != case["receiver_host"] for case in cases.values()),
        "cases": results,
    }


def _read(path: Path) -> bytes:
    with path.open("rb") as stream:
        return stream.read(MAX_WIRE_BYTES + 1)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True)
    parser.add_argument("--observations", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = compare(_read(args.plan), _read(args.observations))
    except (OSError, ValueError):
        report = {"format": FORMAT, "status": "inconclusive", "code": "input_unavailable_or_invalid"}
    print(json.dumps(report, sort_keys=True))
    return {"passed": 0, "failed": 1, "inconclusive": 2}[report["status"]]


if __name__ == "__main__":
    raise SystemExit(main())

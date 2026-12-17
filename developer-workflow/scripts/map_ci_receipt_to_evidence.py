"""Map a validated CI execution receipt into a revision-bound evidence envelope."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

NON_CI_CAPABILITIES = {
    "human-specialist-review",
    "rollback-evidence",
    "security-diff",
    "semantic-review",
}


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise TypeError(f"expected JSON object: {path}")
    return value


def canonical_digest(value: dict[str, Any]) -> str:
    unsigned = {key: item for key, item in value.items() if key != "integrity"}
    encoded = json.dumps(unsigned, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return "sha256:" + hashlib.sha256(encoded).hexdigest()


def execution_window(receipt: dict[str, Any]) -> tuple[str | None, str | None]:
    phases = receipt["phases"]
    started = [phase["started_at"] for phase in phases if phase.get("started_at")]
    completed = [phase["completed_at"] for phase in phases if phase.get("completed_at")]
    return (min(started) if started else None, max(completed) if completed else None)


def build_envelope(
    receipt: dict[str, Any],
    decision: dict[str, Any],
    capabilities: list[str],
    *,
    adapter_id: str,
    adapter_name: str,
    adapter_version: str,
    run_url: str,
    receipt_path: str,
) -> dict[str, Any]:
    subject = receipt["subject"]
    expected = decision["subject"]
    if subject["identifier"] != expected["identifier"]:
        raise ValueError("CI receipt subject identifier does not match the decision record")
    if subject["revision"] != expected["revision"]:
        raise ValueError("CI receipt revision does not match the decision record")
    if not capabilities or len(capabilities) != len(set(capabilities)):
        raise ValueError("capabilities must be a non-empty unique list")
    unsupported = sorted(set(capabilities) - set(decision["required_evidence"]))
    if unsupported:
        raise ValueError(f"capabilities are not required by this decision: {', '.join(unsupported)}")
    non_ci = sorted(set(capabilities) & NON_CI_CAPABILITIES)
    if non_ci:
        raise ValueError(f"CI execution evidence cannot satisfy: {', '.join(non_ci)}")

    status = receipt["outcome"]
    started_at, completed_at = execution_window(receipt)
    if status == "produced" and (started_at is None or completed_at is None):
        raise ValueError("produced CI evidence requires phase start and completion timestamps")
    failure_reason = receipt["failure"]["reason"] if status != "produced" else None
    receipt_digest = receipt["integrity"]["content_digest"]
    envelope: dict[str, Any] = {
        "schema_version": "ai-safe2.evidence-envelope.v1",
        "evidence_id": f"ci:{receipt['receipt_id']}",
        "subject": {
            "type": "repository_change",
            "identifier": subject["identifier"],
            "revision": subject["revision"],
            "scope": capabilities,
        },
        "producer": {
            "adapter_id": adapter_id,
            "name": adapter_name,
            "version": adapter_version,
            "capabilities": capabilities,
            "model": None,
        },
        "execution": {
            "status": status,
            "started_at": started_at,
            "completed_at": completed_at,
            "policy_digest": decision["replay"]["policy_digest"],
            "failure_reason": failure_reason,
        },
        "observations": [
            {
                "receipt_id": receipt["receipt_id"],
                "receipt_capability": subject["capability"],
                "receipt_digest": receipt_digest,
                "run_url": run_url,
                "runner": receipt["runner"],
                "required_phases": receipt["required_phases"],
                "test_results": receipt["test_results"],
                "failure": receipt["failure"],
            }
        ],
        "findings": [],
        "limitations": list(receipt["limitations"])
        + ["This envelope supports only the named capabilities, subject, revision, and policy digest."],
        "artifacts": list(receipt["artifacts"])
        + [
            {
                "type": "ci-execution-receipt",
                "path": receipt_path,
                "content_digest": receipt_digest,
            },
            {"type": "ci-run", "url": run_url},
        ],
        "integrity": {"content_digest": "sha256:" + "0" * 64, "signature": None},
    }
    envelope["integrity"]["content_digest"] = canonical_digest(envelope)
    return envelope


def validate(value: dict[str, Any], schema: dict[str, Any], label: str) -> list[str]:
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    return sorted(f"{label}: {error.message}" for error in validator.iter_errors(value))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--receipt", type=Path, required=True)
    parser.add_argument("--decision-record", type=Path, required=True)
    parser.add_argument("--receipt-schema", type=Path, required=True)
    parser.add_argument("--decision-schema", type=Path, required=True)
    parser.add_argument("--evidence-schema", type=Path, required=True)
    parser.add_argument("--capabilities-json", required=True)
    parser.add_argument("--adapter-id", required=True)
    parser.add_argument("--adapter-name", required=True)
    parser.add_argument("--adapter-version", required=True)
    parser.add_argument("--run-url", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    try:
        receipt = load(args.receipt)
        decision = load(args.decision_record)
        receipt_schema = load(args.receipt_schema)
        decision_schema = load(args.decision_schema)
        evidence_schema = load(args.evidence_schema)
        capabilities_value = json.loads(args.capabilities_json)
        if not isinstance(capabilities_value, list) or not all(
            isinstance(item, str) and item for item in capabilities_value
        ):
            raise ValueError("capabilities-json must be an array of non-empty strings")
        errors = validate(receipt, receipt_schema, "CI receipt")
        errors.extend(validate(decision, decision_schema, "decision record"))
        if errors:
            raise ValueError("; ".join(errors))
        envelope = build_envelope(
            receipt,
            decision,
            capabilities_value,
            adapter_id=args.adapter_id,
            adapter_name=args.adapter_name,
            adapter_version=args.adapter_version,
            run_url=args.run_url,
            receipt_path=args.receipt.name,
        )
        errors = validate(envelope, evidence_schema, "evidence envelope")
        if errors:
            raise ValueError("; ".join(errors))
    except (KeyError, OSError, TypeError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}")
        return 1

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(envelope, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"status": envelope["execution"]["status"], "capabilities": capabilities_value}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

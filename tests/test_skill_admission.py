from __future__ import annotations

import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from click.testing import CliRunner
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from safe2 import __version__
from safe2.admission import (
    AdmissionError,
    create_inventory,
    issue_receipt,
    verify_receipt,
)
from safe2.cli import cli
from safe2.contracts import validate_artifact
from safe2.engines import skill_gate


def _time(offset_minutes: int = 0) -> str:
    return (datetime.now(UTC) + timedelta(minutes=offset_minutes)).isoformat().replace(
        "+00:00", "Z"
    )


def _candidate(root: Path) -> Path:
    skill = root / "candidate"
    skill.mkdir()
    (skill / "SKILL.md").write_text(
        "---\nname: sample\ndescription: Review CSV files when the user asks.\n---\n\n"
        "Read the selected CSV and summarize its columns.\n",
        encoding="utf-8",
    )
    (skill / "references").mkdir()
    (skill / "references" / "rules.md").write_text("Do not modify input files.\n", encoding="utf-8")
    return skill


def _keys(root: Path) -> tuple[Path, str]:
    private = Ed25519PrivateKey.generate()
    private_path = root / "signer.pem"
    private_path.write_bytes(
        private.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        )
    )
    public_pem = private.public_key().public_bytes(
        serialization.Encoding.PEM,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    ).decode("ascii")
    return private_path, public_pem


def _source(package_digest: str) -> dict:
    return {
        "schema_version": "safe2.skill-admission-source.v1",
        "subject": {"skill_id": "sample", "version": "1.0.0"},
        "reviewed_package_digest": package_digest,
        "source_identity": {
            "kind": "git",
            "uri": "https://example.invalid/org/sample",
            "revision": "0123456789abcdef0123456789abcdef01234567",
        },
        "review": {
            "reviewer_id": "reviewer@example.invalid",
            "reviewer_role": "security-reviewer",
            "authorization_reference": "change-42",
            "approved_at": _time(-5),
        },
        "policy": {
            "policy_id": "org.skill-admission.v1",
            "scanner_version": f"safe2-{__version__}",
            "policy_version": "1.0.0",
        },
        "validity": {"not_before": _time(-5), "expires_at": _time(60)},
        "invocation_conditions": {
            "providers": ["openai", "anthropic"],
            "harnesses": ["codex", "claude-code"],
            "triggers": ["csv-review"],
        },
        "capability_envelope": {
            "filesystem_read": ["workspace/input/**"],
            "filesystem_write": ["workspace/output/**"],
            "network_hosts": [],
            "process_execution": False,
            "credential_access": False,
            "browser_access": False,
            "mcp_tools": ["files.read"],
            "side_effects": ["create-output-file"],
        },
        "limitations": ["Static inspection does not prove runtime behavior."],
    }


def _trust(public_pem: str) -> dict:
    return {
        "schema_version": "safe2.skill-trust-store.v1",
        "keys": [
            {
                "key_id": "review-key-1",
                "issuer": "example-security",
                "public_key_pem": public_pem,
                "status": "active",
                "not_before": _time(-60),
                "expires_at": _time(120),
                "allowed_policy_ids": ["org.skill-admission.v1"],
            }
        ],
    }


def _runtime_request() -> dict:
    return {
        "schema_version": "safe2.skill-runtime-request.v1",
        "provider": "openai",
        "harness": "codex",
        "trigger": "csv-review",
        "capabilities": {
            "filesystem_read": ["workspace/input/report.csv"],
            "filesystem_write": ["workspace/output/summary.md"],
            "network_hosts": [],
            "process_execution": False,
            "credential_access": False,
            "browser_access": False,
            "mcp_tools": ["files.read"],
            "side_effects": ["create-output-file"],
        },
    }


def _revocations(*, receipt_ids: list[str] | None = None, key_ids: list[str] | None = None) -> dict:
    return {
        "schema_version": "safe2.skill-revocations.v1",
        "updated_at": _time(-5),
        "expires_at": _time(60),
        "revoked_receipt_ids": receipt_ids or [],
        "revoked_key_ids": key_ids or [],
    }


def _receipt(tmp_path: Path) -> tuple[Path, dict, dict]:
    candidate = _candidate(tmp_path)
    inventory = create_inventory(candidate)
    private_path, public_pem = _keys(tmp_path)
    receipt = issue_receipt(
        _source(inventory["package_digest"]),
        candidate,
        private_path=private_path,
        key_id="review-key-1",
        issuer="example-security",
    )
    return candidate, receipt, _trust(public_pem)


def test_inventory_is_complete_deterministic_and_schema_valid(tmp_path: Path):
    candidate = _candidate(tmp_path)
    first = create_inventory(candidate)
    second = create_inventory(candidate)

    assert first == second
    assert [item["path"] for item in first["files"]] == [
        "SKILL.md",
        "references/rules.md",
    ]
    assert first["coverage"] == {
        "complete": True,
        "files": 2,
        "bytes": sum(item["size"] for item in first["files"]),
    }
    assert validate_artifact("skill-inventory-v1", first) == []


def test_inventory_rejects_symbolic_links(tmp_path: Path):
    candidate = _candidate(tmp_path)
    try:
        (candidate / "linked.md").symlink_to(candidate / "SKILL.md")
    except OSError:
        pytest.skip("symbolic links unavailable in this test environment")

    with pytest.raises(AdmissionError, match="symbolic link"):
        create_inventory(candidate)


def test_inventory_rejects_hard_links(tmp_path: Path):
    candidate = _candidate(tmp_path)
    try:
        os.link(candidate / "SKILL.md", candidate / "copy.md")
    except OSError:
        pytest.skip("hard links unavailable in this test environment")

    with pytest.raises(AdmissionError, match="hard-linked"):
        create_inventory(candidate)


def test_issue_and_verify_exact_bytes_and_runtime_subset(tmp_path: Path):
    candidate, receipt, trust = _receipt(tmp_path)

    result = verify_receipt(
        receipt,
        candidate,
        trust_store=trust,
        revocations=_revocations(),
        runtime_request=_runtime_request(),
    )

    assert result["decision"] == "ALLOW"
    assert result["authorization_granted"] is False
    assert result["checks"]["signature"] == "valid"
    assert result["checks"]["package"] == "exact_match"
    assert result["checks"]["runtime_envelope"] == "within_envelope"
    assert validate_artifact("skill-admission-receipt-v1", receipt) == []
    assert validate_artifact("skill-admission-verification-v1", result) == []


def test_verify_rejects_added_changed_and_removed_files(tmp_path: Path):
    candidate, receipt, trust = _receipt(tmp_path)

    (candidate / "extra.txt").write_text("new", encoding="utf-8")
    assert verify_receipt(receipt, candidate, trust_store=trust, revocations=_revocations())["decision"] == "DENY"
    (candidate / "extra.txt").unlink()

    original = (candidate / "SKILL.md").read_text(encoding="utf-8")
    (candidate / "SKILL.md").write_text(original + "changed\n", encoding="utf-8")
    assert verify_receipt(receipt, candidate, trust_store=trust, revocations=_revocations())["decision"] == "DENY"
    (candidate / "SKILL.md").write_text(original, encoding="utf-8")

    (candidate / "references" / "rules.md").unlink()
    assert verify_receipt(receipt, candidate, trust_store=trust, revocations=_revocations())["decision"] == "DENY"


def test_verify_rejects_untrusted_tampered_expired_and_revoked_receipts(tmp_path: Path):
    candidate, receipt, trust = _receipt(tmp_path)

    untrusted = json.loads(json.dumps(trust))
    untrusted["keys"][0]["key_id"] = "different-key"
    assert verify_receipt(receipt, candidate, trust_store=untrusted, revocations=_revocations())["decision"] == "DENY"

    tampered = json.loads(json.dumps(receipt))
    tampered["capability_envelope"]["process_execution"] = True
    assert verify_receipt(tampered, candidate, trust_store=trust, revocations=_revocations())["decision"] == "DENY"

    expired_source = _source(receipt["package"]["package_digest"])
    expired_source["validity"] = {"not_before": _time(-5), "expires_at": _time(1)}
    private_path, public_pem = _keys(tmp_path)
    expired = issue_receipt(
        expired_source,
        candidate,
        private_path=private_path,
        key_id="expired-key",
        issuer="example-security",
    )
    expired_trust = _trust(public_pem)
    expired_trust["keys"][0]["key_id"] = "expired-key"
    assert (
        verify_receipt(
            expired,
            candidate,
            trust_store=expired_trust,
            revocations=_revocations(),
            now=datetime.now(UTC) + timedelta(minutes=5),
        )["decision"]
        == "DENY"
    )

    revocations = _revocations(receipt_ids=[receipt["receipt_id"]])
    assert (
        verify_receipt(receipt, candidate, trust_store=trust, revocations=revocations)[
            "decision"
        ]
        == "DENY"
    )


def test_verify_rejects_capability_and_invocation_escalation(tmp_path: Path):
    candidate, receipt, trust = _receipt(tmp_path)

    request = _runtime_request()
    request["capabilities"]["network_hosts"] = ["example.com"]
    result = verify_receipt(
        receipt,
        candidate,
        trust_store=trust,
        revocations=_revocations(),
        runtime_request=request,
    )
    assert result["decision"] == "DENY"
    assert result["checks"]["runtime_envelope"] == "exceeds_envelope"

    request = _runtime_request()
    request["provider"] = "gemini"
    result = verify_receipt(
        receipt,
        candidate,
        trust_store=trust,
        revocations=_revocations(),
        runtime_request=request,
    )
    assert result["decision"] == "DENY"
    assert result["checks"]["invocation_conditions"] == "not_allowed"


def test_verify_rejects_stale_revocation_evidence(tmp_path: Path):
    candidate, receipt, trust = _receipt(tmp_path)
    revocations = _revocations()
    revocations["updated_at"] = _time(-120)
    revocations["expires_at"] = _time(-60)

    result = verify_receipt(receipt, candidate, trust_store=trust, revocations=revocations)

    assert result["decision"] == "DENY"
    assert result["checks"]["revocation"] == "stale"


def test_issue_rejects_mismatched_scanner_version(tmp_path: Path):
    candidate = _candidate(tmp_path)
    private_path, _ = _keys(tmp_path)
    inventory = create_inventory(candidate)
    source = _source(inventory["package_digest"])
    source["policy"]["scanner_version"] = "safe2-older"

    with pytest.raises(AdmissionError, match="scanner version"):
        issue_receipt(
            source,
            candidate,
            private_path=private_path,
            key_id="review-key-1",
            issuer="example-security",
        )


def test_issue_rejects_review_digest_mismatch_and_binary_candidate(tmp_path: Path):
    candidate = _candidate(tmp_path)
    private_path, _ = _keys(tmp_path)
    source = _source("0" * 64)

    with pytest.raises(AdmissionError, match="reviewed package digest"):
        issue_receipt(
            source,
            candidate,
            private_path=private_path,
            key_id="review-key-1",
            issuer="example-security",
        )

    inventory = create_inventory(candidate)
    source = _source(inventory["package_digest"])
    (candidate / "payload.exe").write_bytes(b"MZ\x00\x01")
    source["reviewed_package_digest"] = create_inventory(candidate)["package_digest"]
    with pytest.raises(AdmissionError, match="strict skill gate"):
        issue_receipt(
            source,
            candidate,
            private_path=private_path,
            key_id="review-key-1",
            issuer="example-security",
        )


def test_issue_rejects_candidate_changed_during_gate(tmp_path: Path, monkeypatch):
    candidate = _candidate(tmp_path)
    inventory = create_inventory(candidate)
    private_path, _ = _keys(tmp_path)
    original_scan = skill_gate.scan

    def racing_scan(*args, **kwargs):
        findings = original_scan(*args, **kwargs)
        (candidate / "raced.txt").write_text("changed after scan", encoding="utf-8")
        return findings

    monkeypatch.setattr(skill_gate, "scan", racing_scan)
    with pytest.raises(AdmissionError, match="changed while"):
        issue_receipt(
            _source(inventory["package_digest"]),
            candidate,
            private_path=private_path,
            key_id="review-key-1",
            issuer="example-security",
        )


def test_verify_rejects_candidate_changed_during_gate(tmp_path: Path, monkeypatch):
    candidate, receipt, trust = _receipt(tmp_path)
    original_scan = skill_gate.scan

    def racing_scan(*args, **kwargs):
        findings = original_scan(*args, **kwargs)
        (candidate / "raced.txt").write_text("changed after scan", encoding="utf-8")
        return findings

    monkeypatch.setattr(skill_gate, "scan", racing_scan)
    result = verify_receipt(
        receipt,
        candidate,
        trust_store=trust,
        revocations=_revocations(),
    )
    assert result["decision"] == "DENY"
    assert result["checks"]["package"] == "changed_during_verification"
    assert "package_changed_during_verification" in result["reasons"]

def test_cli_round_trip_and_tamper_exit_contract(tmp_path: Path):
    runner = CliRunner()
    candidate = _candidate(tmp_path)
    private_key = tmp_path / "cli-private.pem"
    public_key = tmp_path / "cli-public.pem"
    generated = runner.invoke(
        cli,
        [
            "admission",
            "keygen",
            "--private-key",
            str(private_key),
            "--public-key",
            str(public_key),
        ],
    )
    assert generated.exit_code == 0, generated.output

    inventory_path = tmp_path / "inventory.json"
    inventoried = runner.invoke(
        cli, ["admission", "inventory", str(candidate), "--output", str(inventory_path)]
    )
    assert inventoried.exit_code == 0, inventoried.output
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))

    source_path = tmp_path / "source.json"
    source_path.write_text(json.dumps(_source(inventory["package_digest"])), encoding="utf-8")
    receipt_path = tmp_path / "receipt.json"
    issued = runner.invoke(
        cli,
        [
            "admission",
            "issue",
            str(source_path),
            str(candidate),
            "--private-key",
            str(private_key),
            "--key-id",
            "review-key-1",
            "--issuer",
            "example-security",
            "--output",
            str(receipt_path),
        ],
    )
    assert issued.exit_code == 0, issued.output

    trust_path = tmp_path / "trust.json"
    trust_path.write_text(
        json.dumps(_trust(public_key.read_text(encoding="ascii"))), encoding="utf-8"
    )
    revocations_path = tmp_path / "revocations.json"
    revocations_path.write_text(json.dumps(_revocations()), encoding="utf-8")
    verified = runner.invoke(
        cli,
        [
            "admission",
            "verify",
            str(receipt_path),
            str(candidate),
            "--trust-store",
            str(trust_path),
            "--revocations",
            str(revocations_path),
        ],
    )
    assert verified.exit_code == 0, verified.output
    assert json.loads(verified.output)["decision"] == "ALLOW"

    (candidate / "SKILL.md").write_text("changed", encoding="utf-8")
    denied = runner.invoke(
        cli,
        [
            "admission",
            "verify",
            str(receipt_path),
            str(candidate),
            "--trust-store",
            str(trust_path),
            "--revocations",
            str(revocations_path),
        ],
    )
    assert denied.exit_code == 1
    assert json.loads(denied.output)["decision"] == "DENY"


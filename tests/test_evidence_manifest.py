from __future__ import annotations

import hashlib
import json
from importlib.resources import files
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from jsonschema import Draft202012Validator

import safe2.evidence.manifest as evidence_manifest
from safe2.cli import cli
from safe2.discovery.integrity import seal_inventory
from safe2.evidence.friction import record_event
from safe2.evidence.manifest import (
    _artifact_record,
    _canonical_digest,
    create_manifest,
    verify_assessment_bundle,
    verify_manifest,
)
from safe2.evidence.nexus import collect as collect_nexus

REPO_ROOT = Path(__file__).resolve().parent.parent


def _write(path: Path, value: object) -> Path:
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def _discovery(root: Path) -> dict[str, object]:
    return seal_inventory(
        {
            "schema_version": "safe2.discovery.v1",
            "collected_at": "2026-09-04T00:00:00+00:00",
            "scope": {"type": "local", "root": str(root)},
            "privacy": {
                "mode": "metadata_only",
                "secret_values_collected": False,
                "configuration_contents_collected": False,
            },
            "harnesses": [],
            "environments": [{"id": "host", "type": "operating_system"}],
            "shells": [],
            "targets": [],
            "summary": {
                "harnesses_detected": 0,
                "execution_environments": 1,
                "shells_detected": 0,
                "assessment_status": "inventory_only",
            },
            "limitations": [],
        }
    )


def test_manifest_binds_valid_heterogeneous_evidence(tmp_path: Path):
    discovery = _write(tmp_path / "discovery.json", _discovery(tmp_path))
    friction = _write(
        tmp_path / "friction.json",
        record_event(
            category="missing_evidence",
            outcome="blocked",
            severity="high",
            summary="Evidence was unavailable.",
        ),
    )
    result = create_manifest((discovery, friction), subject_id="workstation-1")
    assert result["summary"] == {"artifacts": 2, "valid": 2, "invalid": 0}
    assert all(row["integrity_verification"] == "valid" for row in result["artifacts"])
    assert len(result["integrity_sha256"]) == 64
    assert verify_manifest(result) == "valid"

    schema = json.loads(
        files("safe2.data").joinpath("run-manifest-v1.schema.json").read_text(encoding="utf-8")
    )
    Draft202012Validator(schema).validate(result)


def _write_assessment_inventory(bundle: Path, source: Path, inventoried_path: str) -> Path:
    inventory = create_manifest((source,), subject_id="bundle-test")
    inventory["artifacts"][0]["path"] = inventoried_path
    inventory["integrity_sha256"] = _canonical_digest(inventory, "integrity_sha256")
    return _write(bundle / "manifest.json", inventory)


@pytest.mark.parametrize("reference", ["relative", "parent", "absolute", "symlink", "symlink-parent"])
def test_assessment_bundle_contains_artifact_reads(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, reference: str
) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    outside = _write(tmp_path / "outside.json", _discovery(tmp_path))
    source = outside
    if reference == "relative":
        source = _write(bundle / "nested.json", _discovery(bundle))
        path = source.name
    elif reference == "parent":
        path = "../outside.json"
    elif reference == "absolute":
        path = str(outside)
    else:
        link = bundle / "link"
        try:
            link.symlink_to(
                outside if reference == "symlink" else tmp_path,
                target_is_directory=reference == "symlink-parent",
            )
        except (NotImplementedError, OSError):
            pytest.skip("symbolic links are unavailable")
        path = link.name if reference == "symlink" else "link/outside.json"
    _write_assessment_inventory(bundle, source, path)
    real_read = evidence_manifest.read_regular_bounded

    def read_without_leaving_bundle(path: Path, *, limit: int) -> bytes:
        assert path.resolve().is_relative_to(bundle.resolve())
        return real_read(path, limit=limit)

    monkeypatch.setattr(evidence_manifest, "read_regular_bounded", read_without_leaving_bundle)
    assert verify_assessment_bundle(bundle) == ("valid" if reference == "relative" else "invalid")


def test_assessment_bundle_rejects_oversized_root_manifest(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    source = _write(bundle / "discovery.json", _discovery(bundle))
    manifest = _write_assessment_inventory(bundle, source, source.name)
    with manifest.open("ab") as handle:
        handle.write(b" " * (20_000_000 - manifest.stat().st_size))
    assert verify_assessment_bundle(bundle) == "valid"
    with manifest.open("ab") as handle:
        handle.write(b" ")
    assert verify_assessment_bundle(bundle) == "invalid"


def test_assessment_bundle_rejects_symlinked_root_manifest(tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    source = _write(bundle / "discovery.json", _discovery(bundle))
    manifest = _write_assessment_inventory(bundle, source, source.name)
    outside = manifest.rename(tmp_path / "outside.json")
    try:
        manifest.symlink_to(outside)
    except (NotImplementedError, OSError):
        pytest.skip("symbolic links are unavailable")
    assert verify_assessment_bundle(bundle) == "invalid"


def _write_verified_bundle(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    bundle = tmp_path / "verified-bundle"
    bundle.mkdir()
    artifact = _write(bundle / "artifact.json", _discovery(bundle))
    manifest = create_manifest((artifact,), subject_id="verified-bundle")
    manifest["artifacts"][0]["path"] = artifact.name
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    return bundle, manifest


def _write_verified_external_bundle(tmp_path: Path) -> tuple[Path, dict[str, Any]]:
    bundle = tmp_path / "verified-external-bundle"
    bundle.mkdir()
    external = tmp_path / "external-manifest.json"
    external.write_text(
        json.dumps(
            {
                "manifest_version": "aisafe2-project-manifest/1",
                "generated_at": "2026-11-29T00:00:00+00:00",
                "project": {"name": "external-project"},
                "agents": [],
                "mcp_servers": [],
            }
        ),
        encoding="utf-8",
    )
    external_bytes = external.read_bytes()
    receipt = {
        "schema_version": "safe2.external-manifest-receipt.v1",
        "manifest_path": str(external),
        "manifest_sha256": hashlib.sha256(external_bytes).hexdigest(),
    }
    receipt["integrity_sha256"] = _canonical_digest(receipt, "integrity_sha256")
    receipt_path = bundle / "manifest-receipt.json"
    receipt_path.write_text(json.dumps(receipt), encoding="utf-8")

    manifest = create_manifest((receipt_path, external), subject_id="external-bundle")
    manifest["artifacts"][0]["path"] = receipt_path.name
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    return bundle, manifest


@pytest.mark.parametrize("change", ["artifacts", "valid", "invalid"])
def test_bundle_verification_rejects_contradictory_summary_counts(
    tmp_path: Path, change: str
) -> None:
    bundle, manifest = _write_verified_bundle(tmp_path)
    manifest["summary"][change] += 1
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    assert verify_assessment_bundle(bundle) == "invalid"


def test_bundle_verification_rejects_duplicate_artifact_paths(tmp_path: Path) -> None:
    bundle = tmp_path / "duplicate-bundle"
    bundle.mkdir()
    artifact = _write(bundle / "artifact.json", _discovery(bundle))
    manifest = create_manifest((artifact, artifact), subject_id="duplicate-bundle")
    for record in manifest["artifacts"]:
        record["path"] = artifact.name
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    assert verify_assessment_bundle(bundle) == "invalid"


@pytest.mark.parametrize("field", ["status", "bytes", "contract", "structural_validation"])
def test_bundle_verification_recomputes_derived_artifact_fields(
    tmp_path: Path, field: str
) -> None:
    bundle, manifest = _write_verified_bundle(tmp_path)
    record = manifest["artifacts"][0]
    record[field] = {"status": "invalid", "bytes": record["bytes"] + 1,
                     "contract": "forged-contract", "structural_validation": "invalid"}[field]
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    assert verify_assessment_bundle(bundle) == "invalid"


def test_external_manifest_record_verifies_against_bounded_bytes(tmp_path: Path) -> None:
    bundle, _ = _write_verified_external_bundle(tmp_path)
    assert verify_assessment_bundle(bundle) == "valid"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("bytes", 1),
        ("status", "invalid"),
        ("schema_version", "aisafe2-project-manifest/999"),
        ("structural_validation", "invalid"),
        ("validation_error_count", 1),
        ("integrity_verification", "invalid"),
    ],
)
def test_external_manifest_record_tampering_is_rejected_after_resealing(
    tmp_path: Path, field: str, value: object
) -> None:
    bundle, manifest = _write_verified_external_bundle(tmp_path)
    external_record = next(
        record for record in manifest["artifacts"] if Path(record["path"]).is_absolute()
    )
    external_record[field] = value
    manifest["summary"] = {
        "artifacts": len(manifest["artifacts"]),
        "valid": sum(record["status"] == "valid" for record in manifest["artifacts"]),
        "invalid": sum(record["status"] == "invalid" for record in manifest["artifacts"]),
    }
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    _write(bundle / "manifest.json", manifest)
    assert verify_assessment_bundle(bundle) == "invalid"


def test_unknown_hosted_manifest_version_is_fail_closed(tmp_path: Path) -> None:
    path = tmp_path / "unknown.json"
    path.write_text(json.dumps({"manifest_version": "aisafe2-project-manifest/999"}), encoding="utf-8")
    record = _artifact_record(path, max_bytes=100_000)
    assert record["status"] == "invalid"
    assert record["error"] == "unknown_schema_version"


def test_manifest_retains_unknown_and_tampered_evidence_as_invalid(tmp_path: Path):
    unknown = _write(
        tmp_path / "unknown.json", {"schema_version": "vendor.future.v9 SECRET_VALUE"}
    )
    tampered_event = record_event(
        category="context_loss",
        outcome="blocked",
        severity="medium",
        summary="Original.",
    )
    tampered_event["summary"] = "Changed."
    tampered = _write(tmp_path / "tampered.json", tampered_event)
    result = create_manifest((unknown, tampered), subject_id="workstation-1")
    assert result["summary"]["invalid"] == 2
    assert result["artifacts"][0]["error"] == "unknown_schema_version"
    assert result["artifacts"][0]["schema_version"] is None
    assert "SECRET_VALUE" not in json.dumps(result)
    assert result["artifacts"][1]["integrity_verification"] == "invalid"


def test_manifest_can_bind_policy_decisions_and_prior_manifests(tmp_path: Path):
    decision = _write(
        tmp_path / "decision.json",
        {
            "schema_version": "safe2.environment-policy-decision.v1",
            "policy_id": "test",
            "disposition": "ALLOW",
            "exit_code": 0,
            "violations": [],
            "unmet_prerequisites": [],
            "facts": {
                "posture_disposition": "REVIEW",
                "finding_counts": {},
                "drift_changes": 0,
                "baseline_integrity": "valid",
            },
            "interpretation": "Scoped local policy result.",
        },
    )
    prior_value = create_manifest((decision,), subject_id="host")
    prior = _write(tmp_path / "prior-manifest.json", prior_value)
    result = create_manifest((decision, prior), subject_id="host")
    assert result["summary"]["invalid"] == 0
    assert result["artifacts"][0]["contract"] == "environment-policy-decision-v1"
    assert result["artifacts"][1]["integrity_verification"] == "valid"


def test_manifest_binds_native_nexus_evidence(tmp_path: Path):
    nexus = _write(tmp_path / "nexus.json", collect_nexus(REPO_ROOT / "NEXUS"))
    result = create_manifest((nexus,), subject_id="nexus-local")
    assert result["summary"] == {"artifacts": 1, "valid": 1, "invalid": 0}
    assert result["artifacts"][0]["contract"] == "nexus-evidence-v1"


def test_manifest_cli_strict_exit_is_agent_safe(tmp_path: Path):
    artifact = _write(tmp_path / "unknown.json", {"schema_version": "unknown"})
    output = tmp_path / "manifest.json"
    result = CliRunner().invoke(
        cli,
        [
            "evidence",
            "manifest",
            str(artifact),
            "--subject-id",
            "agent-host",
            "--output",
            str(output),
            "--strict",
        ],
    )
    assert result.exit_code == 1
    payload = json.loads(output.read_text(encoding="utf-8"))
    assert payload["summary"]["invalid"] == 1
    assert "vendor" not in json.dumps(payload)


def test_evidence_output_creates_parent_directory(tmp_path: Path):
    output = tmp_path / "new" / "nested" / "nexus.json"
    result = CliRunner().invoke(
        cli, ["evidence", "nexus", str(REPO_ROOT / "NEXUS"), "--output", str(output)]
    )
    assert result.exit_code == 0, result.output
    assert output.is_file()

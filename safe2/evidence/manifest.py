"""Create a provenance-preserving manifest across heterogeneous evidence."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from safe2 import __version__
from safe2.challenge.io import parse_json, safe_path
from safe2.contracts import validate_artifact
from safe2.discovery.integrity import verify_inventory
from safe2.evidence.friction import verify_event
from safe2.secure_io import read_regular_bounded

MAX_BUNDLE_FILE_BYTES = 20_000_000
_MAX_EXTERNAL_RECEIPT_BYTES = 100_000
EXTERNAL_MANIFEST_RECEIPT_FILENAME = "manifest-receipt.json"

SCHEMA_CONTRACTS = {
    "safe2.adapter.v1": "adapter-descriptor-v1",
    "safe2.adapter-evidence.v1": "adapter-evidence-v1",
    "safe2.adapter-conformance.v1": "adapter-conformance-v1",
    "safe2.project-assessment.v1": "project-assessment-v1",
    "safe2.project-scan-evidence.v1": "project-scan-evidence-v1",
    "safe2.operational-truth-source.v1": "operational-truth-source-v1",
    "safe2.operational-truth-manifest.v1": "operational-truth-manifest-v1",
    "safe2.change-monitor.v1": "change-monitor-v1",
    "safe2.assessment-scope-source.v1": "assessment-scope-source-v1",
    "safe2.assessment-scope-manifest.v1": "assessment-scope-manifest-v1",
    "safe2.change-attribution-source.v1": "change-attribution-source-v1",
    "safe2.change-attribution-manifest.v1": "change-attribution-manifest-v1",
    "safe2.release-readiness-source.v1": "release-readiness-source-v1",
    "safe2.release-readiness-manifest.v1": "release-readiness-manifest-v1",
    "safe2.failure-source.v1": "failure-source-v1",
    "safe2.failure-diagnosis.v1": "failure-diagnosis-v1",
    "safe2.system-identity-source.v1": "system-identity-source-v1",
    "safe2.system-identity-manifest.v1": "system-identity-manifest-v1",
    "safe2.harness-source.v1": "harness-source-v1",
    "safe2.harness-evidence.v1": "harness-evidence-v1",
    "safe2.challenge-bundle.v1": "challenge-bundle",
    "safe2.challenge-run.v1": "challenge-run",
    "safe2.challenge-comparison.v1": "challenge-comparison",
    "safe2.challenge-source.v1": "challenge-source",
    "safe2.challenge-execution-plan.v1": "challenge-execution-plan-v1",
    "safe2.challenge-execution-receipt.v1": "challenge-execution-receipt-v1",
    "safe2.discovery.v1": "discovery-v1",
    "safe2.discovery-drift.v1": "discovery-drift-v1",
    "safe2.environment-posture.v1": "environment-posture-v1",
    "safe2.environment-policy-decision.v1": "environment-policy-decision-v1",
    "safe2.friction.v1": "friction-event-v1",
    "safe2.friction-summary.v1": "friction-summary-v1",
    "safe2.run-manifest.v1": "run-manifest-v1",
    "aisafe2-project-manifest/1": "aisafe2-project-manifest-1",
    "safe2.manifest-collection-notes.v1": "manifest-collection-notes-v1",
    "safe2.manifest-collection-status.v1": "manifest-collection-status-v1",
    "safe2.external-manifest-receipt.v1": "external-manifest-receipt-v1",
    "safe2.nexus-evidence.v1": "nexus-evidence-v1",
    "safe2.skillspector-evidence.v1": "skillspector-evidence-v1",
    "safe2.skill-admission-verification.v1": "skill-admission-verification-v1",
}


def _canonical_digest(value: dict[str, Any], excluded: str) -> str:
    body = {key: item for key, item in value.items() if key != excluded}
    canonical = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def verify_manifest(manifest: dict[str, Any], *, bundle_dir: Path | None = None) -> str:
    digest = manifest.get("integrity_sha256")
    if digest is None:
        return "not_present"
    if not isinstance(digest, str) or len(digest) != 64:
        return "invalid"
    try:
        if digest != _canonical_digest(manifest, "integrity_sha256"):
            return "invalid"
        if validate_artifact("run-manifest-v1", manifest):
            return "invalid"
        artifacts = manifest["artifacts"]
        summary = manifest["summary"]
        if len({artifact["path"] for artifact in artifacts}) != len(artifacts):
            return "invalid"
        if (
            summary["artifacts"] != len(artifacts)
            or summary["valid"] + summary["invalid"] != len(artifacts)
            or summary["valid"] != sum(artifact["status"] == "valid" for artifact in artifacts)
            or summary["invalid"] != sum(artifact["status"] == "invalid" for artifact in artifacts)
        ):
            return "invalid"
        if bundle_dir is not None and not _verify_bundle_files(safe_path(bundle_dir), manifest):
            return "invalid"
    except (OSError, ValueError, RuntimeError):
        return "invalid"
    return "valid"


def _read_bundle_file(root: Path, relative: Path, *, limit: int) -> bytes:
    if relative.anchor:
        raise ValueError("Bundle file path must be relative")
    path = root / relative
    normalized = safe_path(path)
    resolved = path.resolve(strict=True)
    if not resolved.is_relative_to(root) or normalized != resolved:
        raise ValueError("Bundle file path is outside the bundle or uses a link")
    return read_regular_bounded(resolved, limit=limit)


def _verify_external_manifest(artifact: dict[str, Any], receipt_bytes: bytes) -> bool:
    receipt = parse_json(receipt_bytes)
    if validate_artifact("external-manifest-receipt-v1", receipt):
        return False
    if (
        receipt["integrity_sha256"] != _canonical_digest(receipt, "integrity_sha256")
        or receipt["manifest_path"] != artifact["path"]
        or receipt["manifest_sha256"] != artifact["sha256"]
        or artifact.get("contract") != "aisafe2-project-manifest-1"
    ):
        return False

    path = Path(artifact["path"])
    safe_path(path)
    body = read_regular_bounded(path, limit=MAX_BUNDLE_FILE_BYTES)
    if (
        validate_artifact("aisafe2-project-manifest-1", parse_json(body))
        or hashlib.sha256(body).hexdigest() != receipt["manifest_sha256"]
    ):
        return False
    expected_record = _artifact_record_from_bytes(path, body, display_path=artifact["path"])
    return artifact == expected_record


def _verify_bundle_files(root: Path, manifest: dict[str, Any]) -> bool:
    external = None
    receipt_bytes = None
    for artifact in manifest["artifacts"]:
        path_value = artifact["path"]
        expected = artifact.get("sha256")
        if expected is None:
            return False
        path = Path(path_value)
        if path.is_absolute():
            if external is not None:
                return False
            external = artifact
            continue

        is_receipt = path_value == EXTERNAL_MANIFEST_RECEIPT_FILENAME
        raw = _read_bundle_file(
            root, path, limit=_MAX_EXTERNAL_RECEIPT_BYTES if is_receipt else MAX_BUNDLE_FILE_BYTES
        )
        if hashlib.sha256(raw).hexdigest() != expected:
            return False
        expected_record = _artifact_record_from_bytes(path, raw, display_path=path_value)
        if artifact != expected_record:
            return False
        if is_receipt:
            if receipt_bytes is not None:
                return False
            receipt_bytes = raw

    # Verify all in-bundle bytes, including the inventoried receipt, before reading outside.
    return external is None or (
        receipt_bytes is not None and _verify_external_manifest(external, receipt_bytes)
    )


def verify_assessment_bundle(bundle_dir: Path) -> str:
    """Verify the canonical run manifest and every byte it inventories."""
    try:
        root = safe_path(bundle_dir)
        manifest = parse_json(
            _read_bundle_file(root, Path("manifest.json"), limit=MAX_BUNDLE_FILE_BYTES)
        )
    except (OSError, ValueError, RuntimeError):
        return "invalid"
    return verify_manifest(manifest, bundle_dir=root)


def _artifact_record_from_bytes(
    path: Path, raw: bytes, *, display_path: str | None = None
) -> dict[str, Any]:
    record: dict[str, Any] = {
        "path": str(path) if display_path is None else display_path,
        "status": "invalid",
        "bytes": len(raw),
    }
    record["sha256"] = hashlib.sha256(raw).hexdigest()
    try:
        artifact = json.loads(raw)
    except (ValueError, RecursionError) as exc:
        return {**record, "error": type(exc).__name__}
    if not isinstance(artifact, dict):
        return {**record, "error": "top_level_not_object"}

    declared_version = artifact.get("schema_version")
    if declared_version is None and "manifest_version" in artifact:
        declared_version = artifact.get("manifest_version")
    contract = SCHEMA_CONTRACTS.get(str(declared_version))
    if declared_version == "1.0" and "subject" in artifact and "cells" in artifact:
        contract = "aism-assessment-v1"
    schema_version = (
        declared_version
        if isinstance(declared_version, str)
        and re.fullmatch(r"[A-Za-z0-9._-]{1,100}", declared_version)
        else None
    )
    record.update({"schema_version": schema_version, "contract": contract})
    if contract is None:
        return {
            **record,
            "error": "unknown_schema_version",
            "structural_validation": "not_available",
        }
    is_challenge = contract in {
        "challenge-run", "challenge-comparison", "challenge-source", "challenge-bundle",
    }
    if is_challenge:
        try:
            artifact = parse_json(raw)
        except ValueError:
            return {
                **record,
                "structural_validation": "not_available",
                "integrity_verification": "invalid",
                "challenge_verification": {"valid": False, "error": "strict_parse_failed"},
            }

    violations = validate_artifact(contract, artifact)
    record["structural_validation"] = "valid" if not violations else "invalid"
    record["validation_error_count"] = len(violations)
    if declared_version == "safe2.discovery.v1":
        record["integrity_verification"] = verify_inventory(artifact)
    elif declared_version == "safe2.friction.v1":
        record["integrity_verification"] = verify_event(artifact)
    elif declared_version == "safe2.run-manifest.v1":
        record["integrity_verification"] = verify_manifest(artifact)
    elif contract == "challenge-source":
        record["integrity_verification"] = "not_applicable"
    elif is_challenge:
        from safe2.challenge.model import verify_comparison, verify_run

        try:
            if contract == "challenge-bundle":
                from safe2.challenge.bundle import verify_bundle

                result = verify_bundle(path.parent)
                record["integrity_verification"] = (
                    "valid" if path.name == "bundle.json" and result["valid"] else "invalid"
                )
                record["challenge_verification"] = result
            else:
                result = (
                    verify_run(artifact)
                    if contract == "challenge-run"
                    else verify_comparison(artifact)
                )
                record["integrity_verification"] = "valid" if result["valid"] else "invalid"
                record["challenge_verification"] = result
        except (OSError, ValueError):
            record["integrity_verification"] = "invalid"
            record["challenge_verification"] = {"valid": False, "error": "verification_failed"}
    elif "integrity_sha256" in artifact:
        claimed = artifact.get("integrity_sha256")
        record["integrity_verification"] = (
            "valid"
            if isinstance(claimed, str)
            and len(claimed) == 64
            and claimed == _canonical_digest(artifact, "integrity_sha256")
            else "invalid"
        )
    else:
        record["integrity_verification"] = "not_applicable"
    record["status"] = (
        "valid" if not violations and record["integrity_verification"] != "invalid" else "invalid"
    )
    return record


def _artifact_record(path: Path, *, max_bytes: int) -> dict[str, Any]:
    record: dict[str, Any] = {"path": str(path), "status": "invalid"}
    if path.is_symlink():
        return {**record, "error": "symbolic_link_rejected"}
    try:
        raw = read_regular_bounded(path, limit=max_bytes)
    except (OSError, ValueError) as exc:
        return {**record, "error": type(exc).__name__}
    return _artifact_record_from_bytes(path, raw)


def create_manifest(
    paths: tuple[Path, ...], *, subject_id: str, max_bytes: int = MAX_BUNDLE_FILE_BYTES
) -> dict[str, Any]:
    if not subject_id.strip():
        raise ValueError("subject_id must not be empty")
    artifacts = [_artifact_record(path, max_bytes=max_bytes) for path in paths]
    valid = sum(row["status"] == "valid" for row in artifacts)
    manifest: dict[str, Any] = {
        "schema_version": "safe2.run-manifest.v1",
        "run_id": f"safe2-run-{uuid.uuid4()}",
        "created_at": datetime.now(UTC).isoformat(),
        "subject_id": subject_id,
        "collector": {"name": "safe2", "version": __version__},
        "artifacts": artifacts,
        "summary": {"artifacts": len(artifacts), "valid": valid, "invalid": len(artifacts) - valid},
        "decision_scope": "evidence_inventory_only",
        "limitations": [
            "Manifest inclusion does not establish factual accuracy, authorization, control effectiveness, or conformance.",
            "SHA-256 binds artifact bytes but does not authenticate their author or approver.",
        ],
    }
    manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
    return manifest

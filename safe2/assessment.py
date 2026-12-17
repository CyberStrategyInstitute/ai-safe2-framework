"""One-command, evidence-bounded project assessment orchestration."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import stat
import tempfile
import uuid
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from safe2 import __version__
from safe2.configuration import ConfigurationError, resolve_configuration
from safe2.contracts import validate_artifact
from safe2.discovery import assess_posture, discover_local, inventory_assets, seal_inventory
from safe2.discovery.config import inspect_inventory
from safe2.engines.project import run_scan
from safe2.evidence.manifest import (
    EXTERNAL_MANIFEST_RECEIPT_FILENAME,
    MAX_BUNDLE_FILE_BYTES,
    create_manifest,
)
from safe2.secure_io import read_regular_bounded, reject_symlink_ancestry, write_new_atomic
from scanner.scanner import SKIP_DIR_PREFIXES, SKIP_DIRS


class AssessmentError(ValueError):
    """Raised when an assessment cannot preserve its declared boundaries."""


MANIFEST_COLLECTION_STATUS_FILENAME = "manifest-collection-status.json"
PARTIAL_RECEIPT_MAX_MANIFEST_BYTES = 100_000_000


def _manifest_collection_status(error: BaseException | None) -> dict[str, Any]:
    """Describe requested manifest collection without copying exception text into evidence."""
    return {
        "schema_version": "safe2.manifest-collection-status.v1",
        "requested": True,
        "status": "completed" if error is None else "failed",
        "reason": None if error is None else "collection_failed",
    }


def _canonical_digest(value: dict[str, Any], excluded: str) -> str:
    unsigned = {key: item for key, item in value.items() if key != excluded}
    raw = json.dumps(unsigned, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _write_json(path: Path, value: dict[str, Any]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as handle:
        json.dump(value, handle, indent=2, ensure_ascii=False, allow_nan=False)
        handle.write("\n")


def _matches_file_identity(path: Path, identity: os.stat_result) -> bool:
    try:
        return os.path.samestat(path.lstat(), identity)
    except FileNotFoundError:
        return False


def _bounded_manifest_digest(path: Path, identity: os.stat_result) -> str | None:
    """Hash only the still-owned regular file; an unconfirmed file gets no digest receipt."""
    try:
        if not _matches_file_identity(path, identity):
            return None
        body = read_regular_bounded(path, limit=PARTIAL_RECEIPT_MAX_MANIFEST_BYTES)
        if not _matches_file_identity(path, identity):
            return None
    except (OSError, ValueError):
        return None
    return hashlib.sha256(body).hexdigest()


def _write_partial_publication_receipt(
    manifest_path: Path, bundle_path: Path, phase: str, identity: os.stat_result
) -> None:
    """Retain a typed pointer only when the surviving external file is still invocation-owned.

    If identity cannot be confirmed or the bounded read cannot complete, no receipt is written:
    a partial receipt without a digest would not bind the surviving bytes.
    """
    manifest_sha256 = _bounded_manifest_digest(manifest_path, identity)
    if manifest_sha256 is None:
        return
    receipt_path = manifest_path.with_name(f"safe2-{uuid.uuid4().hex}.partial-receipt.json")
    receipt: dict[str, Any] = {
        "schema_version": "safe2.partial-manifest-publication-receipt.v1",
        "status": "partial",
        "publication_phase": phase,
        "manifest_path": str(manifest_path),
        "bundle_path": str(bundle_path),
        "cleanup": "failed",
        "manifest_sha256": manifest_sha256,
    }
    try:
        receipt["integrity_sha256"] = _canonical_digest(receipt, "integrity_sha256")
        if validate_artifact("partial-manifest-publication-receipt-v1", receipt):
            return
        write_new_atomic(
            receipt_path,
            (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode("utf-8"),
        )
    except (OSError, ValueError):
        # The original publication failure remains the authoritative error. There is no safe
        # path to claim cleanup or receipt retention when this last-resort write also fails.
        pass


def _project_scan(root: Path, *, enabled: bool, max_files: int) -> dict[str, Any]:
    result: dict[str, Any] = {
        "schema_version": "safe2.project-scan-evidence.v1",
        "collected_at": datetime.now(UTC).isoformat(),
        "scope": {"root": str(root)},
        "collector": {"name": "safe2", "version": __version__, "engine": "static-project-scan"},
        "status": "not_requested",
        "content_read_locally": False,
        "result": None,
        "limitations": [
            "Static analysis does not prove deployed configuration, runtime behavior, control effectiveness, or framework conformance."
        ],
    }
    if enabled:
        traversed = 0
        pending = [root]
        while pending:
            current = pending.pop()
            with os.scandir(current) as entries:
                for entry in entries:
                    if entry.is_dir(follow_symlinks=False) and (
                        entry.name in SKIP_DIRS or entry.name.startswith(SKIP_DIR_PREFIXES)
                    ):
                        continue
                    traversed += 1
                    if traversed > max_files:
                        break
                    if entry.is_symlink():
                        raise AssessmentError("static scan refuses symbolic links")
                    if entry.is_dir(follow_symlinks=False):
                        pending.append(Path(entry.path))
        scan = run_scan(str(root), max_files=max_files)
        serialized = scan.model_dump(mode="json")
        for violation in serialized.get("violations", []):
            violation["evidence"] = "[redacted: inspect the source locally]"
        result.update(
            {
                "status": "incomplete" if scan.meta.get("scan_truncated") else "completed",
                "content_read_locally": True,
                "result": serialized,
            }
        )
    result["integrity_sha256"] = _canonical_digest(result, "integrity_sha256")
    violations = validate_artifact("project-scan-evidence-v1", result)
    if violations:
        raise AssessmentError("project scan evidence failed its packaged contract")
    return result


def _render_card(assessment: dict[str, Any]) -> str:
    summary = assessment["summary"]
    coverage = assessment["coverage"]
    actions = assessment["next_actions"]
    lines = [
        "# AI SAFE² Project Assessment Card",
        "",
        f"**Disposition:** {summary['disposition']}",
        f"**Subject:** `{assessment['subject']['id']}`",
        f"**Evidence confidence:** {summary['evidence_confidence']}",
        "",
        "## What was observed",
        "",
        f"- Agent harnesses detected: {summary['harnesses_detected']}",
        f"- Security-relevant assets inventoried: {summary['assets_inventoried']}",
        f"- Environment posture findings: {summary['environment_findings']}",
        f"- Static scan violations: {summary['static_violations'] if summary['static_violations'] is not None else 'NOT ASSESSED'}",
        "",
        "## Coverage",
        "",
        "| Surface | Status | Meaning |",
        "|---|---|---|",
    ]
    for row in coverage:
        lines.append(f"| {row['surface']} | {row['status']} | {row['meaning']} |")
    lines.extend(["", "## Next actions", ""])
    lines.extend(f"{index}. {action}" for index, action in enumerate(actions, 1))
    lines.extend(
        [
            "",
            "## Decision boundary",
            "",
            (
                "This card is a projection of `assessment.json`. It does not authorize deployment, "
                "establish certification, prove completion, or replace accountable human review."
            ),
            "",
        ]
    )
    return "\n".join(lines)


def run_assessment(
    root: Path,
    *,
    output_dir: Path | None,
    config_path: Path | None,
    scan_content: bool,
    inspect_config: bool,
    include_wsl: bool,
    include_manifest: bool = False,
    manifest_out: Path | None = None,
) -> dict[str, Any]:
    """Run the bounded golden path and atomically publish a reviewable evidence bundle."""
    root = root.absolute()
    try:
        root_info = root.lstat()
    except OSError as exc:
        raise AssessmentError("assessment root is not readable") from exc
    if stat.S_ISLNK(root_info.st_mode) or not stat.S_ISDIR(root_info.st_mode):
        raise AssessmentError("assessment root must be a regular directory, not a symbolic link")
    try:
        config, config_source = resolve_configuration(explicit=config_path, start=root)
    except ConfigurationError as exc:
        raise AssessmentError(str(exc)) from exc
    content_enabled = scan_content or config["privacy"]["collect_content"]
    config_enabled = inspect_config
    if inspect_config and not config["privacy"]["collect_content"] and not scan_content:
        raise AssessmentError(
            "--inspect-config requires explicit --scan-content consent or collect_content=true"
        )

    selected_output = output_dir or (root / config["output"]["directory"])
    if not selected_output.is_absolute():
        selected_output = root / selected_output
    selected_output = selected_output.absolute()
    if selected_output.exists() or selected_output.is_symlink():
        raise AssessmentError(f"output directory already exists: {selected_output}")
    manifest_out_path: Path | None = None
    if manifest_out is not None:
        try:
            # Keep the caller's spelling for the write: resolving here would turn a
            # symlink leaf or parent into its target and allow publication outside the
            # path the caller named. Resolve only the comparison path below.
            manifest_out_path = manifest_out.absolute()
            resolved_manifest_out = manifest_out_path.resolve(strict=False)
            final_bundle_path = selected_output.resolve(strict=False)
        except OSError as exc:
            raise AssessmentError("--manifest-out path is not resolvable") from exc
        if resolved_manifest_out == final_bundle_path or resolved_manifest_out.is_relative_to(final_bundle_path):
            if resolved_manifest_out == final_bundle_path / "manifest-collection-notes.json":
                raise AssessmentError(
                    f"--manifest-out must not be the collection notes file {manifest_out_path}; "
                    "the notes and the manifest are separate files"
                )
            raise AssessmentError(
                "--manifest-out must not equal or be inside the evidence bundle path: "
                f"{manifest_out_path}"
            )
    try:
        reject_symlink_ancestry(selected_output.parent)
    except ValueError as exc:
        raise AssessmentError("symbolic-link output ancestors are not allowed") from exc
    selected_output.parent.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(prefix=".safe2-assess-", dir=selected_output.parent))
    publication_phase = "staging"
    bundle_identity: os.stat_result | None = None
    external_manifest_identity: os.stat_result | None = None

    def record_external_manifest_identity(identity: os.stat_result) -> None:
        nonlocal external_manifest_identity
        external_manifest_identity = identity

    try:
        discovery = discover_local(root, include_wsl=include_wsl)
        discovery["targets"] = []
        discovery["summary"].update(
            {"explicit_targets": 0, "targets_completed": 0, "targets_failed": 0}
        )
        discovery["asset_inventory"] = inventory_assets(
            root,
            max_files=config["limits"]["max_files"],
            hash_contents=False,
            max_hash_bytes=config["limits"]["max_file_bytes"],
        )
        discovery["privacy"]["security_asset_contents_read_locally"] = False
        if config_enabled:
            discovery["configuration_inspection"] = inspect_inventory(
                root,
                discovery["asset_inventory"],
                max_bytes=config["limits"]["max_file_bytes"],
            )
            discovery["privacy"]["mode"] = "metadata_plus_redacted_structure"
            discovery["privacy"]["configuration_contents_read_locally"] = True
        discovery["posture"] = assess_posture(discovery)
        seal_inventory(discovery)

        scan = _project_scan(root, enabled=content_enabled, max_files=config["limits"]["max_files"])
        _write_json(staging / "environment.json", discovery)
        _write_json(staging / "project-scan.json", scan)

        # Hosted-manifest files must exist in staging before the canonical run
        # inventory is created.  If collection fails, retain the ordinary
        # assessment bundle and report the failure after publication, matching
        # the command's existing recoverable-bundle behavior.
        manifest_artifact = None
        manifest_error: BaseException | None = None
        manifest_status_path: Path | None = None
        if include_manifest:
            from safe2.manifest.collect import ManifestCollectionError, ManifestValidationError, parse_json_object
            from safe2.manifest.workflow import MANIFEST_FILENAME, build_and_write
            from safe2.secure_io import PublishedCleanupError

            try:
                if manifest_out is not None and manifest_out.absolute() == (
                    selected_output / "manifest-collection-notes.json"
                ).absolute():
                    raise ValueError(
                        f"--manifest-out must not be the collection notes file {selected_output / 'manifest-collection-notes.json'}; "
                        "the notes and the manifest are separate files"
                    )
                manifest_artifact = build_and_write(
                    root,
                    bundle_dir=staging,
                    config_path=config_path,
                    manifest_out=manifest_out_path,
                    before_manifest_publish=(
                        record_external_manifest_identity if manifest_out_path is not None else None
                    ),
                )
                if manifest_out_path is not None:
                    publication_phase = "external_manifest_published"
            except (ManifestCollectionError, ManifestValidationError, OSError, ValueError) as exc:
                if external_manifest_identity is not None and manifest_out_path is not None:
                    if isinstance(exc, PublishedCleanupError) and exc.path == manifest_out_path:
                        publication_phase = "external_manifest_published"
                    elif _matches_file_identity(manifest_out_path, external_manifest_identity):
                        # A generic error after the link is a failed publication transaction.
                        # The outer handler owns rollback even though the helper did not return.
                        publication_phase = "external_manifest_published"
                        raise
                manifest_error = exc
                manifest_path = (
                    exc.path
                    if isinstance(exc, PublishedCleanupError)
                    else staging / MANIFEST_FILENAME
                )
                notes_path = staging / "manifest-collection-notes.json"
                if (
                    isinstance(exc, PublishedCleanupError)
                    and manifest_path in (staging / MANIFEST_FILENAME, manifest_out_path)
                    and manifest_path.is_file()
                    and notes_path.is_file()
                ):
                    from safe2.manifest.workflow import ManifestArtifact

                    body = read_regular_bounded(manifest_path, limit=MAX_BUNDLE_FILE_BYTES)
                    receipt_path = staging / EXTERNAL_MANIFEST_RECEIPT_FILENAME
                    manifest_artifact = ManifestArtifact(
                        parse_json_object(body, manifest_path),
                        manifest_path,
                        hashlib.sha256(body).hexdigest(),
                        notes_path,
                        receipt_path if receipt_path.is_file() else None,
                    )
            manifest_status_path = staging / MANIFEST_COLLECTION_STATUS_FILENAME
            _write_json(manifest_status_path, _manifest_collection_status(manifest_error))

        inventory_paths = [staging / "environment.json", staging / "project-scan.json"]
        if manifest_status_path is not None:
            inventory_paths.append(manifest_status_path)
        if manifest_artifact is not None:
            inventory_paths.extend(
                [
                    manifest_artifact.path,
                    manifest_artifact.notes_path,
                    *([manifest_artifact.receipt_path] if manifest_artifact.receipt_path else []),
                ]
            )
        manifest = create_manifest(
            tuple(path for path in inventory_paths if path is not None),
            subject_id=config["project"].get("name", root.name),
        )
        publication_phase = "inventory_created"
        for record, source in zip(manifest["artifacts"], inventory_paths, strict=True):
            if manifest_artifact is not None and source == manifest_artifact.path and manifest_out is not None:
                record["path"] = str(manifest_artifact.path)
            else:
                record["path"] = source.name
        manifest["integrity_sha256"] = _canonical_digest(manifest, "integrity_sha256")
        if validate_artifact("run-manifest-v1", manifest):
            raise AssessmentError("evidence manifest failed its packaged contract")
        _write_json(staging / "manifest.json", manifest)

        posture_findings = discovery["posture"]["findings"]
        scan_result = scan["result"]
        scan_violations = None if scan_result is None else len(scan_result["violations"])
        config_incomplete = (
            discovery.get("configuration_inspection", {}).get("summary", {}).get("incomplete", 0)
        )
        incomplete = (
            scan["status"] != "completed"
            or discovery["asset_inventory"].get("truncated", False)
            or bool(config_incomplete)
            or manifest_error is not None
        )
        has_findings = bool(posture_findings) or bool(scan_violations)
        disposition = "INCOMPLETE" if incomplete else ("REVIEW" if has_findings else "BASELINE")
        confidence = "LOW" if incomplete else ("MODERATE" if config_enabled else "LIMITED")
        next_actions = []
        if scan_result is None:
            next_actions.append(
                "Rerun with --scan-content to include consented static content analysis."
            )
        if not config_enabled:
            next_actions.append(
                "Rerun with --scan-content --inspect-config for redacted configuration structure coverage."
            )
        if posture_findings:
            next_actions.append(
                "Assign owners and review the environment posture findings in environment.json."
            )
        if scan_violations:
            next_actions.append(
                "Triage the static findings in project-scan.json before deployment."
            )
        next_actions.append(
            "Add harness runtime, task receipt, AISM, and Challenge evidence when applicable."
        )

        assessment: dict[str, Any] = {
            "schema_version": "safe2.project-assessment.v1",
            "assessment_id": f"safe2-assessment-{uuid.uuid4()}",
            "created_at": datetime.now(UTC).isoformat(),
            "subject": {"id": config["project"].get("name", root.name), "root": str(root)},
            "configuration": {
                "schema_version": config["schema_version"],
                "source": config_source,
                "profile": config["project"]["profile"],
            },
            "summary": {
                "disposition": disposition,
                "evidence_confidence": confidence,
                "harnesses_detected": discovery["summary"]["harnesses_detected"],
                "assets_inventoried": len(discovery["asset_inventory"]["assets"]),
                "environment_findings": len(posture_findings),
                "static_violations": scan_violations,
            },
            "coverage": [
                {
                    "surface": "environment_metadata",
                    "status": "incomplete"
                    if discovery["asset_inventory"].get("truncated", False)
                    else "complete",
                    "meaning": "Local metadata and recognized assets were inventoried within declared limits.",
                },
                {
                    "surface": "configuration_structure",
                    "status": "incomplete"
                    if config_incomplete
                    else "complete"
                    if config_enabled
                    else "not_requested",
                    "meaning": "Raw values are never emitted.",
                },
                {
                    "surface": "static_project_content",
                    "status": "complete" if scan["status"] == "completed" else scan["status"],
                    "meaning": "Content analysis requires explicit consent and remains incomplete when its traversal limit is reached.",
                },
                {
                    "surface": "runtime_and_cloud",
                    "status": "not_assessed",
                    "meaning": "No active harness, network, container, or cloud behavior was observed.",
                },
            ],
            "artifacts": {
                "environment": "environment.json",
                "project_scan": "project-scan.json",
                "manifest": "manifest.json",
                "card": "decision-card.md",
            },
            "next_actions": next_actions,
            "decision_scope": "human_review_support_only",
            "limitations": [
                "The workflow does not establish organizational maturity, framework conformance, certification, or deployment authorization.",
                "Unrequested and unavailable evidence remains explicit and cannot improve the disposition.",
            ],
        }
        assessment["integrity_sha256"] = _canonical_digest(assessment, "integrity_sha256")
        violations = validate_artifact("project-assessment-v1", assessment)
        if violations:
            raise AssessmentError("project assessment failed its packaged contract")
        _write_json(staging / "assessment.json", assessment)
        with (staging / "decision-card.md").open("x", encoding="utf-8", newline="\n") as handle:
            handle.write(_render_card(assessment))
        bundle_identity = staging.lstat()
        publication_phase = "assessment_created"
        try:
            os.replace(staging, selected_output)
        except FileExistsError as exc:
            raise AssessmentError(f"output directory already exists: {selected_output}") from exc
        publication_phase = "bundle_published"
        if manifest_artifact is not None:
            manifest_artifact = replace(
                manifest_artifact,
                path=(
                    manifest_artifact.path
                    if manifest_out is not None
                    else selected_output / "aisafe2-project-manifest-1.json"
                ),
                notes_path=selected_output / "manifest-collection-notes.json",
                receipt_path=(
                    selected_output / "manifest-receipt.json"
                    if manifest_artifact.receipt_path is not None
                    else None
                ),
            )
        return {
            "assessment": assessment,
            "output_dir": str(selected_output),
            "manifest_artifact": manifest_artifact,
            "manifest_error": manifest_error,
        }
    except BaseException:
        if (
            manifest_out_path is not None
            and external_manifest_identity is not None
            and publication_phase != "bundle_published"
        ):
            try:
                # The rename can succeed immediately before an interruption. A published
                # bundle still needs the external artifact listed in its sealed inventory.
                bundle_published = bundle_identity is not None and _matches_file_identity(
                    selected_output, bundle_identity
                )
                if not bundle_published:
                    reject_symlink_ancestry(manifest_out_path.parent)
                    if _matches_file_identity(manifest_out_path, external_manifest_identity):
                        publication_phase = "external_manifest_published"
                        manifest_out_path.unlink(missing_ok=True)
            except (OSError, ValueError):
                _write_partial_publication_receipt(
                    manifest_out_path, selected_output, publication_phase, external_manifest_identity
                )
        shutil.rmtree(staging, ignore_errors=True)
        raise

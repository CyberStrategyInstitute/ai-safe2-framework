from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import pytest
from click.testing import CliRunner

import safe2.assessment as assessment_module
import safe2.evidence.manifest as evidence_manifest
from safe2.cli import cli
from safe2.configuration import initialize_project
from safe2.contracts import validate_artifact
from safe2.evidence.manifest import (
    _canonical_digest,
    create_manifest,
    verify_assessment_bundle,
    verify_manifest,
)


def test_default_assessment_is_honestly_incomplete_without_content_consent(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# demo\n", encoding="utf-8")
    initialize_project(tmp_path, profile="local", project_name="demo")
    output = tmp_path / "evidence"
    result = CliRunner().invoke(
        cli, ["assess", str(tmp_path), "--output-dir", str(output), "--no-wsl"]
    )
    assert result.exit_code == 0, result.output
    assessment = json.loads((output / "assessment.json").read_text(encoding="utf-8"))
    scan = json.loads((output / "project-scan.json").read_text(encoding="utf-8"))
    assert assessment["summary"]["disposition"] == "INCOMPLETE"
    assert assessment["summary"]["static_violations"] is None
    assert scan["status"] == "not_requested"
    assert scan["content_read_locally"] is False
    assert not validate_artifact("project-assessment-v1", assessment)


def test_consented_assessment_writes_valid_sealed_bundle(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("# demo\n", encoding="utf-8")
    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "evidence"
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(tmp_path),
            "--output-dir",
            str(output),
            "--scan-content",
            "--inspect-config",
            "--no-wsl",
            "--format",
            "json",
        ],
    )
    assert result.exit_code == 0, result.output
    scan = json.loads((output / "project-scan.json").read_text(encoding="utf-8"))
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert scan["status"] == "completed"
    assert scan["content_read_locally"] is True
    assert not validate_artifact("project-scan-evidence-v1", scan)
    assert manifest["summary"] == {"artifacts": 2, "valid": 2, "invalid": 0}
    assert verify_manifest(manifest) == "valid"
    assert (
        (output / "decision-card.md")
        .read_text(encoding="utf-8")
        .startswith("# AI SAFE² Project Assessment Card")
    )
    assert not (output / ".incomplete").exists()
    assert {row["path"] for row in manifest["artifacts"]} == {
        "environment.json",
        "project-scan.json",
    }


def test_assessment_refuses_overwrite_and_preserves_first_bundle(tmp_path: Path) -> None:
    initialize_project(tmp_path, profile="local", project_name=None)
    output = tmp_path / "evidence"
    runner = CliRunner()
    first = runner.invoke(cli, ["assess", str(tmp_path), "--output-dir", str(output), "--no-wsl"])
    assert first.exit_code == 0, first.output
    original = (output / "assessment.json").read_bytes()
    second = runner.invoke(cli, ["assess", str(tmp_path), "--output-dir", str(output), "--no-wsl"])
    assert second.exit_code != 0
    assert "already exists" in second.output
    assert (output / "assessment.json").read_bytes() == original


def test_config_inspection_requires_explicit_content_consent(tmp_path: Path) -> None:
    initialize_project(tmp_path, profile="local", project_name=None)
    result = CliRunner().invoke(
        cli,
        ["assess", str(tmp_path), "--output-dir", str(tmp_path / "out"), "--inspect-config"],
    )
    assert result.exit_code != 0
    assert "requires explicit --scan-content consent" in result.output
    assert not (tmp_path / "out").exists()


def _manifest_assessment_args(project: Path, output: Path, *extra: str) -> list[str]:
    return [
        "assess",
        str(project),
        "--output-dir",
        str(output),
        "--manifest",
        "--scan-content",
        "--inspect-config",
        "--no-wsl",
        *extra,
    ]


def test_manifest_files_are_in_the_canonical_inventory_and_tampering_is_rejected(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    initialize_project(project, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    result = CliRunner().invoke(cli, _manifest_assessment_args(project, output))
    assert result.exit_code == 0, result.output

    inventory = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    records = {row["path"]: row for row in inventory["artifacts"]}
    for name in (
        "aisafe2-project-manifest-1.json",
        "manifest-collection-notes.json",
    ):
        assert name in records
        assert records[name]["status"] == "valid"
        assert records[name]["sha256"] == hashlib.sha256((output / name).read_bytes()).hexdigest()
    assert verify_assessment_bundle(output) == "valid"

    notes = output / "manifest-collection-notes.json"
    notes.write_bytes(notes.read_bytes() + b"tampered")
    assert verify_assessment_bundle(output) == "invalid"


def test_failed_requested_manifest_is_incomplete_and_retained_bundle_is_typed(
    tmp_path: Path,
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    initialize_project(project, profile="ci", project_name="demo")
    (project / ".mcp.json").write_text("{broken", encoding="utf-8")
    output = tmp_path / "bundle"

    result = CliRunner().invoke(cli, _manifest_assessment_args(project, output))

    assert result.exit_code != 0
    assessment = json.loads((output / "assessment.json").read_text(encoding="utf-8"))
    assert assessment["summary"]["disposition"] == "INCOMPLETE"
    status = json.loads((output / "manifest-collection-status.json").read_text(encoding="utf-8"))
    assert status["requested"] is True
    assert status["status"] == "failed"
    assert status["reason"] == "collection_failed"
    inventory = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    records = {row["path"]: row for row in inventory["artifacts"]}
    assert records["manifest-collection-status.json"]["status"] == "valid"
    assert verify_assessment_bundle(output) == "valid"


def test_recovering_a_published_manifest_rejects_ambiguous_json(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from safe2.manifest import workflow
    from safe2.manifest.collect import ManifestCollectionError
    from safe2.secure_io import PublishedCleanupError

    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    build = workflow.build_and_write

    def corrupt_after_build(*args, **kwargs):
        path = build(*args, **kwargs).path
        body = path.read_bytes()
        path.write_bytes(body.replace(b"{", b'{"manifest_version":"ambiguous",', 1))
        raise PublishedCleanupError(path, path.with_suffix(".tmp"), OSError("injected cleanup failure"))

    monkeypatch.setattr(workflow, "build_and_write", corrupt_after_build)

    with pytest.raises(ManifestCollectionError, match=r"aisafe2-project-manifest-1\.json: .*duplicate"):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True,
        )
    assert not output.exists()


@pytest.mark.parametrize(
    "change",
    ["valid", "missing", "uninventoried", "path", "digest", "seal", "contract", "large"],
)
def test_external_manifest_requires_a_validated_receipt(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, change: str
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    initialize_project(project, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"
    result = CliRunner().invoke(
        cli, _manifest_assessment_args(project, output, "--manifest-out", str(external))
    )
    assert result.exit_code == 0, result.output

    receipt_path = output / "manifest-receipt.json"
    receipt = json.loads(receipt_path.read_text(encoding="utf-8"))
    assert receipt["manifest_path"] == str(external)
    assert receipt["manifest_sha256"] == hashlib.sha256(external.read_bytes()).hexdigest()
    inventory_path = output / "manifest.json"
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    records = {row["path"]: row for row in inventory["artifacts"]}
    assert str(external) in records
    assert records[str(external)]["sha256"] == receipt["manifest_sha256"]
    if change == "valid":
        assert verify_manifest(inventory, bundle_dir=output) == "valid"
        assert verify_assessment_bundle(output) == "valid"
        external.write_bytes(external.read_bytes() + b"tampered")
        assert verify_manifest(inventory, bundle_dir=output) == "invalid"
        return

    if change == "missing":
        receipt_path.unlink()
    elif change == "uninventoried":
        inventory["artifacts"].remove(records[receipt_path.name])
        inventory["summary"]["artifacts"] -= 1
        inventory["summary"]["valid"] -= 1
    else:
        if change == "path":
            receipt["manifest_path"] = str(external.with_name("other.json"))
        elif change == "digest":
            receipt["manifest_sha256"] = "0" * 64
        elif change == "contract":
            receipt["unexpected"] = True
        receipt["integrity_sha256"] = (
            "0" * 64 if change == "seal" else _canonical_digest(receipt, "integrity_sha256")
        )
        raw = json.dumps(receipt).encode()
        if change == "large":
            raw += b" " * 100_000
        receipt_path.write_bytes(raw)
        records[receipt_path.name].update(sha256=hashlib.sha256(raw).hexdigest(), bytes=len(raw))
    inventory["integrity_sha256"] = _canonical_digest(inventory, "integrity_sha256")
    inventory_path.write_text(json.dumps(inventory), encoding="utf-8")

    real_read = evidence_manifest.read_regular_bounded

    def read_without_leaving_bundle(path: Path, *, limit: int) -> bytes:
        assert path.resolve().is_relative_to(output.resolve())
        return real_read(path, limit=limit)

    monkeypatch.setattr(evidence_manifest, "read_regular_bounded", read_without_leaving_bundle)
    assert verify_assessment_bundle(output) == "invalid"


@pytest.mark.parametrize(
    "manifest_out",
    [
        lambda output: output,
        lambda output: output / "nested" / "manifest.json",
        lambda output: output / "nested" / ".." / "manifest.json",
    ],
)
def test_manifest_out_equal_to_or_inside_bundle_is_rejected_before_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, manifest_out
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    initialize_project(project, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    collection_started = False

    def fail_if_collection_starts(*args, **kwargs):
        nonlocal collection_started
        collection_started = True
        raise AssertionError("collection must not start for a colliding manifest path")

    monkeypatch.setattr(assessment_module, "discover_local", fail_if_collection_starts)
    result = CliRunner().invoke(
        cli,
        _manifest_assessment_args(
            project, output, "--manifest-out", str(manifest_out(output))
        ),
    )

    assert result.exit_code != 0
    assert "inside the evidence bundle" in result.output
    assert collection_started is False
    assert not output.exists()


@pytest.mark.parametrize("failure_phase", ["inventory", "assessment", "bundle"])
def test_later_failure_removes_invocation_owned_external_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure_phase: str
) -> None:
    project = tmp_path / "project"
    project.mkdir()
    initialize_project(project, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"

    if failure_phase == "inventory":
        def fail_inventory(*args, **kwargs):
            raise assessment_module.AssessmentError("inventory failed")

        monkeypatch.setattr(assessment_module, "create_manifest", fail_inventory)
    elif failure_phase == "assessment":
        real_write_json = assessment_module._write_json

        def fail_assessment(path: Path, value: dict) -> None:
            if path.name == "assessment.json":
                raise assessment_module.AssessmentError("assessment failed")
            real_write_json(path, value)

        monkeypatch.setattr(assessment_module, "_write_json", fail_assessment)
    else:
        real_replace = os.replace

        def fail_bundle(source: str | bytes | os.PathLike, destination: str | bytes | os.PathLike) -> None:
            if Path(destination) == output:
                raise OSError("bundle publication failed")
            real_replace(source, destination)

        monkeypatch.setattr(assessment_module.os, "replace", fail_bundle)

    result = CliRunner().invoke(
        cli,
        _manifest_assessment_args(project, output, "--manifest-out", str(external)),
    )

    assert result.exit_code != 0
    assert not external.exists()
    assert not output.exists()


def _link_destination_matches(destination: str | Path, directory_fd: int | None, expected: Path) -> bool:
    if directory_fd is None:
        return Path(destination) == expected
    return destination == expected.name and os.path.samestat(os.fstat(directory_fd), expected.parent.stat())


@pytest.mark.parametrize("failure_point", ["link", "helper_return", "inventory"])
@pytest.mark.parametrize("failure", [KeyboardInterrupt, RuntimeError, OSError])
def test_external_publication_rolls_back_before_bundle_commit(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, failure_point: str, failure: type[BaseException]
) -> None:
    from safe2.manifest import workflow

    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"

    if failure_point == "link":
        real_link = os.link

        def link_then_fail(source, destination, *args, **kwargs):
            real_link(source, destination, *args, **kwargs)
            if _link_destination_matches(destination, kwargs.get("dst_dir_fd"), external):
                raise failure("injected after link")

        monkeypatch.setattr(os, "link", link_then_fail)
    elif failure_point == "helper_return":
        real_build = workflow.build_and_write

        def build_then_fail(*args, **kwargs):
            real_build(*args, **kwargs)
            raise failure("injected before helper return")

        monkeypatch.setattr(workflow, "build_and_write", build_then_fail)
    else:
        def fail_inventory(*args, **kwargs):
            assert external.is_file()
            raise failure("injected before inventory")

        monkeypatch.setattr(assessment_module, "create_manifest", fail_inventory)

    with pytest.raises(failure, match="injected"):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True, manifest_out=external,
        )

    assert not external.exists()
    assert not output.exists()
    assert not list(tmp_path.glob(".safe2-assess-*"))


@pytest.mark.parametrize("receipt_case", ["sealed-receipt", "reject-extra-field", "stale-sidecar"])
def test_external_manifest_cleanup_failure_enforces_partial_receipt_contract(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, receipt_case: str,
) -> None:
    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"
    stale_receipt = external.with_name("manifest.json.partial-receipt.json")
    stale_bytes = b'{"manifest_sha256":"' + b"0" * 64 + b'"}\n'
    if receipt_case == "stale-sidecar":
        external.parent.mkdir()
        stale_receipt.write_bytes(stale_bytes)
    contract = "partial-manifest-publication-receipt-v1"
    real_unlink = Path.unlink
    violations = []

    def fail_inventory(*args, **kwargs):
        assert external.is_file()
        raise assessment_module.AssessmentError("inventory failed")

    def fail_external_unlink(path: Path, missing_ok: bool = False) -> None:
        if path == external:
            raise PermissionError("external manifest cleanup failed")
        real_unlink(path, missing_ok=missing_ok)

    def validate_with_extra_field(name, artifact):
        if name == contract:
            artifact["unexpected"] = True
        errors = validate_artifact(name, artifact)
        if name == contract:
            violations.extend(errors)
        return errors

    monkeypatch.setattr(assessment_module, "create_manifest", fail_inventory)
    monkeypatch.setattr(Path, "unlink", fail_external_unlink)
    if receipt_case == "reject-extra-field":
        monkeypatch.setattr(assessment_module, "validate_artifact", validate_with_extra_field)

    with pytest.raises(assessment_module.AssessmentError, match="inventory failed"):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True, manifest_out=external,
        )

    assert external.is_file()
    assert not output.exists()
    assert not list(tmp_path.glob(".safe2-assess-*"))
    if receipt_case == "stale-sidecar":
        assert stale_receipt.read_bytes() == stale_bytes
    else:
        assert not stale_receipt.exists()
    receipts = list(external.parent.glob("safe2-*.partial-receipt.json"))
    if receipt_case == "reject-extra-field":
        assert [error["validator"] for error in violations] == ["additionalProperties"]
        assert receipts == []
    else:
        assert len(receipts) == 1
        receipt = json.loads(receipts[0].read_text(encoding="utf-8"))
        assert not validate_artifact(contract, receipt)
        integrity_sha256 = receipt.pop("integrity_sha256")
        assert receipt == {
            "schema_version": "safe2.partial-manifest-publication-receipt.v1",
            "status": "partial",
            "publication_phase": "external_manifest_published",
            "manifest_path": str(external),
            "bundle_path": str(output),
            "cleanup": "failed",
            "manifest_sha256": hashlib.sha256(external.read_bytes()).hexdigest(),
        }
        canonical = json.dumps(receipt, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        assert integrity_sha256 == hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def test_link_interrupt_with_cleanup_failure_seals_surviving_manifest(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"
    real_link = os.link
    real_unlink = Path.unlink

    def link_then_interrupt(source, destination, *args, **kwargs):
        real_link(source, destination, *args, **kwargs)
        if _link_destination_matches(destination, kwargs.get("dst_dir_fd"), external):
            raise KeyboardInterrupt("injected after external manifest link")

    def fail_external_unlink(path: Path, missing_ok: bool = False) -> None:
        if path == external:
            raise PermissionError("external manifest cleanup failed")
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(os, "link", link_then_interrupt)
    monkeypatch.setattr(Path, "unlink", fail_external_unlink)

    with pytest.raises(KeyboardInterrupt, match="injected after external manifest link"):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True, manifest_out=external,
        )

    assert external.is_file()
    receipts = list(external.parent.glob("safe2-*.partial-receipt.json"))
    assert len(receipts) == 1
    receipt = json.loads(receipts[0].read_text(encoding="utf-8"))
    assert receipt["publication_phase"] == "external_manifest_published"
    assert receipt["manifest_sha256"] == hashlib.sha256(external.read_bytes()).hexdigest()
    assert not validate_artifact("partial-manifest-publication-receipt-v1", receipt)


def test_replaced_external_manifest_cannot_receive_a_digest_receipt(tmp_path: Path) -> None:
    external = tmp_path / "external" / "manifest.json"
    external.parent.mkdir()
    external.write_bytes(b"original manifest")
    identity = external.lstat()
    replacement = tmp_path / "replacement.json"
    replacement.write_bytes(b"replacement manifest")
    os.replace(replacement, external)

    assert assessment_module._bounded_manifest_digest(external, identity) is None


def test_interrupt_at_bundle_commit_preserves_published_outputs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"
    real_replace = os.replace

    def replace_then_interrupt(source, destination, *args, **kwargs):
        real_replace(source, destination, *args, **kwargs)
        if destination == output:
            raise KeyboardInterrupt

    monkeypatch.setattr(os, "replace", replace_then_interrupt)
    with pytest.raises(KeyboardInterrupt):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True, manifest_out=external,
        )

    assert external.is_file()
    assert verify_assessment_bundle(output) == "valid"


def test_rollback_preserves_a_replacement_at_the_external_path(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch,
) -> None:
    initialize_project(tmp_path, profile="ci", project_name="demo")
    output = tmp_path / "bundle"
    external = tmp_path / "external" / "manifest.json"
    replacement = tmp_path / "replacement.json"
    replacement.write_bytes(b"other process's file")

    def replace_manifest_then_fail(*args, **kwargs):
        os.replace(replacement, external)
        raise OSError("injected after replacement")

    monkeypatch.setattr(assessment_module, "create_manifest", replace_manifest_then_fail)
    with pytest.raises(OSError, match="injected after replacement"):
        assessment_module.run_assessment(
            tmp_path, output_dir=output, config_path=None, scan_content=True,
            inspect_config=True, include_wsl=False, include_manifest=True, manifest_out=external,
        )

    assert external.read_bytes() == b"other process's file"
    assert not output.exists()


def test_bundle_verification_rejects_malformed_artifact_inventories(tmp_path: Path) -> None:
    artifact = tmp_path / "artifact.json"
    artifact.write_text("{}\n", encoding="utf-8")

    for malformed in ([], None, ["not-an-artifact-record"]):
        bundle = tmp_path / f"bundle-{len(str(malformed))}"
        bundle.mkdir()
        manifest = create_manifest((artifact,), subject_id="malformed-test")
        manifest["artifacts"] = malformed
        body = {key: value for key, value in manifest.items() if key != "integrity_sha256"}
        manifest["integrity_sha256"] = hashlib.sha256(
            json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest()
        (bundle / "manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )

        assert verify_assessment_bundle(bundle) == "invalid"

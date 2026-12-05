"""Exercise the NEXUS release selector and publication boundaries."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from scripts import check_nexus_release as release

ROOT = Path(__file__).resolve().parents[1]

VERSION = "0.6.0"
RECORD = {"schema_version": "nexus-sdk-release/v1", "version": VERSION}


def commit(root: Path) -> str:
    release.git(root, "add", "--all")
    release.git(
        root, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
        "commit", "--quiet", "-m", "Release selection fixture",
    )
    return release.git(root, "rev-parse", "HEAD").strip()


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, str]:
    release.git(tmp_path, "init", "--quiet")
    nexus = tmp_path / "NEXUS"
    (nexus / "releases").mkdir(parents=True)
    (nexus / "pyproject.toml").write_text(
        '[project]\nname = "nexus-a2a-sdk"\nversion = "0.6.0"\n', encoding="utf-8"
    )
    (nexus / "RELEASE-NOTES-v0.6.0.md").write_text("# Release notes\n", encoding="utf-8")
    return tmp_path, commit(tmp_path)


def write_record(root: Path, version: str, data: dict) -> None:
    (root / "NEXUS" / "releases" / f"{version}.json").write_text(json.dumps(data), encoding="utf-8")


def test_ordinary_change_selects_no_release(repo) -> None:
    root, before = repo
    (root / "NEXUS" / "README.md").write_text("Documentation only\n", encoding="utf-8")
    assert release.select_release(root, before, commit(root)) is None


def test_release_record_selects_existing_source_version(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    assert release.select_release(root, before, commit(root)) == VERSION


def test_existing_record_is_immutable(repo) -> None:
    root, _ = repo
    write_record(root, VERSION, RECORD)
    before = commit(root)
    write_record(root, VERSION, {})
    with pytest.raises(ValueError, match="immutable"):
        release.select_release(root, before, commit(root))


def test_multiple_records_are_refused(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    write_record(root, "0.7.0", {**RECORD, "version": "0.7.0"})
    with pytest.raises(ValueError, match="exactly one"):
        release.select_release(root, before, commit(root))


def test_package_version_mismatch_is_refused(repo) -> None:
    root, before = repo
    write_record(root, "0.7.0", {**RECORD, "version": "0.7.0"})
    (root / "NEXUS" / "RELEASE-NOTES-v0.7.0.md").write_text("# Release notes\n", encoding="utf-8")
    with pytest.raises(ValueError, match="distribution name and version"):
        release.select_release(root, before, commit(root))


def test_missing_notes_is_refused(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    (root / "NEXUS" / "RELEASE-NOTES-v0.6.0.md").unlink()
    with pytest.raises(ValueError, match="release record and notes"):
        release.select_release(root, before, commit(root))


def test_checkout_mismatch_is_refused(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    commit(root)
    with pytest.raises(ValueError, match="Checkout"):
        release.select_release(root, before, before)


def test_pypi_preflight_refuses_existing_and_older_version(monkeypatch) -> None:
    monkeypatch.setattr(release, "index_metadata", lambda _: {"releases": {"0.6.0": []}})
    with pytest.raises(ValueError, match="already has"):
        release.check_new_version("pypi", "0.6.0")
    with pytest.raises(ValueError, match="advance"):
        release.check_new_version("pypi", "0.5.0")
    release.check_new_version("pypi", "0.7.0")


def test_index_must_serve_verified_bytes(tmp_path, monkeypatch) -> None:
    files = []
    for name in ("nexus_a2a_sdk-0.6.0-py3-none-any.whl", "nexus_a2a_sdk-0.6.0.tar.gz"):
        data = name.encode()
        (tmp_path / name).write_bytes(data)
        files.append({"filename": name, "digests": {"sha256": hashlib.sha256(data).hexdigest()},
                      "yanked": False})
    monkeypatch.setattr(release, "index_metadata", lambda *_: {"urls": files})
    release.verify_files("pypi", VERSION, tmp_path, timeout=0)
    files[0]["digests"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="unexpected files or digests"):
        release.verify_files("pypi", VERSION, tmp_path, timeout=0)


def test_production_publish_is_bound_to_main_and_verified_before_tagging() -> None:
    path = ROOT / ".github/workflows/publish-nexus.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    triggers = workflow.get("on") or workflow[True]
    assert triggers["push"]["branches"] == ["main"]
    assert "release" not in triggers
    jobs = workflow["jobs"]
    assert jobs["publish-pypi"]["needs"] == ["select", "build", "qualify-native"]
    assert jobs["publish-pypi"]["environment"]["name"] == "nexus-pypi"
    assert "refs/heads/main" in jobs["publish-pypi"]["if"]
    assert "needs.select.outputs.version == needs.build.outputs.version" in jobs["publish-pypi"]["if"]
    assert "needs.qualify-native.result == 'success'" in jobs["publish-pypi"]["if"]
    build_steps = {step.get("name"): step for step in jobs["build"]["steps"]}
    dependency_check = build_steps["Install locked qualification dependencies"]
    assert "--require-hashes" in dependency_check["run"]
    assert "sdk/python/requirements-lock.txt" in dependency_check["run"]
    peer_check = build_steps["Verify installed wheel against the official A2A peer"]
    assert list(build_steps).index(peer_check["name"]) < list(build_steps).index("Upload verified distribution")
    assert "if" not in peer_check and not peer_check.get("continue-on-error")
    peer_installs = [line for line in peer_check["run"].splitlines() if "-m pip install" in line]
    assert len(peer_installs) == 1
    assert "--require-hashes --only-binary=:all:" in peer_installs[0]
    assert "sdk/python/requirements-a2a-lock.txt" in peer_installs[0]
    assert 'test_official_a2a_rest_binding_over_https' in peer_check["run"]
    policy_check = build_steps["Run NEXUS tests and verify APAY and MCP coverage"]
    assert "if" not in policy_check and not policy_check.get("continue-on-error")
    assert "test_apay_agency_check" in policy_check["run"]
    assert "test_mcp_adapter_authz" in policy_check["run"]
    assert 'case.find("skipped")' in policy_check["run"]
    assert "id-token" not in workflow["permissions"]
    assert {name for name, job in jobs.items() if "id-token" in job.get("permissions", {})} == {
        "publish-pypi", "publish-testpypi"
    }
    assert "!cancelled()" in jobs["publish-testpypi"]["if"]
    assert "needs.build.result == 'success'" in jobs["publish-testpypi"]["if"]
    assert jobs["publish-testpypi"]["needs"] == ["build", "qualify-native"]
    assert "needs.qualify-native.result == 'success'" in jobs["publish-testpypi"]["if"]
    assert jobs["qualify-native"]["needs"] == "build"
    native_steps = jobs["qualify-native"]["steps"]
    assert any(step.get("with", {}).get("name") == "nexus-dist" for step in native_steps)
    native_check = next(step for step in native_steps if "verify_install.py" in step.get("run", ""))
    assert "--mode native-runtime" not in native_check["run"]
    assert "--require-hashes" in native_check["run"]
    assert "NEXUS/sdk/python/requirements-lock.txt" in native_check["run"]
    assert "verify-index" in jobs["github-release"]["needs"]
    assert "needs.verify-index.result == 'success'" in jobs["github-release"]["if"]
    assert jobs["github-release"]["permissions"] == {"contents": "write"}


def test_release_validation_uses_pr_base_even_when_synchronize_has_before() -> None:
    path = ROOT / ".github/workflows/publish-nexus.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    intent = next(step for step in workflow["jobs"]["select"]["steps"] if step.get("id") == "intent")
    assert intent["env"]["BEFORE"] == (
        "${{ github.event_name == 'pull_request' && github.event.pull_request.base.sha || github.event.before }}"
    )

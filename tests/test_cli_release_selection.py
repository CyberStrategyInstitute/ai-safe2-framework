"""Exercise the CLI release selector and publication boundaries."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest
import yaml

from scripts import check_cli_release as release

ROOT = Path(__file__).resolve().parents[1]
VERSION = "1.1.1"
RECORD = {"schema_version": "safe2-cli-release/v1", "version": VERSION}


def commit(root: Path) -> str:
    release.git(root, "add", "--all")
    release.git(
        root,
        "-c",
        "user.name=Fixture",
        "-c",
        "user.email=fixture@example.invalid",
        "commit",
        "--quiet",
        "-m",
        "Release selection fixture",
    )
    return release.git(root, "rev-parse", "HEAD").strip()


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, str]:
    release.git(tmp_path, "init", "--quiet")
    (tmp_path / "safe2" / "releases").mkdir(parents=True)
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "ai-safe2"\nversion = "1.1.1"\n', encoding="utf-8"
    )
    (tmp_path / "safe2" / "RELEASE-NOTES-v1.1.1.md").write_text("# Release notes\n", encoding="utf-8")
    return tmp_path, commit(tmp_path)


def write_record(root: Path, version: str, data: dict) -> None:
    (root / "safe2" / "releases" / f"{version}.json").write_text(json.dumps(data), encoding="utf-8")


def test_ordinary_change_selects_no_release(repo) -> None:
    root, before = repo
    (root / "safe2" / "README.md").write_text("Documentation only\n", encoding="utf-8")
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
    write_record(root, "1.2.0", {**RECORD, "version": "1.2.0"})
    with pytest.raises(ValueError, match="exactly one"):
        release.select_release(root, before, commit(root))


def test_package_version_mismatch_is_refused(repo) -> None:
    root, before = repo
    write_record(root, "1.2.0", {**RECORD, "version": "1.2.0"})
    (root / "safe2" / "RELEASE-NOTES-v1.2.0.md").write_text("# Release notes\n", encoding="utf-8")
    with pytest.raises(ValueError, match="distribution name and version"):
        release.select_release(root, before, commit(root))


def test_missing_notes_is_refused(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    (root / "safe2" / "RELEASE-NOTES-v1.1.1.md").unlink()
    with pytest.raises(ValueError, match="release record and notes"):
        release.select_release(root, before, commit(root))


def test_duplicate_record_fields_are_refused(repo) -> None:
    root, before = repo
    path = root / "safe2" / "releases" / f"{VERSION}.json"
    path.write_text(
        '{"schema_version":"safe2-cli-release/v1","version":"1.1.1","version":"1.1.1"}',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="Duplicate release record field"):
        release.select_release(root, before, commit(root))


def test_checkout_mismatch_is_refused(repo) -> None:
    root, before = repo
    write_record(root, VERSION, RECORD)
    commit(root)
    with pytest.raises(ValueError, match="Checkout"):
        release.select_release(root, before, before)


def test_pypi_preflight_refuses_existing_and_older_version(monkeypatch) -> None:
    monkeypatch.setattr(release, "index_metadata", lambda _: {"releases": {"1.1.1": []}})
    with pytest.raises(ValueError, match="already has"):
        release.check_new_version("pypi", "1.1.1")
    with pytest.raises(ValueError, match="advance"):
        release.check_new_version("pypi", "1.0.1")
    release.check_new_version("pypi", "1.2.0")


def test_index_must_serve_verified_bytes(tmp_path, monkeypatch) -> None:
    files = []
    for name in ("ai_safe2-1.1.1-py3-none-any.whl", "ai_safe2-1.1.1.tar.gz"):
        data = name.encode()
        (tmp_path / name).write_bytes(data)
        files.append(
            {
                "filename": name,
                "digests": {"sha256": hashlib.sha256(data).hexdigest()},
                "yanked": False,
            }
        )
    monkeypatch.setattr(release, "index_metadata", lambda *_: {"urls": files})
    release.verify_files("pypi", VERSION, tmp_path, timeout=0)
    files[0]["digests"]["sha256"] = "0" * 64
    with pytest.raises(ValueError, match="unexpected files or digests"):
        release.verify_files("pypi", VERSION, tmp_path, timeout=0)


def test_production_publish_is_bound_to_main_and_verified_before_tagging() -> None:
    path = ROOT / ".github/workflows/publish.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    triggers = workflow.get("on") or workflow[True]
    assert triggers["push"]["branches"] == ["main"]
    assert "release" not in triggers
    jobs = workflow["jobs"]
    assert jobs["publish-pypi"]["needs"] == ["select", "build"]
    assert jobs["publish-pypi"]["environment"]["name"] == "pypi"
    assert "refs/heads/main" in jobs["publish-pypi"]["if"]
    assert "needs.select.outputs.version == needs.build.outputs.version" in jobs["publish-pypi"]["if"]
    assert "id-token" not in workflow["permissions"]
    assert {name for name, job in jobs.items() if "id-token" in job.get("permissions", {})} == {
        "publish-pypi",
        "publish-testpypi",
    }
    assert "!cancelled()" in jobs["publish-testpypi"]["if"]
    assert "needs.build.result == 'success'" in jobs["publish-testpypi"]["if"]
    assert "verify-index" in jobs["github-release"]["needs"]
    assert "needs.verify-index.result == 'success'" in jobs["github-release"]["if"]
    assert jobs["github-release"]["permissions"] == {"contents": "write"}
    release_step = next(
        step for step in jobs["github-release"]["steps"] if step.get("name", "").startswith("Tag")
    )
    assert "--latest" in release_step["run"]
    assert "--latest=false" not in release_step["run"]


def test_release_validation_uses_pr_base_even_when_synchronize_has_before() -> None:
    workflow = yaml.safe_load((ROOT / ".github/workflows/publish.yml").read_text(encoding="utf-8"))
    intent = next(step for step in workflow["jobs"]["select"]["steps"] if step.get("id") == "intent")
    assert intent["env"]["BEFORE"] == (
        "${{ github.event_name == 'pull_request' && github.event.pull_request.base.sha || github.event.before }}"
    )

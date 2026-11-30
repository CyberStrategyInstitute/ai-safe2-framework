"""CLI behavior of `safe2 assess --manifest`: consent gate, no network by default, output location."""

from __future__ import annotations

import json
import os
import socket
import sys
from pathlib import Path

import pytest
from assess_manifest_support import (
    TARVIN_KEY,
    build_golden_project,
    bundle_text,
    init_project,
    isolate_home,
)
from click.testing import CliRunner

from safe2.cli import cli
from safe2.commands.assess import assess_command
from safe2.manifest import post as post_module
from safe2.manifest.workflow import ManifestArtifact

CONSENT = ["--scan-content", "--inspect-config"]
CONSENT_MESSAGE = "--manifest requires explicit --scan-content and --inspect-config consent"
LEGACY_TIER_FLAG = "--" + "pro"


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    isolate_home(monkeypatch, tmp_path / "home")
    root = tmp_path / "project"
    build_golden_project(root)
    init_project(root)
    return root


@pytest.fixture
def no_sockets(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Any attempt to create a socket, resolve a name, or connect fails the test."""
    attempts: list[str] = []

    class Forbidden:
        def __init__(self, *args, **kwargs) -> None:
            attempts.append("socket")
            raise AssertionError("a socket was opened")

    def forbidden(*args, **kwargs):
        attempts.append("network call")
        raise AssertionError("a network call was made")

    monkeypatch.setattr(socket, "socket", Forbidden)
    monkeypatch.setattr(socket, "create_connection", forbidden)
    monkeypatch.setattr(socket, "getaddrinfo", forbidden)
    return attempts


@pytest.mark.parametrize("flags", [[], ["--scan-content"], ["--inspect-config"]])
def test_manifest_without_both_consent_flags_fails_closed_and_reads_nothing(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_sockets, flags: list[str]
) -> None:
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", TARVIN_KEY)
    calls: list[str] = []

    def record(name: str):
        def inner(*args, **kwargs):
            calls.append(name)
            raise AssertionError(f"{name} ran without consent")

        return inner

    monkeypatch.setattr("safe2.commands.assess.run_assessment", record("run_assessment"))
    monkeypatch.setattr("safe2.manifest.collect.read_regular_bounded", record("read_regular_bounded"))
    monkeypatch.setattr("safe2.manifest.workflow.build_and_write", record("build_and_write"))
    monkeypatch.setattr("safe2.commands.assess.build_and_write", record("build_and_write"))
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", "--post", *flags, "--output-dir", str(out)])
    assert result.exit_code != 0
    assert CONSENT_MESSAGE in result.output
    assert calls == [] and no_sockets == []
    assert not out.exists() and not (project / ".safe2" / "evidence").exists()
    assert TARVIN_KEY not in result.output


def test_consent_message_matches_the_existing_consent_gate_wording(project: Path, tmp_path: Path) -> None:
    existing = CliRunner().invoke(
        cli, ["assess", str(project), "--inspect-config", "--output-dir", str(tmp_path / "x")]
    )
    assert "requires explicit --scan-content consent" in existing.output
    manifest = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", "--output-dir", str(tmp_path / "y")]
    )
    assert "requires explicit --scan-content" in manifest.output
    assert "--inspect-config consent" in manifest.output


def test_post_and_manifest_out_require_manifest(project: Path, tmp_path: Path) -> None:
    runner = CliRunner()
    for extra in (
        ["--post"],
        ["--manifest-out", str(tmp_path / "m.json")],
        ["--post-target", "staging"],
    ):
        result = runner.invoke(cli, ["assess", str(project), *CONSENT, *extra, "--output-dir", str(tmp_path / "o")])
        assert result.exit_code == 2
        assert "require --manifest" in result.output
        assert not (tmp_path / "o").exists()


def test_staging_target_requires_post(project: Path, tmp_path: Path) -> None:
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--post-target",
            "staging",
            "--output-dir",
            str(tmp_path / "o"),
        ],
    )
    assert result.exit_code == 2
    assert "--post-target staging requires --post" in result.output
    assert not (tmp_path / "o").exists()


def test_legacy_tier_flag_is_not_an_alias(project: Path, tmp_path: Path) -> None:
    runner = CliRunner()
    result = runner.invoke(
        cli,
        ["assess", str(project), LEGACY_TIER_FLAG, *CONSENT, "--output-dir", str(tmp_path / "o")],
    )
    assert result.exit_code == 2
    assert "No such option" in result.output
    help_text = runner.invoke(cli, ["assess", "--help"]).output
    assert "--manifest" in help_text
    assert LEGACY_TIER_FLAG not in help_text
    assert not (tmp_path / "o").exists()


def test_manifest_without_post_opens_no_sockets_even_with_a_key_in_the_environment(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_sockets
) -> None:
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", TARVIN_KEY)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code == 0, result.output
    assert no_sockets == []
    assert (out / "aisafe2-project-manifest-1.json").is_file()
    assert "Nothing was sent" in result.output
    assert TARVIN_KEY not in result.output + bundle_text(out)


@pytest.mark.parametrize(
    ("target_args", "key_env"),
    [([], "SAFE2_MCP_PRO_KEY"), (["--post-target", "staging"], "SAFE2_MCP_PRO_STAGING_KEY")],
)
def test_post_without_a_key_prints_the_path_and_rerun_guidance_and_exits_nonzero(
    project: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    no_sockets,
    target_args: list[str],
    key_env: str,
) -> None:
    if target_args:
        monkeypatch.setenv("SAFE2_MCP_PRO_KEY", TARVIN_KEY)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--post", *target_args, "--output-dir", str(out)]
    )
    assert result.exit_code == 1, result.output
    assert no_sockets == []
    manifest_path = out / "aisafe2-project-manifest-1.json"
    assert manifest_path.is_file()
    assert f"Manifest: {manifest_path}" in result.output
    assert f"{key_env} is not set; nothing was sent." in result.output
    assert "UNSIGNED" in result.output
    assert f"Set {key_env} in your environment and rerun the CLI." in result.output
    assert TARVIN_KEY not in result.output
    for fragment in ("curl", "jq -n", "--variable %", "--expand-header"):
        assert fragment not in result.output
    if target_args:
        assert "SAFE2_MCP_PRO_KEY" not in result.output


def test_post_without_a_key_in_json_format_reports_the_skip(project: Path, tmp_path: Path, no_sockets) -> None:
    result = CliRunner().invoke(
        cli,
        ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--post", "--format", "json", "--output-dir", str(tmp_path / "b")],
    )
    assert result.exit_code == 1, result.output
    assert no_sockets == []
    payload = json.loads(result.output)
    assert payload["post"]["status"] == "skipped_no_key" and payload["post"]["sent"] is False
    assert payload["post"]["target"] == "production"
    assert "manual_call" not in payload["post"]
    post_summary = json.dumps(payload["post"])
    for fragment in ("curl", "jq -n", "--variable %", "--expand-header"):
        assert fragment not in post_summary
    assert payload["manifest"]["signed"] is False and payload["manifest"]["schema_validated"] is True
    assert payload["manifest"]["agents"] == 5 and payload["manifest"]["mcp_servers"] == 3


def test_staging_target_uses_only_the_staging_key_and_fixed_endpoint(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    staging_key = "as2k_" + "s" * 32
    production_key = "as2k_" + "p" * 32
    monkeypatch.setenv("SAFE2_MCP_PRO_STAGING_KEY", staging_key)
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", production_key)
    observed: dict[str, object] = {}
    manifest = {
        "manifest_version": "aisafe2-project-manifest/1",
        "agents": [],
        "mcp_servers": [],
        "config_files": [],
    }
    artifact = ManifestArtifact(
        manifest=manifest,
        path=tmp_path / "manifest.json",
        sha256="a" * 64,
        notes_path=tmp_path / "notes.json",
    )

    def fake_assessment(*args, **kwargs):
        return {
            "assessment": {
                "summary": {
                    "disposition": "REVIEW",
                    "evidence_confidence": "PARTIAL",
                    "harnesses_detected": 0,
                    "environment_findings": 0,
                    "static_violations": None,
                }
            },
            "output_dir": str(tmp_path / "staging-bundle"),
            "manifest_artifact": artifact,
        }

    def record_post(manifest, *, key, endpoint):
        observed.update(manifest=manifest, key=key, endpoint=endpoint)
        return post_module.PostOutcome(
            "ok",
            200,
            structured={"applied": True, "manifest": {"source": "cli"}},
        )

    monkeypatch.setattr("safe2.commands.assess.run_assessment", fake_assessment)
    monkeypatch.setattr("safe2.commands.assess.post_manifest", record_post)
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--post",
            "--post-target",
            "staging",
            "--format",
            "json",
            "--output-dir",
            str(tmp_path / "staging-bundle"),
        ],
    )

    assert result.exit_code == 0, result.output
    payload = json.loads(result.output)
    assert observed["key"] == staging_key
    assert observed["key"] != production_key
    assert observed["endpoint"] == post_module.STAGING_ENDPOINT
    assert payload["post"]["target"] == "staging"
    assert payload["post"]["endpoint"] == post_module.STAGING_ENDPOINT


def test_a_malformed_key_is_rejected_before_anything_is_read_and_is_never_echoed(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, no_sockets
) -> None:
    secret = "not-an-as2k-key-SENTINELBADKEY"
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", secret)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--post", "--output-dir", str(out)]
    )
    assert result.exit_code != 0
    assert "SAFE2_MCP_PRO_KEY is set but is not an as2k_" in result.output
    assert secret not in result.output and "SENTINELBADKEY" not in result.output
    assert not out.exists() and no_sockets == []


def test_the_key_cannot_be_supplied_on_the_command_line_or_through_a_click_envvar(project: Path, tmp_path: Path) -> None:
    for option in ("--key", "--api-key", "--token", "--manifest-key"):
        result = CliRunner().invoke(
            cli, ["assess", str(project), "--manifest", *CONSENT, option, TARVIN_KEY, "--output-dir", str(tmp_path / "z")]
        )
        assert result.exit_code == 2 and "No such option" in result.output
        assert TARVIN_KEY not in result.output
        assert not (tmp_path / "z").exists()
    assert all(param.envvar is None for param in assess_command.params)
    help_text = CliRunner().invoke(cli, ["assess", "--help"]).output
    assert "SAFE2_MCP_PRO_KEY" in help_text  # documented as an environment variable only
    assert not any(option in help_text for option in ("--key", "--api-key", "--token"))


def test_manifest_out_writes_there_relative_to_the_caller_and_refuses_overwrite(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    caller = tmp_path / "caller"
    caller.mkdir()
    monkeypatch.chdir(caller)
    bundle = tmp_path / "bundle"
    args = ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--manifest-out", "out/manifest.json", "--output-dir", str(bundle)]
    result = CliRunner().invoke(cli, args)
    assert result.exit_code == 0, result.output
    written = caller / "out" / "manifest.json"
    assert json.loads(written.read_text(encoding="utf-8"))["manifest_version"] == "aisafe2-project-manifest/1"
    assert not (bundle / "aisafe2-project-manifest-1.json").exists()
    assert (bundle / "manifest-collection-notes.json").is_file()  # explanations stay in the bundle
    original = written.read_bytes()
    again = CliRunner().invoke(cli, [*args[:-1], str(tmp_path / "bundle2")])
    assert again.exit_code != 0 and "already exists" in again.output
    assert written.read_bytes() == original


def test_manifest_out_dangling_symlink_is_refused_without_creating_target(
    project: Path, tmp_path: Path
) -> None:
    target = tmp_path / "outside" / "manifest.json"
    link = tmp_path / "manifest-link.json"
    link.symlink_to(target)
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--manifest-out",
            str(link),
            "--output-dir",
            str(tmp_path / "bundle"),
        ],
    )
    assert result.exit_code != 0
    assert not target.exists()
    assert link.is_symlink()


def test_manifest_out_symlinked_parent_is_refused(
    project: Path, tmp_path: Path
) -> None:
    real_parent = tmp_path / "real-parent"
    real_parent.mkdir()
    linked_parent = tmp_path / "linked-parent"
    linked_parent.symlink_to(real_parent, target_is_directory=True)
    target = linked_parent / "manifest.json"
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--manifest-out",
            str(target),
            "--output-dir",
            str(tmp_path / "bundle"),
        ],
    )
    assert result.exit_code != 0
    assert not (real_parent / "manifest.json").exists()


@pytest.mark.parametrize("manifest_out_kind", ["parent", "dotdot"])
def test_manifest_out_containment_rejects_paths_resolving_into_bundle(
    project: Path, tmp_path: Path, manifest_out_kind: str
) -> None:
    bundle = tmp_path / "bundle"
    if manifest_out_kind == "parent":
        alias = tmp_path / "bundle-alias"
        alias.symlink_to(bundle, target_is_directory=True)
        manifest_out = alias / "manifest.json"
    else:
        manifest_out = bundle / "nested" / ".." / "manifest.json"
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--manifest-out",
            str(manifest_out),
            "--output-dir",
            str(bundle),
        ],
    )
    assert result.exit_code != 0
    assert "inside the evidence bundle path" in result.output
    assert not bundle.exists()


def test_manifest_out_cannot_be_the_collection_notes_path(project: Path, tmp_path: Path) -> None:
    bundle = tmp_path / "bundle"
    notes = bundle / "manifest-collection-notes.json"
    args = ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)]
    result = CliRunner().invoke(cli, [*args, "--manifest-out", str(notes)])
    assert result.exit_code != 0
    assert "collection notes" in result.output and "--manifest-out" in result.output
    assert not notes.exists()  # nothing was written to the colliding path
    assert not (bundle / "aisafe2-project-manifest-1.json").exists()


def fail_writing(monkeypatch, filename: str) -> None:
    from safe2.manifest import workflow

    real = workflow.write_new_atomic

    def fail(path: Path, content: bytes, **kwargs) -> None:
        if path.name == filename:
            raise OSError("disk full")
        real(path, content, **kwargs)

    monkeypatch.setattr(workflow, "write_new_atomic", fail)


def test_a_notes_write_failure_leaves_no_manifest_and_says_so(project: Path, tmp_path: Path, monkeypatch) -> None:
    from safe2.manifest import workflow

    fail_writing(monkeypatch, workflow.NOTES_FILENAME)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)])
    assert result.exit_code != 0
    assert "no manifest was written" in result.output and "disk full" in result.output
    assert not (bundle / workflow.MANIFEST_FILENAME).exists()
    assert not (bundle / workflow.NOTES_FILENAME).exists()


def test_a_manifest_write_failure_removes_the_notes_written_before_it(project: Path, tmp_path: Path, monkeypatch) -> None:
    from safe2.manifest import workflow

    fail_writing(monkeypatch, workflow.MANIFEST_FILENAME)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)])
    assert result.exit_code != 0
    assert "no manifest was written" in result.output and "disk full" in result.output
    assert not (bundle / workflow.MANIFEST_FILENAME).exists()
    assert not (bundle / workflow.NOTES_FILENAME).exists()  # nothing from the failed run is left behind


def test_an_existing_manifest_out_fails_the_run_and_leaves_no_notes_behind(project: Path, tmp_path: Path) -> None:
    from safe2.manifest import workflow

    target = tmp_path / "elsewhere" / "manifest.json"
    target.parent.mkdir()
    target.write_bytes(b"{}")
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle), "--manifest-out", str(target)]
    )
    assert result.exit_code != 0
    assert target.read_bytes() == b"{}"  # the caller's file is untouched
    assert not (bundle / workflow.NOTES_FILENAME).exists() and not (bundle / workflow.MANIFEST_FILENAME).exists()


def test_an_existing_notes_file_is_never_removed_by_a_failed_run(project: Path, tmp_path: Path) -> None:
    from safe2.manifest import workflow

    bundle = tmp_path / "bundle"
    args = ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)]
    first = CliRunner().invoke(cli, args)
    assert first.exit_code == 0
    kept = (bundle / workflow.NOTES_FILENAME).read_bytes()
    # A second run into the same bundle may not clobber the first run's files.
    assert CliRunner().invoke(cli, args).exit_code != 0
    assert (bundle / workflow.NOTES_FILENAME).read_bytes() == kept


def test_a_collection_failure_keeps_the_bundle_writes_no_manifest_and_names_the_next_step(
    project: Path, tmp_path: Path
) -> None:
    (project / ".mcp.json").write_text("{broken", encoding="utf-8")
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code != 0
    assert ".mcp.json: not a valid JSON object" in result.output
    assert f"bundle was kept at {out}" in result.output and "new --output-dir" in result.output
    assert (out / "assessment.json").is_file()
    assert not (out / "aisafe2-project-manifest-1.json").exists()


def test_agent_frontmatter_that_names_a_read_key_without_a_colon_fails_cleanly_not_with_a_traceback(
    project: Path, tmp_path: Path
) -> None:
    agents = project / ".claude" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "broken.md").write_text("---\ntools\n  - Bash\n---\nbody\n", encoding="utf-8")
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code == 1
    assert isinstance(result.exception, SystemExit), repr(result.exception)
    assert ".claude/agents/broken.md" in result.output and "without a `:`" in result.output
    assert f"bundle was kept at {out}" in result.output
    assert (out / "assessment.json").is_file()
    assert not (out / "aisafe2-project-manifest-1.json").exists()
    assert not (out / "manifest-collection-notes.json").exists()


def test_a_truncated_inventory_stops_the_manifest_but_not_the_ordinary_assessment(tmp_path: Path, monkeypatch) -> None:
    isolate_home(monkeypatch, tmp_path / "home")
    root = tmp_path / "project"
    for index in range(12):
        (root / "src").mkdir(parents=True, exist_ok=True)
        (root / "src" / f"f{index}.py").write_text("x = 1\n", encoding="utf-8")
    init_project(root, max_files=5)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(root), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code != 0 and "limits.max_files" in result.output
    assert not (out / "aisafe2-project-manifest-1.json").exists()


def test_ordinary_assess_output_and_options_are_unchanged_without_manifest(
    project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code == 0, result.output
    assert "Project Manifest" not in result.output
    assert not (out / "aisafe2-project-manifest-1.json").exists()
    assert not (out / "manifest-collection-notes.json").exists()


def fail_removing_staging_file(monkeypatch, final_name: str) -> None:
    """Make removing the staging hard link of `final_name` fail, after the real publish succeeded."""
    real = os.unlink

    def unlink(path, *, dir_fd=None) -> None:
        name = Path(path).name
        if name.startswith(f".{final_name}.") and name.endswith(".tmp"):
            raise PermissionError("staging file is locked")
        real(path, dir_fd=dir_fd)

    monkeypatch.setattr(os, "unlink", unlink)


def test_a_staging_cleanup_failure_after_the_manifest_is_published_keeps_manifest_and_notes(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    from safe2.manifest import workflow

    fail_removing_staging_file(monkeypatch, workflow.MANIFEST_FILENAME)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)])
    manifest = bundle / workflow.MANIFEST_FILENAME
    assert result.exit_code != 0
    assert manifest.is_file() and json.loads(manifest.read_bytes())["manifest_version"]
    assert (bundle / workflow.NOTES_FILENAME).is_file()  # the notes explaining the manifest stay with it
    assert "no manifest was written" not in result.output
    assert str(manifest) in result.output and "staging file" in result.output
    assert "staging file is locked" in result.output


def test_external_manifest_cleanup_failure_recovers_the_published_external_file(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    from safe2.manifest import workflow

    external = tmp_path / "external" / "published-manifest.json"
    fail_removing_staging_file(monkeypatch, external.name)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--manifest-out",
            str(external),
            "--output-dir",
            str(bundle),
        ],
    )

    assert result.exit_code != 0
    assert external.is_file()
    assert (bundle / workflow.NOTES_FILENAME).is_file()
    assert (bundle / workflow.RECEIPT_FILENAME).is_file()
    assert "no manifest was written" not in result.output
    assert str(external) in result.output and "staging file" in result.output


def test_receipt_cleanup_failure_is_not_reported_as_a_published_manifest(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    from safe2.manifest import workflow

    external = tmp_path / "external" / "manifest.json"
    fail_removing_staging_file(monkeypatch, workflow.RECEIPT_FILENAME)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli,
        [
            "assess",
            str(project),
            "--manifest",
            *CONSENT,
            "--no-wsl",
            "--manifest-out",
            str(external),
            "--output-dir",
            str(bundle),
        ],
    )

    assert result.exit_code != 0
    assert "no manifest was written" in result.output
    assert not external.exists()
    assert not (bundle / workflow.NOTES_FILENAME).exists()
    assert not (bundle / workflow.RECEIPT_FILENAME).exists()


def test_a_staging_cleanup_failure_on_the_notes_leaves_no_manifest_and_no_notes(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    from safe2.manifest import workflow

    fail_removing_staging_file(monkeypatch, workflow.NOTES_FILENAME)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)])
    assert result.exit_code != 0
    assert "no manifest was written" in result.output and "staging file is locked" in result.output
    assert "The manifest was written to" not in result.output
    assert not (bundle / workflow.MANIFEST_FILENAME).exists()
    assert not (bundle / workflow.NOTES_FILENAME).exists()


def test_a_staging_cleanup_failure_never_sends_anything(project: Path, tmp_path: Path, monkeypatch) -> None:
    from safe2.manifest import workflow

    fail_removing_staging_file(monkeypatch, workflow.MANIFEST_FILENAME)
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", "as2k_" + "a" * 32)

    def no_network(*args, **kwargs):
        raise AssertionError("must not post after a failed local write")

    monkeypatch.setattr(post_module, "post_manifest", no_network)
    monkeypatch.setattr("safe2.commands.assess.post_manifest", no_network, raising=False)
    bundle = tmp_path / "bundle"
    result = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", "--post", *CONSENT, "--no-wsl", "--output-dir", str(bundle)]
    )
    assert result.exit_code != 0
    assert "Nothing was sent" in result.output


def test_an_existing_manifest_still_removes_the_notes_written_by_the_failed_run(
    project: Path, tmp_path: Path
) -> None:
    from safe2.manifest import workflow

    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / workflow.MANIFEST_FILENAME).write_bytes(b"{}")  # somebody else's file already there
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)])
    assert result.exit_code != 0
    assert (bundle / workflow.MANIFEST_FILENAME).read_bytes() == b"{}"
    assert not (bundle / workflow.NOTES_FILENAME).exists()


# --- a project-controlled file name is encoded before it reaches the terminal (class C8) ---------

_HOSTILE_NAMES = ["a\x1b[31mred", "a\n::error::forged", "a\r\n## heading", "a\u202eevil", "a\u200bzw", "a\x07bell"]


@pytest.mark.parametrize("hostile", _HOSTILE_NAMES)
def test_a_collection_error_never_prints_control_or_format_characters_from_a_path(
    project: Path, tmp_path: Path, monkeypatch, hostile: str
) -> None:
    from safe2.manifest import workflow
    from safe2.manifest.collect import ManifestCollectionError

    def failing(*args, **kwargs):
        raise ManifestCollectionError(f".claude/agents/{hostile}.md: frontmatter repeats `tools`")

    monkeypatch.setattr(workflow, "collect_manifest", failing)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code == 1
    message = next(line for line in result.output.splitlines() if "frontmatter repeats" in line)
    assert all(character.isprintable() for character in message), repr(message)
    assert not any(line.startswith(("::", "## ")) for line in result.output.splitlines())
    assert any(escape in message for escape in ("\\u", "\\x", "\\n"))  # escaped visibly, not dropped


def test_duplicate_key_recovery_error_with_hostile_path_is_encoded_at_cli_boundary(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    from safe2.manifest.collect import parse_json_object

    hostile = "agent\n::workflow-command\x1b[31m"

    def failing(*args, **kwargs):
        parse_json_object(b'{"tools": 1, "tools": 2}', hostile)

    monkeypatch.setattr("safe2.commands.assess.run_assessment", failing)
    result = CliRunner().invoke(
        cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(tmp_path / "out")]
    )
    assert result.exit_code == 1
    message = next(line for line in result.output.splitlines() if "not a valid JSON object" in line)
    assert "agent\\n::workflow-command\\x1b[31m" in message
    assert "\x1b" not in result.output
    assert not any(line.startswith("::workflow-command") for line in result.output.splitlines())


@pytest.mark.skipif(sys.platform == "win32", reason="Windows file names cannot hold control characters")
def test_a_hostile_agent_file_name_is_escaped_in_the_real_collection_error(project: Path, tmp_path: Path) -> None:
    agents = project / ".claude" / "agents"
    agents.mkdir(parents=True, exist_ok=True)
    (agents / "a\x1b[31m\n::error::x.md").write_text('---\ntools: "\\x54ask"\n---\n', encoding="utf-8")
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(out)])
    assert result.exit_code == 1
    assert "\x1b" not in result.output
    assert not any(line.startswith("::") for line in result.output.splitlines())
    assert "a\\x1b[31m\\n::error::x.md" in result.output


@pytest.mark.skipif(sys.platform == "win32", reason="Windows file names cannot hold control characters")
@pytest.mark.parametrize("extra", [[], ["--post"]])
def test_hostile_output_paths_are_escaped_on_the_success_and_no_key_post_paths(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, extra: list[str]
) -> None:
    monkeypatch.delenv("SAFE2_MCP_PRO_KEY", raising=False)
    hostile = tmp_path / "out\n::error::forged\x1b[31m"
    hostile.mkdir()
    bundle = tmp_path / "bundle\n## heading"
    args = ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(bundle)]
    result = CliRunner().invoke(cli, [*args, "--manifest-out", str(hostile / "m.json"), *extra])
    assert result.exit_code == (1 if extra else 0), result.output
    lines = result.output.splitlines()
    assert not any(line.startswith(("::", "## ")) for line in lines), result.output
    assert "\x1b" not in result.output
    assert any(
        line.startswith("Manifest: ") and line.endswith("out\\n::error::forged\\x1b[31m/m.json")
        for line in lines
    )
    if extra:
        assert "SAFE2_MCP_PRO_KEY is not set; nothing was sent." in lines


@pytest.mark.skipif(sys.platform == "win32", reason="Windows file names cannot hold control characters")
def test_json_output_keeps_the_raw_path_for_machines(project: Path, tmp_path: Path) -> None:
    hostile = tmp_path / "out\nx"
    hostile.mkdir()
    args = ["assess", str(project), "--manifest", *CONSENT, "--no-wsl", "--output-dir", str(tmp_path / "b"), "--format", "json"]
    result = CliRunner().invoke(cli, [*args, "--manifest-out", str(hostile / "m.json")])
    assert result.exit_code == 0, result.output
    assert json.loads(result.output)["manifest"]["path"] == str(hostile / "m.json")

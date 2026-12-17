"""Owner-controlled local MCP executable pinning."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from assess_manifest_support import isolate_home, write
from click.testing import CliRunner

from safe2.cli import cli
from safe2.contracts import validate_artifact


def test_pin_command_requires_explicit_acceptance_and_produces_valid_lock(
    tmp_path: Path, monkeypatch
) -> None:
    project, executable = tmp_path / "project", tmp_path / "local-mcp.exe"
    isolate_home(monkeypatch, tmp_path / "home")
    executable.write_bytes(b"known local mcp executable")
    write(
        project,
        ".mcp.json",
        json.dumps({"mcpServers": {"local": {"command": str(executable)}}}),
    )
    runner = CliRunner()
    refused = runner.invoke(
        cli,
        ["mcp", "pin-executable", str(project), "--server", "local", "--command", str(executable)],
    )
    assert refused.exit_code == 2
    assert "--accept-current is required" in refused.output

    accepted = runner.invoke(
        cli,
        [
            "mcp",
            "pin-executable",
            str(project),
            "--server",
            "local",
            "--command",
            str(executable),
            "--accept-current",
        ],
    )
    assert accepted.exit_code == 0, accepted.output
    assert "Pinned local to sha256:" in accepted.output
    lock = json.loads((project / ".safe2" / "mcp-integrity-lock.json").read_bytes())
    assert not validate_artifact("mcp-integrity-lock-v1", lock)
    assert lock["servers"][0]["sha256"] == hashlib.sha256(executable.read_bytes()).hexdigest()


def test_pin_command_rejects_name_or_command_that_does_not_match_collection(
    tmp_path: Path, monkeypatch
) -> None:
    project, executable = tmp_path / "project", tmp_path / "local-mcp.exe"
    isolate_home(monkeypatch, tmp_path / "home")
    executable.write_bytes(b"known executable")
    write(project, ".mcp.json", json.dumps({"mcpServers": {"local": {"command": str(executable)}}}))
    runner = CliRunner()
    missing = runner.invoke(
        cli,
        [
            "mcp",
            "pin-executable",
            str(project),
            "--server",
            "other",
            "--command",
            str(executable),
            "--accept-current",
        ],
    )
    assert missing.exit_code == 1 and "found 0" in missing.output

    wrong = tmp_path / "wrong.exe"
    wrong.write_bytes(b"different executable")
    mismatch = runner.invoke(
        cli,
        [
            "mcp",
            "pin-executable",
            str(project),
            "--server",
            "local",
            "--command",
            str(wrong),
            "--accept-current",
        ],
    )
    assert mismatch.exit_code == 1 and "must exactly match the executable configured" in mismatch.output

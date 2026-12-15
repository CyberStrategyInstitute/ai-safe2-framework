"""Dependency-audit battery cases for the MCP SDK advisory cluster."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner

from safe2.cli import cli
from safe2.commands.dependencies import _run_json, build_report
from safe2.contracts import validate_artifact

MCP_ADVISORIES = (
    "CVE-2026-59951",
    "CVE-2026-116685",
    "CVE-2026-116684",
    "CVE-2026-116686",
    "CVE-2026-115563",
)


def _write_report(path: Path, version: str, advisories: tuple[str, ...]) -> None:
    path.write_text(
        json.dumps(
            {
                "dependencies": [
                    {
                        "name": "mcp",
                        "version": version,
                        "vulns": [
                            {
                                "id": advisory,
                                "aliases": [],
                                "fix_versions": ["1.30.0"],
                                "description": "battery fixture",
                            }
                            for advisory in advisories
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )


@pytest.mark.parametrize("advisory", MCP_ADVISORIES)
def test_mcp_129_fails_and_130_passes_for_each_advisory(tmp_path: Path, advisory: str) -> None:
    vulnerable = tmp_path / "mcp-1.29.0.json"
    fixed = tmp_path / "mcp-1.30.0.json"
    _write_report(vulnerable, "1.29.0", (advisory,))
    _write_report(fixed, "1.30.0", ())

    vulnerable_result = build_report(tmp_path, python_report=vulnerable)
    fixed_result = build_report(tmp_path, python_report=fixed)

    assert vulnerable_result["summary"]["status"] == "vulnerable"
    assert vulnerable_result["findings"][0]["controls"] != ["P5.T9.4"]
    assert fixed_result["summary"]["status"] == "clear"
    assert validate_artifact("dependency-audit-v1", vulnerable_result) == []
    assert validate_artifact("dependency-audit-v1", fixed_result) == []


def test_wcmatch_advisory_is_reported_as_supply_chain_evidence(tmp_path: Path) -> None:
    report = tmp_path / "wcmatch.json"
    report.write_text(
        json.dumps(
            {
                "dependencies": [
                    {
                        "name": "wcmatch",
                        "version": "8.5.2",
                        "vulns": [
                            {
                                "id": "CVE-2026-132276",
                                "aliases": [],
                                "fix_versions": ["11.2"],
                            }
                        ],
                    }
                ]
            }
        ),
        encoding="utf-8",
    )

    result = build_report(tmp_path, python_report=report)

    assert result["summary"]["status"] == "vulnerable"
    assert result["findings"][0]["controls"] == ["P5.T9.4"]


def test_dependency_audit_cli_preserves_vulnerable_exit_code(tmp_path: Path) -> None:
    report = tmp_path / "mcp.json"
    _write_report(report, "1.29.0", ("CVE-2026-116684",))

    result = CliRunner().invoke(
        cli, ["dependencies", "audit", str(tmp_path), "--python-report", str(report)]
    )

    assert result.exit_code == 1
    document = json.loads(result.output)
    assert document["summary"]["status"] == "vulnerable"
    assert "MCP-R02" in document["findings"][0]["controls"]


def test_dependency_audit_cli_fails_closed_without_provider(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "requirements.txt").write_text("mcp==1.29.0\n", encoding="utf-8")
    monkeypatch.setattr("safe2.commands.dependencies.shutil.which", lambda _: None)

    result = CliRunner().invoke(cli, ["dependencies", "audit", str(tmp_path)])

    assert result.exit_code == 2
    assert json.loads(result.output)["summary"]["status"] == "incomplete"


@pytest.mark.parametrize("document", [{}, {"error": {"summary": "registry unavailable"}}])
def test_invalid_npm_report_is_incomplete(tmp_path: Path, document: dict) -> None:
    report = tmp_path / "npm.json"
    report.write_text(json.dumps(document), encoding="utf-8")

    result = build_report(tmp_path, npm_report=report)

    assert result["summary"] == {
        "status": "incomplete",
        "findings": 0,
        "coverage_complete": False,
    }
    npm_coverage = next(item for item in result["coverage"] if item["ecosystem"] == "npm")
    assert npm_coverage["status"] == "incomplete"
    assert validate_artifact("dependency-audit-v1", result) == []


def test_live_npm_error_object_is_incomplete(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "package-lock.json").write_text("{}\n", encoding="utf-8")
    monkeypatch.setattr("safe2.commands.dependencies.shutil.which", lambda name: name)
    monkeypatch.setattr(
        "safe2.commands.dependencies._run_json",
        lambda *args, **kwargs: ({"error": {"summary": "registry unavailable"}}, None),
    )

    result = build_report(tmp_path)

    assert result["summary"]["status"] == "incomplete"


def test_python_live_audit_disables_builds_and_stays_incomplete(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "requirements.txt").write_text("mcp==1.30.0\n", encoding="utf-8")
    commands: list[list[str]] = []
    monkeypatch.setattr("safe2.commands.dependencies.shutil.which", lambda name: name)

    def fake_run(command, cwd, **kwargs):
        commands.append(command)
        return ({"dependencies": []}, None)

    monkeypatch.setattr("safe2.commands.dependencies._run_json", fake_run)

    result = build_report(tmp_path)

    assert result["summary"]["status"] == "incomplete"
    assert "--no-deps" in commands[0]
    assert "--disable-pip" in commands[0]
    python_coverage = next(item for item in result["coverage"] if item["ecosystem"] == "PyPI")
    assert "only packages explicitly listed" in python_coverage["detail"]


def test_pyproject_only_requires_imported_report(tmp_path: Path, monkeypatch) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='untrusted'\n", encoding="utf-8")
    monkeypatch.setattr("safe2.commands.dependencies.shutil.which", lambda name: name)

    result = build_report(tmp_path)

    assert result["summary"]["status"] == "incomplete"
    python_coverage = next(item for item in result["coverage"] if item["ecosystem"] == "PyPI")
    assert python_coverage["source"] == "pyproject.toml requires --python-report"
    assert "target-controlled code" in python_coverage["detail"]


def test_audit_subprocess_rejects_unaccepted_exit_code(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda *args, **kwargs: subprocess.CompletedProcess(
            args[0], 2, stdout='{"error": {"summary": "registry unavailable"}}', stderr=""
        ),
    )

    value, error = _run_json(
        ["npm", "audit", "--json"],
        tmp_path,
        accepted_returncodes=frozenset({0, 1}),
    )

    assert value is None
    assert error == "audit tool exited 2"


def test_invalid_npm_report_cli_exits_incomplete(tmp_path: Path) -> None:
    report = tmp_path / "npm.json"
    report.write_text('{"error": {"summary": "registry unavailable"}}', encoding="utf-8")

    result = CliRunner().invoke(
        cli, ["dependencies", "audit", str(tmp_path), "--npm-report", str(report)]
    )

    assert result.exit_code == 2
    assert json.loads(result.output)["summary"]["status"] == "incomplete"

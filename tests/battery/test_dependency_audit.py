"""Dependency-audit battery cases for the MCP SDK advisory cluster."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from safe2.cli import cli
from safe2.commands.dependencies import build_report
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

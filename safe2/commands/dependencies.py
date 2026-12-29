"""Dependency vulnerability evidence for Python and npm projects."""

from __future__ import annotations

import json
import shutil
import subprocess
from collections.abc import Callable
from pathlib import Path
from typing import Any

import click

SCHEMA_VERSION = "safe2.dependency-audit.v1"

# Each MCP advisory maps to the profile controls whose regression_vectors name it
# (safe2/data/mcp-profile-v3.5.json) and, for MCP SDK and transport packages, to the
# MCP-R17 deploy-time advisory clause. tests/test_mcp_profile_contract.py keeps the
# two in agreement.
_ADVISORY_CONTROLS = {
    "CVE-2026-59951": ["P5.T9.4", "MCP-4", "MCP-8", "MCP-16", "MCP-R17"],
    "CVE-2026-116685": ["P5.T9.4", "MCP-4", "MCP-6", "MCP-9", "MCP-19", "MCP-R10", "MCP-R17"],
    "CVE-2026-116684": ["P5.T9.4", "MCP-4", "MCP-19", "MCP-R02", "MCP-R17"],
    "CVE-2026-116686": ["P5.T9.4", "MCP-2", "MCP-4", "MCP-19", "MCP-R17"],
    "CVE-2026-115563": ["P5.T9.4", "MCP-4", "MCP-19", "MCP-R17"],
    "GHSA-WMQP-MJQX-WRVR": ["P5.T9.4", "MCP-2", "MCP-9"],
    "GHSA-XXR8-V7RM-CQP9": ["P5.T9.4", "MCP-3", "MCP-9", "MCP-14"],
    "CVE-2026-132276": ["P5.T9.4"],
}


def _run_json(
    command: list[str],
    cwd: Path,
    *,
    accepted_returncodes: frozenset[int] = frozenset({0}),
) -> tuple[Any | None, str | None]:
    try:
        completed = subprocess.run(
            command,
            cwd=cwd,
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return None, str(exc)
    if completed.returncode not in accepted_returncodes:
        detail = completed.stderr.strip() or f"audit tool exited {completed.returncode}"
        return None, detail
    try:
        return json.loads(completed.stdout), None
    except json.JSONDecodeError:
        detail = completed.stderr.strip() or "audit tool did not return JSON"
        return None, detail


def _load_json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise click.ClickException(f"unable to read audit report {path}: {exc}") from exc


def _map_advisory(ids: list[str]) -> list[str]:
    controls = {"P5.T9.4"}
    for advisory_id in ids:
        controls.update(_ADVISORY_CONTROLS.get(advisory_id.upper(), []))
    return sorted(controls)


def _python_findings(report: Any) -> list[dict[str, Any]]:
    dependencies = report.get("dependencies", report) if isinstance(report, dict) else report
    if not isinstance(dependencies, list):
        raise click.ClickException("pip-audit JSON must contain a dependency list")
    findings: list[dict[str, Any]] = []
    for dependency in dependencies:
        if not isinstance(dependency, dict):
            continue
        for vulnerability in dependency.get("vulns", []):
            ids = [str(vulnerability.get("id", ""))]
            ids.extend(str(value) for value in vulnerability.get("aliases", []))
            ids = sorted({value for value in ids if value})
            findings.append(
                {
                    "ecosystem": "PyPI",
                    "package": dependency.get("name", "unknown"),
                    "installed_version": dependency.get("version", "unknown"),
                    "advisory_ids": ids,
                    "fix_versions": vulnerability.get("fix_versions", []),
                    "controls": _map_advisory(ids),
                    "description": vulnerability.get("description", ""),
                    "source": "pip-audit",
                }
            )
    return findings


def _npm_findings(report: Any) -> list[dict[str, Any]]:
    if not isinstance(report, dict) or not isinstance(report.get("vulnerabilities"), dict):
        raise click.ClickException("npm audit JSON must contain a vulnerabilities mapping")
    vulnerabilities = report["vulnerabilities"]
    findings: list[dict[str, Any]] = []
    for package, record in vulnerabilities.items():
        if not isinstance(record, dict):
            continue
        advisory_ids: set[str] = set()
        for item in record.get("via", []):
            if isinstance(item, dict):
                for value in (item.get("url"), item.get("source"), item.get("name")):
                    if value:
                        advisory_ids.add(str(value))
        ids = sorted(advisory_ids)
        findings.append(
            {
                "ecosystem": "npm",
                "package": package,
                "installed_version": record.get("range", "unknown"),
                "advisory_ids": ids,
                "fix_available": record.get("fixAvailable", False),
                "controls": _map_advisory(ids),
                "severity": record.get("severity", "unknown"),
                "source": "npm audit",
            }
        )
    return findings


def _consume_report(
    report: Any,
    parser: Callable[[Any], list[dict[str, Any]]],
) -> tuple[list[dict[str, Any]], str | None]:
    try:
        return parser(report), None
    except click.ClickException as exc:
        return [], exc.format_message()


def build_report(
    root: Path,
    *,
    python_report: Path | None = None,
    npm_report: Path | None = None,
) -> dict[str, Any]:
    findings: list[dict[str, Any]] = []
    coverage: list[dict[str, str]] = []

    requirements = sorted(root.glob("requirements*.txt"))
    python_inputs = requirements or (
        [root / "pyproject.toml"] if (root / "pyproject.toml").is_file() else []
    )
    if python_report:
        parsed, error = _consume_report(_load_json(python_report), _python_findings)
        findings.extend(parsed)
        coverage.append(
            {
                "ecosystem": "PyPI",
                "status": "incomplete" if error else "complete",
                "source": str(python_report),
                **({"detail": error} if error else {}),
            }
        )
    elif requirements and (pip_audit := shutil.which("pip-audit")):
        reports: list[Any] = []
        errors: list[str] = []
        for requirement in requirements:
            value, error = _run_json(
                [
                    pip_audit,
                    "-r",
                    str(requirement),
                    "--no-deps",
                    "--disable-pip",
                    "-f",
                    "json",
                    "--progress-spinner",
                    "off",
                ],
                root,
                accepted_returncodes=frozenset({0, 1}),
            )
            if error:
                errors.append(f"{requirement.name}: {error}")
            else:
                reports.append(value)
        for value in reports:
            parsed, error = _consume_report(value, _python_findings)
            findings.extend(parsed)
            if error:
                errors.append(error)
        coverage.append(
            {
                "ecosystem": "PyPI",
                "status": "incomplete",
                "source": "pip-audit",
                "detail": (
                    "; ".join(errors)
                    if errors
                    else (
                        "Resolution-free audit covers only packages explicitly listed in "
                        "requirements files. Import a full resolved provider report with "
                        "--python-report to establish complete dependency coverage."
                    )
                ),
            }
        )
    elif requirements:
        coverage.append(
            {
                "ecosystem": "PyPI",
                "status": "not_assessed",
                "source": "pip-audit unavailable; install ai-safe2[audit]",
            }
        )
    elif python_inputs:
        coverage.append(
            {
                "ecosystem": "PyPI",
                "status": "incomplete",
                "source": "pyproject.toml requires --python-report",
                "detail": (
                    "Live project resolution is disabled because build backends can execute "
                    "target-controlled code. Generate pip-audit JSON in a trusted build "
                    "environment and import it with --python-report."
                ),
            }
        )
    else:
        coverage.append({"ecosystem": "PyPI", "status": "not_applicable", "source": "no Python dependency input"})

    package_lock = root / "package-lock.json"
    if npm_report:
        parsed, error = _consume_report(_load_json(npm_report), _npm_findings)
        findings.extend(parsed)
        coverage.append(
            {
                "ecosystem": "npm",
                "status": "incomplete" if error else "complete",
                "source": str(npm_report),
                **({"detail": error} if error else {}),
            }
        )
    elif package_lock.is_file() and (npm := shutil.which("npm")):
        value, error = _run_json(
            [npm, "audit", "--json", "--package-lock-only", "--ignore-scripts"],
            root,
            accepted_returncodes=frozenset({0, 1}),
        )
        if error:
            coverage.append({"ecosystem": "npm", "status": "incomplete", "source": "npm audit", "detail": error})
        else:
            parsed, parse_error = _consume_report(value, _npm_findings)
            findings.extend(parsed)
            coverage.append(
                {
                    "ecosystem": "npm",
                    "status": "incomplete" if parse_error else "complete",
                    "source": "npm audit",
                    **({"detail": parse_error} if parse_error else {}),
                }
            )
    elif package_lock.is_file():
        coverage.append({"ecosystem": "npm", "status": "not_assessed", "source": "npm unavailable"})
    else:
        coverage.append({"ecosystem": "npm", "status": "not_applicable", "source": "no package-lock.json"})

    incomplete = any(item["status"] in {"incomplete", "not_assessed"} for item in coverage)
    return {
        "schema_version": SCHEMA_VERSION,
        "subject": str(root.resolve()),
        "summary": {
            "status": "vulnerable" if findings else ("incomplete" if incomplete else "clear"),
            "findings": len(findings),
            "coverage_complete": not incomplete,
        },
        "coverage": coverage,
        "findings": findings,
        "decision_scope": "dependency_advisory_evidence_only",
        "limitations": [
            "A clear result covers only the supplied lock or manifest resolution and advisory data available to the provider at run time.",
            "Control mapping supports triage; it does not establish control conformance or exploitability in this deployment.",
        ],
    }


@click.group("dependencies")
def dependencies() -> None:
    """Audit Python and npm dependencies with external advisory providers."""


@dependencies.command("audit")
@click.argument("path", default=".", type=click.Path(exists=True, file_okay=False, path_type=Path))
@click.option(
    "--python-report", type=click.Path(exists=True, dir_okay=False, path_type=Path)
)
@click.option("--npm-report", type=click.Path(exists=True, dir_okay=False, path_type=Path))
@click.option("--output", type=click.Path(dir_okay=False, path_type=Path))
def audit_dependencies(
    path: Path,
    python_report: Path | None,
    npm_report: Path | None,
    output: Path | None,
) -> None:
    """Run or import dependency audits and map advisories to AI SAFE² controls."""
    report = build_report(path.resolve(), python_report=python_report, npm_report=npm_report)
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if output:
        output.write_text(rendered + "\n", encoding="utf-8")
        click.echo(str(output))
    else:
        click.echo(rendered)
    status = report["summary"]["status"]
    raise SystemExit(1 if status == "vulnerable" else 2 if status == "incomplete" else 0)


"""`safe2 gate` - the pass/fail decision layer for CI/CD.

Exit-code contract (uniform across every `gate` subcommand):
  0 = PASS / APPROVE     — no blocking finding within this scanner's scope
  1 = FAIL / REJECT      — block the pipeline
  2 = HOLD FOR REVIEW    — needs a human; only emitted by `gate skill` in
                            non-strict mode (a HIGH-severity finding without
                            a CRITICAL one). Treat as a soft fail in CI: it
                            should not auto-merge, but it's not an
                            automatic hard reject either.
  3 = ERROR               — bad input (target missing, unreachable, etc.),
                            not a security verdict.

`gate project` and `gate mcp` have no HOLD state today and only ever
return 0/1/3; `gate skill` is the only one that can return 2. This is
documented here once so all three subcommands, and anyone scripting
against them, share one contract instead of the three inconsistent ones
the pre-consolidation tools had (skill_trust_gate.py returned 0/2 only;
mcp-scan --ci and mcp-score --ci-fail-below both used bare 0/1).
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

import click

from safe2.engines import project as project_engine
from safe2.engines import skill_gate
from safe2.reporting.formats import print_project_findings, print_skill_findings

EXIT_PASS = 0
EXIT_FAIL = 1
EXIT_HOLD = 2
EXIT_ERROR = 3


@click.group()
def gate():
    """Pass/fail CI gates. See module docstring for the exit-code contract."""


@gate.command("project")
@click.argument("path", default=".", type=click.Path(exists=True))
@click.option(
    "--tier",
    default="Tier1",
    type=click.Choice(["Tier1", "Tier2", "Tier3"]),
    help="Tier3=strict (fail <90), Tier2=balanced (fail <70), Tier1=baseline (fail <50)",
)
@click.option(
    "--fail-under",
    default=None,
    type=float,
    help="Overrides --tier with an explicit score threshold",
)
@click.option(
    "--controls-json",
    default=None,
    help="Path to an AI SAFE2 controls JSON (v3.5 bundled by default)",
)
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True, dir_okay=False),
    help="Scanner YAML configuration",
)
@click.option(
    "--exclude", multiple=True, help="Additional relative path glob to exclude; repeat as needed"
)
@click.option(
    "--allow-reduced-coverage",
    is_flag=True,
    help="Acknowledge config exclusions or ignored source files; CI caller must opt in",
)
@click.option("--quiet", is_flag=True)
def gate_project(
    path, tier, fail_under, controls_json, config_path, exclude, allow_reduced_coverage, quiet
):
    """Gate a codebase on its 173-control score."""
    result = project_engine.run_scan(
        path, controls_json=controls_json, config_path=config_path, exclude=exclude
    )
    if not quiet:
        print_project_findings(result)

    if project_engine.fails(
        result, tier, fail_under, allow_reduced_coverage=allow_reduced_coverage
    ):
        if result.meta.get("scan_truncated"):
            reason = "scan was truncated"
        elif result.meta.get("coverage_reduced") and not allow_reduced_coverage:
            count = result.meta.get("ignored_supported_files", 0)
            reason = f"coverage reduced by policy or ignore rules ({count} ignored supported files)"
        elif fail_under is not None:
            reason = f"score {result.score}/100 is below explicit threshold {fail_under}"
        else:
            reasons = project_engine.tier_failure_reasons(result, tier)
            reason = "; ".join(reasons)
        click.echo(f"\nGATE: FAIL - {reason} ({result.score}/100)", err=True)
        sys.exit(EXIT_FAIL)
    click.echo(f"\nGATE: PASS - score {result.score}/100")
    sys.exit(EXIT_PASS)


@gate.command("skill")
@click.argument("path", default=".", type=click.Path(exists=True, file_okay=False))
@click.option("--strict", is_flag=True, help="Treat HIGH severity as REJECT instead of HOLD FOR REVIEW")
@click.option("--quiet", is_flag=True)
@click.option("--output", "-o", type=click.Choice(["text", "json"]), default="text", show_default=True,
              help="json prints one safe2.skill-gate.v1 document; the exit-code contract is unchanged")
@click.option("--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True)
@click.option("--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True)
@click.option("--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True)
def gate_skill(path, strict, quiet, output, max_files, max_file_bytes, max_total_bytes):
    """Gate a skill package on the static trust-gate rules."""
    root = Path(path)
    try:
        findings = skill_gate.scan(
            root, max_files=max_files, max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
    except skill_gate.ScanLimitExceeded as exc:
        if output == "json":
            click.echo(json.dumps(skill_gate.gate_document(root, None, strict, error=str(exc)), indent=2))
        else:
            click.echo(f"GATE: FAIL - {exc}", err=True)
        sys.exit(EXIT_FAIL)
    decision, severity = skill_gate.decision_for(findings, strict)

    if output == "json":
        click.echo(json.dumps(skill_gate.gate_document(root, findings, strict), indent=2, ensure_ascii=False))
        sys.exit(skill_gate.DECISION_EXIT_CODES[decision])
    if not quiet:
        print_skill_findings(root, findings)
    click.echo(f"\nGATE: {decision} (highest severity: {severity})")
    click.echo(f"Coverage: {findings.text_files}/{findings.files_read} text files; "
               "static heuristics only, not proof of safety.")
    sys.exit(skill_gate.DECISION_EXIT_CODES[decision])


@gate.command("mcp")
@click.argument("target")
@click.option(
    "--ci-fail-below",
    default=70,
    type=int,
    help="For a URL target: fail if the remote score is below this",
)
@click.option("--token", default=None, help="Bearer token, for a URL target")
@click.option("--timeout", default=15.0, help="Per-request timeout in seconds, for a URL target")
@click.option("--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True)
@click.option("--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True)
@click.option("--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True)
def gate_mcp(target, ci_fail_below, token, timeout, max_files, max_file_bytes, max_total_bytes):
    """Gate an MCP target - a URL is remotely scored, a path is statically scanned."""
    if urlparse(target).scheme in ("http", "https"):
        from aisafe2_mcp_tools.score.assessor import MCPAssessor
        from aisafe2_mcp_tools.score.reporter import print_terminal_report

        try:
            assessor = MCPAssessor(target, token=token, timeout=timeout)
        except ValueError as exc:
            raise click.ClickException(str(exc)) from exc
        report = asyncio.run(assessor.assess())
        print_terminal_report(report)
        if report.blocking_findings:
            click.echo(
                "\nGATE: FAIL - hostile content observed in tool schemas: "
                + ", ".join(report.blocking_findings),
                err=True,
            )
            sys.exit(EXIT_FAIL)
        if report.total_score < ci_fail_below:
            click.echo(f"\nGATE: FAIL - {report.total_score}/100 below {ci_fail_below}", err=True)
            sys.exit(EXIT_FAIL)
        click.echo(f"\nGATE: PASS - {report.total_score}/100")
        sys.exit(EXIT_PASS)

    from aisafe2_mcp_tools.scan.analyzer import MCPScanner

    path = Path(target).resolve()
    if not path.exists():
        click.echo(f"GATE: ERROR - {path} does not exist", err=True)
        sys.exit(EXIT_ERROR)

    scanner = MCPScanner(
        str(path),
        max_files=max_files,
        max_file_bytes=max_file_bytes,
        max_total_bytes=max_total_bytes,
    )
    try:
        findings = scanner.scan()
    except RuntimeError as exc:
        click.echo(f"GATE: FAIL - {exc}", err=True)
        sys.exit(EXIT_FAIL)
    click.echo(scanner.terminal_report(findings))
    if any(f.severity in ("critical", "high") for f in findings):
        click.echo("\nGATE: FAIL - critical/high findings present", err=True)
        sys.exit(EXIT_FAIL)
    click.echo("\nGATE: PASS - no critical/high findings")
    sys.exit(EXIT_PASS)

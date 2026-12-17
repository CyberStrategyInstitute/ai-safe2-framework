"""`safe2 scan` - static, informational scanning. No pass/fail decision.

For CI gating use `safe2 gate`, which runs the same engines and turns the
result into an exit code. `scan` is for a human looking at what's there.
"""

from __future__ import annotations

import json
from pathlib import Path

import click

from safe2.engines import project as project_engine
from safe2.engines import provider_text
from safe2.engines import skill_gate
from safe2.reporting.formats import print_project_findings, print_skill_findings

BOLD = "\033[1m"
RESET = "\033[0m"


@click.group()
def scan():
    """Static analysis - report findings, make no pass/fail decision."""


@scan.command("project")
@click.argument("path", default=".", type=click.Path(exists=True))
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
@click.option("--max-findings", default=50, help="Maximum findings to display (default: 50)")
@click.option("--max-files", default=10_000, type=click.IntRange(min=1), show_default=True)
def scan_project(path, controls_json, config_path, exclude, max_findings, max_files):
    """Scan a codebase against the 173 AI SAFE2 v3.5 controls."""
    click.echo(f"\n{BOLD}AI SAFE2 v3.5 Project Scan{RESET}\nTarget: {path}\n" + "-" * 60)
    result = project_engine.run_scan(
        path,
        controls_json=controls_json,
        max_files=max_files,
        config_path=config_path,
        exclude=exclude,
    )
    print_project_findings(result, max_findings=max_findings)


@scan.command("skill")
@click.argument("path", default=".", type=click.Path(exists=True, file_okay=False))
@click.option("--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True)
@click.option("--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True)
@click.option("--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True)
def scan_skill(path, max_files, max_file_bytes, max_total_bytes):
    """Scan a skill package directory for trust-gate violations (no decision)."""
    root = Path(path)
    try:
        findings = skill_gate.scan(
            root,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
    except skill_gate.ScanLimitExceeded as exc:
        raise click.ClickException(str(exc)) from exc
    print_skill_findings(root, findings)


@scan.command("text")
@click.argument("path", type=click.Path(exists=True))
@click.option("--output", "-o", type=click.Choice(["terminal", "json"]), default="terminal", show_default=True)
@click.option("--allow-host", "allow_hosts", multiple=True, metavar="HOST",
              help="Expected URL host (subdomains included); other hosts are reported. Repeatable.")
@click.option("--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True)
@click.option("--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True)
@click.option("--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True)
def scan_text(path, output, allow_hosts, max_files, max_file_bytes, max_total_bytes):
    """Scan provider text (docs, tool descriptions, fetched pages) that an agent will read.

    \b
    Finds shell commands inside data, instructions aimed at AI agents,
    credential patterns, URLs off an allow-list, and hidden Unicode. Reports a
    data gate verdict (APPROVE, HOLD or DENY) but always exits 0 when the scan
    completes; use the verdict, not the exit code. Nothing is executed.
    """
    try:
        result = provider_text.scan(
            Path(path), allow_hosts=tuple(allow_hosts), max_files=max_files,
            max_file_bytes=max_file_bytes, max_total_bytes=max_total_bytes,
        )
    except skill_gate.ScanLimitExceeded as exc:
        raise click.ClickException(str(exc)) from exc
    document = result.to_dict()
    if output == "json":
        click.echo(json.dumps(document, indent=2, ensure_ascii=False))
        return
    click.echo(f"\n{BOLD}Provider Text Scan - {_console(document['target'])}{RESET}")
    coverage = document["coverage"]
    click.echo(f"Coverage: {coverage['text_files']}/{coverage['files_read']} files inspected as text; "
               f"{coverage['bytes_read']} bytes read. Static heuristics only, not proof of safety.")
    for finding in document["findings"]:
        click.echo(f"  [{finding['severity'].upper()}] {finding['class']} {finding['rule_id']} "
                   f"{_console(finding['file'])}:{finding['line']} - {_console(finding['description'])}")
    if not document["findings"]:
        click.echo("No findings.")
    click.echo(f"\nDATA GATE: {document['gate']['verdict']} - {document['gate']['reason']}")


def _console(text: str) -> str:
    return "".join(ch if ch.isprintable() else f"<U+{ord(ch):04X}>" for ch in str(text))


@scan.command("mcp")
@click.argument("path", default=".", type=click.Path(exists=True))
@click.option(
    "--severity",
    "-s",
    type=click.Choice(["critical", "high", "medium", "low", "all"]),
    default="all",
)
@click.option("--output", "-o", type=click.Choice(["terminal", "json", "html"]), default="terminal")
@click.option("--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True)
@click.option("--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True)
@click.option("--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True)
def scan_mcp(path, severity, output, max_files, max_file_bytes, max_total_bytes):
    """Static-analyze MCP server source code (CP.5.MCP threat classes)."""
    from aisafe2_mcp_tools.scan.analyzer import MCPScanner
    from aisafe2_mcp_tools.scan.findings import SEVERITY_ORDER

    target = Path(path).resolve()
    scanner = MCPScanner(
        str(target),
        max_files=max_files,
        max_file_bytes=max_file_bytes,
        max_total_bytes=max_total_bytes,
    )
    try:
        findings = scanner.scan()
    except RuntimeError as exc:
        raise click.ClickException(str(exc)) from exc

    if severity != "all":
        min_rank = SEVERITY_ORDER[severity]
        findings = [f for f in findings if SEVERITY_ORDER.get(f.severity, 0) >= min_rank]

    if output == "json":
        click.echo(scanner.json_report(findings))
    elif output == "html":
        click.echo(scanner.html_report(findings))
    else:
        click.echo(scanner.terminal_report(findings))

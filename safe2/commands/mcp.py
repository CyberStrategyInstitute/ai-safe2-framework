"""`safe2 mcp` - consumer-side MCP runtime protection (mcp-safe-wrap, absorbed).

`scan`/`gate`/`score`/`report` cover the static and remote-assessment legs
of the MCP Security Toolkit. This module covers the third leg: wrapping a
live MCP connection (stdio or HTTP) with injection scanning, audit
logging, and rate limiting at runtime.

`safe2 mcp serve` is intentionally a stub. The AI SAFE2 MCP Server
(skills/mcp, an async server exposing the framework controls as MCP
resources/tools) is a different product from the MCP Security Toolkit
absorbed here, and folding it in without a full read-through would mean
claiming an integration this pass didn't actually verify. Flagging that
honestly rather than faking it; wiring it in is the natural next PR.
"""
from __future__ import annotations

import asyncio
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path

import click

from safe2.configuration import resolve_configuration
from safe2.manifest.collect import ManifestCollectionError, collect_manifest
from safe2.manifest.integrity import IntegrityLockError, write_pin


@click.group()
def mcp():
    """MCP-specific operations: runtime wrapping, plus thin launchers for the knowledge server and gateway."""


@mcp.command("pin-executable")
@click.argument("target", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True))
@click.option("--server", required=True, help="Exact MCP server name in the collected manifest.")
@click.option("--command", required=True, help="Executable path or PATH name used by that server.")
@click.option(
    "--accept-current",
    is_flag=True,
    help="Explicitly accept the currently resolved executable bytes as the project pin.",
)
def pin_executable(target: Path, server: str, command: str, accept_current: bool) -> None:
    """Pin one local MCP executable after an explicit owner decision.

    This command never starts the executable. It writes a local project lock that
    future ``safe2 assess --manifest`` runs verify before reporting MCP-4 pin evidence.
    """
    if not accept_current:
        raise click.UsageError("--accept-current is required; creating a trust pin is an owner decision")
    root = target.resolve()
    try:
        config, _ = resolve_configuration(start=root)
        collection = collect_manifest(
            root,
            project_name=config["project"].get("name", root.name),
            max_files=config["limits"]["max_files"],
            max_file_bytes=config["limits"]["max_file_bytes"],
        )
        matches = [row for row in collection.manifest["mcp_servers"] if row["name"] == server]
        if len(matches) != 1:
            raise IntegrityLockError(
                f"expected exactly one collected MCP server named {server!r}; found {len(matches)}"
            )
        if matches[0]["transport"] != "stdio":
            raise IntegrityLockError("pin-executable supports local stdio servers only")
        signals = [
            row
            for row in collection.notes["mcp_integrity"]
            if row["subject"] == f"mcp_server:{server}"
        ]
        configured_command = signals[0].get("command_name") if len(signals) == 1 else None
        configured_locator_digest = (
            signals[0].get("command_locator_digest") if len(signals) == 1 else None
        )
        supplied_locator_digest = hashlib.sha256(command.encode("utf-8")).hexdigest()
        if (
            not configured_command
            or Path(command).name.lower() != configured_command.lower()
            or supplied_locator_digest != configured_locator_digest
        ):
            raise IntegrityLockError(
                f"--command must exactly match the executable configured for MCP server {server!r}"
            )
        path, digest = write_pin(
            root,
            name=server,
            command=command,
            config_digest=matches[0]["config_digest"],
        )
    except (IntegrityLockError, ManifestCollectionError, OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"Pinned {server} to sha256:{digest}")
    click.echo(f"Integrity lock: {path}")
    click.echo("Rerun safe2 assess --manifest; changed config or executable bytes will remain unpinned.")


@mcp.command("wrap-stdio")
@click.argument("command", nargs=-1, required=True)
@click.option("--audit-log", default="~/.safe2/mcp-audit.jsonl")
@click.option("--scan-inputs/--no-scan-inputs", default=True)
@click.option("--scan-outputs/--no-scan-outputs", default=True)
@click.option("--block/--log-only", default=True, help="Block injections (default) or log-only mode")
@click.option("--rate-limit", default=0, type=int, help="Max requests/hour/session (0=disabled)")
@click.option("--approved-catalog", help="Operator-approved lowercase SHA-256 of the complete catalog. Requires block mode.")
@click.option("--pin-schema", is_flag=True, default=False,
              help="Pin a session catalog. Block mode stops calls before discovery and after drift.")
def wrap_stdio(command, audit_log, scan_inputs, scan_outputs, block, rate_limit, pin_schema, approved_catalog=None):
    """Wrap a STDIO MCP server with injection scanning and audit logging.

    \b
    Example:
      safe2 mcp wrap-stdio -- python -m mcp_server.app
    """
    from aisafe2_mcp_tools.wrap.wrapper import StdioWrapper

    wrapper = StdioWrapper(
        command=list(command),
        audit_log=audit_log,
        scan_inputs=scan_inputs,
        scan_outputs=scan_outputs,
        block_on_match=block,
        rate_limit=rate_limit,
        pin_schema=pin_schema, approved_catalog=approved_catalog,
    )
    try:
        asyncio.run(wrapper.run())
    except KeyboardInterrupt:
        pass


@mcp.command("wrap-proxy")
@click.argument("target_url")
@click.option("--token", "-t", default=None)
@click.option("--local-port", default=8080, type=int)
@click.option("--scan-inputs/--no-scan-inputs", default=True)
@click.option("--scan-outputs/--no-scan-outputs", default=True)
@click.option("--audit-log", default="~/.safe2/mcp-audit.jsonl")
@click.option("--rate-limit", default=100, type=int, help="Max requests/hour/IP")
@click.option("--approved-catalog", help="Operator-approved lowercase SHA-256 of the complete catalog. Requires block mode.")
@click.option("--pin-schema", is_flag=True, default=False,
              help="Pin a session catalog. Block mode stops calls before discovery and after drift.")
@click.option("--block/--log-only", default=True,
              help="Block hostile requests/responses (default) or record and redact only")
def wrap_proxy(target_url, token, local_port, scan_inputs, scan_outputs, audit_log, rate_limit,
               pin_schema, block, approved_catalog=None):
    """Run a local HTTP proxy wrapping a remote MCP server."""
    from aisafe2_mcp_tools.wrap.proxy import run_proxy

    try:
        asyncio.run(
            run_proxy(
                target_url=target_url,
                token=token,
                local_port=local_port,
                scan_inputs=scan_inputs,
                scan_outputs=scan_outputs,
                audit_log_path=audit_log,
                rate_limit=rate_limit,
                pin_schema=pin_schema, approved_catalog=approved_catalog,
                block=block,
            )
        )
    except KeyboardInterrupt:
        pass


@mcp.command("serve")
def mcp_serve():
    """[stub] Launch the AI SAFE2 MCP knowledge server - not yet wired into safe2. See module docstring."""
    if shutil.which("ai-safe2-mcp"):
        click.echo("Found ai-safe2-mcp on PATH - launching it directly (not yet a native safe2 integration).")
        raise SystemExit(subprocess.call(["ai-safe2-mcp"]))
    click.echo(
        "`safe2 mcp serve` is not wired up yet - this pass absorbed the MCP Security\n"
        "Toolkit (scan/score/wrap) but deliberately left the AI SAFE2 MCP knowledge\n"
        "server (skills/mcp) out rather than fake-integrate it. For now:\n"
        "  pip install -e skills/mcp && ai-safe2-mcp\n",
        err=True,
    )
    sys.exit(3)

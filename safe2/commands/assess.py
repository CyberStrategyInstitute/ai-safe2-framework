"""Unified project assessment command."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import click

from safe2.assessment import AssessmentError, run_assessment
from safe2.manifest import post as manifest_post
from safe2.manifest.post import (
    UNSIGNED_NOTICE,
    PostError,
    PostOutcome,
    describe_outcome,
    manual_call_hint,
    post_manifest,
    require_key,
)
from safe2.manifest.workflow import ManifestArtifact, build_and_write  # noqa: F401 - compatibility patch point
from safe2.secure_io import PublishedCleanupError

_NAMED_ESCAPES = {"\n": "\\n", "\r": "\\r", "\t": "\\t"}


def _terminal_text(value: object) -> str:
    """Escape every control, format, or separator character visibly before it reaches a terminal.

    Collection errors carry project-controlled file names. A newline could start a forged
    `::error::` workflow command, and an escape or bidirectional override could repaint the line.
    """
    return "".join(
        character
        if character.isprintable()
        else _NAMED_ESCAPES.get(character)
        or (f"\\x{ord(character):02x}" if ord(character) < 0x100 else f"\\u{ord(character):04x}"
            if ord(character) < 0x10000 else f"\\U{ord(character):08x}")
        for character in str(value)
    )


@click.command("assess")
@click.argument(
    "target", default=".", type=click.Path(path_type=Path, file_okay=False, exists=True)
)
@click.option("--output-dir", type=click.Path(path_type=Path), default=None)
@click.option("--config", "config_path", type=click.Path(path_type=Path, dir_okay=False))
@click.option(
    "--scan-content",
    is_flag=True,
    help="Consent to bounded local project-content reads for static analysis.",
)
@click.option(
    "--inspect-config",
    is_flag=True,
    help="Emit redacted structural configuration evidence; requires content consent.",
)
@click.option(
    "--wsl/--no-wsl", default=False, help="Inventory WSL distribution names when available."
)
@click.option(
    "--manifest",
    is_flag=True,
    help=(
        "Also write aisafe2-project-manifest/1 (names, flags, counts, digests only). "
        "Requires --scan-content and --inspect-config. Sends nothing."
    ),
)
@click.option(
    "--manifest-out",
    type=click.Path(path_type=Path, dir_okay=False),
    default=None,
    help="With --manifest, write the manifest here instead of inside the evidence bundle.",
)
@click.option(
    "--post",
    is_flag=True,
    help=(
        "With --manifest, send the manifest to hosted Tarvin. The Tarvin key is read only "
        "from the SAFE2_MCP_PRO_KEY environment variable."
    ),
)
@click.option(
    "--post-target",
    type=click.Choice(["production", "staging"]),
    default="production",
    show_default=True,
    help=(
        "Fixed hosted Tarvin deployment used by --post. Staging uses a separate "
        "SAFE2_MCP_PRO_STAGING_KEY and never receives the production key."
    ),
)
@click.option("--format", "fmt", type=click.Choice(["human", "json"]), default="human")
def assess_command(
    target: Path,
    output_dir: Path | None,
    config_path: Path | None,
    scan_content: bool,
    inspect_config: bool,
    wsl: bool,
    manifest: bool,
    manifest_out: Path | None,
    post: bool,
    post_target: str,
    fmt: str,
) -> None:
    """Create one reviewable environment and project evidence bundle."""
    key: str | None = None
    if manifest:
        # Consent is checked before anything is read, written, or sent.
        if not (scan_content and inspect_config):
            raise click.ClickException(
                "--manifest requires explicit --scan-content and --inspect-config consent"
            )
        if not post and post_target != "production":
            raise click.UsageError("--post-target staging requires --post")
        if post:
            try:
                key = require_key(dict(os.environ), post_target)
            except PostError as exc:
                raise click.ClickException(_terminal_text(exc)) from exc
    elif manifest_out is not None or post or post_target != "production":
        raise click.UsageError("--manifest-out, --post, and a staging --post-target require --manifest")
    try:
        result = run_assessment(
            target,
            output_dir=output_dir,
            config_path=config_path,
            scan_content=scan_content,
            inspect_config=inspect_config,
            include_wsl=wsl,
            include_manifest=manifest,
            manifest_out=manifest_out,
        )
    except (AssessmentError, OSError, ValueError) as exc:
        raise click.ClickException(_terminal_text(exc)) from exc

    produced: ManifestArtifact | None = result.pop("manifest_artifact", None)
    manifest_error = result.pop("manifest_error", None)
    outcome: PostOutcome | None = None
    if manifest:
        if isinstance(manifest_error, PublishedCleanupError) and produced is not None:
            raise click.ClickException(
                f"The manifest was written to {_terminal_text(produced.path)} and is complete, but its staging file "
                f"{_terminal_text(manifest_error.temporary)} could not be removed ({_terminal_text(manifest_error.__cause__)}). "
                f"The collection notes were kept in {_terminal_text(result['output_dir'])}. Remove the "
                "leftover file by hand. Nothing was sent."
            ) from manifest_error
        if manifest_error is not None:
            raise click.ClickException(
                f"{_terminal_text(manifest_error)}. The evidence bundle was kept at {_terminal_text(result['output_dir'])} and no manifest "
                "was written; fix the cause and rerun with a new --output-dir."
            ) from manifest_error
        if produced is None:
            raise click.ClickException(
                "manifest collection produced no artifact; the evidence bundle was kept and nothing was sent"
            )
        if post:
            if key is None:
                outcome = PostOutcome("skipped_no_key")
            else:
                try:
                    outcome = post_manifest(
                        produced.manifest,
                        key=key,
                        endpoint=manifest_post.endpoint_for_target(post_target),
                    )
                except PostError as exc:
                    raise click.ClickException(
                        f"{_terminal_text(exc)}. The manifest was written to {_terminal_text(produced.path)} and was not sent."
                    ) from exc

    if fmt == "json":
        payload = dict(result)
        if produced is not None:
            payload["manifest"] = _manifest_summary(produced)
            payload["post"] = _post_summary(produced, post, post_target, key, outcome)
        try:
            encoded = json.dumps(payload, indent=2, allow_nan=False)
        except ValueError as exc:
            raise click.ClickException("Assessment output cannot be represented as JSON") from exc
        click.echo(encoded)
    else:
        summary = result["assessment"]["summary"]
        click.echo("AI SAFE2 Project Assessment")
        click.echo(f"Disposition: {summary['disposition']}")
        click.echo(f"Evidence confidence: {summary['evidence_confidence']}")
        click.echo(f"Harnesses detected: {summary['harnesses_detected']}")
        click.echo(f"Environment findings: {summary['environment_findings']}")
        click.echo(
            f"Static violations: {summary['static_violations'] if summary['static_violations'] is not None else 'NOT ASSESSED'}"
        )
        click.echo(f"Evidence bundle: {_terminal_text(result['output_dir'])}")
        if produced is not None:
            _echo_manifest(produced, post, post_target, key, outcome)
    if outcome is not None and not outcome.succeeded:
        raise SystemExit(1)


def _manifest_summary(produced: ManifestArtifact) -> dict[str, Any]:
    return {
        "path": str(produced.path),
        "sha256": produced.sha256,
        "manifest_version": produced.manifest["manifest_version"],
        "agents": len(produced.manifest["agents"]),
        "mcp_servers": len(produced.manifest["mcp_servers"]),
        "config_files": len(produced.manifest.get("config_files", [])),
        "schema_validated": True,
        "signed": False,
        "collection_notes": str(produced.notes_path),
        "external_receipt": str(produced.receipt_path) if produced.receipt_path else None,
    }


def _post_summary(
    produced: ManifestArtifact,
    post: bool,
    post_target: str,
    key: str | None,
    outcome: PostOutcome | None,
) -> dict[str, Any]:
    if not post:
        return {"requested": False, "sent": False}
    if outcome is None:
        return {
            "requested": True,
            "sent": False,
            "status": "skipped_no_key",
            "unsigned_notice": UNSIGNED_NOTICE,
            "target": post_target,
            "manual_call": manual_call_hint(produced.path, target=post_target)[-1],
        }
    if outcome.status == "skipped_no_key":
        return {
            "requested": True,
            "sent": False,
            "status": outcome.status,
            "unsigned_notice": UNSIGNED_NOTICE,
            "target": post_target,
            "manual_call": manual_call_hint(produced.path, target=post_target)[-1],
        }
    sent, delivery = _post_delivery(outcome)
    return {
        "requested": True,
        "sent": sent,
        "delivery": delivery,
        "target": post_target,
        "endpoint": manifest_post.endpoint_for_target(post_target),
        "status": outcome.status,
        "http_status": outcome.http_status,
        "attempts": outcome.attempts,
        "unsigned_notice": UNSIGNED_NOTICE,
        "result": outcome.structured,
        "error": outcome.error,
    }


def _post_delivery(outcome: PostOutcome) -> tuple[bool | None, str]:
    """Classify whether the transport can account for request bytes."""
    if outcome.status != "network_error":
        return True, "sent"
    code = (outcome.error or {}).get("code")
    if code in {"ConnectError", "ConnectTimeout"}:
        return False, "not_sent"
    return None, "unknown"


def _echo_manifest(
    produced: ManifestArtifact,
    post: bool,
    post_target: str,
    key: str | None,
    outcome: PostOutcome | None,
) -> None:
    manifest = produced.manifest
    click.echo("")
    click.echo("AI SAFE2 Project Manifest (aisafe2-project-manifest/1)")
    click.echo(
        f"Agents: {len(manifest['agents'])}; MCP servers: {len(manifest['mcp_servers'])}; "
        f"config files scanned: {len(manifest.get('config_files', []))}"
    )
    click.echo(f"Manifest: {_terminal_text(produced.path)}")
    click.echo(f"Collection notes (local only): {_terminal_text(produced.notes_path)}")
    if not post:
        click.echo("Nothing was sent. Add --post to send it to hosted Tarvin.")
        return
    click.echo(UNSIGNED_NOTICE)
    if outcome is None or outcome.status == "skipped_no_key":
        for line in manual_call_hint(produced.path, target=post_target):
            click.echo(_terminal_text(line))
        return
    click.echo(
        f"Post target: {post_target} ({_terminal_text(manifest_post.endpoint_for_target(post_target))})"
    )
    for line in describe_outcome(outcome):
        click.echo(_terminal_text(line))

"""Create and verify exact-byte skill admission receipts."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import click

from safe2.admission import AdmissionError, create_inventory, issue_receipt, verify_receipt
from safe2.challenge.io import read_json, write_json, write_text


def _limits(function):
    function = click.option(
        "--max-total-bytes", default=100_000_000, type=click.IntRange(1), show_default=True
    )(function)
    function = click.option(
        "--max-file-bytes", default=5_000_000, type=click.IntRange(1), show_default=True
    )(function)
    function = click.option(
        "--max-files", default=10_000, type=click.IntRange(1, 100_000), show_default=True
    )(function)
    return function


@click.group()
def admission() -> None:
    """Inventory, sign, and verify provider-neutral skill admission receipts."""


@admission.command("inventory")
@click.argument("candidate", type=click.Path(path_type=Path, exists=True, file_okay=False))
@click.option("--output", "-o", required=True, type=click.Path(path_type=Path))
@_limits
def inventory_command(
    candidate: Path, output: Path, max_files: int, max_file_bytes: int, max_total_bytes: int
) -> None:
    """Inventory every candidate file without executing or loading the skill."""
    try:
        result = create_inventory(
            candidate,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        write_json(output, result)
    except (AdmissionError, OSError, ValueError) as exc:
        raise click.ClickException(f"Skill inventory failed closed: {exc}") from exc
    click.echo(
        json.dumps(
            {
                "output": str(output),
                "package_digest": result["package_digest"],
                "files": result["coverage"]["files"],
                "coverage_complete": True,
                "authorization_granted": False,
            }
        )
    )


@admission.command("keygen")
@click.option("--private-key", required=True, type=click.Path(path_type=Path))
@click.option("--public-key", required=True, type=click.Path(path_type=Path))
def keygen_command(private_key: Path, public_key: Path) -> None:
    """Generate an Ed25519 key pair; outputs are created exclusively."""
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

        key = Ed25519PrivateKey.generate()
        private_pem = key.private_bytes(
            serialization.Encoding.PEM,
            serialization.PrivateFormat.PKCS8,
            serialization.NoEncryption(),
        ).decode("ascii")
        public_pem = key.public_key().public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        ).decode("ascii")
        write_text(private_key, private_pem)
        try:
            write_text(public_key, public_pem)
        except Exception:
            private_key.unlink(missing_ok=True)
            raise
    except ImportError as exc:
        raise click.ClickException("Install ai-safe2[admission] to generate Ed25519 keys") from exc
    except (OSError, ValueError) as exc:
        raise click.ClickException("Key generation failed; existing files were not replaced") from exc
    click.echo(
        json.dumps(
            {
                "private_key": str(private_key),
                "public_key": str(public_key),
                "public_key_sha256": hashlib.sha256(public_pem.encode("ascii")).hexdigest(),
                "trust_store_updated": False,
            }
        )
    )


@admission.command("issue")
@click.argument("source", type=click.Path(path_type=Path, exists=True, dir_okay=False))
@click.argument("candidate", type=click.Path(path_type=Path, exists=True, file_okay=False))
@click.option(
    "--private-key",
    required=True,
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
)
@click.option("--key-id", required=True)
@click.option("--issuer", required=True)
@click.option("--output", "-o", required=True, type=click.Path(path_type=Path))
@_limits
def issue_command(
    source: Path,
    candidate: Path,
    private_key: Path,
    key_id: str,
    issuer: str,
    output: Path,
    max_files: int,
    max_file_bytes: int,
    max_total_bytes: int,
) -> None:
    """Sign reviewed bytes only after the current strict gate approves them."""
    try:
        result = issue_receipt(
            read_json(source),
            candidate,
            private_path=private_key,
            key_id=key_id,
            issuer=issuer,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        write_json(output, result)
    except (AdmissionError, OSError, ValueError, TypeError) as exc:
        raise click.ClickException(f"Admission receipt was not issued: {exc}") from exc
    click.echo(
        json.dumps(
            {
                "output": str(output),
                "receipt_id": result["receipt_id"],
                "package_digest": result["package"]["package_digest"],
                "gate": result["gate"]["decision"],
                "transparency": result["transparency"]["status"],
                "authorization_granted": False,
            }
        )
    )


@admission.command("verify")
@click.argument("receipt", type=click.Path(path_type=Path, exists=True, dir_okay=False))
@click.argument("candidate", type=click.Path(path_type=Path, exists=True, file_okay=False))
@click.option(
    "--trust-store",
    required=True,
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
)
@click.option(
    "--revocations",
    required=True,
    type=click.Path(path_type=Path, exists=True, dir_okay=False),
)
@click.option("--runtime-request", type=click.Path(path_type=Path, exists=True, dir_okay=False))
@click.option("--output", "-o", type=click.Path(path_type=Path))
@_limits
@click.pass_context
def verify_command(
    ctx: click.Context,
    receipt: Path,
    candidate: Path,
    trust_store: Path,
    revocations: Path,
    runtime_request: Path | None,
    output: Path | None,
    max_files: int,
    max_file_bytes: int,
    max_total_bytes: int,
) -> None:
    """Fail closed on trust, bytes, revocation, policy, or capability mismatch."""
    try:
        result = verify_receipt(
            read_json(receipt),
            candidate,
            trust_store=read_json(trust_store),
            revocations=read_json(revocations),
            runtime_request=read_json(runtime_request) if runtime_request else None,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        if output is not None:
            write_json(output, result)
    except (OSError, ValueError, TypeError) as exc:
        raise click.ClickException("Admission verification could not safely read its inputs") from exc
    click.echo(json.dumps(result, indent=2))
    if result["decision"] != "ALLOW":
        ctx.exit(1)

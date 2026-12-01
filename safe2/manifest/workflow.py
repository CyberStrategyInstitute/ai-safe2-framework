"""Orchestrate manifest collection, validation, and local writing for `assess --manifest`."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from safe2.configuration import resolve_configuration
from safe2.evidence.manifest import EXTERNAL_MANIFEST_RECEIPT_FILENAME as RECEIPT_FILENAME
from safe2.manifest.collect import (
    collect_manifest,
    render_manifest,
    render_notes,
    validate_manifest,
)
from safe2.secure_io import PublishedCleanupError, write_new_atomic

MANIFEST_FILENAME = "aisafe2-project-manifest-1.json"
NOTES_FILENAME = "manifest-collection-notes.json"


@dataclass(frozen=True)
class ManifestArtifact:
    manifest: dict[str, Any]
    path: Path
    sha256: str
    notes_path: Path
    receipt_path: Path | None = None


def build_and_write(
    root: Path,
    *,
    bundle_dir: Path,
    config_path: Path | None,
    manifest_out: Path | None,
    before_manifest_publish: Callable[[os.stat_result], None] | None = None,
) -> ManifestArtifact:
    """Collect, validate against the vendored schema, then write. Nothing is sent anywhere.

    Validation happens before any manifest byte is written. The local notes explaining
    every unfavourable default or omitted key go in the evidence bundle, never the manifest.
    """
    config, _ = resolve_configuration(explicit=config_path, start=root.absolute())
    collection = collect_manifest(
        root,
        project_name=config["project"].get("name", root.name),
        max_files=config["limits"]["max_files"],
        max_file_bytes=config["limits"]["max_file_bytes"],
    )
    validate_manifest(collection.manifest)
    body = render_manifest(collection.manifest)
    digest = hashlib.sha256(body).hexdigest()
    manifest_path = manifest_out.absolute() if manifest_out is not None else bundle_dir / MANIFEST_FILENAME
    notes_path = bundle_dir / NOTES_FILENAME
    receipt_path = bundle_dir / RECEIPT_FILENAME if manifest_out is not None else None
    if manifest_path.resolve() == notes_path.resolve():
        raise ValueError(
            f"--manifest-out must not be the collection notes file {notes_path}; "
            "the notes and the manifest are separate files"
        )
    # The notes go first and the manifest is the last file published, so a failure at any point
    # leaves no manifest behind. The notes were created by this call, so they are removed again
    # if the manifest cannot be written. The one exception is a manifest that was published and
    # only its staging link could not be removed: the manifest then exists, so the notes that
    # explain it stay with it and the error says so.
    receipt_body: bytes | None = None
    if receipt_path is not None:
        receipt: dict[str, Any] = {
            "schema_version": "safe2.external-manifest-receipt.v1",
            "manifest_path": str(manifest_path),
            "manifest_sha256": digest,
        }
        receipt["integrity_sha256"] = hashlib.sha256(
            json.dumps(
                receipt, ensure_ascii=False, sort_keys=True, separators=(",", ":")
            ).encode("utf-8")
        ).hexdigest()
        receipt_body = (json.dumps(receipt, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    try:
        write_new_atomic(notes_path, render_notes(collection.notes, digest))
    except PublishedCleanupError as exc:
        # Published notes with no manifest attempted yet: nothing downstream exists, so undo it.
        notes_path.unlink(missing_ok=True)
        raise OSError(f"could not finish writing {notes_path}: {exc.__cause__}") from exc
    try:
        if receipt_path is not None and receipt_body is not None:
            write_new_atomic(receipt_path, receipt_body)
        write_new_atomic(manifest_path, body, before_publish=before_manifest_publish)
    except PublishedCleanupError as exc:
        if exc.path == manifest_path:
            raise
        # A receipt was published, but the manifest was never attempted. Remove the
        # incomplete side artifacts and report an ordinary write failure. The leftover
        # staging link named by the exception remains explicit for operator cleanup.
        notes_path.unlink(missing_ok=True)
        if receipt_path is not None:
            receipt_path.unlink(missing_ok=True)
        raise OSError(
            f"could not finish writing {exc.path}: {exc.__cause__}; remove leftover staging file {exc.temporary}"
        ) from exc
    except BaseException:
        notes_path.unlink(missing_ok=True)
        if receipt_path is not None:
            receipt_path.unlink(missing_ok=True)
        raise
    return ManifestArtifact(collection.manifest, manifest_path, digest, notes_path, receipt_path)

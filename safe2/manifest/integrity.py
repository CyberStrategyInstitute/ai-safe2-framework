"""Project-scoped trust records for local MCP executables.

The lock is local decision evidence.  It never makes an unknown executable trusted:
an entry is usable only when the configured server, command name, configuration
digest, and current executable bytes all match the recorded values.
"""

from __future__ import annotations

import hashlib
import json
import os
import secrets
import shutil
import stat
import sys
from datetime import UTC, datetime
from pathlib import Path

from safe2.contracts import validate_artifact
from safe2.secure_io import read_regular_bounded, write_new_atomic

LOCK_SCHEMA = "safe2.mcp-integrity-lock.v1"
LOCK_RELATIVE_PATH = Path(".safe2") / "mcp-integrity-lock.json"
MAX_LOCK_BYTES = 1_048_576
MAX_EXECUTABLE_BYTES = 100_000_000


class IntegrityLockError(ValueError):
    """The integrity lock or executable cannot support a verified pin."""


def _digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def resolve_executable(command: str) -> Path:
    """Resolve a direct local executable without invoking it."""
    candidate = Path(command)
    found = str(candidate) if candidate.is_absolute() else shutil.which(command)
    if not found:
        raise IntegrityLockError(f"executable is not on PATH: {command}")
    resolved = Path(found)
    try:
        return resolved.resolve(strict=True)
    except OSError as exc:
        raise IntegrityLockError(f"executable cannot be resolved: {command}") from exc


def executable_digest(command: str) -> tuple[str, str]:
    """Return the resolved basename and SHA-256 of one bounded regular executable."""
    path = resolve_executable(command)
    try:
        body = _read_executable(path)
    except (OSError, ValueError) as exc:
        raise IntegrityLockError(f"executable cannot be read safely: {path.name}") from exc
    return path.name, _digest(body)


def _read_executable(path: Path) -> bytes:
    """Read executable bytes without running them.

    Windows Store application aliases can be opened and hashed but their protected
    ``WindowsApps`` parent cannot be enumerated by an ordinary process. For this one
    use case, the opened regular file and its bounded bytes are the security identity:
    later verification must reproduce the accepted digest. Other platforms retain the
    directory-pinned, no-follow reader.
    """
    if sys.platform != "win32":
        return read_regular_bounded(path, limit=MAX_EXECUTABLE_BYTES)
    flags = os.O_RDONLY | getattr(os, "O_BINARY", 0)
    descriptor = os.open(path, flags)
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise IntegrityLockError("executable is not a regular file")
        if info.st_size > MAX_EXECUTABLE_BYTES:
            raise IntegrityLockError(f"executable exceeds {MAX_EXECUTABLE_BYTES} bytes")
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            body = handle.read(MAX_EXECUTABLE_BYTES + 1)
        if len(body) > MAX_EXECUTABLE_BYTES:
            raise IntegrityLockError(f"executable exceeds {MAX_EXECUTABLE_BYTES} bytes")
        return body
    finally:
        os.close(descriptor)


def load_lock(root: Path) -> tuple[dict[str, dict[str, str]], Path | None]:
    """Load and strictly validate the optional project integrity lock."""
    path = root / LOCK_RELATIVE_PATH
    if not path.exists() and not path.is_symlink():
        return {}, None
    try:
        document = json.loads(read_regular_bounded(path, limit=MAX_LOCK_BYTES))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise IntegrityLockError("MCP integrity lock is not valid bounded JSON") from exc
    if not isinstance(document, dict) or set(document) != {"schema_version", "servers"}:
        raise IntegrityLockError("MCP integrity lock has unknown or missing top-level fields")
    if validate_artifact("mcp-integrity-lock-v1", document):
        raise IntegrityLockError("MCP integrity lock does not match safe2.mcp-integrity-lock.v1")
    if document.get("schema_version") != LOCK_SCHEMA or not isinstance(document.get("servers"), list):
        raise IntegrityLockError(f"MCP integrity lock must use {LOCK_SCHEMA}")
    entries: dict[str, dict[str, str]] = {}
    for item in document["servers"]:
        required = {"name", "command", "config_digest", "sha256", "captured_at"}
        if not isinstance(item, dict) or set(item) != required:
            raise IntegrityLockError("each MCP integrity entry must contain only the required fields")
        if not all(isinstance(item[key], str) and item[key] for key in required):
            raise IntegrityLockError("MCP integrity entry values must be non-empty strings")
        if len(item["sha256"]) != 64 or any(c not in "0123456789abcdef" for c in item["sha256"]):
            raise IntegrityLockError("MCP integrity sha256 must be 64 lowercase hexadecimal characters")
        if len(item["config_digest"]) != 64 or any(c not in "0123456789abcdef" for c in item["config_digest"]):
            raise IntegrityLockError("MCP integrity config_digest must be 64 lowercase hexadecimal characters")
        if item["name"] in entries:
            raise IntegrityLockError(f"duplicate MCP integrity entry: {item['name']}")
        entries[item["name"]] = item
    return entries, path


def render_lock(entries: list[dict[str, str]]) -> bytes:
    document = {"schema_version": LOCK_SCHEMA, "servers": sorted(entries, key=lambda row: row["name"])}
    return (json.dumps(document, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def write_pin(
    root: Path,
    *,
    name: str,
    command: str,
    config_digest: str,
    captured_at: datetime | None = None,
) -> tuple[Path, str]:
    """Create or replace one explicitly accepted executable pin."""
    existing, path = load_lock(root)
    command_name, sha256 = executable_digest(command)
    existing[name] = {
        "name": name,
        "command": command_name,
        "config_digest": config_digest,
        "sha256": sha256,
        "captured_at": (captured_at or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    target = path or (root / LOCK_RELATIVE_PATH)
    target.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    body = render_lock(list(existing.values()))
    if target.exists():
        # Stage a complete sibling before replacement. load_lock already rejected a
        # symlink/reparse-point lock and write_new_atomic pins the same parent.
        staged = target.with_name(f".{target.name}.{secrets.token_hex(16)}.replace")
        write_new_atomic(staged, body)
        try:
            os.replace(staged, target)
        except BaseException:
            staged.unlink(missing_ok=True)
            raise
    else:
        write_new_atomic(target, body)
    return target, sha256


def verify_pin(
    entry: dict[str, str] | None,
    *,
    command: object,
    config_digest: str,
) -> tuple[str | None, str]:
    """Return a trusted digest only after lock, config, command, and bytes match."""
    if entry is None:
        return None, "not_locked"
    if not isinstance(command, str) or not command:
        return None, "not_a_local_executable"
    command_name = Path(command.replace("\\", "/")).name
    if entry["command"].lower() != command_name.lower():
        return None, "command_changed"
    if entry["config_digest"] != config_digest:
        return None, "configuration_changed"
    try:
        _, observed = executable_digest(command)
    except IntegrityLockError:
        return None, "executable_unavailable"
    if observed != entry["sha256"]:
        return None, "digest_mismatch"
    return observed, "verified_lock"

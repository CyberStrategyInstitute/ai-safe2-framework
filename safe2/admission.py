"""Exact-byte, signed skill admission receipts.

This module never executes a candidate package. It keeps static inspection,
human review, cryptographic admission, runtime-envelope checks, and protected
action enforcement as separate states.
"""

from __future__ import annotations

import base64
import hashlib
import json
import stat
import unicodedata
from datetime import UTC, datetime
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath
from typing import Any

from safe2 import __version__
from safe2.bounded_files import inventory as bounded_inventory
from safe2.challenge.io import read_bytes, safe_path
from safe2.contracts import validate_artifact
from safe2.engines import skill_gate

INVENTORY_CANONICALIZATION = "json-sort-keys-compact-utf8-v1"
DEFAULT_MAX_FILES = 10_000
DEFAULT_MAX_FILE_BYTES = 5_000_000
DEFAULT_MAX_TOTAL_BYTES = 100_000_000
_EXECUTABLE_SUFFIXES = {
    ".app",
    ".bat",
    ".bin",
    ".cmd",
    ".com",
    ".dll",
    ".dylib",
    ".elf",
    ".exe",
    ".jar",
    ".msi",
    ".ps1",
    ".scr",
    ".sh",
    ".so",
}
_LOCK_NAMES = {
    "bun.lock",
    "bun.lockb",
    "cargo.lock",
    "composer.lock",
    "gemfile.lock",
    "go.sum",
    "npm-shrinkwrap.json",
    "package-lock.json",
    "pnpm-lock.yaml",
    "poetry.lock",
    "pdm.lock",
    "requirements.txt",
    "uv.lock",
    "yarn.lock",
}


class AdmissionError(ValueError):
    """The candidate or admission input cannot satisfy the fail-closed contract."""


def _canonical_bytes(value: object) -> bytes:
    return json.dumps(
        value,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")


def _digest(value: object) -> str:
    return hashlib.sha256(_canonical_bytes(value)).hexdigest()


def _require_contract(name: str, value: dict[str, Any]) -> None:
    if validate_artifact(name, value):
        raise AdmissionError(f"{name} failed structural validation")


def _parse_time(value: str) -> datetime:
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError as exc:
        raise AdmissionError("timestamp is invalid") from exc
    if parsed.tzinfo is None:
        raise AdmissionError("timestamp must include a timezone")
    return parsed.astimezone(UTC)


def _utc_now() -> datetime:
    return datetime.now(UTC)


def _display_time(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _relative_path(root: Path, path: Path) -> str:
    relative = path.relative_to(root).as_posix()
    pure = PurePosixPath(relative)
    if pure.is_absolute() or not relative or any(part in {"", ".", ".."} for part in pure.parts):
        raise AdmissionError("inventory contains an unsafe relative path")
    return unicodedata.normalize("NFC", relative)


def _file_kind(data: bytes) -> str:
    try:
        encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8-sig"
        text = data.decode(encoding)
        if "\x00" in text:
            raise UnicodeError("binary content")
    except UnicodeError:
        return "binary"
    return "text"


def create_inventory(
    root: Path,
    *,
    max_files: int = DEFAULT_MAX_FILES,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
) -> dict[str, Any]:
    """Inventory every regular file under a local candidate without executing it."""
    if min(max_files, max_file_bytes, max_total_bytes) < 1:
        raise AdmissionError("inventory limits must be positive")
    try:
        package_root = safe_path(root)
        if not package_root.is_dir():
            raise AdmissionError("candidate root must be a directory")
        paths = bounded_inventory(package_root, max_entries=max_files)
    except AdmissionError:
        raise
    except (OSError, ValueError) as exc:
        message = str(exc).lower()
        reason = "symbolic link or unsafe entry" if "symbolic" in message or "reparse" in message else "unsafe or incomplete inventory"
        raise AdmissionError(reason) from exc

    if not paths:
        raise AdmissionError("candidate package is empty")
    records: list[dict[str, Any]] = []
    total = 0
    normalized_paths: set[str] = set()
    skill_present = False
    for path in paths:
        try:
            info = path.lstat()
            if not stat.S_ISREG(info.st_mode):
                raise AdmissionError("inventory contains a non-regular entry")
            if info.st_nlink > 1:
                raise AdmissionError("hard-linked files are not allowed")
            data = read_bytes(path, limit=max_file_bytes)
        except AdmissionError:
            raise
        except (OSError, ValueError) as exc:
            message = str(exc).lower()
            reason = "symbolic link or unsafe entry" if "symbolic" in message or "reparse" in message else "file could not be read within inventory limits"
            raise AdmissionError(reason) from exc
        total += len(data)
        if total > max_total_bytes:
            raise AdmissionError("candidate exceeds the total-byte inventory limit")
        relative = _relative_path(package_root, path)
        collision_key = unicodedata.normalize("NFC", relative).casefold()
        if collision_key in normalized_paths:
            raise AdmissionError("candidate contains cross-platform path collisions")
        normalized_paths.add(collision_key)
        skill_present = skill_present or relative == "SKILL.md"
        suffix = path.suffix.lower()
        executable = bool(info.st_mode & 0o111) or suffix in _EXECUTABLE_SUFFIXES
        records.append(
            {
                "path": relative,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "kind": _file_kind(data),
                "executable": executable,
            }
        )
    if not skill_present:
        raise AdmissionError("candidate root must contain SKILL.md")
    records.sort(key=lambda item: item["path"])
    locks = sorted(item["path"] for item in records if PurePosixPath(item["path"]).name.lower() in _LOCK_NAMES)
    digest_input = {"files": records, "dependency_locks": locks}
    result: dict[str, Any] = {
        "schema_version": "safe2.skill-inventory.v1",
        "algorithm": "sha256",
        "canonicalization": INVENTORY_CANONICALIZATION,
        "package_digest": _digest(digest_input),
        "files": records,
        "dependency_locks": locks,
        "coverage": {"complete": True, "files": len(records), "bytes": total},
        "limitations": [
            "SHA-256 proves byte equality, not safety or publisher identity.",
            "Inventory does not execute, detonate, or interpret candidate code.",
        ],
    }
    _require_contract("skill-inventory-v1", result)
    return result


def _load_private_key(path: Path):
    try:
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    except ImportError as exc:  # pragma: no cover - exercised in minimal installed-package checks
        raise AdmissionError("admission signing requires the ai-safe2[admission] extra") from exc
    try:
        key = serialization.load_pem_private_key(read_bytes(path, limit=16_384), password=None)
    except (OSError, ValueError, TypeError) as exc:
        raise AdmissionError("private key could not be loaded") from exc
    if not isinstance(key, Ed25519PrivateKey):
        raise AdmissionError("private key must be Ed25519")
    return key


def _verify_source_time(source: dict[str, Any], now: datetime) -> None:
    not_before = _parse_time(source["validity"]["not_before"])
    expires_at = _parse_time(source["validity"]["expires_at"])
    approved_at = _parse_time(source["review"]["approved_at"])
    if not_before >= expires_at:
        raise AdmissionError("validity window is empty")
    if approved_at > now:
        raise AdmissionError("review approval is in the future")
    if now < not_before or now >= expires_at:
        raise AdmissionError("review authorization is not currently valid")
    if source["policy"]["scanner_version"] != f"safe2-{__version__}":
        raise AdmissionError("review source scanner version does not match this CLI")


def _signature_payload(receipt: dict[str, Any]) -> bytes:
    return _canonical_bytes({key: value for key, value in receipt.items() if key != "signature"})


def issue_receipt(
    source: dict[str, Any],
    root: Path,
    *,
    private_path: Path,
    key_id: str,
    issuer: str,
    now: datetime | None = None,
    max_files: int = DEFAULT_MAX_FILES,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
) -> dict[str, Any]:
    """Issue a signed receipt after exact-byte review binding and a strict gate."""
    _require_contract("skill-admission-source-v1", source)
    current = (now or _utc_now()).astimezone(UTC)
    _verify_source_time(source, current)
    package = create_inventory(
        root,
        max_files=max_files,
        max_file_bytes=max_file_bytes,
        max_total_bytes=max_total_bytes,
    )
    if package["package_digest"] != source["reviewed_package_digest"]:
        raise AdmissionError("reviewed package digest does not match current bytes")
    try:
        findings = skill_gate.scan(
            Path(root),
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
    except skill_gate.ScanLimitExceeded as exc:
        raise AdmissionError("strict skill gate coverage is incomplete") from exc
    decision, severity = skill_gate.decision_for(findings, strict=True)
    if decision != "APPROVE":
        raise AdmissionError("strict skill gate did not approve the candidate")
    stable_package = create_inventory(
        root,
        max_files=max_files,
        max_file_bytes=max_file_bytes,
        max_total_bytes=max_total_bytes,
    )
    if stable_package != package:
        raise AdmissionError("candidate changed while the strict skill gate was running")

    body: dict[str, Any] = {
        "schema_version": "safe2.skill-admission-receipt.v1",
        "receipt_id": "pending",
        "issued_at": _display_time(current),
        "issuer": issuer,
        "key_id": key_id,
        "subject": source["subject"],
        "package": package,
        "source_identity": source["source_identity"],
        "review": source["review"],
        "policy": source["policy"],
        "validity": source["validity"],
        "invocation_conditions": source["invocation_conditions"],
        "capability_envelope": source["capability_envelope"],
        "gate": {
            "engine": "safe2.skill-gate",
            "engine_version": __version__,
            "mode": "strict",
            "decision": decision,
            "highest_severity": severity,
            "finding_count": len(findings),
            "coverage": {
                "files_read": findings.files_read,
                "text_files": findings.text_files,
                "bytes_read": findings.bytes_read,
                "complete": True,
            },
        },
        "transparency": {"status": "not_registered"},
        "limitations": sorted(
            set(source["limitations"])
            | {
                "A valid receipt binds reviewed bytes and conditions, not absence of harmful behavior.",
                "Runtime restrictions require a separate enforcement point.",
            }
        ),
    }
    body["receipt_id"] = f"urn:safe2:skill-admission:{_digest(body)}"
    key = _load_private_key(private_path)
    body["signature"] = {
        "algorithm": "Ed25519",
        "value": base64.b64encode(key.sign(_signature_payload(body))).decode("ascii"),
    }
    _require_contract("skill-admission-receipt-v1", body)
    return body


def _trusted_key(receipt: dict[str, Any], trust_store: dict[str, Any]) -> dict[str, Any] | None:
    for key in trust_store["keys"]:
        if key["key_id"] == receipt["key_id"] and key["issuer"] == receipt["issuer"]:
            return key
    return None


def _verify_signature(receipt: dict[str, Any], key_record: dict[str, Any]) -> bool:
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey

        key = serialization.load_pem_public_key(key_record["public_key_pem"].encode("ascii"))
        if not isinstance(key, Ed25519PublicKey):
            return False
        signature = base64.b64decode(receipt["signature"]["value"], validate=True)
        key.verify(signature, _signature_payload(receipt))
    except (ImportError, InvalidSignature, ValueError, TypeError):
        return False
    return True


def _valid_window(not_before: str, expires_at: str, now: datetime) -> bool:
    try:
        start = _parse_time(not_before)
        end = _parse_time(expires_at)
    except AdmissionError:
        return False
    return start < end and start <= now < end


def _safe_runtime_path(value: str) -> bool:
    path = PurePosixPath(value)
    return bool(value) and not path.is_absolute() and ".." not in path.parts and "\\" not in value


def _paths_within(requested: list[str], allowed: list[str]) -> bool:
    return all(
        _safe_runtime_path(value) and any(fnmatchcase(value, pattern) for pattern in allowed)
        for value in requested
    )


def _runtime_within(request: dict[str, Any], receipt: dict[str, Any]) -> tuple[bool, bool]:
    conditions = receipt["invocation_conditions"]
    condition_ok = (
        request["provider"] in conditions["providers"]
        and request["harness"] in conditions["harnesses"]
        and request["trigger"] in conditions["triggers"]
    )
    requested = request["capabilities"]
    allowed = receipt["capability_envelope"]
    envelope_ok = (
        _paths_within(requested["filesystem_read"], allowed["filesystem_read"])
        and _paths_within(requested["filesystem_write"], allowed["filesystem_write"])
        and set(requested["network_hosts"]) <= set(allowed["network_hosts"])
        and (not requested["process_execution"] or allowed["process_execution"])
        and (not requested["credential_access"] or allowed["credential_access"])
        and (not requested["browser_access"] or allowed["browser_access"])
        and set(requested["mcp_tools"]) <= set(allowed["mcp_tools"])
        and set(requested["side_effects"]) <= set(allowed["side_effects"])
    )
    return condition_ok, envelope_ok


def verify_receipt(
    receipt: dict[str, Any],
    root: Path,
    *,
    trust_store: dict[str, Any],
    revocations: dict[str, Any],
    runtime_request: dict[str, Any] | None = None,
    now: datetime | None = None,
    max_files: int = DEFAULT_MAX_FILES,
    max_file_bytes: int = DEFAULT_MAX_FILE_BYTES,
    max_total_bytes: int = DEFAULT_MAX_TOTAL_BYTES,
) -> dict[str, Any]:
    """Verify trust, exact bytes, current gate state, and an optional runtime request."""
    checks = {
        "contract": "invalid",
        "trusted_key": "not_found",
        "signature": "invalid",
        "key_validity": "invalid",
        "receipt_validity": "invalid",
        "revocation": "not_checked",
        "policy": "not_allowed",
        "package": "not_checked",
        "current_gate": "not_checked",
        "invocation_conditions": "not_evaluated",
        "runtime_envelope": "not_evaluated",
    }
    reasons: list[str] = []
    current = (now or _utc_now()).astimezone(UTC)
    receipt_id: str | None = None
    package_digest: str | None = None
    revocation_updated_at: str | None = None

    def result() -> dict[str, Any]:
        return _verification_result(
            checks,
            reasons,
            evaluated_at=current,
            receipt_id=receipt_id,
            package_digest=package_digest,
            revocation_updated_at=revocation_updated_at,
            runtime_request_evaluated=runtime_request is not None,
        )

    if validate_artifact("skill-admission-receipt-v1", receipt):
        reasons.append("receipt_contract_invalid")
        return result()
    checks["contract"] = "valid"
    receipt_id = receipt["receipt_id"]
    package_digest = receipt["package"]["package_digest"]
    if validate_artifact("skill-trust-store-v1", trust_store):
        reasons.append("trust_store_contract_invalid")
        return result()
    key = _trusted_key(receipt, trust_store)
    if key is None:
        reasons.append("trusted_key_not_found")
        return result()
    checks["trusted_key"] = "found"
    if _verify_signature(receipt, key):
        checks["signature"] = "valid"
    else:
        reasons.append("signature_invalid")
    if key["status"] == "active" and _valid_window(key["not_before"], key["expires_at"], current):
        checks["key_validity"] = "valid"
    else:
        reasons.append("trusted_key_not_currently_valid")
    if _valid_window(receipt["validity"]["not_before"], receipt["validity"]["expires_at"], current):
        checks["receipt_validity"] = "valid"
    else:
        reasons.append("receipt_not_currently_valid")
    if receipt["policy"]["policy_id"] in key["allowed_policy_ids"]:
        checks["policy"] = "allowed"
    else:
        reasons.append("policy_not_allowed_for_key")

    revocation_violations = validate_artifact("skill-revocations-v1", revocations)
    if revocation_violations:
        reasons.append("revocations_contract_invalid")
    elif not _valid_window(
        revocations["updated_at"], revocations["expires_at"], current
    ):
        revocation_updated_at = revocations["updated_at"]
        checks["revocation"] = "stale"
        reasons.append("revocation_evidence_not_current")
    elif (
        receipt["receipt_id"] in revocations["revoked_receipt_ids"]
        or receipt["key_id"] in revocations["revoked_key_ids"]
    ):
        revocation_updated_at = revocations["updated_at"]
        checks["revocation"] = "revoked"
        reasons.append("receipt_or_key_revoked")
    else:
        revocation_updated_at = revocations["updated_at"]
        checks["revocation"] = "not_revoked"

    try:
        package = create_inventory(
            root,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        if package == receipt["package"]:
            checks["package"] = "exact_match"
        else:
            checks["package"] = "mismatch"
            reasons.append("package_inventory_mismatch")
        findings = skill_gate.scan(
            Path(root),
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        decision, _severity = skill_gate.decision_for(findings, strict=True)
        stable_package = create_inventory(
            root,
            max_files=max_files,
            max_file_bytes=max_file_bytes,
            max_total_bytes=max_total_bytes,
        )
        if stable_package != package:
            checks["package"] = "changed_during_verification"
            checks["current_gate"] = "incomplete"
            reasons.append("package_changed_during_verification")
        elif decision == "APPROVE":
            checks["current_gate"] = "approved"
        else:
            checks["current_gate"] = "rejected"
            reasons.append("current_strict_gate_rejected")
    except (AdmissionError, skill_gate.ScanLimitExceeded, OSError, ValueError):
        checks["package"] = "unavailable_or_unsafe"
        checks["current_gate"] = "incomplete"
        reasons.append("package_verification_incomplete")

    if runtime_request is not None:
        if validate_artifact("skill-runtime-request-v1", runtime_request):
            checks["invocation_conditions"] = "invalid_request"
            checks["runtime_envelope"] = "invalid_request"
            reasons.append("runtime_request_contract_invalid")
        else:
            conditions_ok, envelope_ok = _runtime_within(runtime_request, receipt)
            checks["invocation_conditions"] = "allowed" if conditions_ok else "not_allowed"
            checks["runtime_envelope"] = "within_envelope" if envelope_ok else "exceeds_envelope"
            if not conditions_ok:
                reasons.append("invocation_conditions_not_allowed")
            if not envelope_ok:
                reasons.append("runtime_capability_escalation")
    return result()


def _verification_result(
    checks: dict[str, str],
    reasons: list[str],
    *,
    evaluated_at: datetime,
    receipt_id: str | None,
    package_digest: str | None,
    revocation_updated_at: str | None,
    runtime_request_evaluated: bool,
) -> dict[str, Any]:
    decision = "ALLOW" if not reasons else "DENY"
    result: dict[str, Any] = {
        "schema_version": "safe2.skill-admission-verification.v1",
        "evaluated_at": _display_time(evaluated_at),
        "receipt_id": receipt_id,
        "package_digest": package_digest,
        "runtime_request_evaluated": runtime_request_evaluated,
        "revocation_source_updated_at": revocation_updated_at,
        "decision": decision,
        "checks": checks,
        "reasons": sorted(set(reasons)),
        "authorization_granted": False,
        "limitations": [
            "ALLOW means the supplied evidence met this verifier's named conditions.",
            "The protected action is controlled only if an enforcement point denies non-ALLOW results.",
            "Verification does not certify safety, conformance, or reviewer competence.",
        ],
    }
    _require_contract("skill-admission-verification-v1", result)
    return result


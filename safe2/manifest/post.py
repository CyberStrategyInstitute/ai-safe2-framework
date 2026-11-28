"""Opt-in posting of a project manifest to the hosted Tarvin assessment tool.

One JSON-RPC `tools/call` POST over Streamable HTTP, no session, no `initialize`.
The API key comes only from the environment, is held in memory for the one request,
and is never written to disk, logged, printed, or placed in an exception message. If the
server echoes it back, strings from the reply are redacted before they are truncated,
sanitized, or returned.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import re
import shlex
import time
from collections.abc import Callable
from dataclasses import dataclass
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import httpx

from safe2 import __version__

ENDPOINT = "https://mcp.agency-check.app/pro/mcp"
STAGING_ENDPOINT = "https://ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp"
KEY_ENV = "SAFE2_MCP_PRO_KEY"
STAGING_KEY_ENV = "SAFE2_MCP_PRO_STAGING_KEY"
KEY_PREFIX = "as2k_"
TOOL_NAME = "assess_" + "project"
MAX_BODY_BYTES = 1_048_576
MAX_RESPONSE_BYTES = 1_048_576
POST_DEADLINE_SECONDS = 30
CONNECT_RETRY_DELAY_SECONDS = 0.5
UNSIGNED_NOTICE = (
    "Manifest is UNSIGNED: the server trusts generator.name and cannot verify this CLI produced it "
    "(manifest signing is an open decision)."
)
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_CONTROL = re.compile(r"[\x00-\x1f\x7f-\x9f]")
REDACTED = "[redacted]"
_KEY_SHAPED = re.compile(re.escape(KEY_PREFIX) + r"[A-Za-z0-9_\-]+")


class PostError(ValueError):
    """Raised before any network activity when a post cannot be made safely."""


# The id of the one request sent; only a reply with this id is read.
REQUEST_ID = 1


@dataclass(frozen=True)
class PostOutcome:
    """Result of one post attempt. `error` holds server text that has been sanitized."""

    status: str
    http_status: int | None = None
    structured: dict[str, Any] | None = None
    error: dict[str, Any] | None = None
    attempts: int = 1

    @property
    def succeeded(self) -> bool:
        """True only when the server recorded the manifest; `not_applied` means it did not."""
        return self.status == "ok"


def clean_text(value: object, limit: int = 200) -> str:
    """Neutralize untrusted server text before it reaches a terminal or a log."""
    return _CONTROL.sub("?", str(value))[:limit]


def redact(value: Any, key: str) -> Any:
    """Copy `value` with the key, and any other key-shaped token, removed from every string.

    Dict keys and list items are covered as well as values. This runs on the decoded reply, so
    a key hidden behind JSON escapes is caught, and before any truncation, so a key cannot be
    cut in half and printed in part.
    """
    if isinstance(value, str):
        return _KEY_SHAPED.sub(REDACTED, value.replace(key, REDACTED))
    if isinstance(value, dict):
        return {redact(name, key): redact(item, key) for name, item in value.items()}
    if isinstance(value, list):
        return [redact(item, key) for item in value]
    return value


def endpoint_for_target(target: str) -> str:
    """Return an allowlisted hosted endpoint for a named deployment target."""
    if target == "production":
        return ENDPOINT
    if target == "staging":
        return STAGING_ENDPOINT
    raise PostError("post target must be production or staging")


def key_env_for_target(target: str) -> str:
    """Keep staging and production credentials in distinct environment variables."""
    if target == "production":
        return KEY_ENV
    if target == "staging":
        return STAGING_KEY_ENV
    raise PostError("post target must be production or staging")


def require_key(environ: dict[str, str], target: str = "production") -> str | None:
    """Return the key from the environment, None when unset; reject a malformed one unseen."""
    key_env = key_env_for_target(target)
    key = environ.get(key_env, "").strip()
    if not key:
        return None
    if not key.startswith(KEY_PREFIX) or any(character.isspace() for character in key):
        raise PostError(f"{key_env} is set but is not an {KEY_PREFIX}... Tarvin key")
    return key


def build_body(manifest: dict[str, Any]) -> bytes:
    """The exact JSON-RPC request: `{ "manifest": <manifest> }` as the tool arguments."""
    message = {
        "jsonrpc": "2.0",
        "id": REQUEST_ID,
        "method": "tools/call",
        "params": {"name": TOOL_NAME, "arguments": {"manifest": manifest}},
    }
    body = json.dumps(message, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    if len(body) > MAX_BODY_BYTES:
        raise PostError(f"manifest request is {len(body)} bytes; the server accepts at most {MAX_BODY_BYTES}")
    return body


def manual_call_hint(
    manifest_path: Path, endpoint: str | None = None, *, target: str = "production"
) -> list[str]:
    """What to print when no key is set: where the manifest is and the exact one-line call."""
    endpoint = endpoint or endpoint_for_target(target)
    key_env = key_env_for_target(target)
    call = (
        f"jq -n --slurpfile m {shlex.quote(str(manifest_path))} "
        f"'{{jsonrpc:\"2.0\",id:1,method:\"tools/call\",params:{{name:\"{TOOL_NAME}\","
        "arguments:{manifest:$m[0]}}}' | "
        f"curl -q -sS --max-time {POST_DEADLINE_SECONDS} --max-filesize {MAX_RESPONSE_BYTES} "
        f"--variable %{key_env} --expand-header 'Authorization: Bearer {{{{{key_env}:trim}}}}' "
        f"-X POST {shlex.quote(endpoint)} "
        "-H 'Content-Type: application/json' "
        "-H 'Accept: application/json, text/event-stream' --data-binary @-"
    )
    return [
        f"{key_env} is not set; nothing was sent.",
        f"Manifest: {manifest_path}",
        f"Set {key_env} in your environment and rerun the CLI, or use this command with curl 8.4.0 or newer:",
        call,
    ]


def _check_endpoint(endpoint: str) -> None:
    parts = urlsplit(endpoint)
    if parts.scheme == "https":
        return
    if parts.scheme == "http" and (parts.hostname or "") in _LOOPBACK_HOSTS:
        return
    raise PostError("the endpoint must use https (plain http is allowed only for loopback)")


class _ResponseTooLarge(Exception):
    pass


def _send(
    body: bytes, key: str, endpoint: str, transport: httpx.AsyncBaseTransport | None, deadline: float
) -> tuple[int, str, bytes]:
    # Closing the loop without waiting for its executor keeps an already-running system
    # DNS lookup from delaying the return after cancellation. The HTTP request is cancelled.
    loop = asyncio.new_event_loop()
    task = loop.create_task(_stream_response(body, key, endpoint, transport, deadline))
    try:
        return loop.run_until_complete(task)
    finally:
        try:
            if not task.done():
                task.cancel()
                loop.run_until_complete(asyncio.gather(task, return_exceptions=True))
            loop.run_until_complete(loop.shutdown_asyncgens())
        finally:
            loop.close()


async def _stream_response(
    body: bytes, key: str, endpoint: str, transport: httpx.AsyncBaseTransport | None, deadline: float
) -> tuple[int, str, bytes]:
    headers = {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
        "User-Agent": f"safe2/{__version__} assess-manifest",
    }
    timeout = httpx.Timeout(30.0, connect=10.0)
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError
    async with (
        asyncio.timeout(remaining),
        httpx.AsyncClient(timeout=timeout, follow_redirects=False, transport=transport) as client,
        client.stream("POST", endpoint, content=body, headers=headers) as response,
    ):
        chunks: list[bytes] = []
        total = 0
        async for chunk in response.aiter_bytes():
            if time.monotonic() >= deadline:
                raise TimeoutError
            total += len(chunk)
            if total > MAX_RESPONSE_BYTES:
                raise _ResponseTooLarge
            chunks.append(chunk)
    if time.monotonic() >= deadline:
        raise TimeoutError
    return response.status_code, response.headers.get("content-type", ""), b"".join(chunks)


def _is_reply(message: object) -> bool:
    """A JSON-RPC 2.0 reply to this request: version "2.0", integer id 1, and exactly one of result or error."""
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return False
    identifier = message.get("id")
    if type(identifier) is not int or identifier != REQUEST_ID:
        return False
    return ("result" in message) != ("error" in message)


class _DuplicateResponseField(ValueError):
    pass


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    fields: dict[str, Any] = {}
    for name, value in pairs:
        if name in fields:
            raise _DuplicateResponseField
        fields[name] = value
    return fields


def _finite_float(token: str) -> float:
    """Reject non-JSON constants and finite literals that overflow a Python float."""
    number = float(token)
    if not math.isfinite(number):
        raise ValueError("non-finite response number")
    return number


def _decode(content_type: str, payload: bytes, *, strict: bool = True) -> dict[str, Any] | None:
    """The one reply to this request, or None.

    An event stream may carry notifications and messages for other ids, which are skipped; no
    reply, or more than one, is not a reply. A plain JSON body must itself be the reply. With
    `strict=False` (used only to show detail for an HTTP error, never for success) any JSON object
    with an `error` or `result` is accepted.
    """
    accept = _is_reply if strict else (lambda item: isinstance(item, dict) and ("result" in item or "error" in item))
    load = (
        partial(json.loads, object_pairs_hook=_unique_object, parse_constant=_finite_float, parse_float=_finite_float)
        if strict
        else json.loads
    )
    try:
        text = payload.decode("utf-8", "strict" if strict else "replace")
        if "text/event-stream" in content_type:
            replies: list[dict[str, Any]] = []
            data_lines: list[str] = []

            def consume_event() -> None:
                if not data_lines:
                    return
                try:
                    message = load("\n".join(data_lines))
                except json.JSONDecodeError:
                    data_lines.clear()
                    return  # a keep-alive or comment frame is not the reply
                data_lines.clear()
                if accept(message):
                    replies.append(message)

            for line in text.splitlines():
                if line.startswith("data:"):
                    data_lines.append(line[5:].lstrip())
                elif not line.strip():
                    consume_event()
            consume_event()
            return replies[0] if len(replies) == 1 or (replies and not strict) else None
        message = load(text)
    except _DuplicateResponseField:
        raise
    except (ValueError, RecursionError):
        return None
    if not strict:
        return message if isinstance(message, dict) else None
    return message if _is_reply(message) else None


def _tool_error(result: dict[str, Any], key: str) -> dict[str, Any]:
    """Pull `{error:{code,message,...}}` out of an isError result's text, sanitized."""
    error: dict[str, Any] = {"code": "tool_error", "message": ""}
    content = result.get("content")
    first = content[0] if isinstance(content, list) and content and isinstance(content[0], dict) else {}
    try:
        # The text is JSON inside a string, so a key written with escapes only decodes here.
        parsed = redact(json.loads(str(first.get("text", ""))), key)
    except (json.JSONDecodeError, RecursionError):
        return error
    raw = parsed.get("error") if isinstance(parsed, dict) else None
    if not isinstance(raw, dict):
        return error
    error["code"] = clean_text(raw.get("code", "tool_error"), 64)
    error["message"] = clean_text(raw.get("message", ""))
    if isinstance(raw.get("upgrade_url"), str):
        error["upgrade_url"] = clean_text(raw["upgrade_url"], 300)
    if isinstance(raw.get("issues"), list):
        error["issues"] = [
            {"path": clean_text(issue.get("path", "/"), 120), "message": clean_text(issue.get("message", ""), 160)}
            for issue in raw["issues"][:20]
            if isinstance(issue, dict)
        ]
    return error


def _manifest_digest(manifest: dict[str, Any]) -> str:
    """Match Tarvin's canonicalJson for manifest fields (ASCII keys, bounded integers)."""
    canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return "sha256:" + hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _success_identity_error(
    structured: dict[str, Any], manifest: dict[str, Any]
) -> dict[str, str] | None:
    """Validate the server's identity echo before treating `applied` as success."""
    echoed_manifest = structured.get("manifest")
    if not isinstance(echoed_manifest, dict):
        return {"code": "manifest_identity_missing", "message": "manifest identity is missing"}
    digest, source, name = echoed_manifest.get("digest"), echoed_manifest.get("source"), structured.get("name")
    if not all(isinstance(value, str) and value for value in (digest, source, name)):
        return {
            "code": "manifest_identity_missing",
            "message": "manifest digest, source, or project name is missing or malformed",
        }
    project = manifest.get("project")
    project_name = project.get("name") if isinstance(project, dict) else None
    if digest != _manifest_digest(manifest):
        return {
            "code": "manifest_identity_mismatch",
            "message": "manifest digest does not match the submitted manifest",
        }
    if source != "cli" or name != project_name:
        return {
            "code": "manifest_identity_mismatch",
            "message": "manifest source or project name does not match the submission",
        }
    return None


def _interpret(
    http_status: int,
    content_type: str,
    payload: bytes,
    key: str,
    manifest: dict[str, Any],
) -> PostOutcome:
    if http_status in {401, 403}:
        return PostOutcome("auth_failed", http_status)
    http_ok = 200 <= http_status < 300
    try:
        message = _decode(content_type, payload, strict=http_ok)
    except _DuplicateResponseField:
        return PostOutcome("bad_response", http_status, error={"code": "duplicate_response_field", "message": ""})
    if not http_ok:
        detail = None
        if message and isinstance(message.get("error"), dict):
            detail = {
                "code": "http_error",
                "message": clean_text(redact(message["error"].get("message", ""), key)),
            }
        return PostOutcome("http_error", http_status, error=detail)
    if message is None:
        return PostOutcome("bad_response", http_status)
    if isinstance(message.get("error"), dict):
        rpc = message["error"]
        return PostOutcome(
            "tool_error",
            http_status,
            error={"code": "rpc_error", "message": clean_text(redact(rpc.get("message", ""), key))},
        )
    result = message.get("result")
    if not isinstance(result, dict):
        return PostOutcome("bad_response", http_status)
    if "isError" in result and not isinstance(result["isError"], bool):
        return PostOutcome("bad_response", http_status, error={"code": "is_error_not_boolean", "message": ""})
    if result.get("isError") is True:
        error = _tool_error(result, key)
        status = error["code"] if error["code"] in {"pro_required", "invalid_manifest"} else "tool_error"
        return PostOutcome(status, http_status, error=error)
    structured = result.get("structuredContent")
    if not isinstance(structured, dict):
        return PostOutcome("bad_response", http_status)
    applied = structured.get("applied")
    if applied is True:
        identity_error = _success_identity_error(structured, manifest)
        public_result = redact(structured, key)
        if identity_error is not None:
            return PostOutcome("bad_response", http_status, structured=public_result, error=identity_error)
        return PostOutcome("ok", http_status, structured=public_result)
    if applied is False:
        return PostOutcome("not_applied", http_status, structured=redact(structured, key))
    # Missing, null, 0, "false", or an object is not a statement that the record was kept: fail closed.
    return PostOutcome("bad_response", http_status, error={"code": "applied_not_boolean", "message": ""})


def post_manifest(
    manifest: dict[str, Any],
    *,
    key: str,
    endpoint: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    sleep: Callable[[float], None] = time.sleep,
) -> PostOutcome:
    """Send one request. Retries once on a connect error or connect timeout only; never on any HTTP status.

    Both failures happen before any request byte is sent, so the retry cannot duplicate a write.
    A read, write, or overall timeout is not retried: the server may already have the manifest.
    """
    target = endpoint or ENDPOINT
    _check_endpoint(target)
    body = build_body(manifest)
    deadline = time.monotonic() + POST_DEADLINE_SECONDS
    attempts = 0
    while True:
        attempts += 1
        try:
            http_status, content_type, payload = _send(body, key, target, transport, deadline)
        except (httpx.ConnectError, httpx.ConnectTimeout) as exc:
            if attempts >= 2 or deadline - time.monotonic() <= CONNECT_RETRY_DELAY_SECONDS:
                return PostOutcome("network_error", attempts=attempts, error={"code": type(exc).__name__, "message": ""})
            sleep(CONNECT_RETRY_DELAY_SECONDS)
            continue
        except _ResponseTooLarge:
            return PostOutcome("bad_response", attempts=attempts, error={"code": "response_too_large", "message": ""})
        except TimeoutError:
            return PostOutcome("network_error", attempts=attempts, error={"code": "post_deadline_exceeded", "message": ""})
        except httpx.HTTPError as exc:
            return PostOutcome("network_error", attempts=attempts, error={"code": type(exc).__name__, "message": ""})
        try:
            outcome = _interpret(http_status, content_type, payload, key, manifest)
        except RecursionError:
            # A reply nested deeper than the redactor can walk is not trusted or shown.
            return PostOutcome("bad_response", http_status, attempts=attempts)
        return PostOutcome(
            outcome.status, outcome.http_status, outcome.structured, outcome.error, attempts
        )


def _missing_gaps(data: dict[str, Any]) -> list[dict[str, Any]] | None:
    """The reply's missing-control gaps, or None when they cannot be trusted as a count.

    Tarvin lists exactly the controls whose state is `missing` in `gaps` and counts them in
    `summary.missing`. A count is shown only when `gaps` is a list of objects that are all
    `missing` and its length equals a non-negative integer `summary.missing`; an absent,
    malformed, or contradictory reply is never shown as a number.
    """
    raw_gaps, summary = data.get("gaps"), data.get("summary")
    if not isinstance(raw_gaps, list) or not all(isinstance(gap, dict) and gap.get("state") == "missing" for gap in raw_gaps):
        return None
    declared = summary.get("missing") if isinstance(summary, dict) else None
    if type(declared) is not int or declared < 0 or declared != len(raw_gaps):
        return None
    return raw_gaps


def describe_outcome(outcome: PostOutcome) -> list[str]:
    """Human summary lines. Server-supplied text is sanitized; the key is never available here."""
    lines: list[str] = []
    if outcome.status in {"ok", "not_applied"} and outcome.structured is not None:
        data = outcome.structured
        lines.append(f"Project: {clean_text(data.get('name', ''))} ({clean_text(data.get('project_id', ''))})")
        lines.append(f"ACT tier: {clean_text(data.get('act_tier', 'unknown'), 32)}")
        if outcome.status == "not_applied":
            lines.append(
                "NOT APPLIED: the server did not record this manifest "
                f"({clean_text(data.get('reason', 'unspecified'))}). Nothing was changed, and the command "
                "exits 1. The server treats a manifest it does not recognize as CLI-generated as "
                "model-supplied and never lets it replace an existing CLI record; check that the "
                "hosted service recognizes this generator name."
            )
        else:
            lines.append("Applied: yes")
        gaps = _missing_gaps(data)
        if gaps is None:
            lines.append("Missing controls: unknown (the server reply has no readable gap list)")
            gaps = []
        else:
            lines.append(f"Missing controls: {len(gaps)}")
        for gap in gaps[:20]:
            lines.append(
                f"  - {clean_text(gap.get('control_id', ''), 40)} "
                f"{clean_text(gap.get('name', ''), 100)} [{clean_text(gap.get('severity', ''), 20)}]"
            )
        lines.append(f"Snapshot: {clean_text(data.get('snapshot_id', 'none'), 64)}")
        if data.get("signed") is False:
            lines.append("Server reports signed: false (no signature is applied to the record).")
        return lines
    error = outcome.error or {}
    if outcome.status == "pro_required":
        lines.append("Tarvin access is required for the hosted assessment; nothing was recorded.")
        if error.get("upgrade_url"):
            lines.append(f"Upgrade: {error['upgrade_url']}")
    elif outcome.status == "invalid_manifest":
        lines.append("The server rejected the manifest as invalid; nothing was recorded.")
        lines.extend(f"  - {issue['path']}: {issue['message']}" for issue in error.get("issues", []))
    elif outcome.status == "auth_failed":
        lines.append(f"The server rejected the API key (HTTP {outcome.http_status}); nothing was recorded.")
    elif outcome.status == "network_error":
        if error.get("code") == "post_deadline_exceeded":
            lines.append("The post exceeded its overall deadline. Whether the server applied it is unknown.")
        else:
            lines.append(
                f"Could not reach the server ({error.get('code', 'error')}) after {outcome.attempts} attempt(s)."
            )
    else:
        lines.append(f"The post did not succeed: {outcome.status}")
        if outcome.http_status:
            lines.append(f"  HTTP status: {outcome.http_status}")
        if error.get("code") or error.get("message"):
            lines.append(f"  Server error: {error.get('code', '')} {error.get('message', '')}".rstrip())
    return lines

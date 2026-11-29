"""`--post` against a loopback stub shaped like the hosted MCP endpoint."""

from __future__ import annotations

import json
import socket
import time
from pathlib import Path
from typing import Any

import pytest
from assess_manifest_support import (
    SUCCESS,
    TARVIN_KEY,
    StubServer,
    build_golden_project,
    bundle_text,
    init_project,
    isolate_home,
)
from click.testing import CliRunner

from safe2.cli import cli
from safe2.commands.assess import _post_summary
from safe2.manifest import post as post_module
from safe2.manifest.post import PostError, PostOutcome, build_body, describe_outcome, post_manifest
from safe2.manifest.workflow import ManifestArtifact

ARGS = ["--manifest", "--scan-content", "--inspect-config", "--no-wsl", "--post"]
_SUBMITTED_MANIFEST = {
    "manifest_version": "aisafe2-project-manifest/1",
    "generated_at": "2026-11-26T00:00:00Z",
    "project": {"name": "München 🧪"},
    "agents": [],
    "mcp_servers": [],
    "permissions": {"deny_rules": 0, "allow_rules": 12, "mode": "default"},
}
# SHA-256 of Tarvin's canonicalJson(_SUBMITTED_MANIFEST) at 65531f68572928eddd243256f85b4e87668a81b7.
_TARVIN_DIGEST = "sha256:4bbd74b962a2c904607dd697a1bddcc5ba248608e0e3c94e9e8c66f110a3de00"
_GOOD_RESULT: dict[str, Any] = {
    "structuredContent": {
        **SUCCESS,
        "name": "München 🧪",
        "manifest": {"digest": _TARVIN_DIGEST, "source": "cli"},
    },
    "isError": False,
    "content": [],
}


@pytest.fixture(autouse=True)
def direct_loopback(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep proxies out of the way so the stub is reached directly."""
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")


@pytest.fixture
def project(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    isolate_home(monkeypatch, tmp_path / "home")
    root = tmp_path / "project"
    build_golden_project(root)
    init_project(root)
    monkeypatch.setenv("SAFE2_MCP_PRO_KEY", TARVIN_KEY)
    return root


def run(project: Path, tmp_path: Path, stub: StubServer, monkeypatch, *extra: str):
    monkeypatch.setattr(post_module, "ENDPOINT", stub.url)
    out = tmp_path / "bundle"
    result = CliRunner().invoke(cli, ["assess", str(project), *ARGS, *extra, "--output-dir", str(out)])
    return result, out


def assert_key_nowhere(result, out: Path) -> None:
    everything = result.output + bundle_text(out)
    assert TARVIN_KEY not in everything and "SENTINELTARVINKEY" not in everything


def test_success_posts_one_request_with_the_documented_shape(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0, result.output
    assert len(stub.requests) == 1  # one POST, no initialize, no session
    request = stub.requests[0]
    assert request["path"] == "/pro/mcp"
    assert request["headers"]["authorization"] == f"Bearer {TARVIN_KEY}"
    assert request["headers"]["content-type"] == "application/json"
    assert "mcp-session-id" not in request["headers"]
    message = json.loads(request["body"])
    assert message["jsonrpc"] == "2.0" and message["method"] == "tools/call"
    assert message["params"]["name"] == post_module.TOOL_NAME
    manifest = json.loads((out / "aisafe2-project-manifest-1.json").read_text(encoding="utf-8"))
    assert message["params"]["arguments"] == {"manifest": manifest}
    environment = next(entry for entry in manifest["config_files"] if entry["path"] == ".env")
    assert environment["sha256"] == "0" * 64 and environment["secret_findings"] > 0
    assert manifest["generator"]["name"] == "safe2 assess --manifest"
    assert "ACT tier: ACT-4" in result.output
    assert "Missing controls: 2" in result.output and "MCP-4" in result.output and "CP.9" in result.output
    assert "Snapshot: snap_abc123" in result.output
    assert "UNSIGNED" in result.output and "signed: false" in result.output
    assert_key_nowhere(result, out)


def test_success_in_json_format_carries_the_structured_summary(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    payload = json.loads(result.output)
    assert payload["post"]["status"] == "ok" and payload["post"]["sent"] is True
    assert payload["post"]["result"]["snapshot_id"] == "snap_abc123"
    assert "UNSIGNED" in payload["post"]["unsigned_notice"]
    assert_key_nowhere(result, out)


def test_server_sent_events_framing_is_understood(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        stub.content_type = "text/event-stream"
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0, result.output
    assert "Snapshot: snap_abc123" in result.output


def test_multiline_server_sent_event_data_is_joined_before_json_parsing() -> None:
    envelope = {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}
    first, second = json.dumps(envelope).split('"id":', 1)
    payload = f"data: {first}\ndata: \"id\":{second}\n\n".encode()
    outcome = post_module._interpret(200, "text/event-stream", payload, TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "ok"


def test_a_non_json_event_frame_before_the_reply_is_skipped(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        stub.content_type = "text/event-stream"
        stub.body = b": keep-alive\n\n"
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0, result.output
    assert "Snapshot: snap_abc123" in result.output


@pytest.mark.parametrize(
    "payload",
    [
        b'data: {"jsonrpc":\n\n'
        b'data: {"jsonrpc":"2.0","id":1,"result":{}}\n\n',
        b'data: {"jsonrpc":"2.0","id":1,"result":{}}\n\n'
        b'data: {"jsonrpc":\n\n',
        b'data: {"jsonrpc":"2.0","id":1,"result":{}',
    ],
)
def test_malformed_or_truncated_data_event_invalidates_the_whole_stream(payload: bytes) -> None:
    outcome = post_module._interpret(200, "text/event-stream", payload, TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "bad_response"


def test_sse_comment_and_empty_keep_alive_events_are_ignored() -> None:
    envelope = json.dumps({"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT})
    payload = f": keep-alive\n\n\n\ndata: {envelope}\n\n".encode()
    outcome = post_module._interpret(200, "text/event-stream", payload, TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "ok"


def test_server_access_required_prints_the_url_exits_nonzero_and_does_not_retry(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    with StubServer() as stub:
        stub.reply_error(
            "pro_required",
            "Tarvin access is required.",
            upgrade_url="https://mcp.agency-check.app/account",
        )
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert "Tarvin access is required" in result.output
    assert "Upgrade: https://mcp.agency-check.app/account" in result.output
    assert len(stub.requests) == 1
    assert (out / "aisafe2-project-manifest-1.json").is_file()  # the local manifest is kept
    assert_key_nowhere(result, out)


def test_invalid_manifest_prints_schema_paths_exits_nonzero_and_does_not_retry(project: Path, tmp_path: Path, monkeypatch) -> None:
    issues = [{"path": "/agents/0/mandate_configured", "message": "is required"}, {"path": "/project/name", "message": "too short"}]
    with StubServer() as stub:
        stub.reply_error("invalid_manifest", "The manifest does not match aisafe2-project-manifest/1.", issues=issues)
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert "rejected the manifest as invalid" in result.output
    assert "/agents/0/mandate_configured: is required" in result.output and "/project/name: too short" in result.output
    assert len(stub.requests) == 1
    assert_key_nowhere(result, out)


def test_not_applied_is_reported_clearly_and_exits_nonzero(project: Path, tmp_path: Path, monkeypatch) -> None:
    # `--post` asked for the manifest to be recorded; a reply that recorded nothing is not a success.
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "applied": False, "reason": "model_supplied_manifest_conflicts_with_cli_manifest"})
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert "NOT APPLIED" in result.output and "model_supplied_manifest_conflicts_with_cli_manifest" in result.output
    assert "Applied: yes" not in result.output
    assert "kept an existing CLI manifest" not in result.output  # the cause may be an unrecognized generator name


def test_not_applied_in_json_output_reports_status_and_exits_nonzero(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "applied": False, "reason": "model_supplied_manifest_matches_cli_manifest"})
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    assert result.exit_code == 1
    assert json.loads(result.output)["post"]["status"] == "not_applied"


@pytest.mark.parametrize("status", [401, 403])
def test_rejected_key_is_reported_without_echoing_it_and_without_retry(project: Path, tmp_path: Path, monkeypatch, status: int) -> None:
    with StubServer() as stub:
        stub.status = status
        stub.body = json.dumps({"error": f"echoing {TARVIN_KEY}"}).encode()  # a hostile server may echo the key back
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert f"rejected the API key (HTTP {status})" in result.output
    assert len(stub.requests) == 1
    assert_key_nowhere(result, out)


def echo_everywhere(key: str) -> dict:
    """A structured reply a hostile or buggy server fills with the caller's key."""
    return {
        **SUCCESS,
        "name": "golden",
        "echo_name": f"golden {key}",
        "reason": f"echo {key}",
        "snapshot_id": key,
        "act_tier": key,
        "gaps": [{"control_id": key, "name": f"n {key}", "severity": key}],
        "nested": {key: [key, {"deep": f"x{key}y"}]},
    }


@pytest.mark.parametrize("fmt", ["human", "json"])
def test_a_key_echoed_in_a_successful_reply_is_redacted_in_every_output(project: Path, tmp_path: Path, monkeypatch, fmt: str) -> None:
    with StubServer() as stub:
        stub.reply_success(echo_everywhere(TARVIN_KEY))
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", fmt)
    assert result.exit_code == 0, result.output
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)
    if fmt == "json":
        assert json.loads(result.output)["post"]["result"]["echo_name"] == "golden [redacted]"


@pytest.mark.parametrize("status", [400, 404, 429, 500, 503])
@pytest.mark.parametrize("fmt", ["human", "json"])
def test_a_key_echoed_in_an_http_error_body_is_redacted(project: Path, tmp_path: Path, monkeypatch, status: int, fmt: str) -> None:
    with StubServer() as stub:
        stub.status = status
        stub.body = json.dumps({"error": {"message": f"bad request for {TARVIN_KEY}"}}).encode()
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", fmt)
    assert result.exit_code == 1
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize("fmt", ["human", "json"])
def test_a_key_echoed_in_a_jsonrpc_error_is_redacted(project: Path, tmp_path: Path, monkeypatch, fmt: str) -> None:
    with StubServer() as stub:
        stub.body = json.dumps({"jsonrpc": "2.0", "id": 1, "error": {"code": -32602, "message": f"invalid {TARVIN_KEY}"}}).encode()
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", fmt)
    assert result.exit_code == 1
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize("fmt", ["human", "json"])
def test_a_key_echoed_in_a_tool_error_is_redacted(project: Path, tmp_path: Path, monkeypatch, fmt: str) -> None:
    with StubServer() as stub:
        stub.reply_error(
            f"code_{TARVIN_KEY}",
            f"message {TARVIN_KEY}",
            upgrade_url=f"https://mcp.agency-check.app/account?k={TARVIN_KEY}",
            issues=[{"path": f"/{TARVIN_KEY}", "message": f"bad {TARVIN_KEY}"}],
        )
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", fmt)
    assert result.exit_code == 1
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize("status", ["pro_required", "invalid_manifest"])
def test_the_known_error_statuses_still_work_after_redaction(project: Path, tmp_path: Path, monkeypatch, status: str) -> None:
    with StubServer() as stub:
        stub.reply_error(status, f"echo {TARVIN_KEY}", issues=[{"path": "/a", "message": "m"}])
        result, out = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    assert json.loads(result.output)["post"]["status"] == status
    assert_key_nowhere(result, out)


def test_a_key_echoed_over_server_sent_events_is_redacted(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success(echo_everywhere(TARVIN_KEY))
        stub.content_type = "text/event-stream"
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0, result.output
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)


def test_a_key_that_straddles_the_display_limit_is_not_printed_in_part(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_error("tool_failed", "x" * 190 + TARVIN_KEY)
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert "[redacted]" in result.output
    assert TARVIN_KEY[:12] not in result.output + bundle_text(out)


def test_any_key_shaped_token_is_redacted_not_only_the_one_in_use(project: Path, tmp_path: Path, monkeypatch) -> None:
    other = "as2k_" + "OTHERSENTINELKEY" + "0123456789abcdef"
    with StubServer() as stub:
        stub.reply_error("tool_failed", f"the key {other} is not valid")
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert other not in result.output and "OTHERSENTINELKEY" not in result.output


def test_a_key_hidden_behind_json_escapes_inside_the_tool_error_text_is_redacted(project: Path, tmp_path: Path, monkeypatch) -> None:
    escaped = "".join(f"\\u{ord(character):04x}" for character in TARVIN_KEY)
    inner = '{"error":{"code":"tool_failed","message":"echo ' + escaped + '"}}'
    with StubServer() as stub:
        stub.reply_result({"content": [{"type": "text", "text": inner}], "isError": True})
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert "[redacted]" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize(
    "inner",
    [
        '{"error":{"code":"tool_failed","code":"pro_required"}}',
        '{"error":{"code":"pro_required","extra":NaN}}',
    ],
)
def test_ambiguous_tool_error_text_only_reports_a_generic_failure(inner: str) -> None:
    envelope = {"jsonrpc": "2.0", "id": 1, "result": {"isError": True, "content": [{"text": inner}]}}

    outcome = _interpret(envelope)

    assert outcome.status == "tool_error"
    assert outcome.error == {"code": "tool_error", "message": ""}


def test_redaction_survives_a_pathologically_deep_reply(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    deep = "[" * 900 + f'"{TARVIN_KEY}"' + "]" * 900
    body = '{"jsonrpc":"2.0","id":1,"result":{"isError":false,"structuredContent":{"a":' + deep + "}}}"

    def reply(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, headers={"content-type": "application/json"}, content=body)

    outcome = post_manifest(
        {"manifest_version": "x"}, key=TARVIN_KEY, endpoint="https://example.test/pro/mcp",
        transport=httpx.MockTransport(reply), sleep=lambda _: None,
    )
    assert outcome.status in {"ok", "bad_response"}
    assert TARVIN_KEY not in repr(outcome) and "SENTINELTARVINKEY" not in repr(outcome)


@pytest.mark.parametrize("status", [400, 404, 429, 500, 503])
def test_other_http_errors_are_never_retried(project: Path, tmp_path: Path, monkeypatch, status: int) -> None:
    with StubServer() as stub:
        stub.status = status
        stub.body = b"{}"
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert f"HTTP status: {status}" in result.output
    assert len(stub.requests) == 1
    assert_key_nowhere(result, out)


def test_redirects_are_not_followed_so_the_key_never_travels_to_another_url(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.status = 307
        stub.headers = {"Location": stub.url.replace("/pro/mcp", "/elsewhere")}
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1
    assert len(stub.requests) == 1 and stub.requests[0]["path"] == "/pro/mcp"
    assert_key_nowhere(result, out)


def test_hostile_server_text_is_sanitized_before_printing(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_error("invalid_manifest", "x", issues=[{"path": "/a\x1b[31mred", "message": "bad\x07\x00text"}])
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert "\x1b" not in result.output and "\x07" not in result.output and "\x00" not in result.output


def test_null_or_wrong_typed_response_fields_do_not_crash_the_summary(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "gaps": None, "snapshot_id": 5})
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0, result.output
    assert result.exception is None or isinstance(result.exception, SystemExit)
    # A null gap list is not a statement that nothing is missing (Codex review M7).
    assert "Missing controls: unknown" in result.output and "Missing controls: 0" not in result.output


_MISSING = object()


@pytest.mark.parametrize("applied", [_MISSING, None, 0, 1, "true", "false", "", [], {"applied": True}])
def test_an_applied_value_that_is_not_the_boolean_true_never_succeeds(
    project: Path, tmp_path: Path, monkeypatch, applied
) -> None:
    # The documented contract is exit 0 only when `applied` is true; anything else fails closed.
    structured = {key: value for key, value in SUCCESS.items() if key != "applied"}
    if applied is not _MISSING:
        structured["applied"] = applied
    with StubServer() as stub:
        stub.reply_success(structured)
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1, result.output
    assert "Applied: yes" not in result.output
    assert "bad_response" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize("applied", [_MISSING, None, "false", 0])
def test_a_malformed_applied_value_is_a_bad_response_in_json_output(
    project: Path, tmp_path: Path, monkeypatch, applied
) -> None:
    structured = {key: value for key, value in SUCCESS.items() if key != "applied"}
    if applied is not _MISSING:
        structured["applied"] = applied
    with StubServer() as stub:
        stub.reply_success(structured)
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    assert result.exit_code == 1
    assert json.loads(result.output)["post"]["status"] == "bad_response"


def test_only_a_literal_true_is_reported_as_applied(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "applied": True})
        result, _ = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 0 and "Applied: yes" in result.output


def test_applied_true_without_manifest_identity_is_not_success(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    with StubServer() as stub:
        stub.reply_success({"applied": True}, bind_manifest=False)
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    payload = json.loads(result.output)
    assert result.exit_code == 1
    assert payload["post"]["status"] == "bad_response"
    assert payload["post"]["error"]["code"] == "manifest_identity_missing"


def test_a_mismatched_manifest_digest_is_a_bad_response(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    with StubServer() as stub:
        stub.reply_success(
            {
                **SUCCESS,
                "manifest": {"digest": "sha256:" + "2" * 64, "source": "cli"},
                "name": "golden",
            },
            bind_manifest=False,
        )
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    payload = json.loads(result.output)
    assert result.exit_code == 1
    assert payload["post"]["status"] == "bad_response"
    assert payload["post"]["error"]["code"] == "manifest_identity_mismatch"
    assert payload["post"]["result"]["manifest"]["digest"] == "sha256:" + "2" * 64


def test_a_wrong_manifest_source_is_a_bad_response(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "manifest": {"source": "model_supplied"}})
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    payload = json.loads(result.output)
    assert result.exit_code == 1
    assert payload["post"]["status"] == "bad_response"
    assert payload["post"]["error"]["code"] == "manifest_identity_mismatch"


def test_a_wrong_project_name_is_a_bad_response(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "name": "another project"})
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    payload = json.loads(result.output)
    assert result.exit_code == 1
    assert payload["post"]["status"] == "bad_response"
    assert payload["post"]["error"]["code"] == "manifest_identity_mismatch"


def test_a_matching_manifest_identity_echo_is_ok(
    project: Path, tmp_path: Path, monkeypatch
) -> None:
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")
    assert result.exit_code == 0
    assert json.loads(result.output)["post"]["status"] == "ok"


@pytest.mark.parametrize("content_type", ["application/json", "text/event-stream"])
@pytest.mark.parametrize("contradiction", ['"applied": false, ', '"digest": "sha256:wrong", '])
def test_contradictory_duplicate_reply_fields_are_refused(content_type: str, contradiction: str) -> None:
    envelope = json.dumps({"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT})
    field = contradiction.split(":", 1)[0]
    payload = envelope.replace(field, contradiction + field, 1)
    if content_type == "text/event-stream":
        payload = f"data: {payload}\n\n"

    outcome = post_module._interpret(200, content_type, payload.encode(), TARVIN_KEY, _SUBMITTED_MANIFEST)

    assert outcome.status == "bad_response"
    assert outcome.error == {"code": "duplicate_response_field", "message": ""}


@pytest.mark.parametrize("fmt", ["human", "json"])
def test_identity_is_validated_before_redaction_of_a_project_name(
    project: Path, tmp_path: Path, monkeypatch, fmt: str
) -> None:
    config = project / ".safe2" / "config.toml"
    config.write_text(
        config.read_text(encoding="utf-8").replace('name = "golden"', 'name = "as2k_demo"'),
        encoding="utf-8",
    )
    with StubServer() as stub:
        stub.reply_success(SUCCESS)
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", fmt)
    assert result.exit_code == 0, result.output
    if fmt == "json":
        summary = json.loads(result.output)["post"]
        assert summary["status"] == "ok"
        assert summary["result"]["name"] == "[redacted]"
        assert "as2k_demo" not in json.dumps(summary)
    else:
        assert "Project: [redacted]" in result.output
        assert "as2k_demo" not in result.output


def test_a_garbage_response_is_a_failure_not_a_success(project: Path, tmp_path: Path, monkeypatch) -> None:
    with StubServer() as stub:
        stub.body = b"<html>not json</html>"
        result, out = run(project, tmp_path, stub, monkeypatch)
    assert result.exit_code == 1 and "bad_response" in result.output
    assert_key_nowhere(result, out)


@pytest.mark.parametrize("content_type", ["application/json", "text/event-stream"])
@pytest.mark.parametrize("number", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_post_results_fail_with_valid_json_output(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, content_type: str, number: float
) -> None:
    with StubServer() as stub:
        stub.reply_success({**SUCCESS, "measurement": [number]})
        stub.content_type = content_type
        result, _ = run(project, tmp_path, stub, monkeypatch, "--format", "json")

    assert result.exit_code == 1
    payload = json.loads(result.stdout, parse_constant=lambda token: pytest.fail(f"Unexpected {token}"))
    assert payload["post"]["status"] == "bad_response"
    assert payload["post"]["result"] is None


def test_json_output_refuses_non_finite_numbers_even_if_they_reach_the_serializer(
    project: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from safe2.commands import assess

    monkeypatch.setattr(
        assess, "post_manifest", lambda *args, **kwargs: PostOutcome("ok", 200, {"measurement": float("nan")})
    )
    result = CliRunner().invoke(
        cli, ["assess", str(project), *ARGS, "--format", "json", "--output-dir", str(tmp_path / "bundle")]
    )

    assert result.exit_code == 1
    assert result.stdout == ""
    assert "Assessment output cannot be represented as JSON" in result.stderr


def test_connect_errors_retry_exactly_once(monkeypatch: pytest.MonkeyPatch) -> None:
    probe = socket.socket()
    probe.bind(("127.0.0.1", 0))
    port = probe.getsockname()[1]
    probe.close()  # nothing is listening now
    sleeps: list[float] = []
    for name in ("HTTP_PROXY", "HTTPS_PROXY", "ALL_PROXY", "http_proxy", "https_proxy", "all_proxy"):
        monkeypatch.delenv(name, raising=False)
    outcome = post_manifest({"manifest_version": "x"}, key=TARVIN_KEY, endpoint=f"http://127.0.0.1:{port}/pro/mcp", sleep=sleeps.append)
    assert outcome.status == "network_error" and outcome.attempts == 2
    assert sleeps == [post_module.CONNECT_RETRY_DELAY_SECONDS]
    assert TARVIN_KEY not in repr(outcome)


def test_a_connect_timeout_is_retried_once_then_succeeds() -> None:
    import httpx

    calls: list[int] = []
    reply = {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}

    def flaky(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        if len(calls) == 1:
            raise httpx.ConnectTimeout("no route yet", request=request)
        return httpx.Response(200, json=reply)

    sleeps: list[float] = []
    outcome = post_manifest(
        _SUBMITTED_MANIFEST, key=TARVIN_KEY, endpoint="https://example.test/pro/mcp",
        transport=httpx.MockTransport(flaky), sleep=sleeps.append,
    )
    assert outcome.status == "ok" and outcome.attempts == 2 and len(calls) == 2
    assert sleeps == [post_module.CONNECT_RETRY_DELAY_SECONDS]


def test_a_repeated_connect_timeout_is_a_network_error_after_exactly_two_attempts() -> None:
    import httpx

    calls: list[int] = []

    def never(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ConnectTimeout("no route", request=request)

    outcome = post_manifest(
        {"manifest_version": "x"}, key=TARVIN_KEY, endpoint="https://example.test/pro/mcp",
        transport=httpx.MockTransport(never), sleep=lambda _: None,
    )
    assert outcome.status == "network_error" and outcome.attempts == 2 and len(calls) == 2
    assert outcome.error == {"code": "ConnectTimeout", "message": ""}


@pytest.mark.parametrize(
    ("outcome", "sent", "delivery"),
    [
        (PostOutcome("network_error", attempts=2, error={"code": "ConnectError", "message": ""}), False, "not_sent"),
        (PostOutcome("network_error", attempts=2, error={"code": "ConnectTimeout", "message": ""}), False, "not_sent"),
        (PostOutcome("network_error", attempts=1, error={"code": "ReadTimeout", "message": ""}), None, "unknown"),
    ],
)
def test_connection_failures_report_delivery_state(
    outcome: PostOutcome, sent: bool | None, delivery: str, tmp_path: Path
) -> None:
    produced = ManifestArtifact(
        {"manifest_version": "aisafe2-project-manifest/1", "agents": [], "mcp_servers": []},
        tmp_path / "manifest.json",
        "a" * 64,
        tmp_path / "notes.json",
    )
    summary = _post_summary(produced, True, "production", "as2k_" + "a" * 32, outcome)
    assert summary["sent"] is sent
    assert summary["delivery"] == delivery


def test_a_request_timeout_is_not_retried(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    calls: list[int] = []

    def slow(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ReadTimeout("slow", request=request)

    outcome = post_manifest(
        {"manifest_version": "x"}, key=TARVIN_KEY, endpoint="https://example.test/pro/mcp",
        transport=httpx.MockTransport(slow), sleep=lambda _: None,
    )
    assert outcome.status == "network_error" and outcome.attempts == 1 and len(calls) == 1


def test_plain_http_to_a_non_loopback_host_is_refused_before_any_request() -> None:
    with pytest.raises(PostError, match="https"):
        post_manifest({"manifest_version": "x"}, key=TARVIN_KEY, endpoint="http://example.com/pro/mcp")


def test_an_oversized_request_is_refused_locally() -> None:
    with pytest.raises(PostError, match="accepts at most"):
        build_body({"filler": "a" * 1_100_000})


def test_a_slow_drip_response_exceeds_the_total_post_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(post_module, "POST_DEADLINE_SECONDS", 0.4, raising=False)
    with StubServer() as stub:
        stub.body = b" " * 80
        stub.body_byte_delay = 0.025
        started = time.monotonic()
        outcome = post_manifest(_SUBMITTED_MANIFEST, key=TARVIN_KEY, endpoint=stub.url)
        elapsed = time.monotonic() - started
        assert len(stub.requests) == 1
    assert outcome.status == "network_error" and outcome.attempts == 1
    assert outcome.error == {"code": "post_deadline_exceeded", "message": ""}
    assert elapsed < 1.5


def test_over_limit_streamed_response_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(post_module, "MAX_RESPONSE_BYTES", 64)
    with StubServer() as stub:
        stub.body = b" " * 65
        outcome = post_manifest(_SUBMITTED_MANIFEST, key=TARVIN_KEY, endpoint=stub.url)
    assert outcome.status == "bad_response" and outcome.attempts == 1
    assert outcome.error == {"code": "response_too_large", "message": ""}


def test_the_default_endpoint_is_the_hosted_https_url() -> None:
    assert post_module.ENDPOINT == "https://mcp.agency-check.app/pro/mcp"
    assert post_module.KEY_ENV == "SAFE2_MCP_PRO_KEY"


def test_hosted_targets_are_fixed_and_use_separate_key_variables() -> None:
    assert post_module.endpoint_for_target("production") == "https://mcp.agency-check.app/pro/mcp"
    assert post_module.endpoint_for_target("staging") == (
        "https://ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp"
    )
    assert post_module.key_env_for_target("production") == "SAFE2_MCP_PRO_KEY"
    assert post_module.key_env_for_target("staging") == "SAFE2_MCP_PRO_STAGING_KEY"
    with pytest.raises(PostError, match="production or staging"):
        post_module.endpoint_for_target("attacker")


def test_staging_never_falls_back_to_the_production_key() -> None:
    production = "as2k_" + "p" * 32
    staging = "as2k_" + "s" * 32
    assert post_module.require_key({"SAFE2_MCP_PRO_KEY": production}, "staging") is None
    assert (
        post_module.require_key(
            {
                "SAFE2_MCP_PRO_KEY": production,
                "SAFE2_MCP_PRO_STAGING_KEY": staging,
            },
            "staging",
        )
        == staging
    )


def test_staging_manual_call_names_only_the_staging_credential(tmp_path: Path) -> None:
    lines = post_module.manual_call_hint(tmp_path / "manifest.json", target="staging")
    rendered = "\n".join(lines)
    assert "SAFE2_MCP_PRO_STAGING_KEY" in rendered
    assert "ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp" in rendered
    assert "--variable %SAFE2_MCP_PRO_STAGING_KEY" in rendered
    assert "{{SAFE2_MCP_PRO_STAGING_KEY:trim}}" in rendered
    assert "SAFE2_MCP_PRO_KEY" not in rendered


# --- an absent or malformed gap list is unknown, never zero (Codex review M7) ---------------------


@pytest.mark.parametrize(
    "gaps", [_MISSING, None, "none", 0, {"control_id": "CP.9"}, [None], ["CP.9"], [{"control_id": "CP.9"}, 3]]
)
def test_a_missing_or_malformed_gap_list_is_shown_as_unknown(gaps: object) -> None:
    data = {key: value for key, value in SUCCESS.items() if key != "gaps"}
    if gaps is not _MISSING:
        data["gaps"] = gaps
    lines = describe_outcome(PostOutcome("ok", 200, structured=data))
    assert "Missing controls: unknown (the server reply has no readable gap list)" in lines
    assert not any(line.startswith(("Missing controls: 0", "  - ")) for line in lines)


def test_an_explicit_empty_gap_list_is_zero() -> None:
    data = {**SUCCESS, "gaps": [], "summary": {**SUCCESS["summary"], "missing": 0}}
    lines = describe_outcome(PostOutcome("ok", 200, structured=data))
    assert "Missing controls: 0" in lines


# --- only a well-formed reply to this request can be a success (pre-push gate, C1/C3) -----------

def _interpret(envelope: object, content_type: str = "application/json") -> PostOutcome:
    if content_type == "text/event-stream":
        assert isinstance(envelope, list)
        payload = "".join(f"event: message\ndata: {json.dumps(item)}\n\n" for item in envelope).encode()
    else:
        payload = json.dumps(envelope).encode()
    return post_module._interpret(200, content_type, payload, TARVIN_KEY, _SUBMITTED_MANIFEST)


@pytest.mark.parametrize("content_type", ["application/json", "text/event-stream"])
def test_a_well_formed_reply_is_still_a_success(content_type: str) -> None:
    structured = {**_GOOD_RESULT["structuredContent"], "measurement": 1.25}
    envelope = {"jsonrpc": "2.0", "id": 1, "result": {**_GOOD_RESULT, "structuredContent": structured}}
    body = json.dumps(envelope, ensure_ascii=False).encode("utf-8")
    outcome = post_module._interpret(200, content_type, _post_body(body, content_type), TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "ok"
    assert outcome.structured == structured


def _post_body(body: bytes, content_type: str) -> bytes:
    return b"data: " + body + b"\n\n" if content_type == "text/event-stream" else body


@pytest.mark.parametrize("content_type", ["application/json", "text/event-stream"])
def test_malformed_utf8_in_a_post_reply_is_a_bad_response(content_type: str) -> None:
    envelope = {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT, "extra": "invalid UTF-8"}
    body = json.dumps(envelope).encode().replace(b"invalid UTF-8", b"\xff")
    outcome = post_module._interpret(200, content_type, _post_body(body, content_type), TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "bad_response"
    assert outcome.structured is None


@pytest.mark.parametrize("content_type", ["application/json", "text/event-stream"])
@pytest.mark.parametrize("number", [b"NaN", b"Infinity", b"-Infinity", b"1e400", b"-1e400"])
def test_non_finite_post_numbers_are_a_bad_response(content_type: str, number: bytes) -> None:
    envelope = {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}
    valid_body = json.dumps(envelope).encode()
    for body in (number, valid_body[:-1] + b', "extra": ' + number + b"}"):
        outcome = post_module._interpret(
            200, content_type, _post_body(body, content_type), TARVIN_KEY, _SUBMITTED_MANIFEST
        )
        assert outcome.status == "bad_response"
        assert outcome.structured is None


@pytest.mark.parametrize("invalid_frame", [b": \xff\n\n", b'data: {"id": 7, "result": Infinity}\n\n'])
def test_an_invalid_event_frame_cannot_be_ignored_before_a_valid_reply(invalid_frame: bytes) -> None:
    envelope = {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}
    payload = invalid_frame + _post_body(json.dumps(envelope).encode(), "text/event-stream")
    outcome = post_module._interpret(200, "text/event-stream", payload, TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "bad_response"
    assert outcome.structured is None


def test_lenient_http_error_details_cannot_be_successful() -> None:
    payload = b'{"error": {"message": "bad \xff encoding", "number": Infinity}}'
    outcome = post_module._interpret(500, "application/json", payload, TARVIN_KEY, _SUBMITTED_MANIFEST)
    assert outcome.status == "http_error"
    assert outcome.structured is None


@pytest.mark.parametrize("missing", ["digest", "source", "name"])
def test_a_partial_identity_echo_is_a_bad_response(missing: str) -> None:
    structured = _GOOD_RESULT["structuredContent"]
    manifest_identity = {key: value for key, value in structured["manifest"].items() if key != missing}
    partial = {key: value for key, value in structured.items() if key != missing}
    result = {**_GOOD_RESULT, "structuredContent": {**partial, "manifest": manifest_identity}}
    outcome = _interpret({"jsonrpc": "2.0", "id": 1, "result": result})
    assert outcome.status == "bad_response"
    assert outcome.error is not None and outcome.error["code"] == "manifest_identity_missing"


@pytest.mark.parametrize(
    "envelope",
    [
        {"id": 1, "result": _GOOD_RESULT},
        {"jsonrpc": "1.0", "id": 1, "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": 2, "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": "1", "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": True, "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": 1.0, "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": None, "result": _GOOD_RESULT},
        {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT, "error": {"code": 1, "message": "x"}},
        {"jsonrpc": "2.0", "id": 1},
    ],
)
def test_a_reply_not_bound_to_this_request_is_never_a_success(envelope: dict) -> None:
    assert _interpret(envelope).status == "bad_response"


@pytest.mark.parametrize("flag", ["true", "false", 1, 0, None, [], {}])
def test_a_non_boolean_is_error_is_a_bad_response(flag: object) -> None:
    result = {**_GOOD_RESULT, "isError": flag}
    assert _interpret({"jsonrpc": "2.0", "id": 1, "result": result}).status == "bad_response"


def test_an_absent_is_error_is_allowed() -> None:
    result = {key: value for key, value in _GOOD_RESULT.items() if key != "isError"}
    assert _interpret({"jsonrpc": "2.0", "id": 1, "result": result}).status == "ok"


def test_an_event_stream_skips_unrelated_messages_and_reads_the_reply() -> None:
    frames = [
        {"jsonrpc": "2.0", "method": "notifications/progress", "params": {}},
        {"jsonrpc": "2.0", "id": 7, "result": {"structuredContent": {"applied": True}}},
        {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT},
    ]
    assert _interpret(frames, "text/event-stream").status == "ok"


@pytest.mark.parametrize(
    "frames",
    [
        [{"jsonrpc": "2.0", "id": 7, "result": _GOOD_RESULT}],
        [{"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}, {"jsonrpc": "2.0", "id": 1, "error": {"code": 1, "message": "x"}}],
        [{"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}, {"jsonrpc": "2.0", "id": 1, "result": _GOOD_RESULT}],
        [{"id": 1, "result": _GOOD_RESULT}],
    ],
)
def test_an_event_stream_without_exactly_one_valid_reply_is_a_bad_response(frames: list) -> None:
    assert _interpret(frames, "text/event-stream").status == "bad_response"


# --- the gap count must agree with the server's own summary (pre-push gate round 2, C3) ----------
# Tarvin's gapsOf lists exactly the rule rows whose state is "missing", so summary.missing == len(gaps).


@pytest.mark.parametrize(
    "change",
    [
        {"summary": {**SUCCESS["summary"], "missing": 5}, "gaps": []},
        {"summary": {**SUCCESS["summary"], "missing": 1}},
        {"summary": {**SUCCESS["summary"], "missing": "2"}},
        {"summary": {**SUCCESS["summary"], "missing": True}},
        {"summary": {**SUCCESS["summary"], "missing": -2}},
        {"summary": None},
        {"summary": "2"},
        {"gaps": [{**SUCCESS["gaps"][0], "state": "uncertain"}, SUCCESS["gaps"][1]]},
        {"gaps": [{key: value for key, value in SUCCESS["gaps"][0].items() if key != "state"}, SUCCESS["gaps"][1]]},
    ],
)
def test_an_inconsistent_or_unreadable_count_is_unknown_never_a_number(change: dict) -> None:
    data = {**SUCCESS, **change}
    lines = describe_outcome(PostOutcome("ok", 200, structured=data))
    assert any(line.startswith("Missing controls: unknown") for line in lines), lines
    assert not any(line.startswith(("Missing controls: 0", "Missing controls: 1", "Missing controls: 2", "Missing controls: 5")) for line in lines)


def test_an_absent_summary_is_unknown() -> None:
    data = {key: value for key, value in SUCCESS.items() if key != "summary"}
    assert "Missing controls: unknown (the server reply has no readable gap list)" in describe_outcome(PostOutcome("ok", 200, structured=data))


def test_a_consistent_count_is_shown() -> None:
    assert "Missing controls: 2" in describe_outcome(PostOutcome("ok", 200, structured=SUCCESS))
    empty = {**SUCCESS, "summary": {**SUCCESS["summary"], "missing": 0}, "gaps": []}
    assert "Missing controls: 0" in describe_outcome(PostOutcome("ok", 200, structured=empty))

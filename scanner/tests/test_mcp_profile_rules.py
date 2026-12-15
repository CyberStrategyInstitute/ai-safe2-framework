"""Regression coverage for activated MCP profile rules."""

from scanner.rules.mcp_profile import _check_header_body_integrity, _check_mrtr_integrity


def test_mcp15_header_body_mismatch_control_is_active() -> None:
    source = 'mcp_method = request.headers["Mcp-Method"]\ncall_tool(body)\n'
    assert _check_header_body_integrity(source, source.splitlines(), "client.py")
    fixed = source + "method_matches = compare_header(mcp_method, body)\n"
    assert _check_header_body_integrity(fixed, fixed.splitlines(), "client.py") == []


def test_mcp15_accepts_direct_header_body_comparison() -> None:
    source = '''
if headers["Mcp-Method"] != body["method"]:
    raise ValueError("mismatch")
call_tool(body)
'''
    assert _check_header_body_integrity(source, source.splitlines(), "client.py") == []


def test_mcp17_mrtr_replay_control_is_active() -> None:
    source = "# model-mediated MCP response\ncall_tool(result)\n"
    assert _check_mrtr_integrity(source, source.splitlines(), "client.py")
    fixed = source + "response_hash = bind_request_id(request_id, result)\n"
    assert _check_mrtr_integrity(fixed, fixed.splitlines(), "client.py") == []

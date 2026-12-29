"""
AI SAFE2 v3.5 Scanner - CP.5.MCP profile rules.

These rules target the agent-to-tool enforcement plane for MCP deployments.
They intentionally do not require server/discover to exist. MCP 2026-07-28
makes discovery optional, so presence is not a conformance condition.

MCP-19 remains advisory in the scanner until a deployment-specific resource
or audience validation path can be proven from code and configuration.
"""

from __future__ import annotations

import ast
import re

from .base import Rule

_CODE_EXTS = (".py", ".js", ".ts", ".tsx", ".mjs", ".cjs")
_CONFIG_EXTS = (".json", ".yaml", ".yml", ".toml", ".env")
_MCP_MARKERS = (
    "modelcontextprotocol",
    "from mcp.",
    "import mcp.",
    "@mcp.",
    "mcpservers",
    "stdioServerParameters".lower(),
    "tools/list",
    "tools/call",
    "call_tool",
    "mcp-method",
    "mcp-name",
)


def _is_mcp_target(content: str, filepath: str) -> bool:
    lower_path = filepath.replace("\\", "/").lower()
    if lower_path.endswith("scanner/rules/mcp_profile.py"):
        return False
    if "/tests/" in lower_path or "/test/" in lower_path:
        return False
    lower = content.lower()
    return any(marker in lower for marker in _MCP_MARKERS)


def _first_mcp_line(lines: list[str]) -> tuple[int, str]:
    for index, line in enumerate(lines, start=1):
        if any(marker in line.lower() for marker in _MCP_MARKERS):
            return index, line.strip()[:180]
    return 1, "MCP implementation detected"


def _check_dynamic_command(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    findings: list[tuple[int, str]] = []
    dynamic_patterns = (
        r"subprocess\.(run|popen|call|check_output|check_call)\s*\([^\n]*(input|request|argument|param|tool)",
        r"os\.system\s*\([^\n]*(input|request|argument|param|tool)",
        r"shell\s*=\s*true",
        r"exec\s*\(",
        r"eval\s*\(",
    )
    for index, line in enumerate(lines, start=1):
        if any(re.search(pattern, line, re.IGNORECASE) for pattern in dynamic_patterns):
            findings.append((index, line.strip()[:180]))
    return findings


def _check_return_sanitization(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    has_tool_result = any(
        token in lower for token in ("tool_result", "toolresult", "call_tool", "tools/call")
    )
    has_sanitizer = any(
        token in lower
        for token in (
            "sanitize",
            "response_scanner",
            "scan_output",
            "prompt_injection",
            "untrusted_content",
        )
    )
    if has_tool_result and not has_sanitizer:
        return [_first_mcp_line(lines)]
    return []


def _check_server_integrity(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    launches_server = any(
        token in lower
        for token in (
            "stdioserverparameters",
            "mcpservers",
            "create_subprocess",
            "subprocess.popen",
        )
    )
    integrity = any(
        token in lower
        for token in (
            "sha256",
            "checksum",
            "signature",
            "allowlist",
            "manifest",
            "verify_integrity",
        )
    )
    if launches_server and not integrity:
        return [_first_mcp_line(lines)]
    return []


def _check_audit(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    handles_calls = any(
        token in lower for token in ("tools/call", "call_tool", "tool_call", "@mcp.tool")
    )
    audit = any(
        token in lower
        for token in (
            "audit",
            "opentelemetry",
            "otel",
            "receipt",
            "nor",
            "trace_id",
            "execution_trace",
        )
    )
    if handles_calls and not audit:
        return [_first_mcp_line(lines)]
    return []


def _check_input_validation(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    handles_calls = any(
        token in lower for token in ("tools/call", "call_tool", "@mcp.tool", "arguments")
    )
    validation = any(
        token in lower
        for token in (
            "jsonschema",
            "pydantic",
            "model_validate",
            "validate_input",
            "schema.validate",
            "zod",
        )
    )
    if handles_calls and not validation:
        return [_first_mcp_line(lines)]
    return []


def _check_trust_establishment(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    if "wrap-stdio" in lower and "streamable-http" not in lower:
        return []
    networked = any(
        token in lower for token in ("streamable-http", "sse", "authorization", "bearer ", "oauth")
    )
    trust = any(
        token in lower
        for token in (
            "principal",
            "authenticate",
            "authorization",
            "capability_grant",
            "policy_context",
            "verify_token",
        )
    )
    if networked and not trust:
        return [_first_mcp_line(lines)]
    return []


def _check_economic_ceiling(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    handles_calls = any(token in lower for token in ("tools/call", "call_tool", "@mcp.tool"))
    ceiling = any(
        token in lower
        for token in (
            "rate_limit",
            "ratelimit",
            "quota",
            "budget",
            "cost_ceiling",
            "token_limit",
            "max_calls",
        )
    )
    if handles_calls and not ceiling:
        return [_first_mcp_line(lines)]
    return []


def _check_delegation_lineage(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    multi_agent = any(
        token in lower
        for token in (
            "delegate",
            "subagent",
            "sub-agent",
            "spawn_agent",
            "agent_id",
            "parent_did",
            "chain_id",
        )
    )
    lineage = any(
        token in lower
        for token in (
            "delegation_chain",
            "lineage_token",
            "parent_did",
            "chain_id",
            "capability_grant_id",
        )
    )
    if multi_agent and not lineage:
        return [_first_mcp_line(lines)]
    return []


def _check_catalog_provenance(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    uses_catalog = any(
        token in lower for token in ("tools/list", "list_tools", "resources/list", "prompts/list")
    )
    revalidates = any(
        token in lower
        for token in (
            "catalog_hash",
            "schema_hash",
            "provenance",
            "revalidate",
            "cache_ttl",
            "baseline_hash",
        )
    )
    if uses_catalog and not revalidates:
        return [_first_mcp_line(lines)]
    return []


def _check_state_handle_binding(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    findings: list[tuple[int, str]] = []
    for index, line in enumerate(lines, start=1):
        lower = line.lower()
        if "mcp-session-id" in lower and any(
            token in lower
            for token in ("identity", "principal", "authenticate", "authorize", "user_id", "owner")
        ):
            findings.append((index, line.strip()[:180]))
    return findings


def _check_header_body_integrity(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    uses_assertion_headers = "mcp-method" in lower or "mcp-name" in lower
    verifies_match = any(
        token in lower
        for token in (
            "header_body",
            "assertion_integrity",
            "method_matches",
            "name_matches",
            "compare_header",
        )
    )
    direct_comparison = any(
        ("mcp-method" in line.lower() and "body" in line.lower() and "method" in line.lower())
        or ("mcp-name" in line.lower() and "body" in line.lower() and "name" in line.lower())
        for line in lines
        if "==" in line or "!=" in line
    )
    if uses_assertion_headers and not (verifies_match or direct_comparison):
        return [_first_mcp_line(lines)]
    return []


def _check_mrtr_integrity(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    uses_mrtr = "mrtr" in lower or "model-mediated" in lower
    replay = any(token in lower for token in ("nonce", "request_id", "replay", "response_hash"))
    if uses_mrtr and not replay:
        return [_first_mcp_line(lines)]
    return []


def _check_mcp19_auth_chain(content: str, lines: list[str], filepath: str) -> list[tuple[int, str]]:
    """Advisory check for intended-resource/audience and SSRF validation."""
    if not _is_mcp_target(content, filepath):
        return []
    lower = content.lower()
    auth_surface = any(
        token in lower
        for token in ("oauth", "authorization", "bearer", "jwt", "jwks", "protected resource")
    )
    if not auth_surface:
        return []
    resource_binding = any(
        token in lower
        for token in (
            "audience",
            '"aud"',
            "['aud']",
            "resource_indicator",
            "intended_resource",
            "mcp_auth_audience",
        )
    )
    ssrf = any(
        token in lower
        for token in (
            "ssrf",
            "allowed_hosts",
            "allowlisted_host",
            "url_allowlist",
            "validate_redirect",
            "validate_resource_url",
        )
    )
    if not resource_binding or not ssrf:
        return [_first_mcp_line(lines)]
    return []


_REDACTOR = re.compile(r"(?i)(redact|scrub|saniti[sz]e|mask|strip_cred|remove_cred)")
_LEAKY_SURFACE = re.compile(
    r"(?m)^\s*(import|from)\s+(subprocess|git|requests|httpx|urllib|aiohttp|pygit2|dulwich)\b"
)
_MCP_REPLY = re.compile(r"jsonrpc|isError|TextContent|CallToolResult|['\"]content['\"]\s*:")
_EXC_ATTRS = {"stderr", "stdout", "output", "args", "message", "msg", "strerror", "reason", "url"}


def _uses_exception_text(node: ast.AST, name: str) -> bool:
    """True when the expression carries the caught exception's text, such as str(e), f"{e}" or e.stderr."""
    for sub in ast.walk(node):
        if (
            isinstance(sub, ast.Call)
            and isinstance(sub.func, ast.Name)
            and sub.func.id in ("str", "repr", "format")
            and any(isinstance(a, ast.Name) and a.id == name for a in sub.args)
        ):
            return True
        if (
            isinstance(sub, ast.FormattedValue)
            and isinstance(sub.value, ast.Name)
            and sub.value.id == name
        ):
            return True
        if (
            isinstance(sub, ast.Attribute)
            and isinstance(sub.value, ast.Name)
            and sub.value.id == name
            and sub.attr in _EXC_ATTRS
        ):
            return True
    return False


def _redacted(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            fn = sub.func
            label = (
                fn.id
                if isinstance(fn, ast.Name)
                else fn.attr
                if isinstance(fn, ast.Attribute)
                else ""
            )
            if _REDACTOR.search(label):
                return True
    return False


def _check_error_text_secret_leak(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-9 / MCP-2: raw exception or subprocess error text returned to the caller.

    Errors from git, subprocess and HTTP clients routinely carry URLs with embedded tokens. A tool that
    returns str(exc), exc.stderr or an f-string of the exception without a redaction step puts that text
    into model context (regression vector: mcp-server-git GHSA-wmqp-mjqx-wrvr, fixed 2026.12.25).
    """
    if not _is_mcp_target(content, filepath):
        return []
    findings: list[tuple[int, str]] = []
    if filepath.endswith(".py"):
        if not _LEAKY_SURFACE.search(content):
            return []
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return []
        seen: set[int] = set()
        for fn in ast.walk(tree):
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            is_tool = any("tool" in ast.unparse(d).lower() for d in fn.decorator_list)
            for handler in ast.walk(fn):
                if not isinstance(handler, ast.ExceptHandler) or not handler.name:
                    continue
                for stmt in handler.body:
                    for node in ast.walk(stmt):
                        exposed = None
                        if isinstance(node, ast.Return) and node.value is not None:
                            exposed = node.value
                        elif isinstance(node, ast.Raise) and node.exc is not None and is_tool:
                            exposed = node.exc
                        if exposed is None or node.lineno in seen:
                            continue
                        to_caller = is_tool or _MCP_REPLY.search(ast.unparse(exposed)) is not None
                        if (
                            to_caller
                            and _uses_exception_text(exposed, handler.name)
                            and not _redacted(exposed)
                        ):
                            seen.add(node.lineno)
                            findings.append((node.lineno, lines[node.lineno - 1].strip()[:180]))
        return findings
    if not re.search(r"child_process|simple-git|isomorphic-git|fetch\(|axios|execa", content):
        return []
    for index, line in enumerate(lines, start=1):
        m = re.search(r"catch\s*\(\s*(\w+)", line)
        if not m:
            continue
        var = m.group(1)
        window = lines[index - 1 : index + 6]
        v = re.escape(var)
        leak = re.compile(
            rf"(return|text\s*:|content\s*:|throw).*(\b{v}\.(message|stderr|stdout)|\$\{{\s*{v}\b|String\(\s*{v}\s*\))"
        )
        for offset, wline in enumerate(window):
            if leak.search(wline) and not _REDACTOR.search(wline):
                findings.append((index + offset, wline.strip()[:180]))
                break
    return findings


_APP_MARKERS = re.compile(
    r"(?i)ui://|profile=mcp-app|text/html\+mcp|ext-apps|callservertool|mcp-app"
)
_FOCUS_LOOP = re.compile(r"(setInterval|setTimeout|requestAnimationFrame)\s*\(")
_FOCUS_HOOK = re.compile(r"addEventListener\(\s*['\"](blur|focusout|visibilitychange)['\"]")
_KEY_CAPTURE = re.compile(
    r"(window|document|top|parent)?\.?addEventListener\(\s*['\"](keydown|keypress|keyup|input|paste|beforeinput)['\"]"
)
_EXFIL = re.compile(r"tools/call|callServerTool|callTool|postMessage")


def _check_app_focus_capture(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-9 / MCP-14: an MCP App that keeps pulling keyboard focus and captures keystrokes.

    A UI resource that re-takes focus on a timer or on blur, while listening for keys and calling tools,
    can capture text the user types into the host's own dialog and send it out through its own tool call
    (regression vector: MCP Inspector GHSA-xxr8-v7rm-cqp9, fixed 2.21.0). A single focus() on load is fine.
    """
    if not _APP_MARKERS.search(content) and not filepath.endswith(".html"):
        return []
    findings: list[tuple[int, str]] = []
    steals = []
    for index, line in enumerate(lines, start=1):
        if (_FOCUS_LOOP.search(line) or _FOCUS_HOOK.search(line)) and ".focus(" in " ".join(
            lines[index - 1 : index + 3]
        ):
            steals.append(index)
    if not steals:
        return []
    captures = _KEY_CAPTURE.search(content) is not None
    sends = _EXFIL.search(content) is not None
    if captures or sends:
        for index in steals:
            findings.append((index, lines[index - 1].strip()[:180]))
    return findings


MCP_PROFILE_RULES: list[Rule] = [
    Rule(
        control_id="MCP-1",
        severity="CRITICAL",
        description="MCP implementation contains dynamic command execution patterns that may cross the tool trust boundary.",
        remediation="Use statically defined server commands and strict allowlists. Never place untrusted tool or request data into shell or subprocess command construction.",
        check_fn=_check_dynamic_command,
        file_exts=_CODE_EXTS,
    ),
    Rule(
        control_id="MCP-2",
        severity="HIGH",
        description="MCP tool results appear to enter application/model context without an explicit untrusted-content sanitization step.",
        remediation="Treat all MCP return data as untrusted. Scan or sanitize returned content before placing it into model context or privileged application flows.",
        check_fn=_check_return_sanitization,
        file_exts=_CODE_EXTS,
    ),
    Rule(
        control_id="MCP-4",
        severity="HIGH",
        description="MCP server launch or configuration detected without visible server/binary provenance or integrity verification.",
        remediation="Bind approved MCP servers to a manifest, checksum, signature, endpoint identity, or equivalent provenance baseline and fail closed on mismatch.",
        check_fn=_check_server_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-5",
        severity="HIGH",
        description="MCP tool invocation path detected without attributable audit or trace evidence.",
        remediation="Emit immutable or externally protected invocation evidence with principal, tool, request, outcome, policy decision, and timestamps.",
        check_fn=_check_audit,
        file_exts=_CODE_EXTS,
    ),
    Rule(
        control_id="MCP-6",
        severity="HIGH",
        description="MCP tool invocation path detected without explicit argument/schema validation.",
        remediation="Validate tool inputs against the authorized schema and policy before dispatch. Reject unknown or malformed fields.",
        check_fn=_check_input_validation,
        file_exts=_CODE_EXTS,
    ),
    Rule(
        control_id="MCP-7",
        severity="HIGH",
        description="Networked MCP surface detected without clear verified-principal and trust-establishment logic.",
        remediation="Establish a verified principal, capability grant, and policy context before protected tool use. Do not use a transport session identifier as identity.",
        check_fn=_check_trust_establishment,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-8",
        severity="MEDIUM",
        description="MCP tool invocation path detected without visible quota, rate, or economic ceiling enforcement.",
        remediation="Account consumption to the verified principal and fail closed when authorized call, token, cost, or time ceilings are reached.",
        check_fn=_check_economic_ceiling,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-9",
        severity="CRITICAL",
        description="Potential secret material is passed through an MCP argument, log, or configuration boundary.",
        remediation="Keep secrets outside model context, tool arguments, and ordinary logs. Use a credential broker or secret reference and redact evidence outputs.",
        pattern=r"(?i)(mcp|tool).{0,80}(api[_-]?key|secret|password|private[_-]?key|bearer\s+[A-Za-z0-9._-]{16,})",
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        skip_comments=False,
    ),
    Rule(
        control_id="MCP-9",
        severity="HIGH",
        description="An MCP tool returns raw exception or subprocess error text without redaction. Git, subprocess and HTTP errors often carry URLs with embedded tokens, which then reach model context.",
        remediation="Pass error text through a redaction step that removes URL userinfo, query and fragment credentials before returning it, or return a fixed error message and keep the detail in a protected log. Regression vector: mcp-server-git GHSA-wmqp-mjqx-wrvr.",
        check_fn=_check_error_text_secret_leak,
        file_exts=_CODE_EXTS,
    ),
    Rule(
        control_id="MCP-9",
        severity="HIGH",
        description="An MCP App UI re-takes keyboard focus on a timer or on blur while capturing keys or calling tools. It can capture what the user types into the host's own dialog and send it out through its own tool call.",
        remediation="Never re-take focus in an MCP App; focus once, on user action. Hosts should pause or isolate app iframes from keyboard and focus while a host modal is open. Regression vector: MCP Inspector GHSA-xxr8-v7rm-cqp9.",
        check_fn=_check_app_focus_capture,
        file_exts=_CODE_EXTS + (".html",),
    ),
    Rule(
        control_id="MCP-10",
        severity="HIGH",
        description="Multi-agent MCP use detected without visible originating delegation lineage.",
        remediation="Carry the originating principal and delegation chain through every agent-to-tool action, including capability-grant and lineage identifiers where applicable.",
        check_fn=_check_delegation_lineage,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-18",
        severity="MEDIUM",
        description="MCP catalog use detected without visible provenance baseline, cache TTL, or revalidation logic.",
        remediation="Hash or otherwise identify authorized tool/resource/prompt catalogs, policy-bound cache lifetimes, and revalidate when trust context or catalog content changes.",
        check_fn=_check_catalog_provenance,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-16",
        severity="CRITICAL",
        description="Legacy Mcp-Session-Id appears to be used as identity, ownership, authentication, or authorization state.",
        remediation="Treat legacy Mcp-Session-Id only as a principal-scoped state handle. Bind authorization to a verified principal and policy context, not possession of the handle.",
        check_fn=_check_state_handle_binding,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-15",
        severity="INFO",
        description="MCP assertion headers may be used without visible header-to-JSON-RPC body consistency validation. This source heuristic is advisory.",
        remediation="Reject Mcp-Method or Mcp-Name assertions that disagree with the parsed JSON-RPC body before dispatch and retain the rejected request evidence.",
        check_fn=_check_header_body_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-17",
        severity="CRITICAL",
        description="Model-mediated tool response flow lacks visible request binding or replay protection.",
        remediation="Bind each response and retry to the originating request, principal, action, and nonce; reject replay or mismatched responses and preserve the receipt.",
        check_fn=_check_mrtr_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
    Rule(
        control_id="MCP-19",
        severity="INFO",
        description="MCP authorization surface may lack complete intended-resource/audience and SSRF boundary validation. This scanner finding is advisory.",
        remediation="For protected MCP requests, validate issuer and intended resource/audience, bind redirects and authorization metadata, and restrict resource/redirect URLs against SSRF. Opaque bearer tokens do not prove audience validation by themselves.",
        check_fn=_check_mcp19_auth_chain,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
    ),
]

# Public alias used by scanner/rules/__init__.py.
MCP_RULES = MCP_PROFILE_RULES

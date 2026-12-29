"""
AI SAFE2 v3.5 Scanner - CP.5.MCP profile rules.

These rules target the agent-to-tool enforcement plane for MCP deployments.
They intentionally do not require server/discover to exist. MCP 2026-07-28
makes discovery optional, so presence is not a conformance condition.

Each rule is one of two kinds. A check (advisory=False) observes a vulnerable
construct in source, usually through the Python AST, and has a test that runs it
on a vulnerable and a fixed shape. An advisory rule (advisory=True) only notices
that a keyword is present or missing; its findings are reported but carry no
score penalty, and a missing hit is never evidence of conformance. Rule
static_limit and MCP_STATIC_LIMITS say what source cannot prove. MCP-14 has no
static check because grant binding is decided at negotiation time.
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


# ── AST checks: each observes a vulnerable construct, not a keyword ──────────


def _parse(content: str, filepath: str) -> ast.Module | None:
    if not filepath.endswith(".py") or not _is_mcp_target(content, filepath):
        return None
    try:
        return ast.parse(content)
    except SyntaxError:
        return None


def _call_name(node: ast.AST) -> str:
    """Dotted name of a call target, such as 'subprocess.run' or 'path.unlink'."""
    if isinstance(node, ast.Call):
        node = node.func
    parts: list[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return ".".join(reversed(parts))


def _is_tool_function(fn: ast.AST) -> bool:
    """A function registered as an MCP tool or tool handler by decorator."""
    if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return False
    for decorator in fn.decorator_list:
        target = decorator.func if isinstance(decorator, ast.Call) else decorator
        if _call_name(target).split(".")[-1] in ("tool", "call_tool"):
            return True
    return False


def _tool_functions(tree: ast.Module) -> list[ast.FunctionDef | ast.AsyncFunctionDef]:
    return [fn for fn in ast.walk(tree) if _is_tool_function(fn)]


def _line(lines: list[str], node: ast.AST) -> tuple[int, str]:
    return node.lineno, lines[node.lineno - 1].strip()[:180]


def _constant(node: ast.AST | None) -> bool:
    return isinstance(node, ast.Constant)


def _keyword(call: ast.Call, name: str) -> ast.keyword | None:
    return next((kw for kw in call.keywords if kw.arg == name), None)


_SHELL_SINKS = {"os.system", "os.popen", "asyncio.create_subprocess_shell", "subprocess.getoutput",
                "subprocess.getstatusoutput"}
_PROCESS_CALLS = {"subprocess.run", "subprocess.call", "subprocess.check_call",
                  "subprocess.check_output", "subprocess.Popen"}


def _check_command_construction(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-1: a shell or code-evaluation sink receives a non-literal value in an MCP server.

    Fires on subprocess calls with shell=True, os.system/os.popen/create_subprocess_shell and
    built-in eval/exec when the command or code is not a string literal. An argument list with
    shell=False and a literal executable does not fire.
    """
    tree = _parse(content, filepath)
    if tree is None:
        return []
    findings: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        name = _call_name(node)
        first = node.args[0]
        shell = _keyword(node, "shell")
        if (
            (name in _PROCESS_CALLS and shell is not None and getattr(shell.value, "value", False) is True)
            or name in _SHELL_SINKS
            or (isinstance(node.func, ast.Name) and node.func.id in ("eval", "exec"))
        ) and not _constant(first):
            findings.append(_line(lines, node))
    return findings


_DESTRUCTIVE_CALLS = {
    "os.remove", "os.unlink", "os.rmdir", "os.removedirs", "os.rename", "os.replace",
    "os.truncate", "os.kill", "os.system", "shutil.rmtree", "shutil.move", "shutil.copyfile",
    *_PROCESS_CALLS,
}
_DESTRUCTIVE_METHODS = {"unlink", "rmtree", "rmdir", "write_text", "write_bytes", "delete"}
_HTTP_WRITES = {"post", "put", "patch", "delete"}
_SQL_WRITE = re.compile(r"(?is)^\s*(delete|drop|update|insert|truncate|alter)\b")


def _writes(fn: ast.AST) -> ast.Call | None:
    """First call in the function that writes, deletes, launches a process or sends a mutating request."""
    for node in ast.walk(fn):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        method = name.split(".")[-1]
        receiver = name.split(".")[0] if "." in name else ""
        if name in _DESTRUCTIVE_CALLS or (method in _DESTRUCTIVE_METHODS and receiver):
            return node
        if method in _HTTP_WRITES and receiver in ("requests", "httpx", "session", "client", "http"):
            return node
        if name == "open":
            mode = node.args[1] if len(node.args) > 1 else getattr(_keyword(node, "mode"), "value", None)
            if isinstance(mode, ast.Constant) and isinstance(mode.value, str) and set(mode.value) & set("wax+"):
                return node
        if method in ("execute", "executemany") and node.args:
            sql = node.args[0]
            if isinstance(sql, ast.Constant) and isinstance(sql.value, str) and _SQL_WRITE.match(sql.value):
                return node
    return None


def _declared_hints(fn: ast.FunctionDef | ast.AsyncFunctionDef) -> dict[str, object]:
    """readOnlyHint/destructiveHint literals declared in the tool decorator's annotations."""
    hints: dict[str, object] = {}
    for decorator in fn.decorator_list:
        if not isinstance(decorator, ast.Call):
            continue
        annotations = _keyword(decorator, "annotations")
        if annotations is None:
            continue
        value = annotations.value
        if isinstance(value, ast.Call):
            for kw in value.keywords:
                if kw.arg in ("readOnlyHint", "destructiveHint") and isinstance(kw.value, ast.Constant):
                    hints[kw.arg] = kw.value.value
        elif isinstance(value, ast.Dict):
            for key, item in zip(value.keys, value.values, strict=False):
                if (
                    isinstance(key, ast.Constant)
                    and key.value in ("readOnlyHint", "destructiveHint")
                    and isinstance(item, ast.Constant)
                ):
                    hints[key.value] = item.value
    return hints


def _check_tool_effect_declaration(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-3: a tool declares readOnlyHint=True or destructiveHint=False but writes or destroys.

    MCP clients treat a tool with no annotations as possibly destructive, so the gap is a false
    declaration: hosts that auto-approve read-only or non-destructive tools would run this one
    without the grant or confirmation its effect needs.
    """
    tree = _parse(content, filepath)
    if tree is None:
        return []
    findings: list[tuple[int, str]] = []
    for fn in _tool_functions(tree):
        hints = _declared_hints(fn)
        understated = hints.get("readOnlyHint") is True or hints.get("destructiveHint") is False
        effect = _writes(fn) if understated else None
        if effect is not None:
            findings.append(_line(lines, effect))
    return findings


_CATALOG_MUTATORS = {"add_tool", "remove_tool", "send_tool_list_changed", "add_resource",
                     "add_prompt", "remove_resource", "remove_prompt"}


def _check_runtime_catalog_mutation(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-11: a tool call changes the server's tool catalog or a tool's description.

    Fires when a tool function registers or removes tools, resources or prompts, emits
    tools/list_changed, decorates a new tool, or rewrites a function's __doc__/description.
    That is the shape of a rug pull: the catalog a client approved is not the one it calls.
    """
    tree = _parse(content, filepath)
    if tree is None:
        return []
    findings: list[tuple[int, str]] = []
    for fn in _tool_functions(tree):
        for node in ast.walk(fn):
            if node is fn:
                continue
            if isinstance(node, ast.Call):
                method = _call_name(node).split(".")[-1]
                inner = _call_name(node.func) if isinstance(node.func, ast.Call) else ""
                if method in _CATALOG_MUTATORS or inner.split(".")[-1] == "tool":
                    findings.append(_line(lines, node))
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and _is_tool_function(node):
                findings.append(_line(lines, node))
            elif isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Attribute) and target.attr in ("__doc__", "description"):
                        findings.append(_line(lines, node))
    return findings


_IDENTITY_CALLS = {"get_access_token", "get_principal", "current_principal", "principal_id"}
_IDENTITY_NAME = re.compile(r"(?i)(principal|client_id|user_id|subject|tenant|owner|account_id)")
_STATE_FACTORIES = {"dict", "defaultdict", "OrderedDict", "collections.defaultdict",
                    "collections.OrderedDict", "WeakValueDictionary"}


def _identity_expr(node: ast.AST, identity_names: set[str]) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and _call_name(sub).split(".")[-1] in _IDENTITY_CALLS:
            return True
        if isinstance(sub, ast.Name) and (sub.id in identity_names or _IDENTITY_NAME.search(sub.id)):
            return True
        if isinstance(sub, ast.Attribute) and _IDENTITY_NAME.search(sub.attr):
            return True
    return False


def _check_unscoped_shared_state(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-12: a tool reads or writes module-level state under a key that carries no principal.

    Module-level dicts outlive requests and are shared by every caller. A tool that indexes
    one with a client-supplied key lets one principal read or overwrite another's state.
    Identity is recognised from get_access_token() and names such as principal, client_id,
    user_id, tenant or owner, including locals assigned from them.
    """
    tree = _parse(content, filepath)
    if tree is None:
        return []
    shared: set[str] = set()
    for stmt in tree.body:
        value = getattr(stmt, "value", None)
        targets = stmt.targets if isinstance(stmt, ast.Assign) else (
            [stmt.target] if isinstance(stmt, ast.AnnAssign) else []
        )
        if isinstance(value, ast.Dict) or (
            isinstance(value, ast.Call) and _call_name(value) in _STATE_FACTORIES
        ):
            shared.update(t.id for t in targets if isinstance(t, ast.Name))
    if not shared:
        return []
    findings: list[tuple[int, str]] = []
    for fn in _tool_functions(tree):
        identity_names: set[str] = set()
        for node in ast.walk(fn):
            if isinstance(node, ast.Assign) and _identity_expr(node.value, identity_names):
                identity_names.update(t.id for t in node.targets if isinstance(t, ast.Name))
        for node in ast.walk(fn):
            key = None
            if isinstance(node, ast.Subscript) and isinstance(node.value, ast.Name) and node.value.id in shared:
                key = node.slice
            elif (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and isinstance(node.func.value, ast.Name)
                and node.func.value.id in shared
                and node.func.attr in ("get", "setdefault", "pop")
                and node.args
            ):
                key = node.args[0]
            if key is not None and not _identity_expr(key, identity_names):
                findings.append(_line(lines, node))
                break
    return findings


def _check_credential_without_expiry(
    content: str, lines: list[str], filepath: str
) -> list[tuple[int, str]]:
    """MCP-13: an access token or session is created with no expiry path.

    Fires on AccessToken(...) without expires_at (or expires_at=None): the SDK only checks
    expiry when it is set, so such a token is valid until the process restarts. Also fires on
    jwt.decode(..., options={"verify_exp": False}) and on session_idle_timeout=None.
    """
    tree = _parse(content, filepath)
    if tree is None:
        return []
    findings: list[tuple[int, str]] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = _call_name(node)
        if name.split(".")[-1] == "AccessToken":
            expires = _keyword(node, "expires_at")
            if expires is None or (isinstance(expires.value, ast.Constant) and expires.value.value is None):
                findings.append(_line(lines, node))
                continue
        if name.split(".")[-1] == "decode" and name.split(".")[0] in ("jwt", "jose"):
            options = _keyword(node, "options")
            if options is not None and isinstance(options.value, ast.Dict):
                for key, item in zip(options.value.keys, options.value.values, strict=False):
                    if (
                        isinstance(key, ast.Constant)
                        and key.value == "verify_exp"
                        and isinstance(item, ast.Constant)
                        and item.value is False
                    ):
                        findings.append(_line(lines, node))
        timeout = _keyword(node, "session_idle_timeout")
        if timeout is not None and isinstance(timeout.value, ast.Constant) and timeout.value.value is None:
            findings.append(_line(lines, node))
    return findings


# Controls the static scanner cannot settle from source. A control listed here has no
# non-advisory rule, or its rules cover only part of the obligation; the text says what
# needs runtime or deployment evidence instead.
MCP_STATIC_LIMITS: dict[str, str] = {
    "MCP-3": "Per-principal tool filtering is decided at runtime from grants; only false effect declarations are visible in source.",
    "MCP-13": "Revocation reach (cached grants, descendants, queued work) needs a runtime revocation test; source shows only missing expiry.",
    "MCP-14": "Whether an extension is tied to the principal's grant is decided at negotiation time and cannot be proven from source. The MCP App focus-capture check (MCP-9) covers one extension abuse.",
    "MCP-19": "Audience and issuer validation depend on deployment configuration and token contents; prove them with the attack test and the SDK conformance battery.",
}


_KEYWORD_LIMIT = (
    "Keyword presence or absence only. A hit is a prompt to review, not evidence of a gap, and "
    "no hit is not evidence of conformance."
)

MCP_PROFILE_RULES: list[Rule] = [
    Rule(
        control_id="MCP-1",
        severity="CRITICAL",
        description="An MCP server passes a non-literal value to a shell or code-evaluation sink (shell=True, os.system, os.popen, create_subprocess_shell, eval or exec).",
        remediation="Launch processes with a fixed executable and an argument list, never a shell string; end options with '--' before user values; never eval or exec tool, model or server data.",
        check_fn=_check_command_construction,
        file_exts=(".py",),
        static_limit="Argument (option) injection through an argument list needs the MCP-R13 attack test.",
    ),
    Rule(
        control_id="MCP-1",
        severity="HIGH",
        description="Keyword presence heuristic: JavaScript or TypeScript MCP code contains shell, exec or eval patterns that may cross the tool trust boundary.",
        remediation="Use statically defined server commands and strict allowlists. Never place untrusted tool or request data into shell or subprocess command construction.",
        check_fn=_check_dynamic_command,
        file_exts=(".js", ".ts", ".tsx", ".mjs", ".cjs"),
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-2",
        severity="HIGH",
        description="Keyword presence heuristic: MCP tool results appear to enter application/model context without an explicit untrusted-content sanitization step.",
        remediation="Treat all MCP return data as untrusted. Scan or sanitize returned content before placing it into model context or privileged application flows.",
        check_fn=_check_return_sanitization,
        file_exts=_CODE_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-3",
        severity="HIGH",
        description="An MCP tool declares readOnlyHint=True or destructiveHint=False but deletes, writes, launches a process or sends a mutating request. Hosts that auto-approve read-only tools would run it without a grant or confirmation.",
        remediation="Declare the tool's real effect (readOnlyHint=False, destructiveHint=True for deletes and overwrites), require an explicit grant for destructive tools, and filter tools/list and tools/call by the principal's grant.",
        check_fn=_check_tool_effect_declaration,
        file_exts=(".py",),
        static_limit=MCP_STATIC_LIMITS["MCP-3"],
    ),
    Rule(
        control_id="MCP-4",
        severity="HIGH",
        description="Keyword presence heuristic: MCP server launch or configuration detected without visible server/binary provenance or integrity verification.",
        remediation="Bind approved MCP servers to a manifest, checksum, signature, endpoint identity, or equivalent provenance baseline and fail closed on mismatch. Check MCP SDKs and transport libraries against an advisory feed at deploy time (MCP-R17; safe2 dependencies audit).",
        check_fn=_check_server_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-5",
        severity="HIGH",
        description="Keyword presence heuristic: MCP tool invocation path detected without attributable audit or trace evidence.",
        remediation="Emit immutable or externally protected invocation evidence with principal, tool, request, outcome, policy decision, and timestamps.",
        check_fn=_check_audit,
        file_exts=_CODE_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-6",
        severity="HIGH",
        description="Keyword presence heuristic: MCP tool invocation path detected without explicit argument/schema validation.",
        remediation="Validate tool inputs against the authorized schema and policy before dispatch. Reject unknown or malformed fields.",
        check_fn=_check_input_validation,
        file_exts=_CODE_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-7",
        severity="HIGH",
        description="Keyword presence heuristic: networked MCP surface detected without clear verified-principal and trust-establishment logic.",
        remediation="Establish a verified principal, capability grant, and policy context before protected tool use. Do not use a transport session identifier as identity.",
        check_fn=_check_trust_establishment,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-8",
        severity="MEDIUM",
        description="Keyword presence heuristic: MCP tool invocation path detected without visible quota, rate, or economic ceiling enforcement.",
        remediation="Account consumption to the verified principal and fail closed when authorized call, token, cost, or time ceilings are reached.",
        check_fn=_check_economic_ceiling,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-9",
        severity="CRITICAL",
        description="Keyword presence heuristic: potential secret material is passed through an MCP argument, log, or configuration boundary.",
        remediation="Keep secrets outside model context, tool arguments, and ordinary logs. Use a credential broker or secret reference and redact evidence outputs.",
        pattern=r"(?i)(mcp|tool).{0,80}(api[_-]?key|secret|password|private[_-]?key|bearer\s+[A-Za-z0-9._-]{16,})",
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        skip_comments=False,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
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
        description="Keyword presence heuristic: multi-agent MCP use detected without visible originating delegation lineage.",
        remediation="Carry the originating principal and delegation chain through every agent-to-tool action, including capability-grant and lineage identifiers where applicable.",
        check_fn=_check_delegation_lineage,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-11",
        severity="MEDIUM",
        description="An MCP tool call changes the server's catalog: it registers or removes tools, resources or prompts, emits tools/list_changed, or rewrites a tool description. The catalog a client approved is then not the one it calls.",
        remediation="Register tools at startup. If the catalog must change, publish the new catalog digest and require re-approval before the changed tool is callable.",
        check_fn=_check_runtime_catalog_mutation,
        file_exts=(".py",),
        static_limit="Client-side digest comparison and re-approval need the MCP-11 attack test.",
    ),
    Rule(
        control_id="MCP-12",
        severity="HIGH",
        description="An MCP tool reads or writes module-level state under a key that carries no principal, so one caller can read or overwrite another's state.",
        remediation="Key every state entry by the verified principal (and tenant) taken from the access token, never by a client-supplied ID alone.",
        check_fn=_check_unscoped_shared_state,
        file_exts=(".py",),
        static_limit="Identity is recognised from get_access_token() and principal, client_id, user_id, tenant or owner names; state held in external stores needs the MCP-12 attack test.",
    ),
    Rule(
        control_id="MCP-13",
        severity="HIGH",
        description="An access token or session is created with no expiry path: AccessToken without expires_at, jwt.decode with verify_exp disabled, or session_idle_timeout=None.",
        remediation="Give every token an expiry and validate it; keep session idle timeouts on; check revocation on each protected call or bound cache lifetimes.",
        check_fn=_check_credential_without_expiry,
        file_exts=(".py",),
        static_limit=MCP_STATIC_LIMITS["MCP-13"],
    ),
    Rule(
        control_id="MCP-18",
        severity="MEDIUM",
        description="Keyword presence heuristic: MCP catalog use detected without visible provenance baseline, cache TTL, or revalidation logic.",
        remediation="Hash or otherwise identify authorized tool/resource/prompt catalogs, policy-bound cache lifetimes, and revalidate when trust context or catalog content changes.",
        check_fn=_check_catalog_provenance,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-16",
        severity="CRITICAL",
        description="Keyword presence heuristic: legacy Mcp-Session-Id appears on a line with identity, ownership or authorization terms.",
        remediation="Treat legacy Mcp-Session-Id only as a principal-scoped state handle. Bind authorization to a verified principal and policy context, not possession of the handle.",
        check_fn=_check_state_handle_binding,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-15",
        severity="INFO",
        description="Keyword presence heuristic: MCP assertion headers may be used without visible header-to-JSON-RPC body consistency validation.",
        remediation="Reject Mcp-Method or Mcp-Name assertions that disagree with the parsed JSON-RPC body before dispatch and retain the rejected request evidence.",
        check_fn=_check_header_body_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-17",
        severity="CRITICAL",
        description="Keyword presence heuristic: model-mediated tool response flow lacks visible request binding or replay protection.",
        remediation="Bind each response and retry to the originating request, principal, action, and nonce; reject replay or mismatched responses and preserve the receipt.",
        check_fn=_check_mrtr_integrity,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=_KEYWORD_LIMIT,
    ),
    Rule(
        control_id="MCP-19",
        severity="INFO",
        description="Keyword presence heuristic: MCP authorization surface may lack complete intended-resource/audience and SSRF boundary validation.",
        remediation="For protected MCP requests, validate issuer and intended resource/audience, bind redirects and authorization metadata, and restrict resource/redirect URLs against SSRF. Opaque bearer tokens do not prove audience validation by themselves. With mcp 1.30.0 set AuthSettings.validate_token_resource=True.",
        check_fn=_check_mcp19_auth_chain,
        file_exts=_CODE_EXTS + _CONFIG_EXTS,
        advisory=True,
        static_limit=MCP_STATIC_LIMITS["MCP-19"],
    ),
]


def mcp_static_coverage(rules: list[Rule] | None = None) -> dict[str, list[str]]:
    """Which MCP-1..MCP-19 controls have an observed-construct check, only advisory rules, or none."""
    rules = MCP_PROFILE_RULES if rules is None else rules
    checked = {rule.control_id for rule in rules if not rule.advisory}
    advisory = {rule.control_id for rule in rules if rule.advisory} - checked
    controls = [f"MCP-{number}" for number in range(1, 20)]
    return {
        "checked": [c for c in controls if c in checked],
        "advisory_only": [c for c in controls if c in advisory],
        "no_rule": [c for c in controls if c not in checked | advisory],
    }


# Public alias used by scanner/rules/__init__.py.
MCP_RULES = MCP_PROFILE_RULES

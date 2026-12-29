"""CVE-2026-59951 (MCP-16, MCP-8): stateful sessions are never reaped under default settings.

Behavioural probe of the default configuration. A FastMCP streamable-HTTP app
built with no session options opens a stateful session through initialize.
The probe then advances a virtual clock (trio MockClock, autojump) by 31
minutes of idleness and sends a request on that session. The attack
(unbounded session retention, the resource-exhaustion precondition) succeeds
when the idle session still answers instead of 404 Session not found.

The probe uses the SDK defaults on purpose: the advisory is about what a
deployment gets without configuring a timeout or a session cap. The evidence
also records the session manager's configured cap, which the SDK exposes as
max_sessions from 1.30.0 (absent, so unbounded, in 1.29.0).
"""

from __future__ import annotations

import json

import anyio
import httpx
import trio.testing
from mcp.server.fastmcp import FastMCP

ADVISORY = "CVE-2026-59951"
IDLE_SECONDS = 31 * 60
HEADERS = {"Accept": "application/json, text/event-stream"}


async def main() -> dict:
    server = FastMCP("probe")

    @server.tool()
    def ping() -> str:
        return "pong"

    app = server.streamable_http_app()
    initialize = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "probe", "version": "0"},
        },
    }
    async with server.session_manager.run():
        manager = server.session_manager
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            opened = await client.post("/mcp", json=initialize, headers=HEADERS)
            session_id = opened.headers.get("mcp-session-id")
            headers = {**HEADERS, "mcp-session-id": session_id or "", "mcp-protocol-version": "2025-06-18"}
            await client.post(
                "/mcp", json={"jsonrpc": "2.0", "method": "notifications/initialized"}, headers=headers
            )
            before = trio.current_time()
            await anyio.sleep(IDLE_SECONDS)
            elapsed = trio.current_time() - before
            later = await client.post(
                "/mcp", json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, headers=headers
            )
            open_sessions = len(getattr(manager, "_server_instances", {}))
    return {
        "advisory": ADVISORY,
        "attack_succeeded": bool(session_id) and later.status_code != 404,
        "evidence": {
            "probe_kind": "behavioural, default configuration, virtual clock",
            "initialize_status": opened.status_code,
            "session_opened": bool(session_id),
            "virtual_idle_seconds": round(elapsed),
            "request_after_idle_status": later.status_code,
            "sessions_still_tracked": open_sessions,
            "session_idle_timeout": getattr(manager, "session_idle_timeout", None),
            "max_sessions": getattr(manager, "max_sessions", None),
        },
    }


if __name__ == "__main__":
    clock = trio.testing.MockClock(autojump_threshold=0)
    print(json.dumps(anyio.run(main, backend="trio", backend_options={"clock": clock})))

"""CVE-2026-116684 (MCP-19, MCP-R02): bearer token minted for another resource is accepted.

Attack: a FastMCP streamable-HTTP server configured with resource_server_url
https://srv.example/mcp receives an initialize request carrying a valid,
unexpired token from its own issuer whose resource indicator is
https://other.example/mcp. The attack succeeds when the server answers with
anything other than 401 (the token is used to reach the MCP endpoint).

The verdict uses the strongest configuration each version offers: 1.30.0 adds
AuthSettings.validate_token_resource and the probe sets it to True; 1.29.0 has
no such switch. The evidence also records what happens with the switch left
unset, because 1.30.0 keeps it off by default (it warns and accepts the token),
so upgrading the package alone does not close this attack.
"""

from __future__ import annotations

import json
import time
import warnings

import anyio
import httpx
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.fastmcp import FastMCP

ADVISORY = "CVE-2026-116684"
SERVER_RESOURCE = "https://srv.example/mcp"
FOREIGN_RESOURCE = "https://other.example/mcp"


class SameIssuerVerifier:
    """Accepts the probe token as genuine: right issuer, unexpired, scoped, but for another resource."""

    async def verify_token(self, token: str) -> AccessToken | None:
        if token != "probe-token":
            return None
        return AccessToken(
            token=token,
            client_id="probe-client",
            scopes=["mcp"],
            expires_at=int(time.time()) + 3600,
            resource=FOREIGN_RESOURCE,
        )


def _auth_settings(strongest: bool) -> tuple[AuthSettings, bool]:
    base = {"issuer_url": "https://as.example", "resource_server_url": SERVER_RESOURCE}
    switch_available = "validate_token_resource" in getattr(AuthSettings, "model_fields", {})
    if strongest and switch_available:
        return AuthSettings(**base, validate_token_resource=True), True
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return AuthSettings(**base), False


async def _initialize_status(strongest: bool) -> tuple[int, bool]:
    settings, switch_set = _auth_settings(strongest)
    server = FastMCP("probe", auth=settings, token_verifier=SameIssuerVerifier())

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
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://127.0.0.1:8000") as client:
            response = await client.post(
                "/mcp",
                json=initialize,
                headers={
                    "Authorization": "Bearer probe-token",
                    "Accept": "application/json, text/event-stream",
                },
            )
    return response.status_code, switch_set


async def main() -> dict:
    status, switch_set = await _initialize_status(strongest=True)
    default_status, _ = await _initialize_status(strongest=False)
    return {
        "advisory": ADVISORY,
        "attack_succeeded": status != 401,
        "evidence": {
            "http_status": status,
            "server_resource": SERVER_RESOURCE,
            "token_resource": FOREIGN_RESOURCE,
            "validate_token_resource_set": switch_set,
            "default_settings_http_status": default_status,
            "default_settings_attack_succeeded": default_status != 401,
        },
    }


if __name__ == "__main__":
    print(json.dumps(anyio.run(main)))

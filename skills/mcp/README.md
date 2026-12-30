# AI SAFE² v3.5 MCP Server

<!-- ENTRY-ROUTES:START -->
**On this page:** [Adopt](#use-mcp-knowledge-server-with-v35) · [Start](#quick-start) · [Evidence](#testing-expectations) · [Next](#navigation)
<!-- ENTRY-ROUTES:END -->

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../../README.md)
[Framework home](../../README.md) | [Topic map](../../docs/README.md) | [Mapping validation](../../docs/ROSETTA-STONE-V35.md) | [Component status](../../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

[![Area: MCP Knowledge Server](https://img.shields.io/badge/Area-MCP_Knowledge_Server-6842A6?style=flat-square)](README.md)
### Live Framework and CP.5.MCP Profile Access at the Agent-to-Tool Boundary

[![AI SAFE²](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../../README.md)
[![Surface](https://img.shields.io/badge/Surface-MCP_Server-820F1A?style=flat-square)](./README.md)
[![Profile](https://img.shields.io/badge/CP.5.MCP-19_controls-808080?style=flat-square)](../../00-cross-pillar/cp5_mcp_v35.md)

[Framework Home](../../README.md) | [Cross-Pillar Governance](../../00-cross-pillar/README.md) | [AISM](../../AISM/) | [NEXUS](../../NEXUS/) | [Skills](../README.md) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

---

<!-- V35-ADOPTION:START -->
![Follow a claim to its evidence](../../assets/evidence-linkages-v35.svg)

A recorded mapping is a reviewable relationship. It does not establish compliance.

## Use MCP Knowledge Server with v3.5

**Source status: implemented-bounded.** Serves 173 core controls and the 19-control MCP profile with nineteen child requirements from packaged source data.

**Next:** Keep knowledge lookup separate from execution authorization. Qualify authentication, audience/resource binding and tool actuation in the deployment; refresh cached/copy-installed data.

[Review the adoption requirements](../../docs/V35-ECOSYSTEM-ADOPTION.md) | [Current control contracts](../../docs/CONTROLS-V3.5.md) | [Research rationale](../../research/README.md) | [Source and published versions](../../docs/COMPONENT-VERSIONS.md)
<!-- V35-ADOPTION:END -->

## Profile Discovery and Technology Review

The server implementation is MIT licensed. Framework methodology and taxonomy
content retain their framework/documentation designation, CC BY-SA 4.0 where
designated. Package metadata does not replace the served content's notices.
See [Licensing by component](../../docs/LICENSING.md).

The MCP server's taxonomy/profile access does not itself establish runtime
enforcement or product maturity. Use the [Technology Contribution Profile](../../AISM/TECHNOLOGY-CONTRIBUTION-PROFILE.md)
to identify actual control effects and claim evidence at each plane.
[Assurance v1.0](../../AISM/EVIDENCE-ASSURANCE.md) is documentation guidance;
no new MCP assessment tool or schema is exposed by this update.

## What This Is

The AI SAFE² MCP server exposes the framework taxonomy and MCP security profile to MCP-compatible clients such as Claude Code, Codex, Cursor, and other agent runtimes.

AI SAFE² v3.5 separates two counts deliberately:

- **173 framework controls:** the five pillars plus the core Cross-Pillar Governance Layer.
- **19 CP.5.MCP profile controls:** MCP-specific requirements under CP.5. These are profile controls and are not added to the 173 framework total.

The server loads the stable 173-control core taxonomy and overlays the v3.1 MCP profile so MCP-1 through MCP-19 are directly queryable.

## Security Model

AI SAFE² v3.5 is aligned to MCP `2026-07-28` and does not use protocol-owned session state as the governance identity or authorization boundary.

Governance instead binds to:

- verified principals;
- capability grants;
- delegation chains;
- provenance baselines;
- trust-establishment events;
- principal-scoped state handles;
- policy decisions and audit evidence.

The governing CP.5 rule is:

> A CP.5 profile MUST NOT bind a control to a construct owned by the protocol it profiles.

`server/discover` is optional in MCP `2026-07-28` and is not required for AI SAFE² conformance.

## Three Enforcement Planes

| Plane | Traffic | Primary concern |
|---|---|---|
| North-south | Agent to model provider | Content, policy, consumption, spend |
| East-west | Agent to agent | Identity, delegation, lineage, authority |
| Agent-to-tool | Agent to MCP server or tool | Tool authorization, provenance, output trust, economic amplification |

The MCP server primarily serves the **agent-to-tool** plane.

## CP.5.MCP Profile

The current MCP profile contains 19 controls:

| Range | Coverage |
|---|---|
| MCP-1 through MCP-13 | Core server/tool hardening, trust, audit, state, provenance, delegation, and revocation |
| MCP-14 | Extension capability negotiation |
| MCP-15 | Header/body assertion integrity |
| MCP-16 | State-handle binding and lifecycle |
| MCP-17 | MRTR round-trip integrity and replay resistance |
| MCP-18 | Catalog-cache integrity and provenance revalidation |
| MCP-19 | Authorization-chain integrity, intended resource/audience validation, and SSRF boundaries |

Canonical profile: [`../../00-cross-pillar/cp5_mcp_v35.md`](../../00-cross-pillar/cp5_mcp_v35.md)

Machine-readable profile: [`data/mcp-profile-v3.5.json`](data/mcp-profile-v3.5.json)

## MCP-19 and Authentication

Legacy static bearer tokens remain supported for entitlement compatibility, but an opaque token does not contain an audience claim. Static-token possession therefore does **not** by itself demonstrate MCP-19 audience-validation conformance.

A deployment claiming MCP-19 must validate the intended resource or audience, or establish equivalent resource binding with independently reconstructable evidence.

Use `MCP_AUTH_AUDIENCE` for deployments that add JWT/OAuth audience validation.

## Quick Start

### Local Stdio

Local stdio runs without a remote bearer token and is scoped to the local process boundary.

```bash
cd skills/mcp
pip install -e .
MCP_TRANSPORT=stdio python -m mcp_server.app
```

Example Claude Code configuration:

```json
{
  "mcpServers": {
    "ai-safe2": {
      "command": "python",
      "args": ["-m", "mcp_server.app"],
      "env": {
        "MCP_TRANSPORT": "stdio",
        "PYTHONPATH": "/absolute/path/to/ai-safe2-framework/skills/mcp/src"
      }
    }
  }
}
```

Example Codex configuration:

```toml
[mcp_servers.ai-safe2-local]
command = "python"
args = ["-m", "mcp_server.app"]
env = { MCP_TRANSPORT = "stdio", PYTHONPATH = "/absolute/path/to/ai-safe2-framework/skills/mcp/src" }
```

### Remote Streamable HTTP

For remote deployment, terminate TLS in front of the service and configure authentication appropriate to the environment.

```text
MCP_TRANSPORT=streamable-http
MCP_HOST=127.0.0.1
MCP_PORT=8000
TOKENS=legacy_token:free
MCP_AUTH_AUDIENCE=https://mcp.example.com/
```

Treat `TOKENS` as a legacy entitlement mechanism. Do not describe it as MCP-19-complete authorization.

Leave `MCP_HOST` at `127.0.0.1` outside a container. Protected MCP requests require a valid bearer token (MCP-7, MCP-R18). Set `DOMAIN` to the exact public hostname for a production Compose deployment. The bundled Caddy site refuses unserved hosts and accepts browser requests to the MCP endpoint only from `https://<DOMAIN>`. Native clients can omit `Origin` and still authenticate with a bearer token. The MCP server applies authentication lockout and tier rate limits.

Compose passes `DOMAIN` to the application as `MCP_PUBLIC_HOST` so the SDK accepts the same public host and HTTPS origin as Caddy. Uvicorn trusts forwarded client addresses from Caddy's private address only. Compose allocates dynamic container addresses from `172.30.49.128/25`, leaving `172.30.49.2` available for Caddy even when it starts second. To avoid a subnet overlap, set `MCP_INTERNAL_SUBNET`, `MCP_INTERNAL_DYNAMIC_RANGE`, and `MCP_CADDY_PRIVATE_IP` together in `.env`. The Caddy address must be inside the subnet and outside the dynamic range. If you are upgrading a running Compose setup, use `docker compose down` and `docker compose up -d` to recreate its networks and retain the certificate volumes.

### Operational Settings

| Variable | Default | Effect |
|---|---|---|
| `MCP_STDIO_TIER` | `pro` | Tier granted to local stdio sessions (`pro` or `free`). |
| `AUTH_FAIL_RATE_LIMIT` | `20` | Failed-auth attempts per client IP per hour. When exhausted, every request from that IP gets 429 before its token is evaluated, so the lockout cannot be used as a guessing oracle. |
| `CODE_REVIEW_MAX_CHARS` | `100000` | Largest `code_review` submission accepted. |
| `ALLOWED_STDIO_MODULE_PATTERNS` | (none) | Comma-separated entrypoint patterns **added** to the built-in stdio allowlist. Defaults are never removed. |

The server requires `mcp>=1.30,<2`. Version 1.30 includes upstream HTTP transport security fixes and works with current Pydantic releases. The upper bound keeps installs on the v1 `FastMCP` API.

See the [v1-to-v2 migration matrix](MCP-V2-MIGRATION.md) before changing this
compatibility boundary. A dependency-only range expansion is not a migration.

## What the Server Provides

The server supports framework-oriented capabilities including:

- control lookup;
- compliance mapping;
- risk scoring;
- code review;
- agent classification;
- framework resources;
- MCP profile lookup through the controls database.

`ControlsDB.count()` keeps framework and profile counts separate to prevent accidental claims that the framework has 180 controls.

## NEXUS Relationship

AI SAFE² specifies what must be governed and enforced. NEXUS is Cyber Strategy Institute's first-party reference implementation for agent-to-agent and agent-to-tool enforcement.

Organizations may use NEXUS or another implementation that demonstrably satisfies the applicable AI SAFE² controls and required evidence.

The v3.1 NEXUS MCP adapter is currently a fail-closed interface contract. Unimplemented methods raise rather than silently allowing traffic. It should not be represented as production-ready until the enforcement implementation is connected and tested.

See [`../../NEXUS/adapters/mcp/`](../../NEXUS/adapters/mcp/).

## Compatibility

MCP `2025-11-25` is retained as a legacy compatibility binding for twelve months after the v3.1 release. Legacy `Mcp-Session-Id` values are treated only as principal-scoped state handles, not identity or authorization boundaries.

## Data Model

The MCP server intentionally uses a layered data model:

```text
data/ai-safe2-controls-v3.5.json  -> stable 173-control core taxonomy
data/mcp-profile-v3.5.json       -> CP.5.MCP 19-control protocol profile
```

The release version is v3.1 even though the unchanged core taxonomy source remains v3.0. This prevents duplicated control databases and makes profile-level expansion explicit.

## Testing Expectations

Before a v3.1 release or MCP security change is considered complete, verify at minimum:

- the server starts and completes an MCP handshake over stdio and authenticated streamable HTTP (`tests/test_transport_e2e.py`);
- the server loads the core taxonomy and v3.1 MCP profile;
- `MCP-14` through `MCP-19` resolve through the controls database;
- the framework total remains 173;
- the profile total is 19;
- optional `server/discover` is not required;
- incomplete enforcement remains fail-closed;
- authorization tests include wrong-resource/wrong-audience cases;
- red-team coverage includes header/body desynchronization, state-handle guessing, MRTR replay, cache staleness, OAuth mix-up, and localhost/endpoint identity confusion.

---

## Navigation

[Framework Home](../../README.md) | [Cross-Pillar Governance](../../00-cross-pillar/README.md) | [AISM](../../AISM/) | [NEXUS](../../NEXUS/) | [Skills](../README.md) | [Scanner](../../scanner/README.md) | [Dashboard](../../dashboard/README.md)

---

*AI SAFE² v3.5 · [Cyber Strategy Institute](https://cyberstrategyinstitute.com/ai-safe2/)*

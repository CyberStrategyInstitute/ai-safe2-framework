# MCP dependency advisory evidence

[CLI guide](../README.md) | [MCP profile](../data/mcp-profile-v3.5.json) | [Security policy](../../SECURITY.md)

## Scope

`safe2 dependencies audit` runs or imports advisory-provider output. It keeps
dependency advisories separate from source-pattern findings and maps relevant
advisory identifiers to AI SAFE² controls for triage. The mapping does not prove
that a deployment is exploitable, remediated, or conformant.

## Current MCP SDK mapping

| Advisory | GitHub-reviewed failure mode covered by the 1.2.0 battery | Triage mapping | Coverage judgment |
| --- | --- | --- | --- |
| CVE-2026-59951 | Session state lacks expiry and can grow without limit | P5.T9.4, MCP-8, MCP-16 | Partial: current profile language does not name pre-principal session-store exhaustion |
| CVE-2026-116685 | Cross-origin redirect can forward custom authentication or API headers to another host | P5.T9.4, MCP-6, MCP-19, MCP-R10 | Partial: redirect revalidation is present; credential forwarding needs a specific test |
| CVE-2026-116684 | Bearer token resource binding is not checked | P5.T9.4, MCP-19, MCP-R02 | Direct requirement mapping |
| CVE-2026-116686 | Untrusted schema reference can trigger HTTP or file retrieval | P5.T9.4, MCP-2, MCP-19 | Partial: returned-content and destination controls do not name schema resolution |
| CVE-2026-115563 | OAuth credentials can follow an unvalidated issuer redirect | P5.T9.4, MCP-19 | Direct control mapping; deployment evidence remains required |
| CVE-2026-132276 | Crafted wildcard input can cause excessive matching time | P5.T9.4 | Supply-chain and resource-exhaustion triage |

The battery requires each mapped MCP advisory to appear for a `1.29.0`
provider report and requires a provider report with no findings for `1.30.0` to
clear. These are deterministic adapter tests. A live provider run remains the
authority for the advisory data available at execution time.

## Exit and evidence contract

Live audits may contact package indexes and advisory providers. Use imported
reports when the assessment environment must remain offline or when the exact
provider response needs to be replayed.

For Python, the live path accepts root-level `requirements*.txt` files only. It
runs `pip-audit` with dependency resolution and pip execution disabled, so every
requirement must be pinned to an exact version. A project that supplies only
`pyproject.toml`, an unpinned requirements file, or another unsupported lock
format returns incomplete coverage and exit 2. Generate the audit JSON in a
trusted build environment and pass it with `--python-report`; the CLI will not
invoke a target-controlled build backend. The resolution-free live scan also
remains incomplete because a requirements file may omit transitive packages. It
still reports advisories found in listed packages, but only an imported full
resolved provider report can establish complete Python dependency coverage. npm
audits use the existing `package-lock.json`, disable lifecycle scripts, and
treat tool errors or invalid JSON shapes as incomplete coverage.

| Exit | Meaning |
| --- | --- |
| 0 | Every applicable provider completed and returned no advisories |
| 1 | At least one advisory was reported |
| 2 | An applicable provider, lock input, or report was unavailable or invalid |

Output uses `safe2.dependency-audit.v1`. Retain the report with the exact source
revision, lock files, provider version, and merge decision.

## Remaining MCP evaluation work

The static MCP rule set now registers MCP-15 and MCP-17. It does not claim
complete enforcement coverage for MCP-13 or MCP-14. The v3.5 profile also lacks
control-specific detection, attack, evidence, and remediation fields for every
control. Adding those fields changes the framework profile contract and requires
a separately versioned framework decision. This CLI release records the gap and
does not manufacture passing evidence from keyword presence.

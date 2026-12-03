# Current State and Release Gap

Reviewed: 2026-12-02

## What exists now

| Area | Current capability | Release status |
| --- | --- | --- |
| AI SAFE2 CLI | Consolidated scanning, gates, evidence, decisions, MCP controls, acceptance and self-check | 1.1.0 release target; publication remains pending until the merge-driven workflow verifies PyPI |
| NEXUS | Runtime/distributed trust and enforcement option | Adapter manifest included; deployment-specific integration remains separate |
| Skills | Agent-facing governance and development methods | Supported surface; individual harness installation remains separate |
| Developer Workflow | Provider-neutral risk routing, evidence contracts, validated envelope attachment, documentation ownership, PR templates, adoption guide, generated repository explanation, and game and Skill Onboarding preview profiles | Contract preview available; native-result collection and envelope mapping remain repository-specific |
| Skill Onboarding | Quarantine, derivative review, exact-byte admission, read-only MCP, and separate control surface | Preview profile included; partial SkillGate private-repository canary retained; clean repeat canary, hosted deployment, and provider acceptance remain not tested |
| MCP Pro | Public professional MCP product for coding tools | External product surface; adapter contract included |
| Agency Check | Public everyday decision experience and Decision Card model | Deployment in progress; adapter contract included |
| Codex and Claude | Both can continue coding and reviewing | Optional adapters; no configuration takeover |
| Sovereign Runtime | Runtime integration pattern | Adapter placeholder and contract included |
| Drift/Love Equation | Drift and human-alignment evidence source | Adapter placeholder and contract included |

## Gaps before a general-availability release

### Must close after 0.1

1. Implement and test provider execution adapters instead of only manifests.
2. Add signed or otherwise verifiable evidence integrity beyond content hashes.
3. Integrate AI SAFE2 CLI-native evidence manifest and replay commands end to
   end.
4. Define the production Agency Check API/MCP contract and privacy retention
   behavior.
5. Verify MCP Pro entitlement, authentication, rate-limit, and hosted-endpoint
   behavior against the deployed service.
6. Add end-to-end canary repositories for game, mobile, API, and AI-agent
   profiles, and repeat Skill Onboarding in a clean repository without manual
   repair.
7. Conduct a security review of workflows, untrusted pull-request handling,
   secrets, artifact publication, and adapter execution.
8. Establish upgrade compatibility tests and rollback fixtures.
9. Add an evidence-backed calibration dataset for provider findings.
10. Reconcile public AI SAFE2 version, control-count, licensing, and product
    descriptions before broader marketing.
11. Add a scheduled, read-only upstream update monitor that reports new pinned
    dependency versions without applying them automatically.

## Adoption experience now delivered

The package now explains what it changes before installation and generates a
repository-specific report after configuration. The report shows the active
profile, routes, critical paths, review options, authority boundary, preview
limitations, and safe extension points. The starter workflow places this
report in the GitHub Actions summary and retains it as an artifact.

The attachment bridge verifies envelope schema, digest, subject, and revision.
The CI adapter maps a validated execution receipt to explicitly configured
decision capabilities and the reusable job attaches and reevaluates it. Native
result collection, observation generation, signature authenticity, and provider
execution remain repository or provider responsibilities.

The bundled CI execution receipt distinguishes environment, transport, harness,
assertion, post-processing, and publication outcomes. The mapper preserves that
attribution in an evidence envelope. It does not collect native results, decide
which capabilities a test supports, or collect provider results.

The documentation ownership map names canonical, hand-authored, generated,
historical, and vendored surfaces. The local gate detects unowned Markdown and
stale exported scripts or schemas. It does not verify the truth of manually
maintained prose, external links, or rendered layouts.

## 0.1 exit criteria

This preview is ready to share when:

- every JSON file validates and every bundled test passes;
- the game and Skill Onboarding profiles can classify representative changes;
- Claude and Codex instructions reference the same policy without changing
  either tool's configuration;
- required evidence cannot be satisfied by `unavailable`, `failed`, or
  `not_requested` results;
- decision records identify the exact revision and remain human-authorized;
- dependency updates enter through isolated pull requests and pinned versions;
- the package contains no secret or production credential.

## Claims boundary

This preview demonstrates structure and executable validation. It does not
establish that every listed adapter is implemented, that a project is secure,
or that any organization is compliant or certified.


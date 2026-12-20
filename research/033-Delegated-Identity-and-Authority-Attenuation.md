<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Delegated Identity and Authority Attenuation

<!-- RN:START -->
**AI-SAFE2-RN-033** · Identity and delegation · [Library](README.md#rn-033) · [Previous](./032-Separating-Information-from-Authority.md) · [Next](./034-Verified-Stopping-of-Delegated-Work.md)

Framework record: v3.5 tag | C09 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.9](../docs/CONTROLS-V3.5.md#cp-9) | [Catalog](catalog.json) | [Related notes](README.md#identity-and-delegation)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C09 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

CP.9 already owns descendant lineage. Add resource-side enforcement of bound purpose, scope, expiry and root task. Independent core IDs would duplicate the lifecycle.

The primary owner is **CP.9 Agent Replication Governance (ARG)**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-APR-05 Network-AI Unauthenticated MCP Tool Invocation

**Reported facts in the supplied review** The MCP HTTP transport accepted unauthenticated tool calls while binding to all interfaces. Reachable callers could inspect and change orchestrator configuration, dispatch agents, alter security tokens, and change budget ceilings. Version 5.1.3 patched the issue.

**Source-assigned evidence** **E2.** Reviewed advisory with tested version, affected commit, and enumerated privileged tools.

**Limits** Practical exposure depended on network reachability.

[Source reference 1](https://github.com/advisories/GHSA-fj4g-2p96-q6m3)

### OBS-2026-SEP-05 MCP Atlassian Global-Credential Confused Deputy

**Reported facts in the supplied review** Unauthenticated HTTP MCP requests could reach Jira and Confluence tools that fell back to globally configured operator credentials. A remote caller could act with the operator account’s permissions unless an independent authentication boundary existed.

**Source-assigned evidence** **E2.** Specific request path, identity failure, affected version, and fixed version.

**Limits** Network reachability and server configuration determined practical exposure.

[Source reference 1](https://www.cve.org/CVERecord?id=CVE-2026-77254)

## Requirements and implementation consequences

- **CP.9.R01** Bind each descendant to the root task, verified principal, purpose, permitted resources, expiry and equal or narrower authority.
- **CP.9.R02** Verify the delegation at the final resource; deny fallback from missing identity to shared operator authority.

## Adversarial validation and contrary evidence

End-to-end delegated identity. Verify that a valid child identity cannot widen scope or survive expiry and revocation.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

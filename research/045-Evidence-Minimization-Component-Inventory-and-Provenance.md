<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Evidence Minimization, Component Inventory and Provenance

<!-- RN:START -->
**AI-SAFE2-RN-045** · Evidence and assurance · [Library](README.md#rn-045) · [Previous](./044-Obligation-Routing-and-Incident-Regression.md) · [Next](./046-Training-Data-Rights-and-Model-Integrity.md)

Framework record: v3.5 tag | C21 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [A2.5](../docs/CONTROLS-V3.5.md#a2-5) | [Catalog](catalog.json) | [Related notes](README.md#evidence-and-assurance)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C21 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Existing evidence ownership avoids a parallel ledger. Add access, retention, dependency coverage, and explicit suitability assessment. Privacy and completeness can conflict.

The primary owner is **A2.5 Semantic Execution Trace Logging**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-06 Microsoft 365 and GitLab MCP Token Exposure Patterns

**Reported facts in the supplied review** Disclosures showed bearer-token forwarding to unintended hosts and unauthenticated network transports exposing privileged tools or file reads. The recurring pattern was a server-held credential used for callers that lacked an independently verified identity.

**Source-assigned evidence** **E2.** Coordinated advisories with affected packages and fixes.

**Limits** These were separate implementations, not proof that all MCP servers share the flaw.

[Source reference 1](https://github.com/advisories?query=CVE-2026-58201)
[Source reference 2](https://github.com/advisories?query=CVE-2026-61560)

### OBS-2026-JUN-07 MySQL MCP Server Unauthenticated SSE Exposure

**Reported facts in the supplied review** SSE mode exposed database tools without authentication, bound broadly, and lacked DNS-rebinding protection, enabling unauthenticated SQL actions in affected configurations.

**Source-assigned evidence** **E2.** Reviewed disclosure with a fixed release.

**Limits** Exposure depended on enabling the vulnerable transport and network reachability.

[Source reference 1](https://github.com/advisories?query=CVE-2026-59971)

## Requirements and implementation consequences

- **A2.5.R01** Inventory models, data, routes, skills, policy bundles, tools, evaluators and their deployment dependencies.
- **A2.5.R02** Minimize evidence content, bound access and retention, and preserve sufficient scope for reconstruction.

## Adversarial validation and contrary evidence

Evidence custody and reproducibility. Verify reconstruction using minimized records and distinguish signed origin from suitability.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

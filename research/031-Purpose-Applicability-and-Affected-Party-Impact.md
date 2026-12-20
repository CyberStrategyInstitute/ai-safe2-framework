<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Purpose, Applicability and Affected-Party Impact

<!-- RN:START -->
**AI-SAFE2-RN-031** · Human oversight and accountability · [Library](README.md#rn-031) · [Previous](./030-Organizational-AI-Management-Governance.md) · [Next](./032-Separating-Information-from-Authority.md)

Framework record: v3.5 tag | C07 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.3](../docs/CONTROLS-V3.5.md#cp-3) | [Catalog](catalog.json) | [Related notes](README.md#human-oversight-and-accountability)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C07 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

ACT tiers already determine capability. Add an independent consequence classification so low-autonomy systems with high impact get appropriate review. A separate core control becomes warranted if rights governance needs its own owner and lifecycle.

The primary owner is **CP.3 ACT Capability Tiers 1-4**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-MAY-06 Enterprise Agent Adoption and Shadow-Agent Survey

**Reported facts in the supplied review** The survey reported decentralized enterprise agent use, shadow agents, weak inventories, inconsistent runtime authorization, and slow detection. Nearly half of surveyed organizations reported an agent-related security incident.

**Source-assigned evidence** **E2-.** Useful adoption signal from an industry survey, but vendor sponsorship and respondent methodology constrain inference.

**Limits** Self-reported incidents were not independently validated or consistently defined.

[Source reference 1](https://cloudsecurityalliance.org/artifacts/enterprise-ai-security-starts-with-ai-agents)

### OBS-2026-JUN-04 NSA MCP Security Guidance

**Reported facts in the supplied review** The guidance identified malicious or changing MCP instructions, output poisoning, downstream-agent manipulation, credential exposure, and MCP Inspector RCE. It treated cascading prompt injection and tool-output trust as systemic concerns.

**Source-assigned evidence** **E2.** Authoritative government technical guidance grounded in documented attacks and disclosures.

**Limits** Guidance aggregates evidence and does not independently reproduce every cited attack.

[Source reference 1](https://media.defense.gov/2026/Jun/02/2003943289/-1/-1/0/CSI_MCP_SECURITY.PDF)

## Requirements and implementation consequences

- **CP.3.R01** Classify consequence, reversibility, data sensitivity, affected populations and applicability separately from autonomy.
- **CP.3.R02** Require proportionate review for high-impact decisions even at low ACT tiers.

## Adversarial validation and contrary evidence

Capability versus consequence. Compare high-impact low-autonomy and low-impact high-autonomy cases, including vulnerable and nonparticipating people.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

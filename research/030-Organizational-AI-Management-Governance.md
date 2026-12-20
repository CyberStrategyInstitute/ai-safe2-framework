<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Organizational AI Management Governance

<!-- RN:START -->
**AI-SAFE2-RN-030** · Governance and standards · [Library](README.md#rn-030) · [Previous](./029-Aggregate-Consumable-Authority-Ceilings.md) · [Next](./031-Purpose-Applicability-and-Affected-Party-Impact.md)

Framework record: v3.5 tag | C06 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.14](../docs/CONTROLS-V3.5.md#cp-14) | [Catalog](catalog.json) | [Related notes](README.md#governance-and-standards)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C06 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

CP.4 owns the agent control plane. Leadership, management review, independent audit and corrective action have an organizational owner. Risks duplicating management-system standards if scope is loose.

The primary owner is **CP.14 Organizational AI Management Governance**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-AUG-06 State of AI Infrastructure Governance Signal

**Reported facts in the supplied review** Google reported that 79% of surveyed technology leaders identified security, governance, or operations as the principal challenge to scaling inference and described agents as privileged operational insiders.

**Source-assigned evidence** **E1.** Useful enterprise adoption signal, but largely survey and product-positioning material.

**Limits** Vendor framing and survey methodology limit the strength of control conclusions.

[Source reference 1](https://cloud.google.com/blog/topics/ai-infrastructure/state-of-ai-infrastructure-report-agent-governance-and-security)

### OBS-2026-JUN-04 NSA MCP Security Guidance

**Reported facts in the supplied review** The guidance identified malicious or changing MCP instructions, output poisoning, downstream-agent manipulation, credential exposure, and MCP Inspector RCE. It treated cascading prompt injection and tool-output trust as systemic concerns.

**Source-assigned evidence** **E2.** Authoritative government technical guidance grounded in documented attacks and disclosures.

**Limits** Guidance aggregates evidence and does not independently reproduce every cited attack.

[Source reference 1](https://media.defense.gov/2026/Jun/02/2003943289/-1/-1/0/CSI_MCP_SECURITY.PDF)

## Requirements and implementation consequences

- **CP.14.R01** Define organizational AI scope, leadership responsibility, resources, applicable obligations and statement of applicability.
- **CP.14.R02** Maintain independently reviewable risk, impact, exception, audit and corrective-action records with named owners.
- **CP.14.R03** Conduct management review, address findings and preserve the reason, evidence and approval for material deployment decisions.

## Adversarial validation and contrary evidence

Organizational AIMS and accountability. Pin applicable external clauses and prove a reviewer can reconstruct scope, decisions, exceptions and corrective actions.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

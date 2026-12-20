<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Environmental and Infrastructure Resource Impact

<!-- RN:START -->
**AI-SAFE2-RN-071** · Governance and standards · [Library](README.md#rn-071) · [Previous](./070-Affected-Party-and-Worker-Participation.md) · [Next](./072-Assurer-Competence-and-Conflict-Management.md)

Framework record: v3.5 tag | C47 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [F3.6](../docs/CONTROLS-V3.5.md#f3-6) | [Catalog](catalog.json) | [Related notes](README.md#governance-and-standards)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 02 environmental/resource impacts; Wave 04 generalized consumable authority

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Spend alone omits material compute, energy, water and infrastructure constraints. Add applicability-based measurement and limits. Precise measurement may be unavailable for hosted services.

The primary owner is **F3.6 Aggregate Consumable-Authority Ceiling**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-MAY-06 Enterprise Agent Adoption and Shadow-Agent Survey

**Reported facts in the supplied review** The survey reported decentralized enterprise agent use, shadow agents, weak inventories, inconsistent runtime authorization, and slow detection. Nearly half of surveyed organizations reported an agent-related security incident.

**Source-assigned evidence** **E2-.** Useful adoption signal from an industry survey, but vendor sponsorship and respondent methodology constrain inference.

**Limits** Self-reported incidents were not independently validated or consistently defined.

[Source reference 1](https://cloudsecurityalliance.org/artifacts/enterprise-ai-security-starts-with-ai-agents)

## Requirements and implementation consequences

- **F3.6.R04** Identify material infrastructure and environmental constraints for the deployment.
- **F3.6.R05** Record measured, provider-reported, estimated and unknown resource use separately.
- **F3.6.R06** Apply justified limits or procurement restrictions and recheck after scaling or model changes.

## Adversarial validation and contrary evidence

Compare measured use and estimates under a synthetic scaling scenario. Avoid turning uncertain estimates into exact environmental benefits.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

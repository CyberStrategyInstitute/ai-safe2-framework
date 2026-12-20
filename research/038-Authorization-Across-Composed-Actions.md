<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Authorization Across Composed Actions

<!-- RN:START -->
**AI-SAFE2-RN-038** · Authorization and transactions · [Library](README.md#rn-038) · [Previous](./037-Memory-Admission-and-Recovery.md) · [Next](./039-Multimodal-Inputs-and-Generated-Outputs.md)

Framework record: v3.5 tag | C14 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.15](../docs/CONTROLS-V3.5.md#cp-15) | [Catalog](catalog.json) | [Related notes](README.md#authorization-and-transactions)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C14 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Several individually allowed operations can produce a prohibited root effect. Existing task policy owns combined intent. Tracking composition adds state and can limit legitimate workflows.

The primary owner is **CP.15 Design-Time Coordination Contract**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-01 Skill Composition Risk and SCR-Bench

**Reported facts in the supplied review** Individually benign Skills became harmful when composed. SCR-Bench measured capability flow, trust lifting, and authorization confusion. Reported attack success reached 33.6% in capability-flow composition and more than 96.5% for trust-transfer composition on four of five backends.

**Source-assigned evidence** **E3.** Released benchmark, state-change measurement, multiple composition mechanisms, and isolated baselines.

**Limits** Controlled Skill environments do not represent every framework or real permission topology.

[Source reference 1](https://arxiv.org/abs/2606.15242)

### OBS-2026-MAY-04 Grackle Cross-Task Authorization Bypass

**Reported facts in the supplied review** Several MCP tools omitted ancestry and workspace checks. The MCP server used a full server API key for backend calls, while the backend performed no caller-specific authorization. Scoped agents could perform cross-task and cross-session mutations.

**Source-assigned evidence** **E2.** Reviewed advisory with a traced authorization failure across components.

**Limits** No patched version was listed at publication, and real-world exploitation was not established.

[Source reference 1](https://github.com/advisories/GHSA-f9ff-5x35-7gfw)

## Requirements and implementation consequences

- **CP.15.R01** Evaluate root-task consequences and accumulated authority across the composed workflow.
- **CP.15.R02** Deny a prohibited effect when decomposed into individually permitted calls or skills.

## Adversarial validation and contrary evidence

Task-level consequences. Compare isolated permissions with authorization over a complete synthetic workflow.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

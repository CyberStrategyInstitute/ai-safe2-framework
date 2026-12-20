<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Consumption Attribution and Protected Ceiling Changes

<!-- RN:START -->
**AI-SAFE2-RN-086** · Authorization and transactions · [Library](README.md#rn-086) · [Previous](./085-Hostile-Security-Telemetry-and-Defensive-Authority.md) · [Next](./087-Revision-Bound-Clause-Evidence-and-Source-Disposition.md)

Framework record: v3.5 after the tag | C62 | normative

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [F3.6](../docs/CONTROLS-V3.5.md#f3-6) | [Catalog](catalog.json) | [Related notes](README.md#authorization-and-transactions)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Original F3.6 economic-ceiling source, requirements F3.6.1-F3.6.7; explicit source dispositions in docs/FRAMEWORK-SOURCE-UTILIZATION.md.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Use the existing aggregate authority owner rather than a second economic-control family. Explicit attribution, change authority and breach behavior preserve source nuance; secrecy of the ceiling is not a defensible general security requirement.

The primary owner is **F3.6 Aggregate Consumable-Authority Ceiling**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

How are unattributed exposure, ceiling changes and breach revocation handled without relying on hidden limits?

**Alternative placement** Use the existing aggregate authority owner rather than a second economic-control family. Explicit attribution, change authority and breach behavior preserve source nuance; secrecy of the ceiling is not a defensible general security requirement.

**Advantages** Closes gaps between consumption accounting, human limit changes and actual revocation.

**Costs and limits** Conservative accounting can hold legitimate work; reconciliation and recoverable state add integration burden.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Framework specification and source-disposition analysis. No new incident, runtime result, independent efficacy or legal conclusion is inferred.

## Requirements and implementation consequences

- **F3.6.R07** Attribute consumption to a verified principal, stable unit of work and declared model/provider/route where applicable. Charge unattributable consumption to the governing envelope; conservatively reserve or hold unknown exposure under an explicit reconciliation policy rather than treating it as zero.
- **F3.6.R08** Bind ceiling creation and increases to authority outside the governed agent, with exact scope, units, reason, expiry and recorded approval. For ACT-3/ACT-4, treat a mid-task ceiling increase as a Class-H action under CP.10; the agent cannot grant or enlarge its own consumption authority.
- **F3.6.R09** On a ceiling breach, halt or revoke affected consumption authority at the task and applicable descendant scope, preserve reconstructable evidence and recoverable state, and verify cessation and residual effects rather than issuing only an advisory warning.

## Adversarial validation and contrary evidence

Require positive/negative structural examples and source-disposition integrity. Future component execution remains in #434/#436/#439/#440 and related issues; no new evaluator or runtime enforcement is implemented here. Test unattributed exposure, unauthorized ceiling changes, breach recovery, missing clause/revision and unsupported historical-result promotion at the owning capability boundary.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

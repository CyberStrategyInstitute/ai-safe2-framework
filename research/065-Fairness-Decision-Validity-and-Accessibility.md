<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Fairness, Decision Validity and Accessibility

<!-- RN:START -->
**AI-SAFE2-RN-065** · Human oversight and accountability · [Library](README.md#rn-065) · [Previous](./064-Computer-Use-State-and-Verification.md) · [Next](./066-Assessing-Deployment-Necessity-and-Non-AI-Alternatives.md)

Framework record: v3.5 tag | C41 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.3](../docs/CONTROLS-V3.5.md#cp-3) | [Catalog](catalog.json) | [Related notes](README.md#human-oversight-and-accountability)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 02 governance/fairness; Wave 06 rubric C13 and source crosswalk

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Security and valid authority can coexist with invalid or unfair decisions. Existing impact and oversight homes need explicit statistical and accessibility requirements. Context-specific metrics and conflicting objectives require recorded choices.

The primary owner is **CP.3 ACT Capability Tiers 1-4**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-04 NSA MCP Security Guidance

**Reported facts in the supplied review** The guidance identified malicious or changing MCP instructions, output poisoning, downstream-agent manipulation, credential exposure, and MCP Inspector RCE. It treated cascading prompt injection and tool-output trust as systemic concerns.

**Source-assigned evidence** **E2.** Authoritative government technical guidance grounded in documented attacks and disclosures.

**Limits** Guidance aggregates evidence and does not independently reproduce every cited attack.

[Source reference 1](https://media.defense.gov/2026/Jun/02/2003943289/-1/-1/0/CSI_MCP_SECURITY.PDF)

## Requirements and implementation consequences

- **CP.3.R03** Declare decision validity, affected populations, accessibility needs and task-specific fairness objectives.
- **CP.3.R04** Record sample size, power rationale where applicable, effect sizes, uncertainty and subgroup limitations.
- **CP.3.R05** Distinguish nonsignificant results from established absence of harmful disparities.
- **CP.3.R06** Define mitigation that can change the decision, use restrictions or deployment and monitor its outcome.

## Adversarial validation and contrary evidence

Evaluate authorized decisions that are systematically wrong or inaccessible. A mitigation must change relevant outcomes. Keep legal applicability and CSI-defined numerical thresholds attributed separately.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

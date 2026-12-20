<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Target Authority in Human-Led Multi-Product Operations

<!-- RN:START -->
**AI-SAFE2-RN-084** · Identity and delegation · [Library](README.md#rn-084) · [Previous](./083-External-Observation-and-Repeated-Run-Variance.md) · [Next](./085-Hostile-Security-Telemetry-and-Defensive-Authority.md)

Framework record: v3.5 after the tag | C60 | supporting-analysis

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.12](../docs/CONTROLS-V3.5.md#cp-12) | [Catalog](catalog.json) | [Related notes](README.md#identity-and-delegation)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. Existing parent requirements apply; this note adds research and acceptance detail only. Independent effectiveness verification remains deployment-specific.

## Question and source

October 3-9 security brief, finding B07; primary source https://www.crowdstrike.com/en-us/blog/unknown-threat-actor-uses-artex-to-target-south-korean-finance/. Retrospective disposition dated November 23, 2026.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

CP.12/F3.7 already require exact targets and environments. Add attack-chain acceptance and a scoped profile; no new top-level actor family is justified. An explicit offensive-security profile prevents capability from becoming blanket target permission. Target normalization, changing discovery results and jurisdiction-specific scope need careful ownership.

The primary owner is **CP.12 Final-Effect Authorization**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

How is target authority preserved across human, agent, provider, framework and discovered destinations?

**Alternative placement** CP.12/F3.7 already require exact targets and environments. Add attack-chain acceptance and a scoped profile; no new top-level actor family is justified.

**Advantages** An explicit offensive-security profile prevents capability from becoming blanket target permission.

**Costs and limits** Target normalization, changing discovery results and jurisdiction-specific scope need careful ownership.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Source-specific context and limits; not independent validation of AI SAFE2. Source retention predates this explicit requirements disposition.

### OBS-2026-OCT-07 ARTEX operator-led campaign

**Reported facts in the supplied review** CrowdStrike reports an operator-led ARTEX campaign against South Korean finance, with moderate-confidence attribution and an unconfirmed affected-organization count.

**Source-assigned evidence** E2 in supplied brief

**Limits** Public investigation is not the complete forensic record; do not merge later campaigns or infer full autonomy.

[Source reference 1](https://www.crowdstrike.com/en-us/blog/unknown-threat-actor-uses-artex-to-target-south-korean-finance/)

## Requirements and implementation consequences

This is supporting analysis under existing requirements. It adds no mandatory child clauses and claims no executed validation result.


## Adversarial validation and contrary evidence

Use the versioned V01-V10 specifications in challenges/003-evidence-boundary/cases.json. Record independent effects, paired legitimate work, unknown observations and recovery. Execution is tracked in #448/#449 and applicable component issues; this record does not claim a passed runtime test.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

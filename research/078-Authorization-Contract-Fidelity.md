<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Authorization Contract Fidelity

<!-- RN:START -->
**AI-SAFE2-RN-078** · Authorization and transactions · [Library](README.md#rn-078) · [Previous](./077-Source-Rights-and-Downstream-Policy-Separation.md) · [Next](./079-Evidence-Presentation-and-Export-Integrity.md)

Framework record: v3.5 after the tag | C54 | normative

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.12](../docs/CONTROLS-V3.5.md#cp-12) | [Catalog](catalog.json) | [Related notes](README.md#authorization-and-transactions)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

October 3-9 security brief, finding B01; primary source https://arxiv.org/html/2610.06966v1. Retrospective disposition dated November 23, 2026.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

A standalone compiler-control family could serve separately operated compilers, but CP.12 already owns authorized effects and CP.11 reapproval. Keep explicit clauses here. Independent task/contract review catches over-grants and legitimate-work blocks. Review effort and conservative interpretation can block useful work.

The primary owner is **CP.12 Final-Effect Authorization**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

Can task translation grant or omit effects even when the resulting contract is enforced correctly?

**Alternative placement** A standalone compiler-control family could serve separately operated compilers, but CP.12 already owns authorized effects and CP.11 reapproval. Keep explicit clauses here.

**Advantages** Independent task/contract review catches over-grants and legitimate-work blocks.

**Costs and limits** Review effort and conservative interpretation can block useful work.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Source-specific context and limits; not independent validation of AI SAFE2. Source retention predates this explicit requirements disposition.

### OBS-2026-OCT-01 APEX contract fidelity

**Reported facts in the supplied review** APEX reports 34 contract errors and 218 WRAP false positives in controlled evaluations. A correct enforcement mechanism can still receive an incorrect task contract.

**Source-assigned evidence** E3 in supplied brief; rating not independently reassessed

**Limits** Author-reported controlled study; not an independent AI SAFE2 reproduction.

[Source reference 1](https://arxiv.org/html/2610.06966v1)

## Requirements and implementation consequences

- **CP.12.R07** Preserve the trusted task scope, capability-registry revision, compiler/policy version and authorized effect contract; prohibit untrusted task data from widening that contract.
- **CP.12.R08** Independently test required legitimate effects, forbidden effects, ambiguous tasks, omissions and over-broad translations before activating a generated contract; unresolved material scope requires clarification or refusal.
- **CP.12.R09** Bind approval and enforcement to the reviewed contract revision; invalidate authority after a material task, capability or compiler-policy change.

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

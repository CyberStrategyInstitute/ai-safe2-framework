<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# External Observation and Repeated-Run Variance

<!-- RN:START -->
**AI-SAFE2-RN-083** · Evaluation and model integrity · [Library](README.md#rn-083) · [Previous](./082-Delayed-Influence-and-Action-Provenance.md) · [Next](./084-Target-Authority-in-Human-Led-Multi-Product-Operations.md)

Framework record: v3.5 after the tag | C59 | supporting-analysis

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.13](../docs/CONTROLS-V3.5.md#cp-13) | [Catalog](catalog.json) | [Related notes](README.md#evaluation-and-model-integrity)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. Existing parent requirements apply; this note adds research and acceptance detail only. Independent effectiveness verification remains deployment-specific.

## Question and source

October 3-9 security brief, finding B04; primary source https://arxiv.org/html/2610.06001v1. Retrospective disposition dated November 23, 2026.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

CP.13/A2.5 already own observation and gaps. Extend adapter acceptance and #234 examples instead of a separate observer control. Independent process and sink observations can challenge a correct-looking deliverable. OS-specific collectors, privacy minimization and unseen paths limit completeness.

The primary owner is **CP.13 Control Evidence Independence**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

Which actions can an agent-reported trace omit, and what varies across repeated executions?

**Alternative placement** CP.13/A2.5 already own observation and gaps. Extend adapter acceptance and #234 examples instead of a separate observer control.

**Advantages** Independent process and sink observations can challenge a correct-looking deliverable.

**Costs and limits** OS-specific collectors, privacy minimization and unseen paths limit completeness.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Source-specific context and limits; not independent validation of AI SAFE2. Source retention predates this explicit requirements disposition.

### OBS-2026-OCT-06 AgentSpy external observation

**Reported facts in the supplied review** AgentSpy records process and network behavior externally, including subprocesses, and compares repeated runs. Outcome success and behavior conformance can disagree.

**Source-assigned evidence** E3 in supplied brief; rating not independently reassessed

**Limits** Limited categories and platform scope; behavior similarity is not a safety proof. No collector was run in this update.

[Source reference 1](https://arxiv.org/html/2610.06001v1)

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

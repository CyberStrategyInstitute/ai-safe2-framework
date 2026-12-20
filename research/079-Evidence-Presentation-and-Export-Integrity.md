<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Evidence Presentation and Export Integrity

<!-- RN:START -->
**AI-SAFE2-RN-079** · Evidence and assurance · [Library](README.md#rn-079) · [Previous](./078-Authorization-Contract-Fidelity.md) · [Next](./080-Consequence-Aware-Monitoring-Coverage.md)

Framework record: v3.5 after the tag | C55 | normative

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.13](../docs/CONTROLS-V3.5.md#cp-13) | [Catalog](catalog.json) | [Related notes](README.md#evidence-and-assurance)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

October 3-9 security brief, finding B03; primary source https://metr.org/blog/2026-10-06-ai-systems-could-cover-up-misbehavior/. Retrospective disposition dated November 23, 2026.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

A dedicated UI control would improve team assignment but split custody from presentation. CP.13 owns the chain; issue #448 assigns consumer owners. One traceable chain detects substitutions and omissions across consumers. Rendering isolation, accessibility and transformation verification require integration work.

The primary owner is **CP.13 Control Evidence Independence**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

Can evidence remain intact in storage while its display or exported artifact deceives the reviewer?

**Alternative placement** A dedicated UI control would improve team assignment but split custody from presentation. CP.13 owns the chain; issue #448 assigns consumer owners.

**Advantages** One traceable chain detects substitutions and omissions across consumers.

**Costs and limits** Rendering isolation, accessibility and transformation verification require integration work.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Source-specific context and limits; not independent validation of AI SAFE2. Source retention predates this explicit requirements disposition.

### OBS-2026-OCT-02 METR evidence interface

**Reported facts in the supplied review** METR describes a viewer-only demonstration altering presented evidence without changing stored logs. Its own public post states no observed agent exploitation and prompt patching.

**Source-assigned evidence** E3 in supplied brief; rating not independently reassessed

**Limits** Original article timed out during review; METR organizational post corroborated the mechanism and limits. No reproduction executed.

[Source reference 1](https://metr.org/blog/2026-10-06-ai-systems-could-cover-up-misbehavior/)
[Source reference 2](https://www.linkedin.com/company/metr-evals/)

## Requirements and implementation consequences

- **CP.13.R08** Treat evidence content as untrusted through display, preview and export; use inert rendering or a demonstrably isolated active-content boundary, constrained links and explicit parser failure handling.
- **CP.13.R09** Bind source collection records, retained content and exported artifacts with versioned transformations and completeness indicators; detect suppression, substitution and truncated exports.
- **CP.13.R10** Provide an independent verification path and retest after renderer/exporter changes; record disagreement between stored, displayed and exported evidence.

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

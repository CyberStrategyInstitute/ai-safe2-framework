<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Hostile Security Telemetry and Defensive Authority

<!-- RN:START -->
**AI-SAFE2-RN-085** · Threats and incident response · [Library](README.md#rn-085) · [Previous](./084-Target-Authority-in-Human-Led-Multi-Product-Operations.md) · [Next](./086-Consumption-Attribution-and-Protected-Ceiling-Changes.md)

Framework record: v3.5 after the tag | C61 | supporting-analysis

First repository record: 2026-11-23 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.4](../docs/CONTROLS-V3.5.md#cp-4) | [Catalog](catalog.json) | [Related notes](README.md#threats-and-incident-response)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. Existing parent requirements apply; this note adds research and acceptance detail only. Independent effectiveness verification remains deployment-specific.

## Question and source

October 3-9 security brief, finding B08; primary source https://cert.gov.ng/index.php/advisories/ghostjacking-an-indirect-prompt-injection-against-ai-agents. Retrospective disposition dated November 23, 2026.

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

CP.4/S1.3 already separate data from authority. Deepen defensive-agent tests and profiles rather than duplicate normative requirements. Separately scoped investigation and containment prevent records from minting grants. Derived summaries and provider integrations expand the test surface.

The primary owner is **CP.4 Agentic Control Plane Governance**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Specific question and alternatives

Can a correctly blocked request later gain authority through a security alert or investigation summary?

**Alternative placement** CP.4/S1.3 already separate data from authority. Deepen defensive-agent tests and profiles rather than duplicate normative requirements.

**Advantages** Separately scoped investigation and containment prevent records from minting grants.

**Costs and limits** Derived summaries and provider integrations expand the test surface.

[Versioned case specifications](../challenges/003-evidence-boundary/README.md) | [Requirements revision and work packages](../docs/V35-EVIDENCE-BOUNDARY-FOLLOWTHROUGH.md)

## Supporting reported findings

Source-specific context and limits; not independent validation of AI SAFE2. Source retention predates this explicit requirements disposition.

### OBS-2026-OCT-08 GhostJacking defensive telemetry

**Reported facts in the supplied review** ngCERT describes hostile instructions entering agent workflows through logs, alerts and errors, including records of blocked requests. The advisory is recognition of an earlier technique.

**Source-assigned evidence** E2 in supplied brief

**Limits** Official advisory is not independent reproduction. Preserve the publisher unusual identifier rather than silently correcting it.

[Source reference 1](https://cert.gov.ng/index.php/advisories/ghostjacking-an-indirect-prompt-injection-against-ai-agents)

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

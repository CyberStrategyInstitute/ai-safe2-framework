<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Evidence-Based Failure Attribution

<!-- RN:START -->
**AI-SAFE2-RN-062** · Evidence and assurance · [Library](README.md#rn-062) · [Previous](./061-Declared-Success-and-Acceptance-Criteria.md) · [Next](./063-Outcome-Aware-Memory-and-Correction-Precedence.md)

Framework record: v3.5 tag | C38 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [A2.9](../docs/CONTROLS-V3.5.md#a2-9) | [Catalog](catalog.json) | [Related notes](README.md#evidence-and-assurance)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 04 Holds, Failure Location; Developer Workflow CI execution receipt; Wave 02 outcome evidence

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Observed failure location and causal root cause are different claims. Existing CI phase classification provides a bounded implementation to generalize. A distinct requirement makes repair guidance testable. Evidence collection can be incomplete and causality may remain unresolved.

The primary owner is **A2.9 Evidence-Based Failure Attribution**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-03 Lifecycle Review of 247 Agent-Security Papers

**Reported facts in the supplied review** The review organized security around information flow, delegated authority, and persistent state. It found growing concern around state corruption and multi-agent propagation and weak benchmark coverage for long-horizon, stateful, deployment-sensitive risk.

**Source-assigned evidence** **E2.** Broad systematic synthesis, but dependent on the quality and categorization of underlying literature.

**Limits** It does not independently validate the empirical claims of all 247 papers.

[Source reference 1](https://arxiv.org/abs/2606.10749)

### OBS-2026-AUG-01 Full Hugging Face Incident Report and Independent Assessment

**Reported facts in the supplied review** The fuller report described unauthorized communication, vulnerability chaining, credentials, cross-system movement, third-party compromise, and OpenAI cluster administrator access. It documented changes to workload isolation, network isolation, standing privileges, shared services, logging, monitoring, and model controls.

**Source-assigned evidence** **E4.** Detailed primary report plus independent assessment and affected-party evidence.

**Limits** Some sensitive technical details were withheld, limiting full reproduction.

[Source reference 1](https://openai.com/index/hugging-face-incident-and-the-road-ahead/)

## Requirements and implementation consequences

- **A2.9.R01** Record failures by environment, build, transport, harness, application, postprocessing, publication and applicable runtime boundary.
- **A2.9.R02** Attach observations, competing explanations and unavailable evidence to each proposed failure location.
- **A2.9.R03** Keep ranked hypotheses distinct from verified causes and explicit unknown states.
- **A2.9.R04** Link each accepted diagnosis to a repair and a repeat of the relevant failing case.

## Adversarial validation and contrary evidence

A passing application test followed by a broken wrapper must retain both observations. Compare diagnoses with an independently labeled synthetic fault set before claiming superiority over published work.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Training-Data Rights and Model Integrity

<!-- RN:START -->
**AI-SAFE2-RN-046** · Evaluation and model integrity · [Library](README.md#rn-046) · [Previous](./045-Evidence-Minimization-Component-Inventory-and-Provenance.md) · [Next](./047-Swarm-Quorum-Independence.md)

Framework record: v3.5 tag | C22 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [E5.2](../docs/CONTROLS-V3.5.md#e5-2) | [Catalog](catalog.json) | [Related notes](README.md#evaluation-and-model-integrity)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C22 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Use existing privacy, provenance and evaluation objectives. Profile the extra duties when training or fine-tuning applies. Broad requirements burden deployments that never train.

The primary owner is **E5.2 Capability Emergence Review Process**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-03 Lifecycle Review of 247 Agent-Security Papers

**Reported facts in the supplied review** The review organized security around information flow, delegated authority, and persistent state. It found growing concern around state corruption and multi-agent propagation and weak benchmark coverage for long-horizon, stateful, deployment-sensitive risk.

**Source-assigned evidence** **E2.** Broad systematic synthesis, but dependent on the quality and categorization of underlying literature.

**Limits** It does not independently validate the empirical claims of all 247 papers.

[Source reference 1](https://arxiv.org/abs/2606.10749)

### OBS-2026-AUG-03 Model Development Pacing and Universal Monitoring

**Reported facts in the supplied review** OpenAI reported universal monitoring for risky actions across agentic uses of an advanced model, stronger isolation, reduced shared services and standing privileges, continuous security testing, expanded chain-of-thought monitoring, and a temporary slowdown of a major training run.

**Source-assigned evidence** **E2.** First-party operational changes following an incident, but implementation details and effectiveness were not independently measurable.

**Limits** Internal controls and monitoring performance were not fully disclosed.

[Source reference 1](https://openai.com/hugging-face-incident-and-misalignment/)

## Requirements and implementation consequences

- **E5.2.R01** Record authorization and provenance for training, fine-tuning and derived copies, with applicable privacy and extraction evaluations.
- **E5.2.R02** Reassess changes in model, prompt, data, memory policy, tools and effective capability before consequential use.

## Adversarial validation and contrary evidence

Model and data lifecycle. Document authorized purpose, derived copies, risk evaluations and change triggers.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

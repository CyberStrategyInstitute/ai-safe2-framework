<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Portfolio Concentration and Correlated Failures

<!-- RN:START -->
**AI-SAFE2-RN-067** · Threats and incident response · [Library](README.md#rn-067) · [Previous](./066-Assessing-Deployment-Necessity-and-Non-AI-Alternatives.md) · [Next](./068-Emergency-Exceptions-and-Governance-Agent-Limits.md)

Framework record: v3.5 tag | C43 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.8](../docs/CONTROLS-V3.5.md#cp-8) | [Catalog](catalog.json) | [Related notes](README.md#threats-and-incident-response)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 02 divergent governance ideas; swarm common-mode evidence

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Per-deployment fallback and independent agent identities miss shared providers, models, policies and evaluators. A portfolio assessment extends existing continuity and threshold ownership. Independence can cost money and introduce operational complexity.

The primary owner is **CP.8 Catastrophic Risk Threshold Controls**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-03 Lifecycle Review of 247 Agent-Security Papers

**Reported facts in the supplied review** The review organized security around information flow, delegated authority, and persistent state. It found growing concern around state corruption and multi-agent propagation and weak benchmark coverage for long-horizon, stateful, deployment-sensitive risk.

**Source-assigned evidence** **E2.** Broad systematic synthesis, but dependent on the quality and categorization of underlying literature.

**Limits** It does not independently validate the empirical claims of all 247 papers.

[Source reference 1](https://arxiv.org/abs/2606.10749)

### OBS-2026-AUG-06 State of AI Infrastructure Governance Signal

**Reported facts in the supplied review** Google reported that 79% of surveyed technology leaders identified security, governance, or operations as the principal challenge to scaling inference and described agents as privileged operational insiders.

**Source-assigned evidence** **E1.** Useful enterprise adoption signal, but largely survey and product-positioning material.

**Limits** Vendor framing and survey methodology limit the strength of control conclusions.

[Source reference 1](https://cloud.google.com/blog/topics/ai-infrastructure/state-of-ai-infrastructure-report-agent-governance-and-security)

## Requirements and implementation consequences

- **CP.8.R01** Inventory shared model, provider, route, identity, policy, dataset and evaluator dependencies across deployments.
- **CP.8.R02** Assess correlated loss or defect scenarios and bound cumulative exposure.
- **CP.8.R03** Exercise an approved alternative and document dependencies shared with the primary path.
- **CP.8.R04** Review concentration after material acquisitions, migrations and new deployments.

## Adversarial validation and contrary evidence

Disable a shared policy or provider in a synthetic multi-deployment estate and measure which fallback paths are actually independent.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

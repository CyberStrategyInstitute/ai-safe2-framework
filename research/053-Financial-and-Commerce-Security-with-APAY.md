<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Financial and Commerce Security with APAY

<!-- RN:START -->
**AI-SAFE2-RN-053** · Tools and platforms · [Library](README.md#rn-053) · [Previous](./052-Browser-and-Personal-Agent-Security.md) · [Next](./054-MCP-Trust-and-Permission-Boundaries.md)

Framework record: v3.5 tag | C29 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.5](../docs/CONTROLS-V3.5.md#cp-5) | [Catalog](catalog.json) | [Related notes](README.md#tools-and-platforms)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C29 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Preserve transaction intent, merchant conflicts, cumulative limits and settlement truth. Add a distinct finance profile only for verified institutional duties beyond APAY. Quorum should depend on consequence and applicable policy.

The primary owner is **CP.5 Platform-Specific Agent Security Profiles**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-APR-01 Symbolic Guardrails for Domain-Specific Agents

**Reported facts in the supplied review** A review of 80 agent-security and safety benchmarks found that 85% did not state verifiable requirements. The authors found 74% of evaluated domain requirements could be enforced symbolically, with most requiring simple checks. Released artifacts support reproduction.

**Source-assigned evidence** **E3.** Broad benchmark review, enforceability analysis, empirical evaluation, and public artifacts.

**Limits** Symbolic rules work only where requirements can be represented precisely. They do not solve ambiguous intent, incomplete policy, or unknown future actions.

[Source reference 1](https://arxiv.org/abs/2604.15579)

## Requirements and implementation consequences

- **CP.5.R09** For commerce, bind buyer, merchant, amount, terms, destination, recurring commitments and settlement authority.
- **CP.5.R10** Disclose configured incentives and verify settlement and refund outcomes through independent evidence.

## Adversarial validation and contrary evidence

Agent commerce, conflicts and obligations. Compare purchase, recurring commitment, refund and settlement cases.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

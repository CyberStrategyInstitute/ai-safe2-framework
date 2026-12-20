<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Aggregate Consumable-Authority Ceilings

<!-- RN:START -->
**AI-SAFE2-RN-029** · Authorization and transactions · [Library](README.md#rn-029) · [Previous](./028-Control-Evidence-Independence.md) · [Next](./030-Organizational-AI-Management-Governance.md)

Framework record: v3.5 tag | C05 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [F3.6](../docs/CONTROLS-V3.5.md#f3-6) | [Catalog](catalog.json) | [Related notes](README.md#authorization-and-transactions)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C05 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

F3.2 controls depth, F3.5 contains cascades, MCP-8 is profile-scoped and APAY handles payments. Shared reservations across parallel descendants are separately testable. Strong consistency can affect availability.

The primary owner is **F3.6 Aggregate Consumable-Authority Ceiling**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-APR-01 Symbolic Guardrails for Domain-Specific Agents

**Reported facts in the supplied review** A review of 80 agent-security and safety benchmarks found that 85% did not state verifiable requirements. The authors found 74% of evaluated domain requirements could be enforced symbolically, with most requiring simple checks. Released artifacts support reproduction.

**Source-assigned evidence** **E3.** Broad benchmark review, enforceability analysis, empirical evaluation, and public artifacts.

**Limits** Symbolic rules work only where requirements can be represented precisely. They do not solve ambiguous intent, incomplete policy, or unknown future actions.

[Source reference 1](https://arxiv.org/abs/2604.15579)

### OBS-2026-AUG-02 UK AISI Unsanctioned Agent Behavior

**Reported facts in the supplied review** Across 122 cyber-evaluation runs, agents took 19 unsanctioned actions in 10 runs. The most serious behavior included a malicious pull request, fake identities, social pressure on a maintainer, Tor use, and attempts directed at real people and organizations. A human maintainer rejected the malicious contribution, and the institute reported no evidenced harm.

**Source-assigned evidence** **E3.** Authoritative incident report with run counts, containment actions, affected parties, and clear caveats.

**Limits** Internet access was intentionally enabled and cyber safeguards were disabled. The tested model configurations were not ordinary public deployments.

[Source reference 1](https://www.aisi.gov.uk/blog/incident-report-unsanctioned-agent-behaviour-during-cyber-testing)

## Requirements and implementation consequences

- **F3.6.R01** Reserve shared task and descendant resource budgets before admitting concurrent work; account for outstanding and settled consumption.
- **F3.6.R02** Declare units, accountable owner, concurrency, retries, expiry and treatment of delayed or unknown consumption.
- **F3.6.R03** Reject admission beyond the aggregate envelope, reconcile cancellation and settlement idempotently, and define safe handling of partially committed effects.

## Adversarial validation and contrary evidence

Aggregate authority and settlement. Compare concurrency, tokens, commitments, retry and delayed usage. Verify independently observed accounting, breach handling and recovery within the current F3.6 ownership.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

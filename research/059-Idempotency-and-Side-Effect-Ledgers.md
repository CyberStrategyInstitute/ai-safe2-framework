<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Idempotency and Side-Effect Ledgers

<!-- RN:START -->
**AI-SAFE2-RN-059** · Authorization and transactions · [Library](README.md#rn-059) · [Previous](./058-Environment-Bound-Authority.md) · [Next](./060-Verified-Outcome-Contracts.md)

Framework record: v3.5 tag | C35 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [A2.7](../docs/CONTROLS-V3.5.md#a2-7) | [Catalog](catalog.json) | [Related notes](README.md#authorization-and-transactions)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 04 Holds, Idempotency and Side-Effect Ledger; Wave 02 ASG-13 and transactions

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

C18 compressed ledger semantics into general transaction safety. Reservation, commitment and unknown outcomes warrant an explicit reusable requirement. P2 records evidence; the P3 mechanism prevents duplicate effects. Central state adds collision and availability risks.

The primary owner is **A2.7 Idempotency and Side-Effect Ledger**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-MAY-04 Grackle Cross-Task Authorization Bypass

**Reported facts in the supplied review** Several MCP tools omitted ancestry and workspace checks. The MCP server used a full server API key for backend calls, while the backend performed no caller-specific authorization. Scoped agents could perform cross-task and cross-session mutations.

**Source-assigned evidence** **E2.** Reviewed advisory with a traced authorization failure across components.

**Limits** No patched version was listed at publication, and real-world exploitation was not established.

[Source reference 1](https://github.com/advisories/GHSA-f9ff-5x35-7gfw)

## Requirements and implementation consequences

- **A2.7.R03** Bind each idempotency key to task, operation, destination and canonical action parameters.
- **A2.7.R04** Reserve and commit the operation atomically where supported; reject key reuse for a different action.
- **A2.7.R05** Reconcile ambiguous results against destination state before retrying an irreversible effect.
- **A2.7.R06** Define retention, collision handling, timeout, partial completion and compensation semantics.
- **A2.7.R07** Return the recorded result for a completed identical request without executing it again.

## Adversarial validation and contrary evidence

Exercise concurrent duplicate requests, key collision, timeout after commit and ledger outage. Document external services where exact duplicate suppression cannot be established.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

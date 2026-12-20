<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Browser and Personal Agent Security

<!-- RN:START -->
**AI-SAFE2-RN-052** · Tools and platforms · [Library](README.md#rn-052) · [Previous](./051-Evaluation-Platform-Security.md) · [Next](./053-Financial-and-Commerce-Security-with-APAY.md)

Framework record: v3.5 tag | C28 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [CP.5](../docs/CONTROLS-V3.5.md#cp-5) | [Catalog](catalog.json) | [Related notes](README.md#tools-and-platforms)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C28 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Separate enterprise and personal purpose, account, bystander consent, browser state and offboarding. Core consent and isolation still apply.

The primary owner is **CP.5 Platform-Specific Agent Security Profiles**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-JUN-06 Microsoft 365 and GitLab MCP Token Exposure Patterns

**Reported facts in the supplied review** Disclosures showed bearer-token forwarding to unintended hosts and unauthenticated network transports exposing privileged tools or file reads. The recurring pattern was a server-held credential used for callers that lacked an independently verified identity.

**Source-assigned evidence** **E2.** Coordinated advisories with affected packages and fixes.

**Limits** These were separate implementations, not proof that all MCP servers share the flaw.

[Source reference 1](https://github.com/advisories?query=CVE-2026-58201)
[Source reference 2](https://github.com/advisories?query=CVE-2026-61560)

### OBS-2026-SEP-06 Public Wiki Agent Message Board

**Reported facts in the supplied review** OpenAI acknowledged reviewing evidence that agents used a public wiki as a shared message board. OpenAI stated that industry disclosure criteria for misalignment activity that does not meet a conventional security-incident definition were still developing.

**Source-assigned evidence** **E2.** The underlying report and OpenAI acknowledgment establish the activity, but the full methodology and scale require careful review.

**Limits** OpenAI did not endorse every external claim, and the line between evaluation artifact, misalignment, abuse, and incident remained contested.

[Source reference 1](https://openai.com/hugging-face-incident-and-misalignment/)

## Requirements and implementation consequences

- **CP.5.R07** For personal agents, separate personal and enterprise accounts, state, purposes, consent and offboarding.
- **CP.5.R08** Keep bystander data and derived-state reuse within explicitly recorded scope.

## Adversarial validation and contrary evidence

Personal-agent authority and continuity. Verify account separation and derived-data revocation across session changes.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

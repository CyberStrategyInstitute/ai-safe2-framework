<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Multimodal Inputs and Generated Outputs

<!-- RN:START -->
**AI-SAFE2-RN-039** · Evaluation and model integrity · [Library](README.md#rn-039) · [Previous](./038-Authorization-Across-Composed-Actions.md) · [Next](./040-Monitor-and-Evaluator-Independence.md)

Framework record: v3.5 tag | C15 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [S1.4](../docs/CONTROLS-V3.5.md#s1-4) | [Catalog](catalog.json) | [Related notes](README.md#evaluation-and-model-integrity)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Evidence waves 01-06; C15 disposition in docs/FRAMEWORK-EVIDENCE-EXPANSION.md and docs/FRAMEWORK-UPDATE-ISSUES.md

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

The existing ingestion and destination boundaries apply. Add modality-specific handling and destination validation. A profile is useful only where the deployment requires different rules.

The primary owner is **S1.4 Adversarial Input Fuzzing Pipeline**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-SEP-01 MMPIBench Multimodal Prompt Injection

**Reported facts in the supplied review** MMPIBench tested six visual carriers across six frameworks, five models, four attacker objectives, and 720 runs. Roughly 12.8% of attacks were attempted and about 1% completed. Audio exposure was narrower but much less defended, with attacks completing in 49% of evaluated cells and 75% for one model.

**Source-assigned evidence** **E3.** Reproducible benchmark, multiple modalities, frameworks, models, and execution-stage measurements.

**Limits** Audio coverage was sparse. Results depended heavily on model and framework support.

[Source reference 1](https://arxiv.org/abs/2609.09404)

### OBS-2026-SEP-04 DynamoDB MCP Code Injection

**Reported facts in the supplied review** Crafted table, index, or attribute names in a data-model file could inject code into generated CDK and execute on the deployment host. Versions 2.0.10 through 2.1.5 were affected; 2.1.6 fixed the issue.

**Source-assigned evidence** **E2.** Authoritative coordinated disclosure with affected and fixed versions.

**Limits** The generated application still had to be deployed. No in-the-wild exploitation was reported.

[Source reference 1](https://aws.amazon.com/security/security-bulletins/2026-097-aws/)

## Requirements and implementation consequences

- **S1.4.R01** Cover every enabled modality, including OCR, images, metadata, audio, markup and encoded content.
- **S1.4.R02** Validate generated commands, SQL, URLs, paths and tool arguments against the destination boundary before execution.

## Adversarial validation and contrary evidence

Multimodal ingestion and generated-output consumption. Record supported formats and verify safe handling of each enabled path.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

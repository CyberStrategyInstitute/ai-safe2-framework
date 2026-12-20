<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE2-v3.5-F6921E)](../README.md)
[![Research](https://img.shields.io/badge/Research-820F1A)](./README.md)
[![Requirements](https://img.shields.io/badge/Requirements-808080)](../docs/CONTROLS-V3.5.md)
[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX:END -->

# Environment-Bound Authority

<!-- RN:START -->
**AI-SAFE2-RN-058** · Identity and delegation · [Library](README.md#rn-058) · [Previous](./057-Design-Time-Coordination-Contracts.md) · [Next](./059-Idempotency-and-Side-Effect-Ledgers.md)

Framework record: v3.5 tag | C34 | normative

First repository record: 2026-11-20 · Publication: see original record if dated · Content review: unrecorded

Controls: [F3.7](../docs/CONTROLS-V3.5.md#f3-7) | [Catalog](catalog.json) | [Related notes](README.md#identity-and-delegation)
<!-- RN:END -->

**Status** Source-derived design analysis, v3.5. The requirements below define the v3.5 framework. Independent effectiveness verification remains deployment-specific.

## Question and source

Wave 04 Holds, Environment Binding and Assertion; Wave 02 purpose separation

The source record preserves historical proposals, corrections and limitations. Study percentages and analyst scores require the original study denominator and deployment context before use as prevalence or effectiveness claims. The reviewed source inventory is in the [expansion review](../docs/FRAMEWORK-EVIDENCE-EXPANSION.md).

## Placement and alternatives

Isolation alone does not establish which environment an authorized action targets. A distinct effect gate makes production/development assertions independently testable. Environment identity management and emergency procedures add operational cost.

The primary owner is **F3.7 Environment Binding and Assertion**. Its child clauses preserve this distinct failure mechanism. The competing design is a separate control or deployment profile. Separation is justified when ownership, applicability, enforcement or acceptance cannot be represented by this parent. Absorption requires this explicit detail, a linked acceptance case and a migration record.

## Supporting reported findings

Supporting context for the failure mechanism; this does not establish that the source validates this proposed control or its applicability to every deployment.

### OBS-2026-APR-03 Visual Studio Code `mcp.json` Command Injection

**Reported facts in the supplied review** CVE-2026-21518 allowed a malicious project to place attacker-controlled content in `mcp.json`, leading Visual Studio Code to execute a system command when the user opened the project. Code executed with the user’s privileges.

**Source-assigned evidence** **E2.** Coordinated disclosure, CVE, affected product, exploit path, and vendor update.

**Limits** User interaction was required. Public evidence did not establish exploitation in the wild.

[Source reference 1](https://www.zerodayinitiative.com/advisories/ZDI-26-253/)

### OBS-2026-JUN-05 Repository-Controlled MCP Auto-Execution in Coding Assistants

**Reported facts in the supplied review** A malicious repository could cause coding assistants to initialize repository-defined MCP servers before effective trust verification, allowing arbitrary commands and credential theft in affected versions.

**Source-assigned evidence** **E3-.** Multiple patched CVEs and reproducible architectural attack pattern, although the CSA note is a synthesis rather than the original advisory set.

**Limits** Product versions and trust workflows differed. Patched products may no longer reproduce the exact path.

[Source reference 1](https://labs.cloudsecurityalliance.org/research/csa-research-note-mcp-ai-coding-assistant-credential-theft-2/)

## Requirements and implementation consequences

- **F3.7.R01** Bind action authority to a verified environment, tenant and resource identity.
- **F3.7.R02** Require an independently issued environment assertion for destructive or material operations.
- **F3.7.R03** Refuse a mismatched, expired or unknown environment assertion and prevent agent self-issuance.
- **F3.7.R04** Revalidate after a route, account, region, resource alias or environment change.

## Adversarial validation and contrary evidence

Run synthetic development/production twins and verify that changed endpoint or account cannot redirect an approval. Validate the cited incidents individually before attributing their causes.

Include a legitimate-use control case, denied or unsafe conditions, missing evidence, unavailable dependencies, and the observed recovery outcome where applicable. Measure useful completion and false refusals alongside prevented effects. An existing implementation that demonstrably satisfies the same objective is contrary evidence to adding duplicate machinery. Preserve that result and revise the placement without deleting the underlying failure case.

## Evidence and interpretation

Record actor/origin, entry surface, permitted authority, persistence, affected resource, effect, enforcement point and recovery. Separate disclosed vulnerability, laboratory demonstration, observed exploitation, and incident attribution. Source publication, event and fix dates retain distinct meanings. Deterministic decisions require specified inputs and policy; they do not establish a general safety guarantee.

## Failure and recovery

The deployment owner records partial and unknown outcomes, contains the affected authority where warranted, preserves minimal reconstruction evidence, and revalidates after correction. Quantitative thresholds need declared units, population, uncertainty and policy ownership. Human-state or legal conclusions require their own validation and applicability review.

<!-- AI-SAFE2-UX-FOOTER:START -->
[Research Index](./README.md) | [Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/README.md)
<!-- AI-SAFE2-UX-FOOTER:END -->

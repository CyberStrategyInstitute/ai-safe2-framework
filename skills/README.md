# AI SAFE² Skills Ecosystem

<!-- ENTRY-ROUTES:START -->
**On this page:** [Adopt](#use-skills-and-provider-guidance-with-v35) · [Start](#quick-start-by-use-case) · [Next](#-navigation)
<!-- ENTRY-ROUTES:END -->

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../README.md)
[Framework home](../README.md) | [Topic map](../docs/README.md) | [Mapping validation](../docs/ROSETTA-STONE-V35.md) | [Component status](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

[![Area: Skills](https://img.shields.io/badge/Area-Skills-6842A6?style=flat-square)](README.md)
### Model-Facing Framework Guidance and Live MCP Control Access

[![AI SAFE²](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../README.md)
[![Surface](https://img.shields.io/badge/Surface-Skills-820F1A?style=flat-square)](./README.md)
[![Core](https://img.shields.io/badge/Core-173_controls-808080?style=flat-square)](./mcp/data/ai-safe2-controls-v3.5.json)

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

---

> **The canonical skill moved** (2026-10). It now lives at
> [`ai-safe2-secure-build-copilot/SKILL.md`](./ai-safe2-secure-build-copilot/SKILL.md).
> `skills/` is no longer a skill package. A skill is the whole folder around its
> `SKILL.md`, and this folder also holds the MCP server's code and its
> prompt-injection test corpus, so installing `skills/` as a skill would hand that
> corpus to the model. The skill trust gate correctly rejected it.

---

<!-- V35-ADOPTION:START -->
## Use Skills and Provider Guidance with v3.5

**Source status: guidance.** Current source guidance must load v3.5 clauses, cite exact IDs and preserve unverified evidence states.

**Next:** Reinstall or refresh copied skill packages. Run skill trust checks and evaluate tool-call behavior; reading guidance does not enforce the runtime boundary.

[Review the adoption requirements](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Current control contracts](../docs/CONTROLS-V3.5.md) | [Research rationale](../research/README.md) | [Source and published versions](../docs/COMPONENT-VERSIONS.md)
<!-- V35-ADOPTION:END -->

## Technology Review and Evidence Boundaries

Use the [Technology Contribution Profile](../AISM/TECHNOLOGY-CONTRIBUTION-PROFILE.md)
and [Technology Card](../AISM/templates/TECHNOLOGY-CARD.md) for tool/skill reviews.
Distinguish inspecting an artifact from enforcing an action and testing its effects.
The [validation guide](../AISM/TECHNOLOGY-VALIDATION.md) covers poisoned skills,
forged process evidence, and probabilistic authorization. Skill trust verdicts
and screening scores are not organizational AISM levels or assurance ratings.

## License Scope

The MCP server implementation and executable helpers use the applicable code
license, currently MIT unless explicitly designated otherwise. Framework
methodology, taxonomy content, and framework-based SKILL.md guidance retain
the CC BY-SA 4.0 documentation designation. Preserve notices for third-party
skills and dependencies. See [Licensing by component](../docs/LICENSING.md).

## What This Folder Does

The `skills/` surface packages AI SAFE² guidance for AI assistants and provides the Python MCP server used for live control lookup and governance workflows.

The current v3.5 data model separates the stable core taxonomy from the protocol profile overlay:

```text
skills/mcp/data/ai-safe2-controls-v3.5.json  173-control core taxonomy
skills/mcp/data/mcp-profile-v3.5.json       CP.5.MCP profile, MCP-1 through MCP-19
```

The v3.0 filename on the core taxonomy is intentional historical provenance. AI SAFE² v3.5 did not add new core controls; it updated the MCP profile and enforcement model.

---

## Repository Map

```text
skills/
├── README.md
├── ai-safe2-secure-build-copilot/  Canonical framework skill (installable package)
│   ├── SKILL.md
│   └── SKILL-CARD.md
├── skill-spec.md                    Model-neutral behavior specification
├── evals.md                         Regression/evaluation expectations
├── chatgpt/gpt-instructions.md      ChatGPT-facing instructions
├── gemini/gem-instructions.md       Gemini-facing instructions
├── perplexity/system-instructions.md
└── mcp/
    ├── README.md                    MCP server setup and architecture
    ├── src/mcp_server/              Server implementation
    ├── data/
    │   ├── ai-safe2-controls-v3.5.json
    │   └── mcp-profile-v3.5.json
    └── tests/
```

---

## Quick Start by Use Case

### AI Project or Knowledge Context

Use [`ai-safe2-secure-build-copilot/SKILL.md`](./ai-safe2-secure-build-copilot/SKILL.md) as the primary framework context and follow the target product's supported method for project or system instructions.

### Live Control Lookup and MCP Workflows

Use the [AI SAFE² MCP Server](./mcp/README.md). It exposes core-control lookup plus the separate v3.1 MCP profile.

### ChatGPT-Facing Instructions

Use [`chatgpt/gpt-instructions.md`](./chatgpt/gpt-instructions.md) and provide the core taxonomy/profile artifacts required for the use case.

### Gemini-Facing Instructions

Use [`gemini/gem-instructions.md`](./gemini/gem-instructions.md) together with the relevant framework data artifacts.

---

## MCP Server Capabilities

| Capability | Purpose |
|---|---|
| `lookup_control` | Search the 173 core controls and v3.1 MCP profile controls by ID or text |
| `risk_score` | Apply the AI SAFE² combined risk model |
| `compliance_map` | Reuse control evidence across mapped frameworks |
| `code_review` | Review implementation patterns against applicable controls |
| `agent_classify` | Estimate ACT tier and surface governance requirements |
| governance resources | Retrieve policy, schema, and workflow guidance |

See [skills/mcp/README.md](./mcp/README.md) for current transport, authentication, compatibility, and MCP-19 limitations.

---

## Framework and Component Version Model

| Item | v3.1 state |
|---|---|
| Core framework controls | **173** |
| Core Cross-Pillar controls | **CP.1 through CP.15** |
| MCP profile controls | **MCP-1 through MCP-19** |
| Current MCP binding | **2026-07-28** |
| Legacy MCP binding | **2025-11-25, migration compatibility** |
| Canonical skill | **skills/ai-safe2-secure-build-copilot/SKILL.md** |
| NEXUS role | **CSI reference implementation, not mandatory dependency** |

UAS is a 27-requirement regulatory profile extension, not CP.11, and does not add new controls to the 173-control core.

---

## Conformance Boundary

Skills and MCP tools help users interpret and operationalize AI SAFE². They do not create conformance merely by being installed.

A conformant implementation must satisfy the applicable control outcomes and produce the required evidence. For MCP, this includes the v3.1 profile requirements relevant to the deployment, including authorization/resource binding when MCP-19 applies.

---

## 🔗 Navigation

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [MCP Server](./mcp/README.md) | [Scanner](../scanner/README.md) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

---

*AI SAFE² v3.5 · [Cyber Strategy Institute](https://cyberstrategyinstitute.com/ai-safe2/)*

## Weekly Research Intake

[AI SAFE² Weekly Insights](codex/ai-safe2-weekly-insights/SKILL.md) · [Trust card](codex/ai-safe2-weekly-insights/SKILL-CARD.md) · [Research library](../research/README.md)

Use a dated brief to review sources and record decisions. Promote accepted topics through the research register.

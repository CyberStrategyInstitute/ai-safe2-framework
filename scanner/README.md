# AI SAFE² Scanner

<!-- ENTRY-ROUTES:START -->
**On this page:** [Adopt](#use-scanner-and-mcp-toolkit-with-v35) · [Start](#quick-start) · [Next](#navigation)
<!-- ENTRY-ROUTES:END -->

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../README.md)
[Framework home](../README.md) | [Topic map](../docs/README.md) | [Mapping validation](../docs/ROSETTA-STONE-V35.md) | [Component status](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

### Pre-Commit and CI Analysis for Agentic AI Codebases

[![AI SAFE²](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../README.md)
[![Surface](https://img.shields.io/badge/Surface-Scanner-820F1A?style=flat-square)](./README.md)
[![Rules](https://img.shields.io/badge/Rules-64-808080?style=flat-square)](./rules/)

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

**Previous:** [← NEXUS](../NEXUS/) | **Next:** [Gateway / Runtime Enforcement →](../gateway/)

---

<!-- V35-ADOPTION:START -->
![Follow a claim to its evidence](../assets/evidence-linkages-v35.svg)

A recorded mapping is a reviewable relationship. It does not establish compliance.

## Use Scanner and MCP Toolkit with v3.5

**Source status: implemented-bounded.** The current catalog is available; static detection coverage remains the implemented rule set.

**Next:** Map each rule to its actual clause and test. Report unassessed runtime requirements instead of treating absent static findings as a v3.5 pass.

[Review the adoption requirements](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Current control contracts](../docs/CONTROLS-V3.5.md) | [Research rationale](../research/README.md) | [Source and published versions](../docs/COMPONENT-VERSIONS.md)
<!-- V35-ADOPTION:END -->

## Static Findings and Evidence Assurance

A static scan score is not organizational maturity or a technology contribution
score. Pattern matches and source availability do not prove runtime enforcement.
The [Technology Contribution Profile](../AISM/TECHNOLOGY-CONTRIBUTION-PROFILE.md)
records static evidence as `evidences` or `addresses` where justified, with
[assurance](../AISM/EVIDENCE-ASSURANCE.md) assigned to the specific claim.
Independent validation requires an identified evaluator and material results;
a clean scan or translated report supplies neither automatically.

## Role in the v3.5 Stack

| Surface | Tool | When |
|---|---|---|
| **Design-time** | Skills + AI SAFE² MCP Server | While designing and building |
| **Pre-commit / CI** | **Scanner, you are here** | Before code reaches production |
| **Runtime** | Gateway / enforcement components | During execution |

The scanner evaluates code and configuration against AI SAFE² patterns. It is a static-analysis aid, not proof of full control conformance.

---

## Current Catalog and Retained Rule Model

AI SAFE² v3.5 loads the **173-control core framework taxonomy** and adds a machine-readable **CP.5.MCP profile with MCP-1 through MCP-19**.

The scanner currently exposes **69 detection rules**:

- 53 pillar, cross-pillar, and model-output execution-sink rules;
- 16 grouped CP.5.MCP rules, including active MCP-15 header/body and MCP-17 round-trip integrity checks, and two MCP-9 attack-pattern checks, each tested on a published flaw's vulnerable and fixed shape: raw error text returned to the model (mcp-server-git GHSA-wmqp-mjqx-wrvr) and an MCP App that re-takes keyboard focus while capturing keys (MCP Inspector GHSA-xxr8-v7rm-cqp9).

Profile rules are grouped because several MCP controls require runtime evidence and cannot be proven by a one-pattern-per-control static check. The v3.1 release preserves existing detections rather than deleting rules merely to satisfy an outdated expected count.

Static checks do not yet establish MCP-13 or MCP-14 enforcement. Keyword
presence is not accepted as proof of revocation propagation or extension
authorization. Use deployment evidence and adversarial tests for those controls.

### Retained Protocol Rules

- `server/discover` is optional under MCP `2026-07-28`; the scanner does **not** require it.
- Legacy `Mcp-Session-Id` must not be treated as identity or the authorization boundary.
- MCP-19 intended-resource/audience and SSRF findings are **advisory (`INFO`)** until deployment-specific authorization behavior can be proven.
- Profile findings do not increase the 173 core framework count.

---

## What the Scanner Detects

| Category | Representative controls |
|---|---|
| Secrets and NHI | P1, CP.4, MCP-9 |
| Injection and untrusted content | P1, S1.6, MCP-2 |
| Memory and persistence governance | S1.5, A2.6, MCP-12/MCP-16 |
| Unsafe execution | P1.T2.1, MCP-1 |
| Server and binary provenance | P1.T1.9, MCP-3/MCP-4 |
| Audit gaps | A2.5, P4.T8.3, MCP-5 |
| Tool input validation | P1.T1.1, MCP-6 |
| Trust establishment | CP.4, MCP-7 |
| Economic ceilings | F3.2, MCP-8 |
| Delegation lineage | CP.9, MCP-10 |
| Catalog/schema drift | A2.6, MCP-11/MCP-18 |
| Protocol assertion/replay integrity | MCP-15/MCP-17 |
| Authorization-chain integrity | MCP-19, advisory |
| Missing HEAR / CRT | CP.10, CP.8 |
| Agent spawning | CP.9 |

---

## Quick Start

```bash
pip install -r scanner/requirements.txt

# Scan current directory
python -m scanner.cli scan .

# Scan with a tier threshold
python -m scanner.cli scan ./my-agent --tier Tier2

# JSON and SARIF report
python -m scanner.cli scan . --report both --output report.json

# Fail CI when score is below threshold
python -m scanner.cli scan . --fail-under 80
```

---

## Output

**Score:** static-analysis score derived from finding severity.

**ACT estimate:** inferred autonomy signals used to surface governance gaps such as HEAR, CRT, and replication governance.

**Governance gaps:** structural indications that required ownership, logging, fail-safe, delegation, or protocol controls may be absent.

**Framework mappings:** findings are enriched from the core control taxonomy when data is available. MCP profile metadata is maintained separately from the 173 core controls.

Static findings are evidence inputs. They are not a substitute for runtime conformance testing.

---

## MCP Profile Rules

The v3.1 MCP rules live at:

[`scanner/rules/mcp_profile.py`](./rules/mcp_profile.py)

The machine-readable profile they correspond to is:

[`skills/mcp/data/mcp-profile-v3.1.json`](../skills/mcp/data/mcp-profile-v3.1.json)

The canonical normative specification is:

[CP.5.MCP v3.1](../00-cross-pillar/cp5_mcp_server_security.md)

Regression tests enforce:

- 64 total scanner rules;
- 12 MCP profile rules;
- MCP-19 remains advisory;
- no `server/discover` presence rule;
- coverage reaches the new MCP-16/MCP-18/MCP-19 range.

---

## CI/CD Integration

```yaml
name: AI SAFE2 Security Scan
on: [push, pull_request]

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - run: pip install -r scanner/requirements.txt
      - name: AI SAFE2 v3.5 scan
        run: |
          python -m scanner.cli scan . \
            --tier Tier2 \
            --report both \
            --output ai-safe2-report.json \
            --fail-under 70
```

---

## Data Integration

The current data model separates:

```text
safe2/data/ai-safe2-controls-v3.5.json      current 173-control framework taxonomy
skills/mcp/data/mcp-profile-v3.1.json       CP.5.MCP profile overlay
```

The framework catalog and regulatory or technology profiles remain separate data contracts.

---

## File Structure

```text
scanner/
├── README.md
├── cli.py
├── scanner.py
├── report.py
├── tests/
│   └── test_v31_mcp_profile.py
└── rules/
    ├── __init__.py
    ├── base.py
    ├── p1_sanitize.py
    ├── p2_audit.py
    ├── p3_failsafe.py
    ├── p4_monitor.py
    ├── p5_evolve.py
    ├── cross_pillar.py
    └── mcp_profile.py
```

---

## Navigation

| Previous | Current | Next |
| :--- | :--- | :--- |
| [NEXUS](../NEXUS/) | **Scanner** | [Gateway](../gateway/) |

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [MCP Profile](../00-cross-pillar/cp5_mcp_server_security.md) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

---

*AI SAFE² v3.5 · [Cyber Strategy Institute](https://cyberstrategyinstitute.com/ai-safe2/)*

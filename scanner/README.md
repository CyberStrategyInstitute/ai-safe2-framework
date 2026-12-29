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

The scanner currently exposes **74 detection rules**:

- 53 pillar, cross-pillar, and model-output execution-sink rules;
- 21 CP.5.MCP rules: 7 construct checks and 14 advisory keyword heuristics.

A **construct check** observes a vulnerable construct in source, mostly through the Python AST, and has a test that runs it on a vulnerable shape (must fire) and the fixed shape of the same server (must stay quiet). An **advisory** rule only notices that a keyword is present or missing. Advisory findings are reported with `advisory: true` (SARIF level `note`) but carry no score penalty and do not appear in `controls_failed`; `meta.advisory_controls` lists them. A missing advisory hit is never evidence of conformance, and no finding, advisory or not, establishes conformance.

| Control | Construct check (scored) | Advisory heuristic (not scored) | What source cannot prove |
| --- | --- | --- | --- |
| MCP-1 | Python: non-literal value reaches `shell=True`, `os.system`, `os.popen`, `create_subprocess_shell`, `eval` or `exec` | JS/TS shell, exec and eval patterns | Option injection through an argument list (MCP-R13 attack test) |
| MCP-2 | - | Tool results without a sanitizer keyword | Content inspection behaviour |
| MCP-3 | Python: tool declares `readOnlyHint=True` or `destructiveHint=False` but deletes, writes, launches a process or sends a mutating request | - | Per-principal tool filtering (runtime grants) |
| MCP-4 | - | Server launch without an integrity keyword | Binary verification; run `safe2 dependencies audit` for MCP-R17 |
| MCP-5 to MCP-8, MCP-10 | - | Missing audit, validation, trust or ceiling keywords | Runtime enforcement |
| MCP-9 | Raw exception or subprocess text returned to the caller (GHSA-wmqp-mjqx-wrvr); MCP App focus re-take with key capture (GHSA-xxr8-v7rm-cqp9) | Secret words near `mcp` or `tool` | Secrets in runtime logs and outputs |
| MCP-11 | Python: a tool call registers or removes tools, emits `tools/list_changed` or rewrites a tool description | - | Client digest comparison and re-approval |
| MCP-12 | Python: a tool indexes a module-level dict with a key that carries no principal | - | State in external stores |
| MCP-13 | Python: `AccessToken` without `expires_at`, `jwt.decode` with `verify_exp` off, `session_idle_timeout=None` | - | Revocation reach to caches, descendants and queued work |
| MCP-14 | - | - | Grant binding of extensions is decided at negotiation time; no static check is claimed |
| MCP-15 to MCP-18 | - | Header/body, session-handle, replay and catalog keywords | Runtime request handling |
| MCP-19 | - | Authorization surface without audience and SSRF keywords (`INFO`) | Audience and issuer validation: use the attack test and the SDK conformance battery |

`meta.mcp_profile_static_coverage` in every scan result repeats this split (`checked`, `advisory_only`, `no_rule`) with the static limits. For the five mcp 1.30.0 SDK advisories, behavioural evidence comes from `tests/sdk_conformance`, not from the scanner; see [MCP dependency advisory evidence](../safe2/docs/MCP-DEPENDENCY-AUDIT.md).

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
| Server and binary provenance | P1.T1.9, MCP-4 |
| Tool effect declarations | MCP-3 |
| Credential and session expiry | MCP-13 |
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

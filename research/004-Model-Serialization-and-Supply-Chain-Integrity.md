<!-- AI-SAFE2-UX:START -->
[![AI SAFE² v3.5](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../README.md)
[![Surface: Research](https://img.shields.io/badge/Surface-Research-820F1A?style=flat-square)](./README.md)
[![Context: v3.5 Current](https://img.shields.io/badge/Context-v3.5_Current-808080?style=flat-square)](../docs/REPOSITORY-UX-STANDARD.md)

[Framework Home](../README.md) | [Research Index](./README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

> **Current framework context:** AI SAFE² v3.5. This research note preserves its original publication date, evidence, and historical framework references. Use current v3.5 normative control and profile documents for implementation or conformance decisions.
<!-- AI-SAFE2-UX:END -->

# Research Note: Model Serialization & Supply Chain Integrity

<!-- RN:START -->
**AI-SAFE2-RN-004** · Evaluation and model integrity · [Library](README.md#rn-004) · [Previous](./003-Swarm-Consensus-and-Cascading-Failure.md) · [Next](./005-Indirect-Prompt-Injection-via-Memory-MINJA.md)

Framework record: v3.0 tag | Original report | Historical analysis

First repository record: 2026-01-05 · Publication: see original record if dated · Content review: unrecorded

Controls: [P1.T1.2](../docs/CONTROLS-V3.5.md#p1-t1-2) | [Catalog](catalog.json) | [Related notes](README.md#evaluation-and-model-integrity)
<!-- RN:END -->
**ID:** RN-2025-004 | **Related Control:** [P1.T1.2_ADV], [P2.T2.3_ADV] | **Status:** Verified

## 🚨 The Threat Vector
**Model Pickle Attacks:** Deserialization vulnerabilities in standard model formats (Pickle, PyTorch) allow attackers to execute arbitrary code (RCE) simply by loading a model file.
*   **Attack:** An attacker uploads a backdoored model to HuggingFace. A developer downloads it. Upon `model.load()`, the server is compromised.
*   **Research Basis:** *OpenSSF Model Signing Specification*, *MITRE ATLAS T0031 (Supply Chain Compromise)*.

## 🛡️ The AI SAFE² Solution
We move from "Implicit Trust" (downloading from the internet) to "Cryptographic Verification."

### 1. OpenSSF Model Signing (OMS) [P1.T1.2_ADV]
Implementation of the **Sigstore** infrastructure. Before any model weights are loaded into GPU memory, the system verifies the cryptographic signature against the organization's trusted root.

### 2. Artifact Inventory [P2.T2.3_ADV]
A centralized ledger mapping every deployed model to its SHA-256 hash. Any deviation in hash value during runtime triggers an immediate lockdown (Pillar 3).

## 📚 References
*   [OpenSSF Model Signing SIG](https://openssf.org)
*   [Hugging Face Security: Safetensors](https://huggingface.co/docs/safetensors)

<!-- AI-SAFE2-UX-FOOTER:START -->
---

### Research navigation

[Previous research note](./003-Swarm-Consensus-and-Cascading-Failure.md) | [Research Index](./README.md) | [Next research note](./005-Indirect-Prompt-Injection-via-Memory-MINJA.md)

[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [NEXUS](../NEXUS/) | [Challenge Lab](../challenges/)

*AI SAFE² v3.5 | Cyber Strategy Institute*
<!-- AI-SAFE2-UX-FOOTER:END -->

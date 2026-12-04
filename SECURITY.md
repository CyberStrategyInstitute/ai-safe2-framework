# Security Policy

## Supported Versions

Framework, CLI and component versions are independent. The current framework is
AI SAFE² v3.5. The `ai-safe2` CLI source version is **1.1.1**; the latest
CLI release target is **1.1.1**. NEXUS source is **0.6.0**;
the published SDK is **0.5.0**. Source versions are not publication receipts.
The release workflow verifies uploads by installing them. 1.0.0 was a
GitHub-only release. Verify the version you run with `safe2 --version` and check
release status against the published release, not a branch. CLI 0.2.0 and later include the skill-gate hardening described in
[CSI-2026-001](docs/advisories/2026-09-09-skill-gate-executable-scope.md). See the
[advisory index](docs/advisories/README.md) for risks and remediation.

| Surface | Version | Security support |
| ------- | ------- | ---------------- |
| AI SAFE² Framework | 3.5.x | Current |
| `ai-safe2` CLI package | 1.1.x | Source version; guided onboarding requires a source install until published |
| `ai-safe2` CLI package | 1.0.x | Current published package |
| `ai-safe2` CLI package | 1.1.x | Upgrade to 1.1.1 after verified publication: 1.1.0 omitted `safe2.admission` and the `admission` extra from its public wheel |
| NEXUS reference implementation | 0.6.x | Current source version |
| NEXUS published SDK | 0.5.x | Current published package |
| Gateway | 3.0.x | Current component (north-south plane) |
| Older framework, CLI and component releases | Earlier | No routine fixes |

## Reporting a Vulnerability
Since this is a Governance Framework, a "vulnerability" is defined as:
1.  **Logical Flaw:** A control that, if implemented, introduces a security risk.
2.  **Code Flaw:** A bug in the `safe2` CLI, the AI SAFE² MCP server (`skills/mcp/`), NEXUS, the Gateway, or a published JSON schema or dataset.
3.  **Missing Critical Vector:** A widely exploited attack (e.g., DeepSeek Jailbreak) not covered by the current taxonomy.

### How to Report
Please **DO NOT** open a public GitHub Issue for critical code exploits (Zero-Days).
*   **Email:** `security@cyberstrategyinstitute.com`
*   **Subject:** `[SECURITY] - AI SAFE2 Vulnerability Report`

We will acknowledge your report within 48 hours.

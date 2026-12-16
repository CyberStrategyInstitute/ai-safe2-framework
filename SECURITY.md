# Security Policy

## Supported Versions

Framework, CLI and component versions are independent. The current framework is
AI SAFE² v3.5. The [component version map](docs/COMPONENT-VERSIONS.md) records
the current source versions and the latest verified PyPI packages. The release
workflows verify uploads by installing them. CLI 0.2.0 and later include the skill-gate hardening described in
[CSI-2026-001](docs/advisories/2026-09-09-skill-gate-executable-scope.md). See the
[advisory index](docs/advisories/README.md) for risks and remediation.

| Surface | Version | Security support |
| ------- | ------- | ---------------- |
| AI SAFE² Framework | 3.5.x | Current |
| `ai-safe2` CLI package | 1.2.x | Current source release line; use the guarded release record and exact-revision checks before publication |
| `ai-safe2` CLI package | 1.1.x | Latest verified public package: [1.1.1](https://pypi.org/project/ai-safe2/1.1.1/) with `safe2.admission` and the `admission` extra |
| NEXUS reference implementation | 0.6.x | Current source version |
| NEXUS published SDK | 0.6.x | Consult the [PyPI release history](https://pypi.org/project/nexus-a2a-sdk/#history) for available builds |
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

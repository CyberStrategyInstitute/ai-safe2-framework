# 🟠 AI SAFE² CLI 1.2.0: Find Vulnerable Dependencies and Enforce Honest Scan Coverage

**DEPENDENCY EVIDENCE • ENFORCED SCANNER POLICY • BROADER CI RECOGNITION • REVIEWABLE RELEASE RECEIPTS**

AI SAFE² CLI 1.2.0 helps people and agents answer a practical release question: **Did the project pass because the evidence supports it, or because the scanner missed, skipped, or misread something?**

This update was needed because external acceptance exposed defects that could weaken that answer. The previous CLI could miss current dependency advisories, accept scanner settings it did not fully apply, pass Tier 3 with HIGH findings, scan ignored build output, and misread legitimate security-test content. Version 1.2.0 fixes those defects and makes incomplete coverage visible.

<p>
  <a href="#why-this-matters">Why It Matters</a> ·
  <a href="#before-and-after">Before and After</a> ·
  <a href="#whats-new">What's New</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#understand-the-result">Results</a> ·
  <a href="#security-boundaries">Security</a> ·
  <a href="#release-assurance">Release Assurance</a> ·
  <a href="#findings-and-residual-risk">Findings</a> ·
  <a href="#validation">Validation</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/485">Release PR</a>
</p>

<p><strong>Explore the release:</strong>
  <a href="https://pypi.org/project/ai-safe2/1.2.0/">Install from PyPI</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/README.md">CLI Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/docs/MCP-DEPENDENCY-AUDIT.md">Dependency Audit Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49816258945">Publication Evidence</a>
</p>

---

<a id="why-this-matters"></a>
## 💡 Why should I care and use this now?

A source scanner can find dangerous patterns and still miss a dependency with a published vulnerability. A high score can also hide skipped files, unapplied settings, or incomplete provider evidence.

CLI 1.2.0 gives users and agents:

- Provider-backed Python and npm dependency evidence.
- Explicit incomplete states when the available evidence cannot support a clean result.
- Tier gates that enforce score, severity, governance gaps, and Agent Capability Tier requirements together.
- Coverage warnings when exclusions, ignored source, submodules, or weaker settings narrow a scan.
- Better precision for test fixtures, recovery-objective terms, card-number patterns, and adversarial-testing rules.
- CI recognition for GitHub Actions, GitLab CI, Azure Pipelines, Bitbucket Pipelines, and CircleCI.
- Exact-revision release evidence that separates automated checks, external review, AI SAFE² assessment, and human authority.

<a id="before-and-after"></a>
## 🔄 Before and After

<table width="100%">
  <thead><tr><th>Before CLI 1.2.0</th><th>With CLI 1.2.0</th></tr></thead>
  <tbody>
    <tr><td>Static version checks could miss a newly vulnerable dependency.</td><td><code>safe2 dependencies audit</code> runs or imports evidence from <code>pip-audit</code> and <code>npm audit</code>.</td></tr>
    <tr><td>A high score could pass Tier 3 while HIGH findings remained open.</td><td>Tier gates enforce score, severity, governance gaps, and Agent Capability Tier requirements.</td></tr>
    <tr><td>Scanner settings could be accepted without every documented option taking effect.</td><td>Supported settings are applied. Unsupported settings fail loudly.</td></tr>
    <tr><td>Exclusions and ignored files could narrow a scan without changing the apparent result.</td><td>Reduced source or policy coverage is reported and fails the gate unless explicitly acknowledged.</td></tr>
    <tr><td>Ignored build output could distort scores and create false findings.</td><td>The scanner evaluates Git-tracked files and non-ignored untracked files while excluding ignored build output.</td></tr>
    <tr><td>Security tests and framework language could trigger findings for naming the attacks they test.</td><td>Precision fixes preserve security-relevant test coverage while reducing known false positives.</td></tr>
    <tr><td>Adversarial-evaluation recognition centered on GitHub workflow paths.</td><td>GitHub Actions, GitLab CI, Azure Pipelines, Bitbucket Pipelines, and CircleCI workflow paths are recognized.</td></tr>
    <tr><td>The scanner could not reliably distinguish vulnerable <code>mcp 1.29.0</code> from fixed <code>mcp 1.30.0</code>.</td><td>Provider-backed regression tests distinguish the reviewed advisory evidence for those versions.</td></tr>
  </tbody>
</table>

<a id="whats-new"></a>
## 🧰 What’s new?

<table width="100%">
  <thead><tr><th>Capability</th><th>What it gives you</th><th>Documentation</th></tr></thead>
  <tbody>
    <tr><td><code>safe2 dependencies audit PATH</code></td><td>Provider-attributed dependency findings, coverage, mapped controls, and stable exit behavior.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/docs/MCP-DEPENDENCY-AUDIT.md">Dependency Audit Guide</a></td></tr>
    <tr><td><code>ai-safe2[audit]</code></td><td>A smaller installation path for the dependency-audit provider.</td><td><a href="https://pypi.org/project/ai-safe2/1.2.0/">PyPI Package</a></td></tr>
    <tr><td><code>safe2.dependency-audit.v1</code></td><td>A versioned JSON contract for agents, CI, and retained evidence.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/docs/MCP-DEPENDENCY-AUDIT.md#exit-and-evidence-contract">Output Contract</a></td></tr>
    <tr><td>Coverage-aware project gates</td><td>Built-in policy cannot be weakened silently by exclusions or relaxed settings.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/README.md">CLI Guide</a></td></tr>
    <tr><td>Broader CI recognition</td><td>Adversarial-evaluation checks recognize GitHub, GitLab, Azure, Bitbucket, and CircleCI workflow locations.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/scanner/rules/p5_evolve.py">Scanner Rule</a></td></tr>
    <tr><td>MCP-15 and MCP-17 activation</td><td>Previously dormant checks now run with fail-and-pass regression coverage.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/tree/safe2-cli-v1.2.0/tests/battery">MCP Test Battery</a></td></tr>
  </tbody>
</table>

Existing assessment, AISM, Challenge Lab, skill admission, evidence, and multi-agent workflows remain available.

<a id="quick-start"></a>
## 🚀 Quick start

### 1. Install or upgrade

```console
python -m pip install --upgrade "ai-safe2[all]==1.2.0"
safe2 --version
safe2 self-check --strict
```

Install only the dependency-audit capability:

```console
python -m pip install --upgrade "ai-safe2[audit]==1.2.0"
```

### 2. Audit project dependencies

```console
safe2 dependencies audit . --output dependency-audit.json
```

### 3. Run the enforced project gate

```console
safe2 gate project . --tier Tier3
```

> **Safety note:** The live Python audit accepts root-level, exactly pinned <code>requirements*.txt</code> files. It disables dependency resolution and package builds. Projects that only provide <code>pyproject.toml</code> should import provider JSON produced in a trusted build environment. npm lifecycle scripts are disabled.

<a id="understand-the-result"></a>
## 🚦 Understand the result

<table width="100%">
  <thead><tr><th>Exit</th><th>Result</th><th>Meaning</th></tr></thead>
  <tbody>
    <tr><td><code>0</code></td><td>🟢 Complete with no advisories reported</td><td>Applicable providers completed and returned no advisory findings for the assessed dependency evidence.</td></tr>
    <tr><td><code>1</code></td><td>🟠 Advisories found</td><td>One or more dependency advisories require triage.</td></tr>
    <tr><td><code>2</code></td><td>⚪ Incomplete</td><td>A provider was unavailable, output was invalid, or the available evidence did not establish complete coverage.</td></tr>
  </tbody>
</table>

A clear report does not prove that a package is safe, that an advisory is exploitable in the assessed system, or that an AI SAFE² control conforms.

<a id="security-boundaries"></a>
## 🛡️ Security and evidence boundaries

CLI 1.2.0 fails closed on invalid provider output, disables npm lifecycle scripts, and prevents the live Python path from resolving dependencies or executing target build backends.

Important limits:

- Root-level requirements files may omit transitive dependencies. A live requirements scan remains incomplete.
- Complete Python coverage requires a provider report for the resolved environment.
- <code>--allow-reduced-coverage</code> records an explicit exception. It does not restore missing evidence or erase a blocking finding.
- Static findings and dependency advisories support triage. They do not establish exploitability, certification, deployment authorization, or framework conformance.

<a id="release-assurance"></a>
## 🔎 Release assurance

<table width="100%">
  <thead><tr><th>Review layer</th><th>Result</th><th>Evidence and boundary</th></tr></thead>
  <tbody>
    <tr><td>Greptile Review</td><td>Passed</td><td><a href="https://app.greptile.com/-/switch-tenant?tenant=cyber-strategy-institute&amp;next=%2FCyberStrategyInstitute%2Fai-safe2-framework%2Fpull%2F485">External AI code review for PR #485</a></td></tr>
    <tr><td>Greptile Security</td><td>Passed</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/485/checks">Recorded on the exact PR revision</a></td></tr>
    <tr><td>Deterministic security checks</td><td>Passed</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671420251">Dependency review, Python dependency audit, secret-history scan, and repository guardrails</a></td></tr>
    <tr><td>CodeQL</td><td>Passed</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671419978">Python and JavaScript/TypeScript analysis</a></td></tr>
    <tr><td>AI SAFE² baseline</td><td><code>REVIEW</code>: 0 critical, 0 high, 7 medium, 1 low</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671419987">Metadata-only environment and change assessment</a>. Three expected security-relevant files changed and required review.</td></tr>
    <tr><td>Clean-wheel qualification</td><td>Passed</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671420587">Windows, macOS, Ubuntu, Python 3.11 and 3.14 boundary checks</a></td></tr>
    <tr><td>PR-Agent</td><td>Advisory check unavailable</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671419976">Non-required provider availability failure</a>. It did not override required checks or the human merge decision.</td></tr>
  </tbody>
</table>

**Reviewed revision:** <code>54e6c1301c3f1bec6b1c8a5b0555f272ae4d1634</code><br>
**Published merge revision:** <code>5f62c7b98eff108c6ce168bcc8c659c341221323</code>

The AI SAFE² baseline is a disposition with evidence counts, not a framework-conformance score. Its metadata-only scope did not inspect runtime behavior, cloud control planes, or configuration contents. The result supported human review of the release; it did not authorize the release by itself.

<a id="findings-and-residual-risk"></a>
## 📋 Findings and residual risk

<table width="100%">
  <thead><tr><th>ID and severity</th><th>Observed condition and risk</th><th>Disposition and next action</th></tr></thead>
  <tbody>
    <tr><td><code>DRIFT-ASSET-CHANGED-AGENT-INSTRUCTION-AGENTS-MD</code> · medium</td><td><code>AGENTS.md</code> changed from the comparison baseline. An unreviewed instruction change could alter agent behavior or authority.</td><td>Expected release change accepted through PR review and merge. Retain the reviewed revision as the next baseline.</td></tr>
    <tr><td><code>DRIFT-ASSET-CHANGED-CI-PIPELINE-GITHUB-WORKFLOWS-CLI-RELEASE-QUALIFICATION-YML</code> · medium</td><td>The CLI qualification workflow changed. An unreviewed change could weaken release evidence.</td><td>Expected release change accepted through PR review and hosted qualification. Baseline the merged workflow.</td></tr>
    <tr><td><code>DRIFT-ASSET-CHANGED-CI-PIPELINE-GITHUB-WORKFLOWS-PUBLISH-YML</code> · medium</td><td>The publication workflow changed. An unreviewed change could alter package identity, provenance, or publication controls.</td><td>Expected release change accepted after guarded publication succeeded. Preserve the workflow run and asset digests.</td></tr>
    <tr><td><code>PERSISTENT-STATE-REVIEW</code> · medium</td><td>19 persistent agent-state indicators were found. Metadata did not establish whether they are active or writable by an agent.</td><td>Open classification task. Identify active, example, fixture, and inactive files; record owner, write authority, provenance, quarantine, and rollback for active state.</td></tr>
    <tr><td><code>SCHEDULED-AUTONOMY-REVIEW</code> · medium</td><td>Two heartbeat or scheduled-operation indicators were found. Metadata did not establish whether a scheduler can cause external effects.</td><td>Open classification task. Confirm activation, trigger, owner, credentials, permitted effects, expiration, approval gates, and kill switch.</td></tr>
    <tr><td><code>SKILL-SUPPLY-CHAIN-REVIEW</code> · medium</td><td>Seven skill manifests were found. Presence does not establish that a skill is enabled, trusted, current, or unsafe.</td><td>Open classification task. Gate active skills and retain source, version, owner, permissions, approval, and exact digest.</td></tr>
    <tr><td><code>MCP-INVENTORY-REVIEW</code> · medium</td><td>Nine MCP configuration candidates were found. The metadata-only run did not inspect servers, credentials, tools, or authorization.</td><td>Open classification task. Separate examples and snapshots from deployed configurations; inspect active configurations with consent.</td></tr>
    <tr><td><code>HARNESS-PATH-CODEX</code> · low</td><td>Codex project configuration was present, but no Codex executable was on the CI runner PATH.</td><td>Expected CI coverage limitation. Assess an active Codex installation separately when runtime evidence is required.</td></tr>
  </tbody>
</table>

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49671419987">Open the exact-revision AI SAFE² evidence run</a>.

**Residual coverage:** Runtime behavior, cloud control planes, configuration contents, and active deployment status were not assessed by this metadata-only baseline.

**Distribution impact:** This release published <code>ai-safe2 1.2.0</code>. Later documentation or release-template corrections do not replace those immutable package bytes. A new package version and release record are required for another PyPI publication.

<a id="validation"></a>
## 🧪 Validation and compatibility

- All required pull-request checks passed.
- PyPI trusted publishing completed successfully.
- The workflow rebuilt the package, verified the served files, installed the public wheel, ran installed-package checks, tagged the merged revision, and created this GitHub release.
- Python 3.11, 3.12, 3.13, and 3.14 are supported by the package test matrix.
- Clean-wheel boundary checks passed on Windows, macOS, and Ubuntu.
- AISM, NEXUS, MCP knowledge server, schema, documentation, and framework consistency checks passed.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/485/checks">Review all PR checks</a> ·
<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/49816258945">Review publication evidence</a>.

## 🧭 What stays the same?

- AI SAFE² CLI supports accountable human decisions. It does not make them.
- Findings remain risk and evidence signals, not proof of exploitability.
- Framework mappings remain assessment evidence, not automatic compliance.
- Missing, partial, reduced, unavailable, failed, and skipped states remain visible.

---

**Install CLI 1.2.0, run the dependency audit, and retain the evidence with the exact revision assessed.**

<p>
  <a href="https://pypi.org/project/ai-safe2/1.2.0/">Install AI SAFE² CLI 1.2.0</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/safe2-cli-v1.2.0/safe2/README.md">Complete CLI Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework">Framework Home</a>
</p>

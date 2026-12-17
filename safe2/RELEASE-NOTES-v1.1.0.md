# 🟠 AI SAFE² CLI 1.1.0: Guided Assessment and Hosted Project Evidence

**GUIDED START • PROJECT MANIFESTS • MCP INTEGRITY • PRODUCTION POSTING**

<p>
  <a href="#why-this-matters">Why It Matters</a> ·
  <a href="#before-and-after">Before and After</a> ·
  <a href="#whats-new">What's New</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#understand-the-result">Results</a> ·
  <a href="#security-boundaries">Security</a> ·
  <a href="#validation">Validation</a>
</p>

<p><strong>Explore the release:</strong>
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/README.md">CLI Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/GUIDED-START.md">Guided Start</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/ASSESS-MANIFEST.md">Project Manifest Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/docs/assessments/2026-11-15-assess-manifest-pr430/production-acceptance-2026-12-01.md">Production Acceptance</a>
</p>

---

<a id="why-this-matters"></a>
## 💡 Why should I care and use this now?

Most agent assessments stop at a model name or a source-code scan. That misses the
harness, tools, permissions, MCP servers, memory, policy, and evidence that determine
what an agent can actually do.

AI SAFE² CLI 1.1.0 gives a person or an agent one bounded starting point. It inventories
the local project, records what was and was not assessed, checks executable MCP pins,
and can submit a minimized project manifest to the hosted Tarvin assessment only when
the operator explicitly requests it.

- Start with a guided local workflow instead of assembling commands by hand.
- Produce machine-readable evidence and a human decision card from the same run.
- Keep unknown, incomplete, and not-assessed states visible.
- Connect local evidence to hosted decision support without exporting file contents or secrets.

<a id="before-and-after"></a>
## 🔄 Before and After

<table>
  <thead>
    <tr><th>Before CLI 1.1.0</th><th>With CLI 1.1.0</th></tr>
  </thead>
  <tbody>
    <tr><td>New users had to choose among many commands before seeing a useful result.</td><td><code>safe2 start</code> provides a guided, bounded first assessment.</td></tr>
    <tr><td>Hosted assessment depended on manually assembled project facts.</td><td><code>safe2 assess --manifest</code> creates a schema-validated inventory of agents, MCP servers, permissions, hooks, memory signals, and configuration metadata.</td></tr>
    <tr><td>An MCP server name or package reference could be mistaken for executable integrity.</td><td>MCP integrity locks distinguish a verified executable pin from uncertain or missing integrity evidence.</td></tr>
    <tr><td>Posting local evidence required a separate integration path.</td><td>An explicit <code>--post</code> sends one minimized manifest to a fixed production or staging target using an environment-only bearer token.</td></tr>
    <tr><td>A GitHub release had to exist before package publication could start.</td><td>A reviewed release record publishes on merge, verifies the exact PyPI bytes, then creates the tag and GitHub release.</td></tr>
  </tbody>
</table>

<a id="whats-new"></a>
## 🧰 What’s new?

<table>
  <thead>
    <tr><th>Command or capability</th><th>Purpose</th><th>Guide or evidence</th></tr>
  </thead>
  <tbody>
    <tr><td><code>safe2 start [PATH]</code></td><td>Runs a guided first assessment and explains the next useful action.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/GUIDED-START.md">Guided Start</a></td></tr>
    <tr><td><code>safe2 assess PATH --manifest</code></td><td>Produces a bounded project assessment, decision card, collection notes, and schema-valid project manifest.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/ASSESS-MANIFEST.md">Project Manifest Guide</a></td></tr>
    <tr><td><code>--post</code></td><td>Submits the manifest to the fixed hosted assessment endpoint after explicit operator consent.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/ASSESS-MANIFEST.md#posting">Posting Contract</a></td></tr>
    <tr><td>MCP executable integrity</td><td>Records whether an MCP launch target is bound to a verified lock instead of treating configuration presence as integrity proof.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/data/mcp-integrity-lock-v1.schema.json">Integrity Schema</a></td></tr>
    <tr><td>Merge-driven trusted publication</td><td>Builds, tests, publishes, retrieves, and byte-compares the package before creating its GitHub release.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/CLI-RELEASE-WORKFLOW.md">Release Workflow</a></td></tr>
  </tbody>
</table>

Existing commands and evidence contracts remain available. This is a backward-compatible
minor release of the CLI. AI SAFE² remains a decision-support framework, not a certification authority.

<a id="quick-start"></a>
## 🚀 Quick start

### 1. Install and verify

```console
python -m pip install --upgrade "ai-safe2[all]==1.1.0"
safe2 --version
safe2 self-check --strict
```

### 2. Run the guided local workflow

```console
safe2 start .
```

### 3. Create a local project manifest

```console
safe2 assess . --manifest --scan-content --inspect-config --output-dir safe2-evidence
```

Add `--post` only after reviewing the collection scope and configuring the required
environment-only token. Local assessment and manifest creation do not require a hosted account.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/CLI-1.0-WORKFLOW.md">Read the operator workflow</a> ·
<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/ASSESS-MANIFEST.md">Review collection and posting boundaries</a>.

<a id="understand-the-result"></a>
## 🚦 Understand the result

<table>
  <thead>
    <tr><th>State</th><th>Meaning</th></tr>
  </thead>
  <tbody>
    <tr><td>🟢 <strong>Found or verified</strong></td><td>The named evidence was observed within the declared scope. It is not a system-wide assurance claim.</td></tr>
    <tr><td>🟠 <strong>Review or uncertain</strong></td><td>Evidence is conflicting, incomplete, heuristic, or needs a human decision.</td></tr>
    <tr><td>⚪ <strong>Not assessed or not applicable</strong></td><td>The surface was outside the run, unavailable, or inapplicable. It does not count as a pass.</td></tr>
  </tbody>
</table>

The production acceptance returned `REVIEW` with `MODERATE` evidence confidence. That is
an honest result, not a release failure. Runtime and cloud behavior were not assessed.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/docs/assessments/2026-11-15-assess-manifest-pr430/production-acceptance-2026-12-01.md">Read the production acceptance and limits</a>.

<a id="security-boundaries"></a>
## 🛡️ Security and evidence boundaries

The manifest contains names, flags, counts, and digests. It excludes file contents,
prompts, secret values, command lines, environment values, and tool arguments. Posting
uses a fixed HTTPS endpoint, does not follow redirects, limits request and response sizes,
and reads the bearer token only from the process environment.

Important limits:

- The manifest is unsigned. The server cannot cryptographically prove which CLI produced it.
- Stable hosted project identifiers remain deferred.
- Heuristics are evidence inputs, not authorization or proof of control effectiveness.
- A successful synthetic run does not establish results for a customer environment.
- Local evidence can contain operational metadata and should be stored accordingly.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/ASSESS-MANIFEST.md#threat-model">Review the threat model</a>.

<a id="validation"></a>
## 🧪 Validation and compatibility

- The release workflow runs the full CLI and scanner test suites before publication.
- Hosted qualification covers supported Python versions and installed wheels on Linux, macOS, and Windows.
- The workflow installs the built wheel outside the source tree and verifies packaged examples.
- After publication, it verifies both PyPI file digests, downloads the served wheel, compares its bytes with the reviewed build, installs it, and repeats smoke checks.
- Production manifest acceptance returned HTTP 200, `status: ok`, and `applied: true` against the recorded Tarvin revision.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/CLI-1.0-RELEASE-QUALIFICATION.md">Release qualification</a> ·
<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/docs/assessments/2026-11-15-assess-manifest-pr430/production-acceptance-2026-12-01.md">Production acceptance</a>.

## 🧭 What stays the same?

AI SAFE² framework requirements, control identifiers, and profile boundaries do not change
because the CLI package changes. Existing evidence remains bound to its original inputs,
scope, version, and revision.

## ➡️ What comes next?

- Cryptographic manifest signing with an explicit key-management model.
- Stable project identity and clone behavior.
- Broader runtime and cloud observation through consented adapters.

These are roadmap items, not capabilities claimed by this release.

---

**Install the verified package, run the guided start, and keep every unknown visible.**

<p>
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/README.md">Get Started</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/v1.1.0/safe2/docs/README.md">Documentation</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework">Framework Home</a>
</p>

# 🟠 AI SAFE² CLI 1.2.1 | Stop Tool Calls After Catalog Drift

<p> <a href="#why-this-matters">Why It Matters</a> · <a href="#before-and-after">Before and After</a> · <a href="#whats-new">What's New</a> · <a href="#quick-start">Quick Start</a> · <a href="#understand-the-result">Results</a> · <a href="#security-boundaries">Security</a> · <a href="#release-assurance">Release Assurance</a> · <a href="#findings-and-residual-risk">Findings</a> · <a href="#validation">Validation</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/490">Release PR</a> </p>

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/f1588f5596cfc7983e3131d678e6f63123db669a/safe2/README.md">Start Here</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/f1588f5596cfc7983e3131d678e6f63123db669a/safe2/README.md#catalog-admission-in-the-mcp-wrappers-121">Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/f1588f5596cfc7983e3131d678e6f63123db669a">Reviewed Changes</a>

<a id="why-this-matters"></a>

## 💡 Why Use This Release?

A server can change a tool definition after an operator reviews it. Pin the reviewed catalog to keep that change from silently reaching a later call.

<a id="before-and-after"></a>

## 🔄 Before → After

<table width="100%"><thead><tr><th>Before</th><th>After</th></tr></thead><tbody><tr><td>The wrapper withheld a changed list but later calls could still proceed. A first-seen pin resets on restart.</td><td>Operators can pin a reviewed catalog across process restarts.</td></tr></tbody></table>

<a id="whats-new"></a>

## 🧰 What’s New?

The stdio and HTTP wrappers accept an operator-supplied digest through <code>--approved-catalog</code>. In pinned block mode, wait for a complete tools/list response. Drift stops further calls in that session.

<a id="quick-start"></a>

## 🚀 Quick Start

### 1. Install or Upgrade

```console
python -m pip install --upgrade "ai-safe2==1.2.1"
```

### 2. Run the Smallest Useful Example

```console
safe2 --version
safe2 mcp wrap-stdio --help
safe2 mcp wrap-proxy --help
```

### 3. Inspect the Result

Check for version 1.2.1 and the approved catalog option on both wrappers. Help output verifies option availability only.

<a id="understand-the-result"></a>

## 🚦 Understand the Result

A changed digest requires a new operator review.

<a id="security-boundaries"></a>

## 🛡️ Security and Evidence Boundaries

Review every catalog field. Supply the digest from operator-controlled configuration and use one trust context per process. Pagination is unsupported.

<a id="release-assurance"></a>

## 🔎 Release Assurance

Assessed revision <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/f1588f5596cfc7983e3131d678e6f63123db669a">f1588f5596cfc7983e3131d678e6f63123db669a</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/50663339414">PyPI publication passed</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/50663339512">CLI Release Qualification passed</a>. No independent security verdict or AI SAFE² score is asserted here.

<a id="findings-and-residual-risk"></a>

## 📋 Findings and Residual Risk

Queued work and unannounced server behavior remain outside the catalog check. Enforce authorization at the destination. Hold affected tools during rollback and retain the last approved configuration.

<a id="validation"></a>

## 🧪 Validation and Compatibility

See <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/f1588f5596cfc7983e3131d678e6f63123db669a/checks">checks for this commit</a> for hosted validation. The installation example checks package availability. Live deployment behavior requires separate evidence.

## 🧭 What Stays the Same?

The wrapper still depends on a complete tool list and operator trust policy.

## ➡️ What Comes Next?

Test a changed tool definition and verify that later calls stop in your integration.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/f1588f5596cfc7983e3131d678e6f63123db669a/safe2/README.md">Read the Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework">Framework Home</a>

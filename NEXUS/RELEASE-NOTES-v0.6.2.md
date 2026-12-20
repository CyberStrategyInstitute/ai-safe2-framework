# 🟠 NEXUS SDK 0.6.2 | Verify Agent Effects Against Independent Records

<p> <a href="#why-this-matters">Why It Matters</a> · <a href="#before-and-after">Before and After</a> · <a href="#whats-new">What's New</a> · <a href="#quick-start">Quick Start</a> · <a href="#understand-the-result">Results</a> · <a href="#security-boundaries">Security</a> · <a href="#release-assurance">Release Assurance</a> · <a href="#findings-and-residual-risk">Findings</a> · <a href="#validation">Validation</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/491">Release PR</a> </p>

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9/NEXUS/README.md">Start Here</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9/NEXUS/EFFECT-REVIEW.md">Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9">Reviewed Changes</a>

<a id="why-this-matters"></a>

## 💡 Why Use This Release?

A completion message can disagree with what reached a destination. NEXUS lets a reviewer compare the claim with a designated collector.

<a id="before-and-after"></a>

## 🔄 Before → After

<table width="100%"><thead><tr><th>Before</th><th>After</th></tr></thead><tbody><tr><td>An agent report alone leaves the actual effect unresolved.</td><td>Reviewers can compare the reported effect with records from a designated collector, preserve conflicting observations and investigate discrepancies before closing the task.</td></tr></tbody></table>

<a id="whats-new"></a>

## 🧰 What’s New?

Effect review reconciles a scoped observation and retains conflicting records. This package also includes Tool Mandate, Guardian argument restrictions and SQLite budget reservations.

<a id="quick-start"></a>

## 🚀 Quick Start

### 1. Install or Upgrade

```console
python -m pip install --upgrade "nexus-a2a-sdk==0.6.2"
```

### 2. Run the Smallest Useful Example

```console
python -c "from nexus_sdk.effect_review import reconcile; print(reconcile.__name__)"
```

### 3. Inspect the Result

The import should print <code>reconcile</code>. It confirms module availability. A live review requires an authenticated independent collector.

<a id="understand-the-result"></a>

## 🚦 Understand the Result

Treat conflicting records as unresolved until the reviewer reconciles them.

<a id="security-boundaries"></a>

## 🛡️ Security and Evidence Boundaries

Operators must authenticate the collector and protect its storage. No review outcome authorizes an action. Transport and payment qualification limits still apply.

<a id="release-assurance"></a>

## 🔎 Release Assurance

Assessed revision <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9">d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/50664376358">PyPI publication passed</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/50664376449">NEXUS container passed</a>. No independent security verdict or AI SAFE² score is asserted here.

<a id="findings-and-residual-risk"></a>

## 📋 Findings and Residual Risk

Strict consumers must allow optional <code>content_intent_hash</code> and <code>mandate_sha256</code> reservation keys. Before rollback, stop new work, reconcile open reservations, retain the ledger and verify reader compatibility.

<a id="validation"></a>

## 🧪 Validation and Compatibility

See <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9/checks">checks for this commit</a> for hosted validation. The installation example checks package availability. Live deployment behavior requires separate evidence.

## 🧭 What Stays the Same?

NEXUS implements AI SAFE² controls for agent-to-agent security. Each deployment supplies its own trusted evidence sources.

## ➡️ What Comes Next?

Compare a disputed effect with an independently retained destination record.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/d624b4ffb0e5dcde2d51a4a9a2e3df7d583bf3a9/NEXUS/EFFECT-REVIEW.md">Read the Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework">Framework Home</a>

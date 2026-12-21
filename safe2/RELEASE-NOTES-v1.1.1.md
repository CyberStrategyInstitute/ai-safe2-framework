# 🟠 AI SAFE² CLI 1.1.1 | Public Skill Admission Package Repair

<p> <a href="#why-this-matters">Why It Matters</a> · <a href="#before-and-after">Before and After</a> · <a href="#whats-new">What's New</a> · <a href="#quick-start">Quick Start</a> · <a href="#understand-the-result">Results</a> · <a href="#security-boundaries">Security</a> · <a href="#release-assurance">Release Assurance</a> · <a href="#findings-and-residual-risk">Findings</a> · <a href="#validation">Validation</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/477">Release PR</a> </p>

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/7d087c6d700c16ea42e8ce6b5250828ccadb6238/safe2/README.md">Start Here</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/7d087c6d700c16ea42e8ce6b5250828ccadb6238/safe2/docs/SKILL-ADMISSION.md">Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/7d087c6d700c16ea42e8ce6b5250828ccadb6238">Reviewed Changes</a>

<a id="why-this-release"></a>

<a id="why-this-matters"></a>

## 💡 Why Use This Release?

The 1.1.0 wheel shipped without the admission module and optional dependency group. Developer Workflow could exercise the source checkout while PyPI users could not.

<a id="before-and-after"></a>

## 🔄 Before → After

<table width="100%"><thead><tr><th>Before</th><th>After</th></tr></thead><tbody><tr><td>Skill admission required a source pin. The post-upload smoke check disabled dependency resolution.</td><td>Operators can install the reviewed admission package directly from PyPI.</td></tr></tbody></table>

<a id="whats-new"></a>

## 🧰 What’s New?

The wheel advertises the admission extra. Installed-package checks exercise the module and command outside the source tree. The smoke check resolves dependencies and compares the downloaded wheel with the reviewed build.

<a id="quick-start"></a>

## 🚀 Quick Start

### 1. Install or Upgrade

```console
python -m pip install --upgrade "ai-safe2[admission]==1.1.1"
```

### 2. Run the Smallest Useful Example

```console
safe2 --version
safe2 admission --help
```

### 3. Inspect the Result

Look for 1.1.1 and admission help. For Developer Workflow, install <code>ai-safe2[all]==1.1.1</code> and run <code>safe2 self-check --strict</code>.

<a id="understand-the-result"></a>

## 🚦 Understand the Result

A successful check does not install or authorize a skill.

<a id="boundaries"></a>

<a id="security-boundaries"></a>

## 🛡️ Security and Evidence Boundaries

Admission evaluates reviewed bytes, signer trust, policy, validity, revocation and capability limits. The host must enforce the result before installation, loading, updating or invocation.

<a id="release-assurance"></a>

## 🔎 Release Assurance

Assessed revision <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/7d087c6d700c16ea42e8ce6b5250828ccadb6238">7d087c6d700c16ea42e8ce6b5250828ccadb6238</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/47136267527">PyPI publication passed</a>. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/47136267297">CLI Release Qualification failed</a>. No independent security verdict or AI SAFE² score is asserted here.

<a id="findings-and-residual-risk"></a>

## 📋 Findings and Residual Risk

CLI Release Qualification failed at “Verify the expected wheel result”. Publication succeeded separately. Retain the failure in any assurance review and inspect that check before relying on it.

<a id="validation"></a>

## 🧪 Validation and Compatibility

See <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/commit/7d087c6d700c16ea42e8ce6b5250828ccadb6238/checks">checks for this commit</a> for hosted validation. The installation example checks package availability. Live deployment behavior requires separate evidence.

## 🧭 What Stays the Same?

The patch leaves the original 1.1.0 distribution intact.

## ➡️ What Comes Next?

Check host enforcement independently of the installation smoke test.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/7d087c6d700c16ea42e8ce6b5250828ccadb6238/safe2/docs/SKILL-ADMISSION.md">Read the Guide</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework">Framework Home</a>

# 🟠 AI SAFE² CLI 1.1.1: Public Skill Admission Package Repair

**ADMISSION EXTRA • EXACT-BYTE RECEIPTS • WHEEL QUALIFICATION • VERIFIED PUBLICATION**

<p>
  <a href="#why-this-release">Why This Release</a> ·
  <a href="#before-and-after">Before and After</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#validation">Validation</a> ·
  <a href="#boundaries">Boundaries</a>
</p>

<a id="why-this-release"></a>

## Why this release

AI SAFE² CLI 1.1.0 was published before the skill-admission package landed in
the source tree. Its public wheel therefore lacks both `safe2.admission` and the
`admission` optional dependency group. Source-pinned Developer Workflow tests
could exercise admission, while a normal PyPI installation could not.

Version 1.1.1 repairs that package boundary. It also makes the installed-wheel
qualification fail if a future wheel omits the module, extra, or command.

<a id="before-and-after"></a>

## Before and After

<table>
  <thead>
    <tr><th>CLI 1.1.0</th><th>CLI 1.1.1</th></tr>
  </thead>
  <tbody>
    <tr><td>The public wheel does not contain <code>safe2.admission</code>.</td><td>The installed wheel must import <code>safe2.admission</code>.</td></tr>
    <tr><td><code>ai-safe2[admission]</code> is not advertised by package metadata.</td><td>The wheel advertises the <code>admission</code> extra and installs its cryptographic dependency.</td></tr>
    <tr><td>Developer Workflow admission canaries require a source-pinned CLI.</td><td>Developer Workflow pins the separately qualified public 1.1.1 package.</td></tr>
    <tr><td>The post-publication smoke test disabled dependency lookup and failed after upload.</td><td>The smoke test installs the retrieved wheel with bounded dependency resolution and reruns installed-package qualification.</td></tr>
  </tbody>
</table>

<a id="quick-start"></a>

## Quick start

```console
python -m pip install --upgrade "ai-safe2[admission]==1.1.1"
safe2 --version
safe2 admission --help
```

Use the complete optional feature set when running Developer Workflow:

```console
python -m pip install --upgrade "ai-safe2[all]==1.1.1"
safe2 self-check --strict
```

<a id="validation"></a>

## Validation

- The candidate wheel installs with `ai-safe2[admission]` in a fresh environment.
- Distribution metadata must advertise the `admission` extra.
- Installed-package qualification must import `safe2.admission` outside the source tree.
- The installed `safe2 admission --help` command must succeed.
- The release workflow retrieves the exact PyPI wheel, compares its bytes with the reviewed build, resolves runtime dependencies, and repeats installed-package qualification.

<a id="boundaries"></a>

## Security and authority boundaries

Skill admission binds reviewed bytes, signer trust, policy, validity,
revocation, invocation conditions, and a maximum capability envelope. It does
not install, load, invoke, or authorize a skill. Each agent host still needs an
enforcement point at its real pre-install, pre-load, update, or invocation
boundary.

Version 1.1.1 does not replace or mutate PyPI 1.1.0. PyPI releases are
immutable, so the repair is published as a new patch version.

<p>
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/SKILL-ADMISSION.md">Skill Admission Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/CLI-RELEASE-WORKFLOW.md">Release Workflow</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues">Report an Issue</a>
</p>

# Add exact-byte skill admission receipts

Base integrated: `347ec88`

Head: `feat/skill-admission-core`

## Outcome

Add provider-neutral inventory, signed admission, trust, revocation, invocation,
and capability-envelope contracts to SAFE2 CLI. Verification fails closed on
byte drift, trust, signature, validity, revocation, policy, current strict-gate,
invocation, or capability mismatch. It never installs a skill or grants action
authority.

## Current focused validation

- Admission, skill-gate, documentation, CLI release, and component-version
  tests: 79 passed, 3 platform-dependent skips.
- The documentation manifest merge retained both the new skill-admission guide
  and the published CLI 1.1 release workflow.
- Earlier changed-file Ruff, admission-module mypy, package build, installed
  wheel smoke, and Ed25519 key generation checks passed.

## Failed broader gates

- Full repository tests remain red on both revisions. Base: 700 failed, 1,777
  passed, 31 skipped, 20 errors. Branch: 701 failed, 1,789 passed, 32 skipped,
  20 errors; the one branch-only failure passed on isolated rerun, leaving the
  persistent failure identifiers aligned with base.
- Broad Ruff: 82 errors outside the changed-file gate.
- Existing heterogeneous evidence-manifest integration test: failed in the
  local Windows temporary-file environment.

These failures and the earlier base comparison are preserved in the
revision-bound development receipt, which remains `contradicted`. The receipt
binds the original implementation revision, not the later main-line merges.
No persistent regression was detected, but the branch is not cleared for merge
or release while the owning repository gate remains red.

## Outstanding authority

Independent human review, specialist security review, CI comparison, merge,
release, deployment, key custody, and host enforcement remain owner decisions.


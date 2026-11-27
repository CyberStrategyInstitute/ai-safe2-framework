---
name: devloop-ship
description: Use when a branch's work is implemented, verified, and reviewed and you are about to push, open or update a PR, or finish the branch. Runs the local pre-push gates and writes a PR body with before/after evidence, residual risk, and rollback.
version: 1.0.0
sources: obra/superpowers finishing-a-development-branch (MIT); AI SAFE2 AGENTS.md ship-with-receipts, see library/sources.lock.json
---

# Ship with receipts

## 1. Pre-push gate (all fresh, all on this SHA)

```bash
git status --porcelain          # must be empty, or every change intended
git fetch origin && git log --oneline origin/<base>..HEAD
<full test command>             # exit 0
<lint/type/security commands>   # exit 0, e.g. ruff, pyright, gitleaks
git diff --stat origin/<base>...HEAD
```

Scan the final diff yourself for unrelated files, debug output, secrets, new
dependencies, permission or CI changes, and changes to public interfaces.

## 2. Options

Offer the user these and do what they choose:

1. Push the branch and open a **draft** PR (default for agents)
2. Keep the branch local
3. Discard the work. Show what would be lost and require typed confirmation.

## 3. PR body

```markdown
## Problem / value
## Scope / exclusions
## Before → after   (commands, numbers, screenshots)
## Verification     (command → exit code, local vs hosted CI)
## Security & evidence boundary
## Residual risk / unknowns
## Rollback
```

Distinguish local results from hosted CI and pending checks. Link durable
evidence. Never cite a run from an earlier SHA.

## Stop conditions

- Do not push while any gate fails. Report the failure instead.
- Done when the PR exists as a draft, its body matches the tested SHA, and
  the hosted checks have been observed (or are reported as pending).

## Red flags

- "Ready" or "merged-ready" wording while checks are pending.
- A PR body that describes intent rather than observed results.
- Retriggering CI with empty commits, or closing and reopening the PR.

## Limits

- Never force push a shared branch. `--force-with-lease` only on your own branch.
- Never skip hooks with `--no-verify`.
- Never publish packages, create releases, or deploy. Those are owner decisions.
- Never merge or approve. Hand off to the decision owner with the record above.

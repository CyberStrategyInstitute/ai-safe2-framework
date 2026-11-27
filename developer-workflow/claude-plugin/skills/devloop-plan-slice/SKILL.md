---
name: devloop-plan-slice
description: Use when starting a feature, a multi-file change, or any request whose scope, acceptance criteria, or design is unclear, before writing code. Turns the request into acceptance tests and a stack of small, independently verifiable PR slices.
version: 1.0.0
sources: obra/superpowers writing-plans and brainstorming (MIT), see library/sources.lock.json
---

# Plan, then slice

Large diffs defeat reviewers, human and model alike. The plan's job is to make
each step small enough to verify and revert on its own.

## 1. Pin the outcome (ask, don't assume)

Read the relevant code and `AGENTS.md`/`CLAUDE.md` first. Then ask the user
only the questions whose answers change the design, one at a time, giving
options with your recommendation. Record:

- Outcome and user value in one sentence
- Acceptance checks: observable and runnable
- Exclusions: what this will not do
- Risk tier and delivery shape (spike / bounded / architectural)
- Constraints: compatibility, security boundary, performance budget

For architectural or high-risk work, stop and get explicit owner approval of
the design before writing code.

## 2. Slice

Each slice:

- delivers one verifiable behavior or one safe refactor
- stays at or under ~300 changed lines, excluding generated or lock files
- has its own tests and passes CI alone (no "fixed in the next PR")
- names exact files, the test to write first, and the verification command

Order slices so that refactors and contracts land before behavior, risky ones
come early, and each can be reverted without the others.

## 3. Write the plan file

`docs/plans/<date>-<topic>.md` (or the repo's convention):

```markdown
## Slice 2: Validate payment amount at gateway
Files: gateway/validate.py, tests/test_validate.py
Test first: test_rejects_negative_amount (expect 422)
Verify: pytest tests/test_validate.py -q && ruff check gateway
Done when: test seen red->green, suite green, PR <= 300 lines
```

## Stop conditions

- Stop and ask when an acceptance check cannot be written. The requirement
  is not understood yet.
- Done when every slice has files, a first test, a verify command, and a done-when line,
  and the user accepted the scope.

## Red flags

- A slice described as "and also...".
- Acceptance checks that say "works correctly".
- Planning more than ~8 slices ahead. Re-plan after the first three land.
- Placeholder steps ("handle edge cases", "add tests").

## Limits

Do not start implementation before the user accepts the scope on bounded work,
or the owner approves the design on architectural work. Never fold unrelated
cleanup into a slice.

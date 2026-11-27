---
name: devloop-debug
description: Use when a test, build, CI job, or runtime behavior fails unexpectedly, before proposing any fix. Finds the root cause with reproduction, evidence, and one hypothesis at a time; escalates instead of thrashing.
version: 1.0.0
sources: obra/superpowers systematic-debugging (MIT), see library/sources.lock.json
---

# Root cause before fix

Guess-and-patch feels fast and is not. Every unexplained fix is a future incident.

## Phase 1: Reproduce and read

1. Read the whole error: message, stack, exit code, the first failure rather
   than the last. Write the failing command into notes.
2. Reproduce with one command. If it is flaky, run it 5-10 times
   (`for i in $(seq 10); do <cmd> || echo FAIL; done`) and record the rate.
3. Check what changed: `git log --oneline -15`, `git diff origin/HEAD...`,
   dependency lockfile diffs, and environment differences between CI and local.
4. In multi-component paths, log at each boundary (input in, output out) to
   find the component where the data first goes wrong.

## Phase 2: Compare

Find a working example of the same pattern in this codebase or its docs.
List every difference between working and broken, even ones that look trivial.

## Phase 3: One hypothesis at a time

State "X is the cause because Y." Change one variable that tests it. If it
was wrong, revert that change before trying the next one. Never stack guesses.

## Phase 4: Fix

1. Capture the bug in a failing test first (`devloop-tdd`).
2. Make one fix at the root cause, not where the symptom shows.
3. Verify: the new test passes, the original failing command passes, and the
   suite passes.

## Budget and stop conditions

- Stop after 3 failed fix attempts. Write up what was ruled out and question
  the design. Do not attempt a fourth patch on your own; ask the user.
- Stop and ask when the root cause sits in a dependency, infrastructure, or
  code owned by someone else.
- Done when the root cause is named with evidence, a regression test exists,
  and the original reproduction passes.

## Red flags

- "Quick fix now, investigate later."
- Several changes at once and then a rerun.
- Fixing a symptom in the caller because the real fault is far away.
- Raising timeouts or adding retries to hide a race.
- Deleting or skipping the failing test.

## Report

```text
Symptom:      <command> -> <error>
Reproduction: <rate, e.g. 10/10>
Root cause:   <file:line> <mechanism>, evidence: <log/diff>
Ruled out:    <hypotheses rejected and why>
Fix:          <one change>   Regression test: <name>
Verified:     <commands + exit codes>
```

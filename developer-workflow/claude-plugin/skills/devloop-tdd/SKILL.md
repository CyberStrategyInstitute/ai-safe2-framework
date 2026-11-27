---
name: devloop-tdd
description: Use when implementing a feature, fixing a bug, or changing behavior in code that has a test runner, before writing the implementation. Drives an observed red-green-refactor cycle and records the failing and passing runs as evidence.
version: 1.0.0
sources: obra/superpowers test-driven-development (MIT), see library/sources.lock.json
---

# Test-first change

A test you never saw fail proves nothing. The red run is the evidence that the
test can detect the defect; the green run is the evidence the change fixed it.

## Loop

1. **Name the behavior.** One sentence: input, expected output, why it matters.
   Name the production change that would make the test fail.
2. **Red.** Write one small test with a behavior-describing name, real code, and
   no mocks unless the dependency is slow, remote, or nondeterministic. Run only
   that test, for example `pytest path/test_x.py::test_name -q` or
   `npx vitest run file -t "name"`.
   - It must **fail on an assertion**, not error on an import or typo.
   - If it passes, you are testing existing behavior. Rewrite the test.
3. **Green.** Write the least code that passes. No extra options or refactors.
   Rerun the single test, then the affected package's suite.
4. **Refactor.** Remove duplication and fix names while the suite stays green.
5. **Repeat** per behavior. Keep each cycle under ~50 changed lines.

Done when: every new behavior has a test that was observed red then green,
the affected suite passes, and the output has no new warnings.

## When test-first does not fit

Config files, generated code, throwaway spikes, and pure documentation. Say
which exception applies and use the truest alternative: a characterization
test before a refactor, a schema or contract check, or a render check. Never
present that alternative as a red/green cycle.

## Evidence to report

```text
RED   <command>  -> exit 1, failing assertion: <one line>
GREEN <command>  -> exit 0, N passed
SUITE <command>  -> exit 0, N passed, 0 new warnings
```

## Red flags: stop and restart the cycle

- Implementation written before its test. Do not keep it as a reference; delete it.
- A test that passed on its first run.
- Asserting on a mock's calls instead of observable behavior.
- Weakening an assertion, or adding a skip marker, to get green.
- "I'll add tests after." Tests written after the code pass by construction.

## Limits

- Never mark a test skipped or delete one to reach green. If an existing test
  looks wrong, stop and ask the user, with evidence.
- Do not change test infrastructure (fixtures, CI config) inside a feature
  cycle. Propose it separately.
- Stop and escalate after three red-green attempts on one behavior that all
  fail for different reasons. Switch to `devloop-debug`.

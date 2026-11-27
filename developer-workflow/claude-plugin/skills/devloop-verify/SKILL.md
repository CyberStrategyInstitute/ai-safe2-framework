---
name: devloop-verify
description: Use before claiming work is done, fixed, passing, or ready, and before committing, pushing, or opening a PR. Requires fresh command output that proves each claim, including real browser checks for UI changes.
version: 1.0.0
sources: obra/superpowers verification-before-completion (MIT); anthropics/skills webapp-testing (Apache-2.0), see library/sources.lock.json
---

# Evidence before claims

A claim without fresh output is a guess. This includes "should work",
"looks good", and reports from subagents.

## Gate (run for every claim)

1. **Identify** the command that would prove the claim false if it were false.
2. **Run** it fresh and in full, after the last edit. Earlier runs don't count.
3. **Read** the exit code, the counts, and the warnings, not just the last line.
4. **Match** the claim to the evidence. Claim only what the output shows.

## Claim → required evidence

| Claim | Evidence |
|---|---|
| Tests pass | Suite command, exit 0, pass/fail counts |
| Bug fixed | Original reproduction now passes, and the regression test was seen red first |
| Build/lint clean | `make build` / `ruff check .` / `tsc --noEmit` exit 0 |
| UI works | Browser run: navigate, act, assert, screenshot (below) |
| CI green | The hosted run for this exact commit SHA, not a local run |
| Subagent finished | `git diff --stat` plus your own run of its tests |

## UI and workflow changes

Drive a real browser with Playwright against the running app:

```python
from playwright.sync_api import sync_playwright
with sync_playwright() as p:
    page = p.chromium.launch().new_page()
    page.goto("http://localhost:3000"); page.wait_for_load_state("networkidle")
    page.get_by_role("button", name="Save").click()
    assert page.get_by_text("Saved").is_visible()
    page.screenshot(path=".devloop/logs/save.png")
```

Find selectors from the rendered DOM before scripting. A screenshot proves
rendering, not backend enforcement. Say so.

## Stop conditions

- Done when every claim in your final message maps to a command and exit
  code you ran after the last change.
- If a check cannot be run (missing service, credentials, network), stop and
  say exactly which claim is unverified and why. Do not substitute a
  weaker check silently.

## Red flags

- "Should", "probably", "seems to", or "Done!" before a run.
- Partial runs (one file) used to claim the whole suite passes.
- Skipping hooks with `--no-verify` is forbidden; fix the failure.
- Trusting a green check from a different commit.

## Limits

Never fabricate output, counts, or screenshots. Never edit tests or gates to
make verification pass; ask the user if a gate looks wrong.

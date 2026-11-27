---
description: Turn this project's devloop signal ledger into ranked skill-improvement proposals
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/devloop.py" learn --json` from the project root.

Summarize the top proposals in a table: signature, count, sessions, and target skills.
State the boundary plainly: these signals are correlational, local, and redacted.
Recommend at most one proposal to act on next with `/devloop-improve`. Do not edit any skill in this command.

---
name: devloop-context
description: Use when starting a coding session, switching tasks, when a session gets long or slow, or when editing CLAUDE.md. Keeps context lean and cache-friendly by choosing model and effort up front, keeping noisy output out of the conversation, and keeping CLAUDE.md short.
version: 1.0.1
sources: anthropics/claude-plugins-official claude-md-improver (Apache-2.0); Anthropic Claude Code token-cost workshop, see library/sources.lock.json
---

# Context discipline

Everything in context is resent on every request: system prompt, tool
definitions, CLAUDE.md, skill descriptions, and every command output so far.
A stable prefix gets cached; a changed prefix is paid for at full price.

## At session start

1. Pick the model and effort for the task, then leave them. A mid-session
   switch drops the cache. Use the default effort for routine work and raise
   it only for design, security, or a failed attempt.
2. One task per session. New task: `/clear`. Long task before a break:
   `/compact` while the cache is warm.

## While working

- Send noisy output to a file and keep a short tail in context:
  `pytest -q > .devloop/logs/test.txt 2>&1; tail -20 .devloop/logs/test.txt`
- Run only the failing tests when iterating: `pytest --lf -q`.
- Delegate searches and wide reads to a subagent and ask it for a summary.
- When a result misses, ask whether the model didn't know enough (raise the
  model, add context) or didn't try hard enough (raise effort). Don't do both.

## CLAUDE.md (project)

Keep it short; aim for under ~60 lines. Include only what the model cannot
infer from the code:

- build, test-one-file, and lint commands
- hard rules (forbidden actions, owners, protected paths)
- pointers to deeper docs by path, rather than pasting them in

Audit it: delete stale commands, verify each listed command still runs
(`bash -n` or a dry run), and move task-specific steps into skills.

## Stop conditions

- Done when the session has one task, noisy output is in files, and CLAUDE.md
  passes its audit.
- If context passes ~60% of the window mid-task, stop and `/compact` with a
  summary of state, decisions, and next step.

## Red flags

- Pasting full logs or whole files "for reference".
- Ten unused plugins or skills enabled. Every description costs tokens on
  every turn. Disable what this repo doesn't use.
- A CLAUDE.md that restates the README.

## Limits

Never paste secrets, `.env` contents, or private keys into context. Do not
edit global user settings or disable plugins outside this repo: stop and ask
the user, naming each change.

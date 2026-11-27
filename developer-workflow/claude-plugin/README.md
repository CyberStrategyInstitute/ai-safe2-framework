# safe2-devloop: a self-improving coding loop for Claude Code

**Previous:** [← Developer Workflow](../README.md) | **Next:** [AI SAFE² CLI →](../../safe2/README.md)

Version 0.1.0 (preview). MIT. Python 3.10+ standard library only.

safe2-devloop moves your CI gates *inside* the agent loop, makes irreversible
actions impossible by default, and turns every recurring failure into a
gated, receipted improvement to a versioned skill library.

## Install

```text
/plugin marketplace add CyberStrategyInstitute/ai-safe2-framework
/plugin install safe2-devloop@ai-safe2
```

Then run `/devloop-setup` in your repository to generate `.devloop/config.json`
from your real build, lint, and test commands.

## What you get

| Layer | What it does | Mechanism |
|---|---|---|
| Skills (9) | TDD, debug, verify, review, plan/slice, parallel worktrees, ship, context, skill-forge | `skills/*/SKILL.md`, each with eval cases and a changelog |
| Guard | Blocks force push, `--no-verify`, pipe-to-shell, root/home deletes, hard reset, publish, and secret reads | `PreToolUse` hook, exit 2 |
| Fast gate | Single-file check after every edit (for example `ruff check {file}`) | `PostToolUse` hook |
| Stop gate | Session cannot end with changes until the configured suite passes; capped at N blocks, then it reports instead of looping | `Stop` hook |
| Signals | Redacted ledger of gate failures, guard hits, and user corrections (hashed, never stored as text) | `.devloop/ledger.jsonl`, gitignored |
| Learning | `learn` ranks recurring signals → target skills; `skill-forge` adds a failing case, drafts a candidate, runs `promote` | `/devloop-learn`, `/devloop-improve` |
| Promotion gate | Candidate must not lower the rubric score, remove an eval case, rename the skill, or add a forbidden pattern; writes a receipt; `--apply` bumps the version and changelog | `devloop.py promote` |

## The learning loop

```text
code → hooks record signals → learn → proposal → forge: add failing eval case
     → candidate SKILL.md → promote gate (receipt) → apply → draft PR → human merge
```

Nothing self-modifies silently. Every promotion leaves a receipt with the
SHA-256 of both versions, and a human merges the resulting branch.

## Before / after (rubric 1.0.0)

| Skill | Upstream before | After | Words before → after |
|---|---|---|---|
| devloop-tdd | 57.5 | 100 | 1459 → 402 |
| devloop-debug | 52.5 | 100 | 1436 → 381 |
| devloop-verify | 53.8 | 100 | 1008 → 358 |
| devloop-review | 55.8 | 100 | 2436 → 373 |
| devloop-plan-slice | 47.5 | 100 | 4239 → 359 |
| devloop-parallel | 60.8 | 100 | 4756 → 351 |
| devloop-ship | 57.5 | 100 | 1246 → 306 |
| devloop-context | 52.5 | 100 (90 at 1.0.0, promoted by the loop) | 810 → 358 |
| devloop-skill-forge | 50.0 | 100 | 12076 → 437 |

Reproduce: clone the pinned commits in `library/sources.lock.json` into one
folder named by each `checkout` field, then run
`python3 scripts/devloop.py report --sources <folder>`.

**Evidence boundary. Read this before quoting the numbers.**

- Self-assessment: the same author wrote the rubric and the remakes. Expect
  the "after" scores to be inflated against the rubric's own criteria.
- 20 of 100 points (eval cases and provenance) reward this library's file
  format. Upstreams may test skills elsewhere; excluding those two criteria,
  upstream sources score roughly 35-65 of 80.
- The rubric is structural. It does not prove a skill changes model behavior.
  `eval --behavioral` runs every eval case with and without the plugin through
  an authenticated `claude` CLI and reports `not_run` otherwise. No behavioral
  results have been recorded for 0.1.0.
- "Words" sums all merged sources for combined skills.

## Commands

| Command | Purpose |
|---|---|
| `/devloop-setup` | Generate this repo's gate config; every command is run once before it is written |
| `/devloop-eval [behavioral]` | Score the library |
| `/devloop-learn` | Ledger → `.devloop/proposals.json` |
| `/devloop-improve [skill]` | One forge pass on one proposal |

CLI: `python3 scripts/devloop.py {eval,report,learn,promote,hook} --help`.

## Configuration: `.devloop/config.json`

```json
{
  "post_edit": {"*.py": "ruff check --quiet {file}", "*.json": "builtin:json"},
  "stop_gate": ["python3 -m pytest -q -x"],
  "stop_only_if_changed": true,
  "stop_max_blocks": 3,
  "timeout_s": 300,
  "guard_extra_deny": ["terraform\\s+apply"],
  "record_prompts": false
}
```

Commands run without a shell (`shlex` split), so `{file}` cannot inject. If the
config is invalid, the defaults stay in force and a `config:invalid` signal is
recorded. If a guard hook errors, it fails closed (blocks).

## Authority

The plugin proposes, gates, and records. It never merges, releases, deploys,
or accepts risk. `promote --apply` edits only the working tree. Changes to the
rubric, the gate, or the signal map are separate, owner-reviewed PRs, and the
repo's `.claude/settings.json` sets them to `ask`.

## Credits

Remade in our own words from pinned upstream sources: obra/superpowers (MIT),
anthropics/skills and anthropics/claude-plugins-official (Apache-2.0),
Forward-Future/loop-library (MIT), and shadcn/improve (MIT). See
`library/sources.lock.json`.

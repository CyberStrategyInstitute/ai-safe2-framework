---
name: devloop-skill-forge
description: Use when creating a new coding skill, improving an existing devloop skill, acting on .devloop/proposals.json, or after the same failure, correction, or blocked command recurs across sessions. Runs a bounded, evidence-gated improve loop with champion/challenger promotion.
version: 1.0.0
sources: obra/superpowers writing-skills (MIT); anthropics/skills skill-creator (Apache-2.0); Forward-Future loop-library loopy (MIT); shadcn improve (MIT), see library/sources.lock.json
---

# Skill forge: the library's learning loop

Skills are code for agent behavior. They get the same treatment as code:
a failing case first, the smallest fix, a gate, and a receipt.

## Inputs

- `python3 ${CLAUDE_PLUGIN_ROOT}/scripts/devloop.py learn` → `.devloop/proposals.json`,
  recurring failure signatures mapped to target skills
- The current skill: `skills/<name>/SKILL.md`, `evals/cases.json`, `CHANGELOG.md`
- The user's stated correction, if any

## Loop (one proposal per pass)

1. **Pick** the top proposal. Restate the observed failure and how often it
   occurred. A proposal is a hypothesis, not proof the skill caused it.
2. **Red: add the case first.** Append an eval case to `evals/cases.json` that
   captures the failure: a realistic prompt, `must` and `must_not` regexes, and
   `expect`. Cases may be added and never deleted.
3. **Green: smallest edit.** Copy the skill to
   `.devloop/candidates/<name>/SKILL.md` and change only what closes the case:
   a rule, a red flag, a command, or a stop condition. Keep the body under the
   word budget. Remove a word for every word you add if you can.
4. **Gate:**
   ```bash
   python3 ${CLAUDE_PLUGIN_ROOT}/scripts/devloop.py promote <name> \
     .devloop/candidates/<name>/SKILL.md --rationale "<signal> x<count>: <change>"
   ```
   The candidate must not regress the rubric score, must not remove a case,
   must not rename the skill, and must have no forbidden patterns. Add
   `--behavioral` when the `claude` CLI is authenticated.
5. **Apply** only if eligible (`--apply`). This bumps the patch version and
   appends to CHANGELOG with the receipt name. Then commit on a branch and
   open a draft PR (`devloop-ship`).

## New skills

Start from a real, repeated failure, never a hunch. Write 3+ eval cases
(including one `no_trigger`) before the body. Use frontmatter with `name`,
`description` ("Use when..."), `version`, and `sources`, plus a CHANGELOG.md.

## Stop conditions

- One proposal per pass. At most 3 candidate attempts per proposal. Then
  stop and report what the gate rejected and why.
- Stop and ask the user before changing a skill's trigger description, name,
  or authority limits. Those change who and what the skill governs.
- Done when the receipt is `eligible`, the change is applied on a branch, and a
  draft PR is open. Or when the proposal is closed as not-a-skill-problem.

## Red flags

- Editing the rubric, the gate, or the signal map in the same change as a skill.
  Gate changes are a separate, owner-reviewed PR.
- Optimizing wording to the rubric's regexes instead of the failure.
- Growing a skill past the word budget "for completeness".

## Limits

Never self-modify skills in place without a receipt. Never weaken a skill's
safety or authority rules to pass a case; escalate to the owner instead. A
human merges every promotion.

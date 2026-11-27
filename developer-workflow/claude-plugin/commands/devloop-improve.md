---
description: Run one evidence-gated improvement pass on a devloop skill (add failing case, draft candidate, promote gate)
argument-hint: "[skill-name or proposal signature]"
---

Use the `devloop-skill-forge` skill for exactly one proposal: $ARGUMENTS
If no argument is given, take the top entry from `.devloop/proposals.json` (run `/devloop-learn` first if it is missing).

Follow the forge loop. Add the eval case first. Write the candidate under `.devloop/candidates/<skill>/SKILL.md`. Run the
`promote` gate and show the receipt. Only run `promote --apply` after the gate says `eligible`, and tell the user
that a human must review and merge the resulting branch.

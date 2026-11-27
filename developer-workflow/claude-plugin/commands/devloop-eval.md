---
description: Score the devloop skill library against the versioned rubric (add "behavioral" to also run eval cases through the claude CLI)
argument-hint: "[behavioral]"
---

Run `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/devloop.py" eval --json` and, if "$ARGUMENTS" contains "behavioral", add `--behavioral`.

Report one row per skill: score, version, the weakest criteria, and any blocking safety hits.
Say plainly that rubric scores are structural evidence only. If behavioral runs report `not_run`, say why and do not estimate results.

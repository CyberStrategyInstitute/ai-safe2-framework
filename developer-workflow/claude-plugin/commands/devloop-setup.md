---
description: Configure devloop gates for this repository (.devloop/config.json) from its real build, lint, and test commands
---

Inspect this repository's manifests, CI workflows, and test layout. Propose a `.devloop/config.json` containing:

- `post_edit`: glob → fast single-file check, using `{file}`, for example `"*.py": "ruff check {file}"`. Each check should finish in under 10 seconds.
- `stop_gate`: commands that must pass before a session can end with changes, for example the affected test suite and lint. Keep the total under ~2 minutes.
- `stop_max_blocks` (default 3) and `guard_extra_deny` (extra regexes for commands to block).

Run every command once and show its exit code before writing the file. Leave out any command that fails on a clean
checkout, and report it instead. Ask the user before writing. Never add commands that push, publish, or deploy.

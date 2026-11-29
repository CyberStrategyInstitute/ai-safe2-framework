# PR #430 complete security-diff review (`safe2/**`)

> **BOT-DRAFTED - requires Owner of Record confirmation.**
> Self-assessment by the authoring agent (Claude Sonnet 5.5). It is not independent
> validation, not a design approval, not a conformance claim, and not a `safe2 dev receipt`.
> Nothing here approves a merge, release, deployment, or risk acceptance. It replaces the
> partial review in [README.md](README.md) section 1 of the earlier revision.

## Subject and method

| Item | Value |
|---|---|
| Subject | PR #430, branch `csi/safe2-assess-pro` |
| Base | `origin/main` = `3dd7ecc8bc0f19a0c737f01a91b9bde68d0a20d3` (fetched 2026-11-15; the branch is linear on it, so it is also the merge base) |
| Diff reviewed | **Historical round-6 review:** `git diff origin/main...8d52acb` (the complete PR diff at that code head), including tests-first commit `b3d6e2d` and fix commits `921bcad`, `e486a26`, and `8d52acb` |
| Plane | `agent-to-tool` (local file collection) plus one opt-in outbound request to a hosted endpoint. Evidence from one plane does not validate another. |

How each file was reviewed. "Read" means read in full or, for existing files, every changed hunk
(`git diff`), in this session:

- Read in full: `manifest/collect.py` (913 lines), `manifest/post.py`, `manifest/workflow.py`,
  `manifest/heuristics.py`, the `assess.py`, `cli.py`, `contracts.py`, `discovery/assets.py` and
  `secure_io.py` diffs, `docs/ASSESS-MANIFEST.md`, and the three smaller doc diffs.
- Walked by script, not by eye: the vendored schema (closed objects, external `$ref`, length and
  count bounds, patterns). The heuristics data file was read for its secret patterns, unattended,
  memory, mode-order, `cannot_detect` and tool-category sections.
- Dynamic probes run here (scratch directories outside the repo): the frontmatter `KeyError`
  (before and after), the mode-masking case (before and after), an inheriting agent with no
  settings, and secret-pattern timing on 2 MB single lines (worst case about 1 s, linear).
- Not done: independent line-by-line review by a human, fuzzing of the frontmatter reader, dynamic testing against the hosted service, a dependency audit, an
  installed-wheel run, independent review.

## Current code review refresh (code head `915cc0a`)

This refresh is bound to full code SHA
`915cc0a0d8c3deda507f72e5cbac256b97403afd`. The final delta corrects Windows secure file
publication while preserving the no-replacement ancestor guarantee: directory handles allow child
write sharing but continue to withhold delete sharing. The Windows hard-link path avoids the
unsupported `follow_symlinks` keyword on Python 3.14, while POSIX retains directory-relative,
no-follow publication.

The installed-wheel qualification now performs a secure write/read round trip on Windows, Linux,
and macOS. Hosted qualification passed for Windows Python 3.11 and 3.14, and the complete hosted
CLI/AISM, CodeQL, security, packaging, and consistency matrix passed at this code head. The
[final-head staging acceptance](staging-acceptance-2026-11-29.md) then completed the same Windows
manifest path and received an applied Tarvin staging result. No Critical, High, or Medium finding
was introduced by this correction. This remains bot-drafted review evidence, not independent human
approval.

### Historical code review refresh (code head `fc46b5e`)

This refresh is bound to full code SHA
`fc46b5ef03f91691b382c532b4b0038702312c86`, produced after the M1 fix. It is the last code
revision assessed here; the later documentation-only commit does not change the code. This is a
BOT-DRAFTED self-review, not independent human review, signing, production acceptance, merge
approval, or a conformance claim.

- Strict SSE handling remains fail-closed: multiline `data:` event fields are joined before JSON
  decoding, while comments and empty keep-alives remain accepted; malformed or truncated events
  produce `bad_response`. The existing SSE regression tests pass in the full suite.
- Bundle verification still checks receipt integrity, external-manifest contract, and the bounded
  external byte digest. M1 now also recomputes the complete external artifact record from those
  same bounded bytes, preserves the absolute display path, and rejects any record mismatch. The
  valid external-record test and tampering cases for `bytes`, `status`, `schema_version`,
  `structural_validation`, `validation_error_count`, and `integrity_verification` pass after the
  run-manifest summary and seal are recomputed.
- CLI terminal encoding remains enforced at the exception boundaries for hostile paths, newlines,
  workflow-command text, and terminal escapes. The existing CLI regression tests pass; M1 does not
  alter this boundary.
- Current validation was observed with `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q
  tests/test_evidence_manifest.py -k 'external_manifest_record' -rs` (**7 passed, 22 deselected**),
  the focused manifest suite (**1,198 passed**), and the required full suite (**2,442 passed, 8
  skipped**). Ruff, changed-scope mypy, and `git diff --check` also passed. Repository-wide mypy
  remains non-green with 12 pre-existing errors in 9 untouched files.

No additional Critical, High, or Medium code finding was identified in this bot-drafted refresh.
Open asks remain: independent human review, named review of `manifest-heuristics-v1.json`
(`draft-unreviewed`), human design approval, manifest signing/key custody, hosted production
acceptance, and the final revision-bound development receipt.

Dimensions: **IV** input validation, **PH** path handling, **NT** network/TLS, **DS**
deserialization, **SP** subprocess/exec, **SC** secret handling, **FM** failure modes.
"N/A" = the dimension does not occur in that file.

## Findings

| ID | Severity | Finding | Disposition |
|---|---|---|---|
| F1 | Low | `_parse_frontmatter` raised an uncaught `KeyError` (traceback, exit 1) for an agent file with a bare `tools` / `disallowedTools` line before a list item. No manifest was written (fail closed by accident), but the failure was not reported or handled. | **Fixed** `1812025`. Red first: 5 of 7 new unit cases and the 1 CLI case failed at `5ee98fe` (re-run against the old module: 5 failed, 2 passed; the 2 that passed are must-accept guards). Now a named collection failure. |
| F2 | Medium | An unrecognized `permissions.defaultMode` (for example `dontAsk`) ties with `bypassPermissions` in the mode ranking, and `max()` kept the first of the tie. With `settings.json` = `dontAsk` and `settings.local.json` = `bypassPermissions` the manifest reported mode `other` and `runs_unattended: false`: a favourable under-report that depended on file-name order. | **Fixed** `879b022`: a known mode wins the tie. Red first: 1 of 2 orderings failed at `5ee98fe` (the other is a guard). |
| F3 | Medium | An agent with no `tools:` line reports `tools: []` and every capability flag false when no settings `allow` rules or MCP servers exist (reproduced). In Claude Code an omitted `tools:` inherits the main thread's tools, so such an agent can include `Task`, `Bash`, `Write`, or web tools. This conflicts with "when the CLI cannot tell, it writes the unfavourable value". Only the local notes record `tools_inherited: true`. | **Fixed** `1f5d2d6` (Codex review M1 at `9c9fea5`). An undeclared tool set is now unknown: the four tool-derived flags are written `true` for every harness until `tools:` is declared, and denies cannot lower them. No built-in names are invented; the heuristics file is unchanged. Red first: 6 of 6 new collector tests and the golden planted-flags test failed before the fix. The named heuristics reviewer should still confirm this rule (open decision 3). |
| F4 | Low | `clean_text` strips only C0/C1 control characters. Bidirectional-override and zero-width characters in server text pass through to the terminal. The earlier note and `ASSESS-MANIFEST.md` said "None known". | **Not changed.** The server is the one the user authenticated to; residual only. The claim is corrected in `ASSESS-MANIFEST.md`. |
| F5 | Low | `parse_heuristics` validates `tool_categories`, `approval_point_categories` and the two secret patterns but not `unattended`, `memory`, `permission_mode_order`, `cannot_detect` or the `placeholder_*` keys. A damaged packaged file surfaces as a `KeyError` at collection. | **Not changed.** Packaged, reviewed data; not user-reachable. |
| F6 | Low | `post_manifest` has per-read timeouts (connect 10 s, others 30 s) but no overall deadline; a server that sends one byte per 29 s can hold the command open until the 1 MiB cap. | **Not changed.** Opt-in, user-authenticated endpoint; bounded by size. |
| F7 | Low | The agent name falls back to the file stem unfiltered. A stem over 200 characters or a path over 512 fails schema validation (closed, with a message); control characters in a file name are JSON-escaped and sent as a name. | **Not changed.** Fails closed or sends only a name. |
| F8 | Info | `collect.py` imports the private `scanner.scanner._KNOWN_SECRET`. `scanner` is packaged in the wheel (`pyproject.toml` `packages`), so it resolves, but a rename in `scanner` would break `assess` at import time. | Not changed. |
| F9 | Info | `--post` with no key exited 0 while printing a manual call. | **Fixed** `8d52acb`: explicit `--post` returns nonzero, reports `skipped_no_key`, sends nothing, and retains the manual call. |
| F10 | Info | A symlinked `~/.claude` (dotfile managers) fails `--manifest` closed every time. Documented. | Usability limit. |
| F11 | Info | `httpx` honours `HTTPS_PROXY` and `SSL_CERT_FILE`. Same-host user control; documented for the proxy. | Residual. |
| F12 | Info | `write_new_atomic`: if the staging unlink fails with an `OSError` while another exception is in flight and nothing was published, the unlink error replaces it. The behaviour predates this PR (only the published case is new). | Not changed. |
| R6-M1 | Medium / C3 | Unknown enum-like permission modes could be the only mode and leave `runs_unattended` false. | **Fixed** `921bcad`; red-first tests cover frontmatter, settings, misspelling, and known-safe modes. |
| R6-M2 | Medium / C7 | Project and user discovery could process one physical file twice when the root was the user home. | **Fixed** `921bcad`; canonical absolute-path deduplication gives user scope/display precedence. |
| R6-L1 | Low / C3 | Explicit `--post` without a key could exit successfully without recording anything. | **Fixed** `8d52acb`; docs and human/JSON CLI tests agree on nonzero. |
| R6-L2 | Low / C6 | The schema description omitted the `~/` user-level form emitted by the collector. | **Fixed** `8d52acb`; schema, parity assertion, and docs describe both forms. |
| R6-G-P1a | High / C7 | A named pipe could block in `read_regular_bounded` before the regular-file check. | **Fixed** `e486a26`; `lstat`, `O_NONBLOCK`, post-open `fstat`, and a timed collection test reject it without hanging. |
| R6-G-P1b | High / C3 | Ask rules were converted to whole-category approval points without checking the agent's available tools. | **Fixed** `921bcad`; approval requires every available declared tool in the category, and undeclared tools produce no positive point. |
| R6-G-P2 | Medium / C3 | Each SSE `data:` line was parsed as a separate JSON message. | **Fixed** `8d52acb`; event data lines are joined before JSON parsing and covered by a multiline event test. |

## File-by-file

| File | What was checked | Verdict |
|---|---|---|
| `safe2/commands/assess.py` | **IV** consent (`--scan-content` and `--inspect-config`) checked before any read, write or send; `--manifest-out`/`--post` rejected without `--manifest`; malformed key rejected before the assessment runs and never echoed. **PH** target resolved; output paths pass through `write_new_atomic`. **NT** only calls `post_manifest` when `--post` and a key exist; no key means nothing sent. **DS** N/A. **SP** none added. **SC** key read from `os.environ` only, never an option; JSON output carries only redacted server fields. **FM** each failure class is named (cleanup, collection, validation, post); the bundle is kept and no manifest is left; exit 1 when the server did not record it. | Pass. F1 was reachable through this command as a traceback; fixed in `collect.py`. F9 observation. |
| `safe2/cli.py` | **IV/PH/NT/DS/SP/SC** N/A: registration rename (`assess_project` to `assess_command`) and one help line. A repository-wide search found no other importer of the old name. **FM** N/A. | Pass. |
| `safe2/contracts.py` | **DS** one schema-registry entry; validation builds a local-only `referencing` registry, so a `$ref` cannot be fetched remotely, and the vendored schema has no external `$ref`. Violations carry paths, not values. **IV/PH/NT/SP/SC** N/A. **FM** invalid manifest raises `ManifestValidationError`. | Pass. |
| `safe2/data/aisafe2-project-manifest-1.schema.json` | **IV** every object closed (`additionalProperties: false`, scripted check); bounds present: names 1-200, tools 500, agents/servers/hooks 200, config files 500, paths 512, mode 64; digests patterned. Enums for transport, auth and approval points. **DS** no external `$ref`. Other dimensions N/A. | Pass. Equality to the hosted schema is pinned by a test that skips when no server checkout is available (not run here). |
| `safe2/data/manifest-heuristics-v1.json` | **IV** secret regexes use bounded quantifiers except one linear tail; probed on 2 MB single lines, worst about 1 s. **SC** placeholder prefixes and words reduce false positives only. **FM** F5. Status `draft-unreviewed`. | Pass with caveat: needs a named human reviewer; F3 concerns its use. |
| `safe2/discovery/assets.py` | **IV/PH** `extra_classifier` runs only for files the built-in classes do not recognize; the walk is the existing one (no symlink following, `max_files` bound). Default `None` leaves existing inventories unchanged. **FM** truncated inventory is made fatal by the caller. Other dimensions N/A. | Pass. |
| `safe2/secure_io.py` | **PH** hard-link publish without overwrite, symlink ancestry rejected before and after `mkdir`, `O_EXCL` staging with random name, mode 0600. **FM** new `PublishedCleanupError` separates "published, cleanup failed" from "not written"; the caller keeps the output. F12. **DS/NT/SP/SC** N/A. | Pass. |
| `safe2/manifest/__init__.py` | Docstring only. | Pass. |
| `safe2/manifest/collect.py` | **IV** hand-written frontmatter reader rejects what it cannot read unambiguously; unknown enum modes are unfavorable; approval points require complete declared-tool coverage. **PH** canonical source deduplication gives user scope precedence; reads go through `read_regular_bounded`; discovery uses the bounded inventory. **FM** incomplete collection raises and truncation, over-limit counts, unreadable files, and non-regular inputs fail closed. | **Pass for the reviewed code head**; remaining heuristics interpretation requires human review. |
| `safe2/manifest/heuristics.py` | **IV** structural validation of categories, approval mapping and patterns; `re.compile` errors mapped to `HeuristicsError`. **DS** `json.loads` of packaged bytes. F5. **PH** `importlib.resources`. Others N/A. | Pass with F5. |
| `safe2/manifest/post.py` | **IV** key must start `as2k_` and hold no whitespace, rejected without echo; request over 1 MiB refused locally. **PH** N/A. **NT** fixed `https` endpoint (`http` only for loopback, hostname parsed with `urlsplit`), no redirects, TLS verification left at the `httpx` default, connect/read timeouts, one retry only on connect failure or connect timeout, response read as a stream and capped at 1 MiB after decoding (so a compressed bomb is counted). F6, F11. **DS** reply decoded as JSON or event-stream, depth overflow mapped to `bad_response`; `applied` must be a literal boolean. **SP** none. **SC** key is only in the `Authorization` header, never in an exception message (only the exception type name is kept); every reply string, key and list item is redacted before truncation. **FM** every outcome has a status; only `applied: true` exits 0. F4. | Pass. F4 and F6 low residuals. |
| `safe2/manifest/workflow.py` | **PH** `--manifest-out` made absolute, rejected if it equals the notes path; both writes use `write_new_atomic` (no overwrite, no symlink ancestry). **FM** notes first, manifest last; a failed manifest write removes only the notes this run created, never an earlier run's; published-but-unlinked is re-raised, not swallowed. **IV** validation before any manifest byte. **NT/DS/SP/SC** N/A. | Pass. |
| `safe2/README.md`, `safe2/docs/README.md`, `safe2/docs/UNIFIED-ASSESSMENT.md` | One-line link or sentence additions; the `UNIFIED-ASSESSMENT.md` wording states the one opt-in network exception. All dimensions N/A. | Pass. |
| `safe2/docs/ASSESS-MANIFEST.md` | Claims checked against code: consent order, exit codes (0 only when `applied` is true; explicit no-key `--post` exits 1), redaction, retries, limits, fail-closed list, `tools:` inheritance, user-home deduplication, approval coverage, and atomic-write behaviour. | Pass for the reviewed code head. |

## Conclusion (self-assessment)

Round 6 fixed the Codex M1/M2/L1/L2 findings and Greptile P1/P2 findings with tests written red
first. This is a bot-drafted self-assessment and does not replace independent human review,
dynamic hosted-service testing, a dependency audit, or the Owner of Record's confirmation.

Owner of Record confirmation: _(blank: for Vincent)_

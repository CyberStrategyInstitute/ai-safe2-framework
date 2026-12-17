# PR #430 `safe2 assess --manifest`: security review, rollback runbook, test evidence

> **Owner decision recorded on 2026-11-30.**
> Originally self-assessed by Claude and refreshed by Codex. This is not independent validation,
> a conformance claim, or a `safe2 dev receipt`. The separate owner decision approves the design,
> release, merge, and production promotion with the recorded deferrals.

## Decision record

| Item | State |
|---|---|
| Subject | PR #430, branch `csi/safe2-assess-pro` (CLI `safe2 assess --manifest`, collector, post client, schema, docs, tests) |
| Delivery shape / risk | `architectural` / `critical`, from `safe2 dev plan`: [development-evidence.md](development-evidence.md) section 1 ([plan source](dev-plan-source.json), [owner-approved plan](development-plan-approved.json), exit 0 `ready`, retroactive). Risk equals the policy floor for `safe2/**` |
| Human design approval | **APPROVED by Vincent on 2026-11-30:** [owner decision](owner-release-decision-2026-11-30.md) |
| Revision-bound evidence note | [development-evidence.md](development-evidence.md) section 3. A `safe2 dev receipt` was **not produced**; see [Receipt status](#receipt-status) |
| Owner of Record decision | Approve design, threat model, and heuristics; defer signing and stable IDs; authorize merge and production promotion |
| Decision date | 2026-11-30 |

## Current code-revision validation (code head `89d0f40`)

The [MCP-4 executable-integrity follow-up](mcp4-integrity-follow-up-2026-11-30.md) records the
project-scoped executable lock, final hosted checks, staging acceptance, and clean local rerun at
exact code head `89d0f40b757313548e6d085d915f7ea7007564a0`.

| Gate | Evidence observed at or explicitly bound to the named revision |
|---|---|
| Required local suite | **PASS:** `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs tests/ scanner/tests/` produced **2475 passed, 8 skipped**. |
| Repository-wide typecheck | **NOT GREEN:** `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m mypy safe2` reported 12 pre-existing errors in 9 untouched files; no repository-wide typecheck pass is claimed. |
| L1 no-key regression | **PASS:** Both targets report the missing environment variable and retain the local manifest without sending. Text and JSON omit the manual posting command. The hostile-path regression checks terminal escaping on the no-key path. |
| M1 contract regression | **PASS:** `tests/test_challenge_integrity.py` round-trips valid and rejected challenge runs, comparisons, bundles, and sources. Rejected artifacts stay invalid in a schema-valid, verifiable inventory. |
| Hosted checks | **PASS:** Python 3.11 through 3.14, installed wheels on Linux/macOS/Windows, CodeQL, security, NEXUS, schemas, generated freshness, and repository consistency |
| Staging acceptance | **PASS:** HTTP 200, `status: ok`, `applied: true`, verified MCP executable pin, no gaps or conflicts. [MCP-4 follow-up](mcp4-integrity-follow-up-2026-11-30.md) |
| Production promotion | **PASS:** production returned HTTP 200, `status: ok`, and `applied: true` on 2026-12-01. See [production acceptance](production-acceptance-2026-12-01.md) |

These results prove only the checks and behavior observed for the listed inputs at the exact
framework code head and the separately identified production deployment. They do not prove
manifest provenance, heuristic correctness, or results for a real customer repository.

## Historical release-qualification record (code head `fc46b5e`)

An earlier record was bound to
`fc46b5ef03f91691b382c532b4b0038702312c86`. Its local Linux suite was **2,442 passed, 8
skipped**, but hosted results and final-head staging acceptance had not yet been observed. Those
results predate the Windows corrections at `915cc0a` and the current code revision `8814fa9`.

## Historical release-qualification record (code head `512a3ee`)

An earlier record was bound to
`512a3ee953a3d467d8e7e158f804f700f495f952` and is retained as historical evidence only. Its
hosted CI, clean-wheel, security, and consistency results, and its **2,401 passed, 8 skipped**
local suite, do not establish results for the later code revisions `fc46b5e`, `915cc0a`, or
`814ec77`.

## Historical release-qualification record (code head `d9e6aa9`)

The following record is retained as historical evidence and is not current status. It was bound
to exact code/test head `d9e6aa9cdbe3d327ba9af8b197b77378b2076b05`; its hosted evidence was
[run 45995284194](https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/45995284194),
and its local Linux full suite was **2,199 passed, 8 skipped**. At that head, the hosted run also
reported the clean-wheel matrix and the listed security and consistency checks as passing.
Those results remain valid only for `d9e6aa9`, not for the later code head documented above.

The Tarvin staging acceptance was a separate, later integration record: its own file names
framework `b33bf53f9b0240391f1e66f680f9aac2a235b1fd` and validated implementation
`aedcfd330989bc27d5364b3dc2459534ebe758c5`. It must not be attributed to `d9e6aa9` or
`512a3ee`; this is historical and not current status.

## 1. Security review of the PR diff (self-assessment)

The earlier round-six review is wholly historical. The current bot-drafted review is
[security-diff-review.md](security-diff-review.md), pinned to merge base
`64e816688941606ce0b37fca60a4ffa2ede87395` and last code revision
`8814fa951e3f8cd653a3866dd72beff32507d60e`. It enumerates all **25** changed `safe2/**` paths
and all **14** changed `scripts/`/`tests/` paths, with a security note for each. The owner’s
later documentation commits do not change that code scope. Human design approval, independent
human review, and heuristics-catalog review remain open. The condensed table below is a summary;
the pinned review governs its current-scope details.

| Area | Observation | Evidence | Residual risk |
|---|---|---|---|
| Consent | `--manifest` stops before any read, write, or send unless `--scan-content` and `--inspect-config` are on the command line; `--post` is a separate opt-in | `tests/test_assess_manifest_cli.py` | `--post` is per-run consent; `privacy.network_export` is not consulted (open decision 4 in `ASSESS-MANIFEST.md`) |
| Data minimisation | Manifest carries names, flags, counts, and digests; schema rejects unknown keys | schema + sentinel tests in `test_assess_manifest_collect.py`, `_cli.py`, `_schema.py` | A tool/agent name or a short `.env` digest can still expose low-entropy secrets |
| Reads | Bounded reader, symlinks rejected, `doctor` locations only; unreadable or unparseable config fails the run | `safe2/secure_io.py`, collector tests | Existing assessment steps keep their own reads |
| Fail-closed collection | Unreadable/ambiguous agent frontmatter fails collection instead of yielding a favourable flag (this update closes two gaps, see §4) | `tests/test_assess_manifest_frontmatter.py`, `_collect.py` | Hand-written frontmatter reader (no YAML dependency): it rejects rather than guesses, so valid-but-unusual YAML stops `--manifest` |
| Credential handling | `SAFE2_MCP_PRO_KEY` from environment only; never an option, file, log, or output; server echoes redacted | `safe2/manifest/post.py`, `tests/test_assess_manifest_post.py` | Same-host process-environment reader; a server that re-encodes the key before echoing it is not detected |
| Network | One POST to a fixed `https` endpoint, no redirects, size limits (1 MiB), one retry on connect failure only; collection opens no connection (tests patch `socket`) | `post.py`, post tests, [final-head staging acceptance](staging-acceptance-2026-11-29.md) | A user-set `HTTPS_PROXY` routes the request. Staging acceptance is revision-bound and does not establish production behavior |
| Output safety | Server text stripped of control characters and truncated | post tests | Bidirectional-override and zero-width characters are not stripped (F4) |
| Authenticity | Manifest is **unsigned**; the server trusts `generator.name` | documented | Any client can claim to be the CLI. Signing is an open decision; no key was created |
| Flag heuristics | `manifest-heuristics-v1.json` is `owner-reviewed` | heuristics tests and [owner decision](owner-release-decision-2026-11-30.md) | Heuristics remain fallible signals, not proof |
| Atomic write | Notes first, manifest last; failure leaves no manifest; published-but-unlinked staging file reported distinctly | `tests/test_secure_io_publish.py`, CLI tests | Leftover `.tmp` needs manual removal in the one reported case |
| Dependencies | No new third-party dependency in the PR; `httpx` and `jsonschema` were already declared | `git diff origin/main...HEAD -- pyproject.toml` is empty | No dependency-audit tool was run |

Not covered by this self-assessment: independent human review, fuzzing of the frontmatter reader, a
signed manifest, a real-customer manifest, or a production-readiness claim. Hosted clean-wheel,
dependency, security, and consistency evidence recorded for `915cc0a` remains bound to that
historical code revision. The deployment-smoke and synthetic live-post evidence is the separate,
older revision-bound acceptance record.

## 2. Rollback / recovery runbook

The feature is additive and opt-in. Nothing runs unless a user passes `--manifest`.

**Before merge (PR still draft).** Do nothing to `main`. Stop by leaving the PR draft or closing it.
Reverting is deleting the branch; no deployed artifact exists.

**After merge, before a release.** Revert the merge (or squash) commit through a new PR
(`git revert -m 1 <sha>` for a merge commit, plain `git revert <sha>` for a squash commit).
The entire commit defines the rollback scope. From the PR branch, run
`git diff --name-only 64e816688941606ce0b37fca60a4ffa2ede87395..HEAD` to list the files in each
of the affected groups below.

- CLI and assessment modules in `safe2/assessment.py`, `safe2/cli.py`,
  `safe2/commands/assess.py`, `safe2/contracts.py`, `safe2/secure_io.py`, and
  `safe2/discovery/assets.py`.
- Collection, publication, and evidence modules in `safe2/manifest/` and `safe2/evidence/`.
- The `safe2/data/` changes include seven schemas and the owner-reviewed heuristics catalog.
  - `aisafe2-project-manifest-1.schema.json`
  - `external-manifest-receipt-v1.schema.json`
  - `manifest-collection-notes-v1.schema.json`
  - `manifest-collection-status-v1.schema.json`
  - `manifest-heuristics-v1.schema.json`
  - `partial-manifest-publication-receipt-v1.schema.json`
  - `run-manifest-v1.schema.json`
  - `manifest-heuristics-v1.json`
- Documentation, assessment records, and navigation in `safe2/docs/`, `safe2/README.md`,
  `docs/`, and `PAGE_MAP.md`.
- Release verification in `scripts/`, regression coverage in `tests/`, and the fixture
  exception in `.gitleaksignore`.

**After a CLI release.** Publish a fixed or reverted version through the normal release owner; do
not delete or overwrite a published package version. Users can stop using the feature without a
release: omit `--manifest` and `--post`, or unset `SAFE2_MCP_PRO_KEY`.

**After a `--post` reached the hosted service.** The hosted record is owned by the service
operator. Ask the operator to delete the snapshot; this repository cannot recall a posted
manifest. Rotate the Tarvin key if it may have been exposed (`as2k_...`), through the key owner.

**Local clean-up.** Evidence bundles are written under the chosen `--output-dir`; delete the
bundle, and any leftover `.aisafe2-project-manifest-1.json.*.tmp`, by hand.

**Verification after any rollback.** `safe2 assess .` still runs without `--manifest`;
`python -m pytest tests/ scanner/tests/`; `python scripts/check_agent_manifest.py`.

Decision owner for rollback: Vincent, recorded in the [owner decision](owner-release-decision-2026-11-30.md).

## 3. Test evidence

Current, revision-bound local results for exact code head
`8814fa951e3f8cd653a3866dd72beff32507d60e` are **2475 passed and 8 skipped** in the required
suite and are detailed in [development-evidence.md](development-evidence.md) section 0. The
challenge run-manifest round-trip regression passes at that code head; the repository-wide
typecheck remains non-green with the pre-existing errors listed there.

The historical `d9e6aa9` counts and limitations remain in the historical record in
[development-evidence.md](development-evidence.md), and must not be read as current results.

What these prove: the listed behaviours were observed under these inputs. The later
[final-head staging acceptance](staging-acceptance-2026-11-29.md) proves the named staging endpoint
accepted one synthetic CLI manifest. Neither record proves that the heuristics are correct.

## 4. Historical update (review findings against 6aa07ef)

| Finding | Source | Result |
|---|---|---|
| `_parse_frontmatter` returns partial results when the closing `---` is past the 200-line limit | Greptile P1, `collect.py:330` | **Already fixed before this update**, in `672d4c9` (comment was raised on `31680d2`). Verified at `6aa07ef` by neutralising the `if not closed:` raise: three tests fail (`test_frontmatter_past_the_line_limit_fails_closed_instead_of_dropping_fields`, `test_frontmatter_that_never_closes_fails_closed`, `test_the_closing_delimiter_on_line_200_is_accepted_and_on_line_201_is_rejected`); restored, all pass. No code change and no new test needed; the existing tests cover a long `description` pushing `tools:`/`permissionMode:` past the limit and a missing delimiter. |
| `_scan_flow` ignores an unmatched `)` | Codex L1, `collect.py:182-188` | **Fixed** in `43963bb`, docs in `341cc45`. 29 new tests, written red first (22 failed at `6aa07ef`; of the other 7, 5 are must-accept guards and 2 were already rejected), green after. |
| Missing human design-approval record and revision-bound receipt | Codex I1 | **Drafted here**, labelled BOT-DRAFTED. Owner decision left blank. Receipt pending. |
| Security review partial (M2) | Codex cross-review at `5ee98fe` | **Replaced** by [security-diff-review.md](security-diff-review.md); two defects fixed (`1812025`, `879b022`). |
| Critical-route development evidence (M1) | Codex cross-review at `5ee98fe` | **Added**: [development-evidence.md](development-evidence.md) with `safe2 dev plan` output; human design approval left OPEN for the Owner of Record. |

Design calls for finding 2:

- Depth never goes below zero (a negative depth would stop commas splitting and change both quote
  readings); an unmatched `)` is reported as depth `-1` and rejected where an unclosed `(` already was.
- Block-list items are never split, so the only check they get is the balance check in
  `_strip_comment`. This also newly rejects an unclosed `(` in a block-list item
  (`- Bash(echo`), which was previously read as `Bash`.
- A stray `)` counts only when both quote readings see it. `Bash(echo ")")` is read the same way
  under both readings and stays accepted (an existing positive test); loosening that would have
  meant editing a test, tightening past it would have rejected unambiguous input.
- A quoted entry may hold an unmatched parenthesis (`["Bash(echo))", Task]`): quoting the whole
  entry is the documented escape hatch.

## Receipt status

`safe2 dev receipt PLAN SOURCE` requires a plan and a receipt source that record the final
revision, reviews, and the decision owner's inputs. The plan now exists
([development-plan.json](development-plan.json), `review_required`). No human decision or review
artifact exists yet, and a receipt generated now would manufacture one; see
[development-evidence.md](development-evidence.md) section 4. **Pending**; produce it against the
final head after the Owner of Record decides. A receipt is decision evidence, never merge authority.

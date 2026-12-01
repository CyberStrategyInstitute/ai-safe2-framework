# PR #430 current-scope security-diff review

> **BOT-DRAFTED security review; owner decision recorded on 2026-11-30.**
> This remains a self-assessment by the authoring agent, not independent validation, a
> conformance claim, or a `safe2 dev receipt`. The separate owner decision approves the design,
> merge, release, and production promotion with the recorded deferrals.

## Subject and method

| Item | Value |
|---|---|
| Subject | PR #430, branch `csi/safe2-assess-pro` |
| Merge base | `64e816688941606ce0b37fca60a4ffa2ede87395` |
| Last code revision | `89d0f40b757313548e6d085d915f7ea7007564a0` |
| Diff reviewed | `git diff 64e816688941606ce0b37fca60a4ffa2ede87395..89d0f40b757313548e6d085d915f7ea7007564a0` |
| Scope observed | 28 changed `safe2/**` paths and 15 changed `scripts/` or `tests/` paths |
| Enforcement planes | `agent-to-tool` local collection and the opt-in outbound hosted request; one plane does not validate the other |

Codex self-reviewed the L1 delta and audited the PR diff against C1–C8, using the review of
`32bd8c603fe49be3767befb45138ef6e5988b7ef` as the baseline. The per-file inventory
carries forward the prior bot-drafted review of the PR's earlier changes. The owner
documentation commits `26de1d5` and `54e1991` remain in the branch history.

## Current validation

Observed from the worktree at code revision `8814fa9`:

- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs tests/ scanner/tests/` — **2475 passed, 8 skipped**, exit 0. The skips are four Windows device-namespace cases and four tracked symlinked-venv capture limitations.
- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m mypy safe2` — **exit 1**, 12 pre-existing errors in 9 untouched files; no repository-wide typecheck pass is claimed.
- Changed-code mypy, Python Correctness Lint, and the six focused no-key cases passed. The regression reproduced four failures before the fix.
- The final documentation revision must also pass `git diff --check 64e816688941606ce0b37fca60a4ffa2ede87395..HEAD`.

These are local observations, not hosted CI or independent human review. The current code result
does not make heuristic output proof. The owner review of
`safe2/data/manifest-heuristics-v1.json` is recorded in
[`owner-release-decision-2026-11-30.md`](owner-release-decision-2026-11-30.md).

## C1-C8 assessment

| Class | Result |
|---|---|
| C1 — revision-bound evidence | The local review and file inventory are pinned to the full merge base and code revision `8814fa9`. The PR-body refresh was resolved for `fd5dd20`, with hosted checks counted separately for that head. |
| C2 — claims and limitations | **Constrained:** this document keeps human review, signing/key custody, production acceptance, merge authority, and the final development receipt open. |
| C3 — strict contracts and fail-closed behavior | **M1 addressed at `814ec77`.** Rejected challenge JSON is retained as invalid evidence in a verifiable inventory. Verification failures have closed reason codes. |
| C4 — retry, concurrency, publication | No new issue identified in the current code diff; secure publication, retry, and partial-publication paths have adversarial tests listed below. |
| C5 — authenticity and authority | Unsigned manifest and draft heuristic boundaries remain explicit; no signing key or human authority is claimed. |
| C6 — routing, schemas, documentation | `scripts/classify_pr_change.py` routes the PR as `solution`; the guide is included in the executable-surface route under `safe2/**`. The final diff must pass the whitespace check. |
| C7 — path, network, and resource bounds | Bounded reads, pinned secure-I/O ancestry, fixed targets, deadlines, and identity checks are covered by the changed code and tests below. |
| C8 — output safety | **L1 fixed at `8814fa9`.** The missing-key output uses allowlisted environment variable names, sends the manifest path through `_terminal_text`, and carries machine fields through JSON encoding. The CLI and guide no longer offer the manual curl path. Authenticated posts continue through strict reply validation and redaction. |

## File-by-file current-scope review

Each note below is derived from the corresponding changed hunk or added file in
`64e8166..8814fa9`; “N/A” means the file has no executable security boundary.

### `safe2/**` (25 paths)

| File | Security note |
|---|---|
| `safe2/README.md` | Adds the manifest workflow reference; no executable behavior. |
| `safe2/assessment.py` | Adds opt-in manifest collection to the sealed assessment inventory, rejects bundle-contained external outputs, bounds recovery reads, and records only an identity-bound partial receipt after publication failure. |
| `safe2/cli.py` | Renames the registered assess command and adds one manifest help example; no new parsing or authorization logic. |
| `safe2/commands/assess.py` | Enforces consent and target-specific credentials. On a missing key it exits 1, escapes the displayed manifest path, and prints rerun guidance. JSON reports `skipped_no_key` with `sent: false` and drops `manual_call`. |
| `safe2/contracts.py` | Registers the new manifest and receipt schemas in the local-only schema registry; invalid artifacts fail through the existing validation exception. |
| `safe2/data/aisafe2-project-manifest-1.schema.json` | Closes the project-manifest object, bounds names/counts/paths, constrains transports and auth, and keeps secret findings as counts rather than values. |
| `safe2/data/external-manifest-receipt-v1.schema.json` | Defines the external path and manifest digest binding plus the receipt integrity digest; unknown fields are rejected. |
| `safe2/data/manifest-collection-notes-v1.schema.json` | Separates local collection explanations from the hosted manifest and constrains their top-level shape; notes are not treated as authorization. |
| `safe2/data/manifest-collection-status-v1.schema.json` | Makes requested/completed/failed status explicit and closed; it cannot silently become a successful collection. |
| `safe2/data/manifest-heuristics-v1.json` | Adds the packaged classification rules and labels them `owner-reviewed`; these are heuristics, not proof. |
| `safe2/data/manifest-heuristics-v1.schema.json` | Requires the heuristic categories, detectors, and secret-pattern structure with closed objects and typed arrays. |
| `safe2/data/partial-manifest-publication-receipt-v1.schema.json` | Constrains recovery receipts to a partial state, publication phase, bounded paths, and a manifest digest; it does not assert successful cleanup. |
| `safe2/data/run-manifest-v1.schema.json` | Keeps the per-type verification contracts and adds a closed failure shape with bounded reason codes and invalid artifact and integrity status. Parse rejection requires unavailable structural validation. Legacy source records remain supported. |
| `safe2/discovery/assets.py` | Adds an optional classifier for otherwise-unclassified assets without changing the default inventory walk; existing traversal bounds remain in force. |
| `safe2/docs/ASSESS-MANIFEST.md` | Directs users with a missing key to set the named environment variable and rerun the CLI. The posting guide attributes validation and redaction to the CLI and records the 1 MiB caps and 30-second deadline. |
| `safe2/docs/README.md` | Adds navigation for the manifest guide; N/A for executable security. |
| `safe2/docs/UNIFIED-ASSESSMENT.md` | Records the opt-in manifest/network boundary; N/A for executable security. |
| `safe2/evidence/manifest.py` | Strictly parses identified challenge inputs before schema validation and inventories rejected bytes with an invalid record. It records decoder errors when the version cannot be read. It also checks manifest counts and paths, re-reads bounded bytes, and recomputes external artifact metadata. |
| `safe2/manifest/__init__.py` | Adds the manifest package surface and documentation only; N/A for an independent boundary. |
| `safe2/manifest/_json.py` | Provides strict JSON parsing used for duplicate-key, non-finite-number, and bounded reply handling; malformed input fails closed. |
| `safe2/manifest/collect.py` | Collects only bounded, known project/user locations, rejects ambiguous frontmatter, symlinks, special files, malformed configs, incomplete inventories, and undeclared favorable tool assumptions. |
| `safe2/manifest/heuristics.py` | Loads packaged heuristics through resources, validates the full structure, and maps malformed rules to a collection failure rather than guessing. |
| `safe2/manifest/post.py` | Replaces manual request generation with a notice that names the selected target's key. The authenticated CLI path uses fixed HTTPS targets, separate keys, bounded I/O, one connect retry, strict JSON-RPC/SSE reply binding, identity validation, literal `applied: true`, and redaction before display. |
| `safe2/manifest/workflow.py` | Validates before writing, publishes notes before the manifest, uses no-overwrite atomic writes, cleans invocation-owned sidecars, and preserves a typed published-but-cleanup-failed state. |
| `safe2/secure_io.py` | Pins directory ancestry during reads and publication, rejects links/reparse points and non-regular files, uses exclusive staging, and distinguishes successful publication from staging-cleanup failure across POSIX and Windows paths. |

### `scripts/` and `tests/` (14 paths)

| File | Security note |
|---|---|
| `scripts/check_release_installation.py` | Extends installed-wheel qualification with a real secure write/read round trip; it does not weaken the existing release checks. |
| `tests/assess_manifest_support.py` | Provides bounded temporary-project fixtures and controlled command helpers for manifest tests; fixture inputs are local and synthetic. |
| `tests/test_assess_manifest_cli.py` | Covers consent, target/path guards and atomic cleanup. No-key regressions cover production and staging, socket prohibition, exit status, absence of a command in both output formats, and hostile-path escaping. |
| `tests/test_assess_manifest_collect.py` | Covers fail-closed collection, source scoping/deduplication, pin/auth inference, secret-count minimization, frontmatter limits, symlink/special-file rejection, and unknown tool/mode handling. |
| `tests/test_assess_manifest_docs.py` | Verifies documented command options correspond to the actual CLI; no runtime security behavior is implemented here. |
| `tests/test_assess_manifest_frontmatter.py` | Falsifies ambiguous quoting, delimiters, comments, escapes, nulls, list shapes, and parenthesis handling so unreadable security-relevant fields are rejected rather than dropped. |
| `tests/test_assess_manifest_golden.py` | Pins the minimal manifest facts, digest-only output, omission explanations, deterministic formatting, and absence of secret values. |
| `tests/test_assess_manifest_heuristics.py` | Exercises complete heuristic-schema validation, duplicate/malformed JSON, required fields, secret-pattern capture, and fail-closed damaged packaged data. |
| `tests/test_assess_manifest_post.py` | Covers strict JSON-RPC/SSE framing, identity binding, key redaction, hostile text, retry/deadline/size/redirect rules, fixed targets, and truthful applied/gap counts. |
| `tests/test_assess_manifest_schema.py` | Verifies vendored schema identity/digest/export, closed validation, non-disclosure of bad values, and partial-receipt constraints. |
| `tests/test_challenge_integrity.py` | Exercises valid and malformed runs, comparisons, bundles, and sources through the producer, schema, and verifier. It checks failure-record tampering, exceptional bundle verification, and legacy source records. |
| `tests/test_evidence_manifest.py` | Covers bounded bundle reads, path and count integrity, external manifest receipt binding, derived-record recomputation, and fail-closed tampering. |
| `tests/test_secure_io_publish.py` | Exercises publication/cleanup distinction, ancestor replacement races, no-overwrite behavior, staging collisions, and the platform fallback. |
| `tests/test_unified_assessment.py` | Covers canonical inventory inclusion, failed collection, external publication rollback/ownership, partial receipts, interruption, replacement, and bundle verification. |

## Findings and open evidence

- L1 is fixed by removing the manual curl path from human output, JSON, and the guide. The
  local regression confirms the retained manifest and no network attempt on a missing key.
- The prior M1 finding is addressed by the producer, schema, and round-trip tests at
  `814ec77`. The M1 baseline reproduced 12 failed cases and the focused suite at `814ec77` passed
  93 tests with four Windows-only skips.
- The keeper resolved the PR-body refresh for `fd5dd20bd6920ff3a8652b394f72a919d0c67610`.
  The body identifies that head and records local evidence at code revision `8814fa9`
  separately from the hosted snapshot at `fd5dd20` (latest REST check run per name and
  app, 37 successful and 3 skipped). The body was later refreshed for `95a1f85` after L3
  and again after the acronym tokenization fix at code revision `db8ae1b`.
- The independent Codex sol-high semantic review of `fd5dd20` concluded **hold**. It
  confirmed the prior curl finding was resolved and identified the ancestry diagnostic
  issue addressed later in `7118b74` and its test-double follow-up `0062dd0`.
- The current review is bot-drafted. Human design approval, independent human security
  review, named review of `manifest-heuristics-v1.json`, signing/key custody, production
  acceptance, and the final revision-bound development receipt remain open.
- The eight local skips and the repository-wide mypy errors are limitations, not passes.
- Hosted checks and staging acceptance must remain attributed to their exact observed
  revisions; later documentation does not refresh those results.

## Conclusion

The Codex self-assessment found no additional Critical, High, or Medium issue in the L1
correction. The Owner of Record retains the decision. If the output change must be rolled
back, revert the correction and evidence refresh together. This would restore the reviewed
manual output risk and requires a new decision before release.

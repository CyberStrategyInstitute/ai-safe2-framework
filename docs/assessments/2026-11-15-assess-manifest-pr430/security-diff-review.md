# PR #430 current-scope security-diff review

> **BOT-DRAFTED - requires Owner of Record confirmation.**
> This is a self-assessment by the authoring agent, not independent validation, design
> approval, a conformance claim, or a `safe2 dev receipt`. It does not approve merge,
> release, deployment, production acceptance, or risk acceptance.

## Subject and method

| Item | Value |
|---|---|
| Subject | PR #430, branch `csi/safe2-assess-pro` |
| Merge base | `64e816688941606ce0b37fca60a4ffa2ede87395` |
| Last code revision | `13e09036e7d60c2158d8e39e5e767202e4b4c56c` |
| Diff reviewed | `git diff 64e816688941606ce0b37fca60a4ffa2ede87395..13e09036e7d60c2158d8e39e5e767202e4b4c56c -- safe2/ scripts/ tests/` |
| Scope observed | 25 changed `safe2/**` paths and 14 changed `scripts/` or `tests/` paths |
| Enforcement planes | `agent-to-tool` local collection and the opt-in outbound hosted request; one plane does not validate the other |

I read every changed hunk in existing files and the contents of every added file in the
current-scope diff. The two later owner documentation commits (`26de1d5` and `54e1991`)
are outside the code diff and do not change this review. The code revision is `13e0903`;
the final PR head will be a later documentation-only revision.

## Current validation

Observed from the worktree while checked out at code revision `13e0903`:

- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs tests/ scanner/tests/` — **2447 passed, 8 skipped**, exit 0. The skips are four Windows device-namespace cases and four tracked symlinked-venv capture limitations.
- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m mypy safe2` — **exit 1**, 12 pre-existing errors in 9 untouched files; no repository-wide typecheck pass is claimed.
- The final documentation revision must also pass `git diff --check 64e816688941606ce0b37fca60a4ffa2ede87395..HEAD`.

These are local observations, not hosted CI or human review. The current code result does
not promote the heuristic catalog: `safe2/data/manifest-heuristics-v1.json` remains
`draft-unreviewed`.

## C1-C8 assessment

| Class | Result |
|---|---|
| C1 — revision-bound evidence | **Current scope fixed in this document:** the review and file inventory are pinned to the full merge base and full last code revision above. Earlier round-six material is historical only. |
| C2 — claims and limitations | **Constrained:** this document keeps human review, signing/key custody, production acceptance, merge authority, and the final development receipt open. |
| C3 — strict contracts and fail-closed behavior | **M1 fixed at `13e0903`:** the run-manifest schema now declares typed `challenge_verification` records, and round-trip tests cover challenge run, comparison, and bundle artifacts. |
| C4 — retry, concurrency, publication | No new issue identified in the current code diff; secure publication, retry, and partial-publication paths have adversarial tests listed below. |
| C5 — authenticity and authority | Unsigned manifest and draft heuristic boundaries remain explicit; no signing key or human authority is claimed. |
| C6 — routing, schemas, documentation | Current changed schemas, tests, and documentation are enumerated below; the final whitespace check remains a release gate for this documentation change. |
| C7 — path, network, and resource bounds | Bounded reads, pinned secure-I/O ancestry, fixed targets, deadlines, and identity checks are covered by the changed code and tests below. |
| C8 — output safety | Terminal escaping, JSON-safe output, response redaction, and hostile-path/server-text tests are covered by the changed code and tests below. |

## File-by-file current-scope review

Each note below is derived from the corresponding changed hunk or added file in
`64e8166..13e0903`; “N/A” means the file has no executable security boundary.

### `safe2/**` (25 paths)

| File | Security note |
|---|---|
| `safe2/README.md` | Adds the manifest workflow reference; no executable behavior. |
| `safe2/assessment.py` | Adds opt-in manifest collection to the sealed assessment inventory, rejects bundle-contained external outputs, bounds recovery reads, and records only an identity-bound partial receipt after publication failure. |
| `safe2/cli.py` | Renames the registered assess command and adds one manifest help example; no new parsing or authorization logic. |
| `safe2/commands/assess.py` | Enforces explicit consent before collection, reads posting credentials only from the intended environment variable, keeps staging/production targets separate, escapes terminal text, and returns failure for unrecorded posts. |
| `safe2/contracts.py` | Registers the new manifest and receipt schemas in the local-only schema registry; invalid artifacts fail through the existing validation exception. |
| `safe2/data/aisafe2-project-manifest-1.schema.json` | Closes the project-manifest object, bounds names/counts/paths, constrains transports and auth, and keeps secret findings as counts rather than values. |
| `safe2/data/external-manifest-receipt-v1.schema.json` | Defines the external path and manifest digest binding plus the receipt integrity digest; unknown fields are rejected. |
| `safe2/data/manifest-collection-notes-v1.schema.json` | Separates local collection explanations from the hosted manifest and constrains their top-level shape; notes are not treated as authorization. |
| `safe2/data/manifest-collection-status-v1.schema.json` | Makes requested/completed/failed status explicit and closed; it cannot silently become a successful collection. |
| `safe2/data/manifest-heuristics-v1.json` | Adds the packaged classification rules and explicitly labels them `draft-unreviewed`; these are heuristics, not proof or approval. |
| `safe2/data/manifest-heuristics-v1.schema.json` | Requires the heuristic categories, detectors, and secret-pattern structure with closed objects and typed arrays. |
| `safe2/data/partial-manifest-publication-receipt-v1.schema.json` | Constrains recovery receipts to a partial state, publication phase, bounded paths, and a manifest digest; it does not assert successful cleanup. |
| `safe2/data/run-manifest-v1.schema.json` | Extends the closed run-manifest artifact contract with typed challenge-run, comparison, and bundle verification records, while rejecting that field for unrelated artifacts. |
| `safe2/discovery/assets.py` | Adds an optional classifier for otherwise-unclassified assets without changing the default inventory walk; existing traversal bounds remain in force. |
| `safe2/docs/ASSESS-MANIFEST.md` | Documents consent, collection limits, fail-closed cases, redaction, fixed-target posting, and residual risks; it is guidance, not runtime enforcement. |
| `safe2/docs/README.md` | Adds navigation for the manifest guide; N/A for executable security. |
| `safe2/docs/UNIFIED-ASSESSMENT.md` | Records the opt-in manifest/network boundary; N/A for executable security. |
| `safe2/evidence/manifest.py` | Validates run-manifest structure and summary counts, rejects duplicate or unsafe bundle paths, re-reads bounded bytes, and recomputes external artifact metadata before accepting a bundle. |
| `safe2/manifest/__init__.py` | Adds the manifest package surface and documentation only; N/A for an independent boundary. |
| `safe2/manifest/_json.py` | Provides strict JSON parsing used for duplicate-key, non-finite-number, and bounded reply handling; malformed input fails closed. |
| `safe2/manifest/collect.py` | Collects only bounded, known project/user locations, rejects ambiguous frontmatter, symlinks, special files, malformed configs, incomplete inventories, and undeclared favorable tool assumptions. |
| `safe2/manifest/heuristics.py` | Loads packaged heuristics through resources, validates the full structure, and maps malformed rules to a collection failure rather than guessing. |
| `safe2/manifest/post.py` | Uses fixed HTTPS targets and separate keys, no redirects, bounded request/response/deadline behavior, one safe connect retry, strict JSON-RPC/SSE reply binding, identity validation, literal `applied: true`, and redaction before display. |
| `safe2/manifest/workflow.py` | Validates before writing, publishes notes before the manifest, uses no-overwrite atomic writes, cleans invocation-owned sidecars, and preserves a typed published-but-cleanup-failed state. |
| `safe2/secure_io.py` | Pins directory ancestry during reads and publication, rejects links/reparse points and non-regular files, uses exclusive staging, and distinguishes successful publication from staging-cleanup failure across POSIX and Windows paths. |

### `scripts/` and `tests/` (14 paths)

| File | Security note |
|---|---|
| `scripts/check_release_installation.py` | Extends installed-wheel qualification with a real secure write/read round trip; it does not weaken the existing release checks. |
| `tests/assess_manifest_support.py` | Provides bounded temporary-project fixtures and controlled command helpers for manifest tests; fixture inputs are local and synthetic. |
| `tests/test_assess_manifest_cli.py` | Covers consent ordering, key isolation, target/path guards, atomic cleanup, failure status, and hostile output encoding at the CLI boundary. |
| `tests/test_assess_manifest_collect.py` | Covers fail-closed collection, source scoping/deduplication, pin/auth inference, secret-count minimization, frontmatter limits, symlink/special-file rejection, and unknown tool/mode handling. |
| `tests/test_assess_manifest_docs.py` | Verifies documented command options correspond to the actual CLI; no runtime security behavior is implemented here. |
| `tests/test_assess_manifest_frontmatter.py` | Falsifies ambiguous quoting, delimiters, comments, escapes, nulls, list shapes, and parenthesis handling so unreadable security-relevant fields are rejected rather than dropped. |
| `tests/test_assess_manifest_golden.py` | Pins the minimal manifest facts, digest-only output, omission explanations, deterministic formatting, and absence of secret values. |
| `tests/test_assess_manifest_heuristics.py` | Exercises complete heuristic-schema validation, duplicate/malformed JSON, required fields, secret-pattern capture, and fail-closed damaged packaged data. |
| `tests/test_assess_manifest_post.py` | Covers strict JSON-RPC/SSE framing, identity binding, key redaction, hostile text, retry/deadline/size/redirect rules, fixed targets, and truthful applied/gap counts. |
| `tests/test_assess_manifest_schema.py` | Verifies vendored schema identity/digest/export, closed validation, non-disclosure of bad values, and partial-receipt constraints. |
| `tests/test_challenge_integrity.py` | Adds the `13e0903` M1 regression: challenge run/comparison/bundle artifacts round-trip through a run manifest and typed verification tampering is rejected. |
| `tests/test_evidence_manifest.py` | Covers bounded bundle reads, path and count integrity, external manifest receipt binding, derived-record recomputation, and fail-closed tampering. |
| `tests/test_secure_io_publish.py` | Exercises publication/cleanup distinction, ancestor replacement races, no-overwrite behavior, staging collisions, and the platform fallback. |
| `tests/test_unified_assessment.py` | Covers canonical inventory inclusion, failed collection, external publication rollback/ownership, partial receipts, interruption, replacement, and bundle verification. |

## Findings and open evidence

- The supplied M1 finding in `safe2/evidence/manifest.py` is addressed by the schema and
  round-trip tests in code commit `13e0903`. This review did not execute an independent
  human review or hosted dynamic test.
- The current review is bot-drafted. Human design approval, independent human security
  review, named review of `manifest-heuristics-v1.json`, signing/key custody, production
  acceptance, and the final revision-bound development receipt remain open.
- The eight local skips and the repository-wide mypy errors are limitations, not passes.
- Hosted checks and staging acceptance must remain attributed to their exact observed
  revisions; later documentation does not refresh those results.

## Conclusion

No additional Critical, High, or Medium issue was identified in this documentation-only
review of the current code scope. That is an attributed bot self-assessment, not approval
or a readiness/merge/deployment claim. The decision owner remains the Owner of Record.

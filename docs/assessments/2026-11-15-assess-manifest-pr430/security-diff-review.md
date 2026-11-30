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
| Last code revision | `814ec77bb3ed86d89bcfdba416d12f20f4096495` |
| Diff reviewed | `git diff 64e816688941606ce0b37fca60a4ffa2ede87395..814ec77bb3ed86d89bcfdba416d12f20f4096495 -- safe2/ scripts/ tests/` |
| Scope observed | 25 changed `safe2/**` paths and 14 changed `scripts/` or `tests/` paths |
| Enforcement planes | `agent-to-tool` local collection and the opt-in outbound hosted request; one plane does not validate the other |

Codex reviewed the M1 delta and checked the PR diff against C1–C8. The per-file inventory
also carries forward the prior bot-drafted review of the PR's earlier changes. The owner
documentation commits `26de1d5` and `54e1991` remain in the branch history.

## Current validation

Observed from the worktree while checked out at code revision `814ec77`:

- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs tests/ scanner/tests/` — **2474 passed, 8 skipped**, exit 0. The skips are four Windows device-namespace cases and four tracked symlinked-venv capture limitations.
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
| C3 — strict contracts and fail-closed behavior | **M1 addressed at `814ec77`.** Rejected challenge JSON is retained as invalid evidence in a verifiable inventory. Verification failures have closed reason codes. |
| C4 — retry, concurrency, publication | No new issue identified in the current code diff; secure publication, retry, and partial-publication paths have adversarial tests listed below. |
| C5 — authenticity and authority | Unsigned manifest and draft heuristic boundaries remain explicit; no signing key or human authority is claimed. |
| C6 — routing, schemas, documentation | Current changed schemas, tests, and documentation are enumerated below; the final whitespace check remains a release gate for this documentation change. |
| C7 — path, network, and resource bounds | Bounded reads, pinned secure-I/O ancestry, fixed targets, deadlines, and identity checks are covered by the changed code and tests below. |
| C8 — output safety | Challenge failure records use fixed literals. Terminal escaping and response redaction apply to the CLI. The review's low-severity manual `curl` finding remains open. |

## File-by-file current-scope review

Each note below is derived from the corresponding changed hunk or added file in
`64e8166..814ec77`; “N/A” means the file has no executable security boundary.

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
| `safe2/data/run-manifest-v1.schema.json` | Keeps the per-type verification contracts and adds a closed failure shape with bounded reason codes and invalid artifact and integrity status. Parse rejection requires unavailable structural validation. Legacy source records remain supported. |
| `safe2/discovery/assets.py` | Adds an optional classifier for otherwise-unclassified assets without changing the default inventory walk; existing traversal bounds remain in force. |
| `safe2/docs/ASSESS-MANIFEST.md` | Documents consent, collection limits, fail-closed cases, redaction, fixed-target posting, and residual risks; it is guidance, not runtime enforcement. |
| `safe2/docs/README.md` | Adds navigation for the manifest guide; N/A for executable security. |
| `safe2/docs/UNIFIED-ASSESSMENT.md` | Records the opt-in manifest/network boundary; N/A for executable security. |
| `safe2/evidence/manifest.py` | Strictly parses identified challenge inputs before schema validation and inventories rejected bytes with an invalid record. It records decoder errors when the version cannot be read. It also checks manifest counts and paths, re-reads bounded bytes, and recomputes external artifact metadata. |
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
| `tests/test_challenge_integrity.py` | Exercises valid and malformed runs, comparisons, bundles, and sources through the producer, schema, and verifier. It checks failure-record tampering, exceptional bundle verification, and legacy source records. |
| `tests/test_evidence_manifest.py` | Covers bounded bundle reads, path and count integrity, external manifest receipt binding, derived-record recomputation, and fail-closed tampering. |
| `tests/test_secure_io_publish.py` | Exercises publication/cleanup distinction, ancestor replacement races, no-overwrite behavior, staging collisions, and the platform fallback. |
| `tests/test_unified_assessment.py` | Covers canonical inventory inclusion, failed collection, external publication rollback/ownership, partial receipts, interruption, replacement, and bundle verification. |

## Findings and open evidence

- The supplied M1 finding is addressed by the producer, schema, and round-trip tests at
  `814ec77`. The baseline reproduced 12 failed cases and the current focused suite passed
  93 tests with four Windows-only skips.
- The current review is bot-drafted. Human design approval, independent human security
  review, named review of `manifest-heuristics-v1.json`, signing/key custody, production
  acceptance, and the final revision-bound development receipt remain open.
- The eight local skips and the repository-wide mypy errors are limitations, not passes.
- Hosted checks and staging acceptance must remain attributed to their exact observed
  revisions; later documentation does not refresh those results.

## Conclusion

The Codex self-assessment found no additional Critical, High, or Medium issue in the M1
correction. The decision owner remains the Owner of Record.

# PR #430 development evidence: delivery shape, plan, and revision-bound receipt note

> **Owner decision recorded on 2026-11-30.**
> Originally produced by Claude Sonnet 5.5. Codex refreshed section 0 for the current revision.
> This is decision evidence, never merge,
> release, deployment, exception, completion, or risk-acceptance authority. It is not a
> `safe2 dev receipt`.

## 0. Current coordinated status (last code head `89d0f40`)

This round addresses Codex finding L1 (C8) from review of
`32bd8c603fe49be3767befb45138ef6e5988b7ef`. The CLI and guide no longer offer raw posting.
On a missing key, the CLI retains the local manifest, exits 1 without sending, and tells
the user to set the target's key and rerun. JSON keeps `skipped_no_key` and drops `manual_call`.
Authenticated posts use the existing bounded CLI transport, strict reply validation,
credential redaction, and terminal escaping at the agent-to-tool boundary.

- With the new no-key assertions against baseline `32bd8c6`, the focused selector returned
  **4 failed, 2 passed**. At code revision `8814fa951e3f8cd653a3866dd72beff32507d60e`,
  `python -m pytest -q -rs tests/test_assess_manifest_cli.py tests/test_assess_manifest_post.py
  -k 'post_without_a_key or hostile_output_paths or staging_missing_key_hint'` returned **6 passed**.
- The full local suite, `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs
  tests/ scanner/tests/`, returned **2475 passed, 8 skipped**. Four skips are Windows-only
  device-namespace cases. Four reflect the tracked symlinked-venv capture limitation.
- The repository-wide mypy result at `8814fa9` matches the baseline, with 12 errors in 9
  untouched files. `python -m mypy safe2/commands/assess.py safe2/manifest/post.py` and the
  Python Correctness Lint selection passed.
- The round is bounded, with a critical risk floor for `safe2/**`. After the owner decision was
  recorded, the regenerated [owner-approved plan](development-plan-approved.json) returned
  `ready` with zero gaps; `safe2 dev verify` confirmed its contract and integrity.
- The PR body was refreshed for that round. Its head line now tracks the exact pushed head; the
  last code revision is `db8ae1b` (acronym-aware tool-name tokenization). The heuristic catalog
  is `owner-reviewed`. The [owner decision](owner-release-decision-2026-11-30.md) approves the
  design, threat model, and heuristics; defers signing and stable project IDs; and authorizes
  merge and production promotion. Independent human code review remains unrecorded.

### Historical coordinated status: code head `814ec77`

The M1 evidence below was recorded at code head `814ec77bb3ed86d89bcfdba416d12f20f4096495`.

- The required local command `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs
  tests/ scanner/tests/` produced **2474 passed, 8 skipped** and exited 0.
- The eight skips are four Windows device-namespace cases and four tracked symlinked-venv
  capture limitations. They are not treated as passes.
- The M1 round-trip cases in `tests/test_challenge_integrity.py` produced **12 failed, 8 passed**
  on baseline `8b6b79e` before the producer and schema changes. The focused run at `814ec77` of
  `tests/test_challenge_integrity.py tests/test_evidence_manifest.py tests/test_schema_contracts.py`
  produced **93 passed, 4 Windows-only skips**. It covers valid inputs and rejected duplicate-key,
  non-finite, overflowing-exponent, and malformed UTF-8 inputs for all four challenge types.
- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m mypy safe2` exited 1 with the same 12
  baseline errors in 9 untouched files. Typechecking the two changed Python files passed.
- The targeted development plan classifies this correction as bounded and applies the critical
  risk tier for shipped CLI and evidence code. `safe2 dev plan` returned `review_required`.
  `safe2 dev verify` validated the plan's contract and integrity. Human design approval and its
  reference remain open.
- Human design approval, independent human review, named heuristics review, signing/key custody,
  production acceptance, and the final development receipt remain owner-controlled items.

### Historical coordinated status: code head `915cc0a`

The hosted CLI/AISM, installed-wheel, security, and staging records below are bound to exact
code head `915cc0a0d8c3deda507f72e5cbac256b97403afd`.

- Hosted CLI/AISM tests passed on Python 3.11 through 3.14 in run `46292717212`.
- Clean-wheel qualification passed on Windows, Linux, and macOS with Python 3.11 and 3.14 in
  run `46292717203`.
- The [staging acceptance](staging-acceptance-2026-11-29.md) returned HTTP 200,
  `status: ok`, `applied: true`, a CLI-source identity, and a snapshot at that code revision.

### Historical coordinated status: code head `fc46b5e`

This page preserves older revision-bound development rounds below. Evidence bound to exact code
head `fc46b5ef03f91691b382c532b4b0038702312c86` is historical only; it is not the last code
revision and does not establish results for `915cc0a` or `814ec77`.

- M1 red/green evidence: at baseline `1cbe99e`, the valid external-record case passed but six
  resealed metadata-tampering cases returned `valid`; at `fc46b5e`, the focused
  command `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q tests/test_evidence_manifest.py -k 'external_manifest_record' -rs`
  produced **7 passed, 22 deselected**.
- The focused manifest command
  `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q tests/test_evidence_manifest.py tests/test_assess_manifest_*.py -rs`
  produced **1,198 passed**.
- The required local Linux full suite was run as
  `PATH="$PWD/.venv/bin:$PATH" .venv/bin/python -m pytest -q -rs tests/ scanner/tests/` and
  produced **2,442 passed, 8 skipped**. The eight skips are the tracked Windows-device and
  symlinked-venv limitations reported by pytest.
- `PATH="$PWD/.venv/bin:$PATH" .venv/bin/ruff check safe2/evidence/manifest.py tests/test_evidence_manifest.py`,
  changed-scope `mypy` on those same files, and `git diff --check` passed.
- Repository-wide `mypy safe2` is **not green** at this head: it reports 12 pre-existing errors in
  9 untouched files. No repository-wide typecheck pass is claimed.
- Hosted checks for this newly pushed code revision are not claimed in this local record until
  they are observed through the PR checks. Skipped advisory scans are not substantive review or
  approval.
- Tarvin staging and live-post evidence was **not re-run at this head**. The retained acceptance
  record names framework `b33bf53f9b0240391f1e66f680f9aac2a235b1fd`, validated implementation
  `aedcfd330989bc27d5364b3dc2459534ebe758c5`, and its separate Tarvin deployment; it is not
  evidence for `fc46b5e`.

### Historical coordinated status: code head `d9e6aa9`

The following is retained as a historical, revision-bound record. It is not current coordinated
status. At exact code/test head `d9e6aa9cdbe3d327ba9af8b197b77378b2076b05`, hosted
[run 45995284194](https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/45995284194)
completed successfully, the local Linux full suite was **2,199 passed, 8 skipped**, and the
hosted clean-wheel matrix passed on Windows, macOS, and Linux for Python 3.11 and 3.14. The
security and consistency results recorded for that run remain evidence only for `d9e6aa9`.

The staging acceptance was a separate record, not evidence for `d9e6aa9`: its file identifies
framework `b33bf53f9b0240391f1e66f680f9aac2a235b1fd` and validated implementation
`aedcfd330989bc27d5364b3dc2459534ebe758c5`.

## 1. Delivery shape and plan

| Item | Value |
|---|---|
| Plan source | [`dev-plan-source.json`](dev-plan-source.json) (`safe2.development-plan-source.v1`, validated with `safe2 schema validate development-plan-source-v1`) |
| Plan output | [`development-plan.json`](development-plan.json), produced by the repository's own command from the worktree root: `python -m safe2 dev plan dev-plan-source.json --output development-plan.json` (CLI 1.1.0) |
| Result | **exit 1, `review_required`** (the expected output while approval is open; the source was not tuned to reach exit 0). `safe2 dev verify` on the plan: valid contract, integrity `valid`, `authorization_granted: false` |
| Delivery shape | `architectural` (declared): a new public contract, a new package, and a new outbound trust boundary |
| Risk tier | `critical`, declared and equal to the policy floor (`safe2/**` matches rule `release-and-supply-chain` in `.ai-safe2/review-policy.json`). `risk_raised: false` |
| Derived requirements | human design approval, threat model, before/after, independent review, specialist review, rollback, current Greptile/Codex attribution (advisory, not authority), and 20 required evidence ids (section 3) |
| Plan timing | **Retroactive.** The plan was produced after implementation, by the same agent. It records the design that exists; it was not a pre-implementation gate. |

The plan reports exactly two gaps, both the Owner's:

1. `design_approval_missing`
2. `design_approval_reference_missing`

The design artifact (`safe2/docs/ASSESS-MANIFEST.md`) and its threat-model section are approved by
the Owner of Record. The document remains bot-authored and lacks independent human code review.

## 2. Vincent's owner decision

The [owner release decision](owner-release-decision-2026-11-30.md) records the approval and its
limits. It does not claim independent human code review.

| Item | State |
|---|---|
| Human design approval of the manifest design and threat model | **APPROVED** |
| Approval reference | [owner-release-decision-2026-11-30.md](owner-release-decision-2026-11-30.md) |
| Owner of Record, decision, date | Vincent; approve with documented deferrals; 2026-11-30 |
| Independent human review of [`security-diff-review.md`](security-diff-review.md) | **OPEN** |
| Owner decision on undeclared `tools:` behavior | **OPEN** only for human confirmation of the documented conservative rule; implementation is tested |
| Named reviewer for `manifest-heuristics-v1.json` (`owner-reviewed`) | **COMPLETED:** Vincent, 2026-11-30 |
| Manifest signing / key custody | **DEFERRED for this release** with the unsigned boundary retained |
| Local Tarvin contract accepts `safe2 assess --manifest` and keeps `safe2 assess --pro` compatible | **SUPPORTED LOCALLY** by the coordinated Tarvin contract test; not deployment evidence |
| Confirmation that the deployed hosted service accepts `safe2 assess --manifest` | **SUPPORTED ON STAGING:** an entitled disposable-project request returned `applied: true`, `manifest.source: cli`, and a snapshot; production remains untested |

## 3. Revision-bound evidence receipt note

The current exact-head validation above supersedes the stale round-7 current-head references; the
historical round-7 evidence below remains bound to `d7b5d6aba44c3149725a945b3eb34b90d3b74a69`.

Round 7 code and test evidence is bound to the full exact tested code head
**`d7b5d6aba44c3149725a945b3eb34b90d3b74a69`**. The evidence file itself is committed afterward,
so its record commit is intentionally separate; no code or test result is attributed to that later
documentation commit. Every retained round-seven log has the same full SHA in its first line.
Environment: local Linux, Python 3.13 venv; hosted CI is separate and recorded in the PR body.

Status per required evidence id. "Supported" means the stated command was run here and the stated
result was observed; it is not independent validation.

| Evidence id | Status | Basis |
|---|---|---|
| `full-tests` | supported | `./.venv/bin/python -m pytest -q`: **2120 passed, 8 skipped**, exit 0 at `d7b5d6aba44c3149725a945b3eb34b90d3b74a69`; retained envelope and SHA-256 are listed below |
| `targeted-validation`, `relevant-tests` | supported | `./.venv/bin/python -m pytest -q tests/test_assess_manifest_*.py`: **914 passed**, exit 0 at the exact full SHA |
| `contract-tests` | supported | M1 inventory/hash, external receipt, tamper rejection, M3 unrelated-checksum rejection, and supported pin-form tests pass at the exact full SHA; schema and golden tests also pass |
| `red-state`, `green-state` | supported for round 7 | M3's unrelated-checksum regression was red at baseline `bddf03a6d5da20f1709811f8b47f1a617859f366` and green after the fix; M1 and M3 targeted regressions are green at the exact full SHA |
| `negative-validation`, `adversarial-tests` | partial | fail-closed and ambiguity cases remain; these tests are author-produced. No fuzzing and no independent adversary |
| `security-validation`, `security-review` | partial | [`security-diff-review.md`](security-diff-review.md): bot-drafted review evidence. Not independent, no dynamic test of the hosted service |
| `documentation-validation` | supported | `scripts/check_repo_ux.py` exit 0; `tests/test_assess_manifest_docs.py` pass |
| `manifest-consistency` | supported | `scripts/check_agent_manifest.py` and `scripts/check_component_versions.py` exit 0 |
| Lint / type gates (not plan ids) | supported for changed scope | Ruff and changed-scope mypy pass at the exact full SHA; repository-wide `mypy safe2` remains non-green with 12 pre-existing errors in 9 untouched files |
| `threat-model` | present, unapproved | "Threat model" table in `safe2/docs/ASSESS-MANIFEST.md`; bot-drafted |
| `design-specification` | present, unapproved | `safe2/docs/ASSESS-MANIFEST.md` |
| `implementation-plan` | missing | no separate implementation plan was written before the work; `dev-plan-source.json` is retroactive |
| `human-review` | **OPEN** | independent human review is not recorded |
| `human-release-decision` | **OPEN** | no release is proposed |
| `installed-wheel` | **not run** | no wheel build or installed-wheel check was performed in this update |
| `release-invariants` | **not run** | no release is proposed; not exercised |
| `dependency-audit` | **not run** | no dependency was added, but no audit tool was run |

## 4. Receipt status

`safe2 dev receipt` has not yet been produced for the final owner-approved revision. It needs a receipt source whose `passed` records point at
retained artifacts with SHA-256 digests, and whose human and specialist reviews point at supported
evidence. No human review or approval artifact exists, and the test and review records above are
console results that were not retained as hashed artifacts. A receipt generated now would either
be `review_required` for those reasons or would manufacture inputs. Generate it against the final
head after the artifacts are retained. A receipt is decision
evidence, never merge authority.

Rollback: unchanged from [README.md](README.md) section 2. Decision owner: Vincent.

## 5. Round 7 artifact hashes and open human items

Retained command outputs are outside the repository working tree under
`/workspace/cc-20261113-night/status/` and are referenced by SHA-256 in the final status
record. They are local execution evidence, not hosted CI results or approvals. Remaining human
The owner design and heuristics reviews are recorded. Independent human code review remains
unrecorded. No merge or production result is claimed until those actions complete.

Process-class audit for this round: C1 and C3 repeated classes are fixed in commits
`188860ff015d0b088650d4e43ed67fd41b618553` and `d7b5d6aba44c3149725a945b3eb34b90d3b74a69`; C2, C4, C5, C6, C7, and C8 are clean
for new findings in the whole PR diff. The required append to `/workspace/csi/issues-fixed.md`
could not be written from this sandbox because that path is outside the worktree's writable roots;
the repeat records are preserved here and in the final status artifact.

Open human items remain: human design approval, independent human review, named heuristics catalog
review, deployed-service acceptance, and the final revision-bound development receipt. No human
approval or development receipt is claimed.

| Artifact | SHA-256 | Result |
|---|---|---|
| `fw430r7-artifacts/full-suite-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `2cf5e18770acecc1b9ca1bb2a0c3987b431aeb37d7900f89aa6813f1421fe473` | 2120 passed, 8 skipped |
| `fw430r7-artifacts/targeted-manifest-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `92c7ed77306f63537ba0fdef913ad21e52f5876661d4a7f88595e7aecc089b9e` | 914 passed |
| `fw430r7-artifacts/ruff-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `05c4720a3bf73d0708b613b9b536403ee72520614912e3033518abaa379a0f71` | pass |
| `fw430r7-artifacts/mypy-changed-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `2696889403330a4c950a71e1206365a2e5d36e5f6059109141c166795402d5ca` | pass, 6 files |
| `fw430r7-artifacts/repository-gates-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `f49b47b9edda44e064da3cc8396a731c18c9d01e83d80cb7fafb20a77add1791` | pass |
| `fw430r7-artifacts/mypy-repository-d7b5d6aba44c3149725a945b3eb34b90d3b74a69.log` | `65b374169f87439302e28bf61e297294b0b980afd6c70c19624eefd10e7a2c7b` | nonzero: 12 pre-existing errors in 9 untouched files |

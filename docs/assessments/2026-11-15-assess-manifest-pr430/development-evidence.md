# PR #430 development evidence: delivery shape, plan, and revision-bound receipt note

> **BOT-DRAFTED - requires Owner of Record confirmation.**
> Produced by the authoring agent (Claude Sonnet 5.5). This is decision evidence, never merge,
> release, deployment, exception, completion, or risk-acceptance authority. It is not a
> `safe2 dev receipt`.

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

The design artifact (`safe2/docs/ASSESS-MANIFEST.md`) and the threat-model reference (the
"Threat model" section of the same file) both exist, so those gaps are not raised, but they are
one document drafted by the same agent and are not independently reviewed.

## 2. Open item for Vincent's `/signoff`

**Human design approval is an Owner of Record decision and is NOT recorded here.**

| Item | State |
|---|---|
| Human design approval of the manifest design and threat model | **OPEN** (for Vincent's `/signoff`) |
| Approval reference | _(blank)_ |
| Owner of Record, decision, date | _(blank)_ |
| Independent human review of [`security-diff-review.md`](security-diff-review.md) | **OPEN** |
| Owner decision on undeclared `tools:` behavior | **OPEN** only for human confirmation of the documented conservative rule; implementation is tested |
| Named reviewer for `manifest-heuristics-v1.json` (`draft-unreviewed`) | **OPEN** |
| Manifest signing / key custody | **OPEN** |
| Local Tarvin contract accepts `safe2 assess --manifest` and keeps `safe2 assess --pro` compatible | **SUPPORTED LOCALLY** by the coordinated Tarvin contract test; not deployment evidence |
| Confirmation that the deployed hosted service accepts `safe2 assess --manifest` | **OPEN** until the Tarvin change is merged, deployed, and exercised with a disposable project |

## 3. Revision-bound evidence receipt note

Round 6 code and test evidence is bound to **`8d52acb`**, the exact tested code head before this
record-only evidence refresh. The evidence file itself is committed afterward, so its record
commit is intentionally separate; no code or test result is attributed to that later documentation
commit. Environment: local Linux, Python 3.13 venv; hosted CI is separate and recorded in the PR
body.

Status per required evidence id. "Supported" means the stated command was run here and the stated
result was observed; it is not independent validation.

| Evidence id | Status | Basis |
|---|---|---|
| `full-tests` | supported | `./.venv/bin/python -m pytest tests/ scanner/tests/ -q`: **2122 passed, 8 skipped**, exit 0 at `8d52acb`. The 8 skips are existing Windows device-namespace and capture-pytest symlinked-venv limitations; none are in the manifest regressions |
| `targeted-validation`, `relevant-tests` | supported | `./.venv/bin/python -m pytest tests/test_assess_manifest_*.py -q` and the focused manifest/security set: pass at `8d52acb`; retained output and SHA-256 are listed below |
| `contract-tests` | supported | schema, golden, multiline-SSE, no-key exit, FIFO, canonical-deduplication, permission-mode, and mixed-tool approval tests pass; hosted-schema parity was exercised against the available local schema checkout |
| `red-state`, `green-state` | supported for round 6 | Tests were added in `b3d6e2d` and observed red before fixes: unknown modes, home-root duplication, approval overcoverage, FIFO open timeout, multiline SSE, and no-key exit. All pass at `8d52acb`; fix commits are `921bcad`, `e486a26`, and `8d52acb` |
| `negative-validation`, `adversarial-tests` | partial | many fail-closed and ambiguity cases exist (the frontmatter file alone has 210 tests), authored by the same agent. No fuzzing and no independent adversary |
| `security-validation`, `security-review` | partial | [`security-diff-review.md`](security-diff-review.md): complete file-by-file, bot-drafted, one reviewer. Not independent, no dynamic test of the hosted service |
| `documentation-validation` | supported | `scripts/check_repo_ux.py` exit 0; `tests/test_assess_manifest_docs.py` is in the 490 |
| `manifest-consistency` | supported | `scripts/check_agent_manifest.py` exit 0; `scripts/check_component_versions.py` exit 0 |
| Lint / type gates (not plan ids) | supported for changed scope | Release-critical Ruff passed; `mypy safe2/manifest safe2/commands/assess.py safe2/secure_io.py` passed. Repository-wide `mypy safe2` remains non-green with 12 pre-existing errors in 9 untouched files; no unrelated files were changed to hide them |
| `threat-model` | present, unapproved | "Threat model" table in `safe2/docs/ASSESS-MANIFEST.md`; bot-drafted |
| `design-specification` | present, unapproved | `safe2/docs/ASSESS-MANIFEST.md` |
| `implementation-plan` | missing | no separate implementation plan was written before the work; `dev-plan-source.json` is retroactive |
| `human-review` | **owner-pending** | no human review is recorded |
| `human-release-decision` | **owner-pending** | not requested; no release is proposed |
| `installed-wheel` | **not run** | no wheel build or installed-wheel check was performed in this update |
| `release-invariants` | **not run** | no release is proposed; not exercised |
| `dependency-audit` | **not run** | this PR adds no dependency to `pyproject.toml` (`httpx` and `jsonschema` were already declared), but no audit tool was run |

## 4. Receipt status

`safe2 dev receipt` was **not run**. It needs a receipt source whose `passed` records point at
retained artifacts with SHA-256 digests, and whose human and specialist reviews point at supported
evidence. No human review or approval artifact exists, and the test and review records above are
console results that were not retained as hashed artifacts. A receipt generated now would either
be `review_required` for those reasons or would manufacture inputs. Generate it against the final
head after the Owner of Record decides and the artifacts are retained. A receipt is decision
evidence, never merge authority.

Rollback: unchanged from [README.md](README.md) section 2. Decision owner: _(blank: Owner of Record)_.

## 5. Round 6 artifact hashes and open human items

Retained command outputs are outside the repository working tree under
`/workspace/cc-20261113-night/status/` and are referenced by SHA-256 in the final status
record. They are local execution evidence, not hosted CI results or approvals. Remaining human
items are design approval, independent human review, and named human review of the
`draft-unreviewed` heuristics catalog. No development receipt, human approval, merge, release,
deployment, or risk acceptance is claimed.

Process-class audit for this round: C1, C3, C6, and C7 repeated classes already present in the
shared recurring-findings record. The required append to `/workspace/csi/issues-fixed.md` could
not be written from this sandbox because that path is outside the worktree's writable roots; the
repeat records are preserved here and in the final status artifact.

| Artifact | SHA-256 | Result |
|---|---|---|
| `fw430r6-artifacts/full-suite-8d52acb.log` | `3b35757f03c30856b5e510771b1875ed9369125f6ef217f51c648a4b3bc70b01` | 2122 passed, 8 skipped |
| `fw430r6-artifacts/targeted-manifest-8d52acb.log` | `d1b27d756e6fc8fb853470ba7cff779959938f227016901174e8d3d1130af759` | 910 passed |
| `fw430r6-artifacts/ruff-8d52acb.log` | `82b3e6a6c090a57601d22943bd23fca9218d1031dbe5a7b754092f9a156b4f18` | pass |
| `fw430r6-artifacts/mypy-changed-8d52acb.log` | `050c52a2b0c61e8b681ef5c485e0bc03340b8d55148e0acef27d744c8be42033` | pass, 7 files |
| `fw430r6-artifacts/agent-manifest-8d52acb.log` | `b0c268d76974914cbc8368e27ef60404fcf26cbc671e176de6b488e71c06b335` | pass |
| `fw430r6-artifacts/component-versions-8d52acb.log` | `e6643323103ff5102edd92f4482dfb3e1d3cf722f8282904d47425f91b1ae490` | pass |
| `fw430r6-artifacts/repo-ux-8d52acb.log` | `8ecac183c16d1acf20273a819ba42ecc5fc02d8bd064f72ee3cdec30e744b2ed` | pass |
| `fw430r6-artifacts/navigation-8d52acb.log` | `5eecbe59b1df9f1f07082f8081f2020c3cb4ebf390d2b46d726d42cb48ef85fb` | pass |
| `fw430r6-artifacts/node-example-security-8d52acb.log` | `e7ead0baf6c9e1dcb31c4e070d71124c979a75f88060cacf47721306ad4e5df0` | 6 passed |
| `fw430r6-artifacts/mypy-repository-8d52acb.log` | `96b6b4b7324997ac957d5b54dcf99a44f8cc86078fa7ce3df2a19693ba18fef1` | nonzero: 12 pre-existing errors in 9 untouched files |

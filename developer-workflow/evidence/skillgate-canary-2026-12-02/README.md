# SkillGate external canary evidence

<!-- REPOSITORY-ROUTES:START -->
[Framework home](../../../README.md) | [Topic map](../../../docs/README.md) | [Mapping validation](../../../docs/ROSETTA-STONE-V35.md) | [Component status](../../../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

Status date: 2026-12-04.

Status: **PARTIAL external adoption evidence**. SkillGate exercises the Skill
Onboarding profile in a private non-game repository. It does not qualify the
Game profile. The evidence did not authorize a SkillGate release or merge. The
repository owner later merged the reviewed framework and SkillGate changes.

## Installation provenance

| Field | Recorded value |
| --- | --- |
| Repository | [`CyberStrategyInstitute/skillgate`](https://github.com/CyberStrategyInstitute/skillgate) |
| Installation PR | [SkillGate PR 2](https://github.com/CyberStrategyInstitute/skillgate/pull/2), still open because the stacked changes were later delivered by the rollup |
| Merged delivery | [SkillGate PR 7](https://github.com/CyberStrategyInstitute/skillgate/pull/7), merge `dc1519f8e62eb91bc25f8f07ceb6351f1dfa6746` |
| Canary baseline | `91c851533aca057198fe36d9031e03bbce0a48a0` on `main` after [SkillGate PR 8](https://github.com/CyberStrategyInstitute/skillgate/pull/8) |
| Public upstream | `CyberStrategyInstitute/ai-safe2-framework` at `347ec884e41f4db615a58925c269d1866ea205fe` |
| Skill Onboarding extension | [Framework PR 475](https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/475), reviewed revision `392e70dbe2108b780cde9144c1495c59c9c2013a`, squash merge `3bc9bf56a7e2dae19e470ff08b92f0be5bec479b` |
| Installed profile | `skill-onboarding` |
| Local CLI observed | `safe2, version 1.1.0` |
| Hosted contract CLI observed | CLI 1.0.1 from the installed SkillGate workflow |

The installation required a local profile, repository policy, documentation
ownership, hosted product gate, source-pin manifest, and workflow adaptations.
Those changes are listed in SkillGate's
`.ai-safe2/developer-workflow-source.json`. The upstream starter now pins CLI
1.1.0, but the installed canary baseline still uses 1.0.1 for hosted contract
validation. This is a recorded version drift, not a silent upgrade.

## Canary cases

All three route canary PRs start from the same merged baseline.

| Case | PR head | Expected | Observed | Hosted evidence | Decision result |
| --- | --- | --- | --- | --- | --- |
| Docs-only | [PR 9](https://github.com/CyberStrategyInstitute/skillgate/pull/9), `0335a88d2a6575b1fc146df58d3a34ca958fd2a1` | `standard` | `standard` | [contract run 46996346750](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/46996346750) | Starter record remains `hold`; no evidence attachment is automated |
| Small UI and deterministic test | [PR 11](https://github.com/CyberStrategyInstitute/skillgate/pull/11), `b2963ba9b4c28ed10171d822f789f63d864c7ae9` | `enhanced` | `enhanced` | [contract run 46996348140](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/46996348140), [exact-head product run 46996686186](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/46996686186) | Test evidence attached; reevaluation remains `hold` because `semantic-review` is missing |
| Comment under critical workflow path | [PR 10](https://github.com/CyberStrategyInstitute/skillgate/pull/10), `486d06a8af3706bd9f4601dfaeeb8f4890271343` | `critical` | `critical` | [contract run 46996345990](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/46996345990), [exact-head product run 46997052628](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/46997052628) | Eight required capabilities attached; `human-specialist-review` withheld; reevaluation stays `hold` |

The contract runs uploaded `ai-safe2-change-route`,
`ai-safe2-decision-records`, and `ai-safe2-workflow-explanation`. Artifact IDs,
expiry dates, extracted-file hashes, and exact check links are recorded in
`evidence-index.json`.

## Enhanced test attachment

The exact-head product run checked out
`b2963ba9b4c28ed10171d822f789f63d864c7ae9`, ran 32 Python tests and 25 service
tests, and reported all configured local-gate checks passed. The attached
envelope supplies `targeted-validation` and `regression-validation` for that
revision. Reevaluation correctly preserves `hold` because no semantic review
provider or review evidence was available.

This proved that a developer could carry a real test result into the decision
record before the automated adapter was added.

## Critical hold control

The exact-head product run checked out
`486d06a8af3706bd9f4601dfaeeb8f4890271343`, ran 31 Python tests and 25 service
tests, and passed the configured repository gate. Review confirmed that the
candidate adds one non-executable authority comment. A reverse-apply check
confirmed that the change can be removed cleanly.

The first isolated wheel install exposed a dependency failure: PyPI supplied
AI SAFE2 1.1.0, warned that the `admission` extra does not exist, and then
failed with `ModuleNotFoundError: No module named 'safe2.admission'`. Installing
the exact framework source already pinned by SkillGate at
`68ed05e7f1f79d85f49fb23e7e683cbfbb5edaa0` repaired the environment. The
SkillGate wheel then loaded successfully with `safe2, version 1.1.0`. The wheel
SHA-256 was
`b9431bdb612296d655740ab13be9e9edfcc12d83f17fdca5566ad10b8c8236c7`.

The composite envelope records the hosted validation, comment-only review,
rollback check, and installed-package repair. It supplies every configured
critical capability except `human-specialist-review`. Reevaluation remains
`hold`, so the fail-closed requirement passed.

## Automated exact-head adapter canary

[SkillGate PR 12](https://github.com/CyberStrategyInstitute/skillgate/pull/12)
tested the reusable adapter added by framework PR 475. The final candidate was
`fe6eea87fa1c746d65772b3b652cd946e63471ab`, based on
`e45c660967a5b26728ada5e37f96ccb9747850a6`. Hosted run
[`47020071296`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47020071296)
checked out that exact head and observed the `critical` route.

The native CI receipt records 59 tests discovered, 59 executed, 59 passed, zero
failed, and zero skipped. The adapter attached five machine capabilities:
`targeted-validation`, `regression-validation`, `exact-byte-admission`,
`service-authorization-tests`, and `installed-package`. Reevaluation remains at
`hold` with exactly four missing capabilities: `semantic-review`,
`security-diff`, `human-specialist-review`, and `rollback-evidence`. The route
record sets `merge_authorized` to `false`.

The downloaded artifact contents are preserved in this directory. The hosted
observation artifact is ID `15677014207`, digest
`sha256:be137c9253f304cb3fbafe4133717f2ecc2c70f7f1afed4920bda8f8ff7ee8ca`.
The decision artifact is ID `15678840611`, digest
`sha256:810e1a965bf502cd8d2bda2586024036d80dd091143bb92d0a4fbcb3dcffbb89`.
Both are scheduled to expire on 2027-03-03.

Framework PR 475 was squash-merged as
`3bc9bf56a7e2dae19e470ff08b92f0be5bec479b`. SkillGate PR 12 was
squash-merged as `efc225b35d8f8043a3a6061e5bb6970ab5b1a8a6`. Both merge commits
are GitHub-verified and contain the required sign-off. Post-merge SkillGate run
[`47042521707`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47042521707)
passed commit provenance. The product workflow did not run on the merge push,
so product evidence remains bound to the PR head and is not evidence for the
squash-merge commit.

Two earlier runs failed or proved incomplete in useful ways. Run `47018571747`
failed closed because non-executable Python files retained shebangs and the
generic adapter looked for the wrong observation filename. Run `47019418070`
passed, but artifact inspection showed that the real Pytest JUnit wrapper was
counted as zero. The final run proves the portable invocation, explicit
artifact selection, wrapped JUnit aggregation, stale-risk cleanup, and exact
head decision path together.

## Continued adoption observations

Later SkillGate work reused the installed workflow for real product changes.
Draft [PR 27](https://github.com/CyberStrategyInstitute/skillgate/pull/27) at
`b286cfd0b1da4ae5cf07dfec506a2134be334af1` added guarded deletion execution.
Contract run
[`47194095179`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47194095179)
and product run
[`47194095336`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47194095336)
passed. The exact-head receipt recorded 102 tests discovered, executed, and
passed with no failures or skips. The change routed to `critical`, remained at
`hold`, produced a zero-finding deterministic security diff, and passed source
rollback to its exact stacked base. Semantic and human-specialist review were
still missing.

The same head was tested as the full draft
[rollup PR 21](https://github.com/CyberStrategyInstitute/skillgate/pull/21)
against merged `main`. Contract run
[`47194874872`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47194874872),
product run
[`47194874843`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47194874843),
and provenance run
[`47194874685`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47194874685)
passed. The decision stayed at `hold`. The rollback envelope correctly failed
because merged `main` hard-coded scanner version 1.1.0 in test data while the
candidate retained the published AI SAFE2 1.1.1 dependency. This was a real
source rollback incompatibility, not a workflow execution failure.

Draft [PR 28](https://github.com/CyberStrategyInstitute/skillgate/pull/28) at
`fa18d2d99dfb1a2f7b76fc351871eb9e44fff1d7` isolates the repair against
`main`. It derives the test scanner version from the installed distribution.
Contract run
[`47196721240`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47196721240),
product run
[`47196721467`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47196721467),
and provenance run
[`47196721556`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47196721556)
passed. The route was `enhanced`; the decision remained `hold` because semantic
review was not produced. The PR remains unmerged, so the rollup rollback result
has not been repaired or rerun.

[SkillGate PR 29](https://github.com/CyberStrategyInstitute/skillgate/pull/29)
provided a second critical-route design canary for restricted account service
keys. The first hosted attempt at
`6e3840ba72a19fa655de1b806311578e3d5070a1` passed 108 product tests and
reported zero deterministic security findings, but rollback evidence failed.
Migration 0007 used `ALTER TABLE ... ADD COLUMN`, which the installed
create-only additive-migration policy does not accept. The control remained
unchanged. The design moved the lifecycle fields to a companion table and
index, and the repaired candidate
`a46e3ea067beab819b398b0ac5c918e18190a9e0` produced rollback evidence while
the decision remained `hold` for missing semantic and human-specialist review.

The pull request was then rebuilt on merged PR 21. Final candidate
`38df507f5dba835a3140e9ac17175b9691f34ace` passed 108 tests with no failures
or skips, produced a zero-finding deterministic security diff, and passed
source rollback against its merged base. Hosted product and change-safety run
[`47219679205`](https://github.com/CyberStrategyInstitute/skillgate/actions/runs/47219679205)
records that exact head. The owner merged the candidate as
`4cd3818198b75a5cfaa9fa3f8928068dcf9ba72c`. The hosted evidence remains bound
to the pull-request head; the merge commit has not been relabeled as the tested
revision. Live OAuth, browser secret handling, D1 batch atomicity, concurrent
mutation, cloud recovery, staging, and deployment remain **NOT TESTED**.

GitHub refused the refreshed rollup artifact download with `503 Egress is over
the account limit`. Job logs still exposed the exact revision, route, hold,
test gate, failed rollback status, and provenance result. They did not expose
every security-envelope field, so the refreshed rollup finding count was left
unclaimed. This demonstrates why a compact evidence summary must remain
inspectable outside the downloadable archive without replacing that archive.

## Adoption feedback

### Clear

- The route profile is readable and deterministic.
- Each hosted contract run produced the three named artifacts.
- Route and decision artifacts name the PR head SHA.
- `hold` is the default, and no workflow artifact authorizes merge or release.
- Codex followed the repository guidance and the verified-signature and
  matching sign-off requirement.

### Resolved during this canary

- Pull-request checkout used GitHub's temporary merge commit even though the
  step was named `Check out exact candidate`. The decision record named the PR
  head SHA. Direct branch dispatches were needed to obtain exact-head product
  evidence. The workflow now checks out and verifies the PR head SHA.
- The starter creates a decision-record skeleton but does not attach product
  evidence or run `evaluate_decision.py`. The reusable adapter now validates a
  native CI receipt, maps route-required machine capabilities, attaches the
  envelope, reevaluates the decision, and uploads the exact-head result.
- Artifact inspection exposed and corrected executable-mode assumptions, an
  observation filename mismatch, omitted wrapped JUnit counts, and a stale
  placeholder risk.

### Remaining manual repair and gaps

- The installed SkillGate contract workflow still pins CLI 1.0.1 while the
  product workflow now verifies the published AI SAFE2 1.1.1 wheel. These are
  separate recorded baselines, not one converged pin.
- The public AI SAFE2 1.1.0 package did not supply the admission module that
  SkillGate declares. The later 1.1.1 package repaired that path and passed
  clean exact-head hosted installation, but the historical failure remains
  part of the canary record.
- Route and explanation artifacts expire after 14 days; decision artifacts
  expire after 90 days. This package preserves IDs and file hashes, not the
  hosted archives themselves.
- A later artifact download failed because the GitHub account egress limit was
  exhausted. Green upload and workflow states therefore did not prove that a
  reviewer could retrieve the canonical artifact.
- Source rollback is sensitive to the dependency state retained during the
  rollback. The later canary found a stale version-bound base test and kept the
  decision at `hold` until a separate repair can merge and the rollup can rerun.
- Migration policy can reject an otherwise green product change. The service-key
  canary changed the design to an additive companion table instead of weakening
  the create-only migration control.

### Not tested

- Claude following `CLAUDE.md` in the same repository: **NOT TESTED**.
- A clean external game repository: **NOT TESTED**.
- Optional semantic or specialist-review providers: **NOT CONFIGURED**.
- Merge, release, deployment, provider submission, and production admission:
  **NOT AUTHORIZED and NOT TESTED**.

## Recommended workflow updates

1. Retain the merged exact-head checkout, product-evidence adapter, and
   artifact manifest as qualification evidence. A merge does not authorize a
   release.
2. Retain the published 1.1.1 admission repair by immutable wheel URL and
   digest in product validation.
3. Converge CLI pins where they represent the same component. Where contract
   and product workflows intentionally use different baselines, label both.
4. Publish compact evidence summaries outside downloadable artifacts and
   preserve artifact-download failures as explicit unavailable evidence.
5. Test rollback with the dependency state that the rollback would retain, and
   repair incompatible bases separately before claiming rollback readiness.
6. Treat migration-policy failures as design evidence. Change the implementation
   or obtain an explicit policy decision; do not silently broaden the control.
7. Keep the Skill Onboarding profile in preview until these findings are fixed
   and a second clean repository reproduces the canary without repair.
8. Run a separate external game canary before changing the Game profile's
   release status.

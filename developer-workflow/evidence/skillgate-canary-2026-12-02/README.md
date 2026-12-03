# SkillGate external canary evidence

<!-- REPOSITORY-ROUTES:START -->
[Framework home](../../../README.md) | [Topic map](../../../docs/README.md) | [Mapping validation](../../../docs/ROSETTA-STONE-V35.md) | [Component status](../../../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

Status date: 2026-12-02.

Status: **PARTIAL external adoption evidence**. SkillGate exercises the Skill
Onboarding profile in a private non-game repository. It does not qualify the
Game profile, and it does not authorize a SkillGate release or merge.

## Installation provenance

| Field | Recorded value |
| --- | --- |
| Repository | [`CyberStrategyInstitute/skillgate`](https://github.com/CyberStrategyInstitute/skillgate) |
| Installation PR | [SkillGate PR 2](https://github.com/CyberStrategyInstitute/skillgate/pull/2), still open because the stacked changes were later delivered by the rollup |
| Merged delivery | [SkillGate PR 7](https://github.com/CyberStrategyInstitute/skillgate/pull/7), merge `dc1519f8e62eb91bc25f8f07ceb6351f1dfa6746` |
| Canary baseline | `91c851533aca057198fe36d9031e03bbce0a48a0` on `main` after [SkillGate PR 8](https://github.com/CyberStrategyInstitute/skillgate/pull/8) |
| Public upstream | `CyberStrategyInstitute/ai-safe2-framework` at `347ec884e41f4db615a58925c269d1866ea205fe` |
| Skill Onboarding extension | Draft framework PR 475, branch `feat/skillgate-developer-workflow`, commit `9f7927ae0f4d06ea8998f99bb8b63de6d850ff0a` before this evidence update |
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

All three draft PRs start from the same merged baseline.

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

This proves that a developer can carry a real test result into the decision
record. It also shows that the starter does not do that work automatically.

## Critical hold control

The exact-head product run checked out
`486d06a8af3706bd9f4601dfaeeb8f4890271343`, ran 31 Python tests and 25 service
tests, and passed the configured repository gate. Review confirmed that the
candidate adds one non-executable authority comment. A reverse-apply check
confirmed that the change can be removed cleanly.

The first isolated wheel install exposed a dependency failure: PyPI supplied
`ai-safe2==1.1.0`, warned that the `admission` extra does not exist, and then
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

## Adoption feedback

### Clear

- The route profile is readable and deterministic.
- Each hosted contract run produced the three named artifacts.
- Route and decision artifacts name the PR head SHA.
- `hold` is the default, and no workflow artifact authorizes merge or release.
- Codex followed the repository guidance and the verified-signature and
  matching sign-off requirement.

### Required manual repair

- Pull-request checkout used GitHub's temporary merge commit even though the
  step was named `Check out exact candidate`. The decision record named the PR
  head SHA. Direct branch dispatches were needed to obtain exact-head product
  evidence. The starter workflow is corrected in this PR by setting checkout
  `ref` to the PR head SHA.
- The starter creates a decision-record skeleton but does not attach product
  evidence or run `evaluate_decision.py`. Both evidence attachment and
  reevaluation were manual.
- The installed SkillGate contract workflow still pins CLI 1.0.1 while the
  current starter and local environment use 1.1.0.
- The public `ai-safe2==1.1.0` package did not supply the admission module that
  SkillGate declares. The exact framework-source fallback worked, but a clean
  public installed-package path did not.
- Route and explanation artifacts expire after 14 days; decision artifacts
  expire after 90 days. This package preserves IDs and file hashes, not the
  hosted archives themselves.

### Not tested

- Claude following `CLAUDE.md` in the same repository: **NOT TESTED**.
- A clean external game repository: **NOT TESTED**.
- Optional semantic or specialist-review providers: **NOT CONFIGURED**.
- Merge, release, deployment, provider submission, and production admission:
  **NOT AUTHORIZED and NOT TESTED**.

## Recommended workflow updates

1. Check out the PR head explicitly anywhere an artifact or decision is bound
   to the head SHA.
2. Add a standard product-evidence adapter that emits a validated evidence
   envelope, attaches it, reevaluates the decision, and uploads the result.
3. Fix and independently verify the public CLI 1.1.0 admission package before
   using it as the clean install path.
4. Use one CLI pin across the starter, installed workflow, decision replay
   metadata, and release qualification.
5. Emit a machine-readable artifact manifest with artifact IDs, expiry,
   content hashes, run URL, tested revision, and checkout revision.
6. Keep the Skill Onboarding profile in preview until these findings are fixed
   and a second clean repository reproduces the canary without repair.
7. Run a separate external game canary before changing the Game profile's
   release status.

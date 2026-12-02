# Add the Skill Onboarding Developer Workflow profile

Base integrated: `347ec88`

Head: `feat/skillgate-developer-workflow`

## Outcome

Add a Skill Onboarding change profile to the AI SAFE2 Developer Workflow,
export it through the repository template, and keep the workflow usable for
other product profiles. The profile routes admission, policy, trust,
revocation, provider, service, and packaging changes to the required review
depth without allowing workflow evidence to authorize merge, release, or
runtime action.

## Problem

The Developer Workflow shipped with a game-specific profile and canary
assumption. Skill onboarding needs deterministic routing for trust, admission,
revocation, service authority, provider, and packaging changes without turning
workflow evidence into runtime authority.

## Scope

- Add and export the Skill Onboarding product profile.
- Make the external canary and setup route profile-neutral.
- Keep source and repository-template scripts synchronized.
- Pin the missing jsonschema type stubs required by hosted strict typing.
- Refresh generated repository navigation after adding the PR evidence file.
- Retain the SkillGate external canary package and its adoption findings.
- Check out the exact pull-request head in the starter contract workflow.
- Remove stale placeholder risks when attached evidence is reevaluated.

## Validation

- Developer Workflow contract tests: 51 passed.
- Strict typing across the eight configured workflow scripts: passed.
- Documentation ownership and generated-mirror checks: passed.
- Workflow contract validation: passed.
- Pinned jsonschema and mypy compatibility defect found after integrating the
  current main branch: fixed in both the source package and export template.
- SkillGate standard, enhanced, and critical routes: observed as expected from
  one merged baseline in draft PRs 9, 11, and 10.
- Critical missing-evidence control: `human-specialist-review` withheld and
  reevaluated decision remained `hold`.
- External adoption result: partial. Exact-head checkout, automatic product
  evidence attachment, CLI pin drift, artifact retention, and the public 1.1.0
  admission package remain open findings.

## Boundaries

Local results are not hosted CI, independent security review, merge approval,
release approval, or deployment evidence. SkillGate must still enforce an
admission decision at the real install, load, update, and invocation boundary.
The SkillGate canary does not qualify the Game profile and does not qualify the
Skill Onboarding profile for general availability.

## Compatibility and recovery

The default game profile remains available. Existing product profiles retain
their routes. Reverting the branch removes the Skill Onboarding profile and
portable canary changes without altering receipts, trust stores, deployed
services, or provider accounts.

## Deferred work

Host-specific enforcement, production identity, deployment, provider review,
and independent security assessment remain outside this framework PR.

## Owner decision

Independent review, merge, release, deployment, provider submission, and risk
acceptance remain owner decisions.

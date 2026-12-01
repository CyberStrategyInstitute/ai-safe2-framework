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

## Current validation

- Developer Workflow contract tests: 50 passed.
- Strict typing across the eight configured workflow scripts: passed.
- Documentation ownership and generated-mirror checks: passed.
- Workflow contract validation: passed.
- Pinned jsonschema and mypy compatibility defect found after integrating the
  current main branch: fixed in both the source package and export template.

## Limits

Local results are not hosted CI, independent security review, merge approval,
release approval, or deployment evidence. SkillGate must still enforce an
admission decision at the real install, load, update, and invocation boundary.

## Outstanding authority

Independent review, merge, release, deployment, provider submission, and risk
acceptance remain owner decisions.

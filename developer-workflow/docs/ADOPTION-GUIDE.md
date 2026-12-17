# Adoption and capability guide

## The outcome

AI SAFE2 Developer Workflow changes a repository from a collection of checks
into an evidence-led human decision process. It answers five questions for each
governed change:

1. What changed, and which trust boundaries might it affect?
2. How much review does policy require?
3. Which evidence was actually produced for this exact revision?
4. What is missing, failed, unavailable, or stale?
5. Who made the final decision, with what rationale?

It does not answer “is this safe?” with an unsupported yes. It preserves the
facts, limitations, and decision boundary.

## Before and after

```mermaid
flowchart TB
    subgraph Before[Typical repository]
        B1[PR opened] --> B2[Same checks run]
        B2 --> B3[Outputs in separate tools]
        B3 --> B4[Green can mean ran, skipped, or unavailable]
        B4 --> B5[Human reconstructs context manually]
    end

    subgraph After[AI SAFE2 Developer Workflow]
        A1[PR opened] --> A2[Deterministic risk route]
        A2 --> A3[Capability requirements]
        A3 --> A4[Revision-bound evidence]
        A4 --> A5[Hold or ready for human decision]
        A5 --> A6[Attributable human record]
    end
```

## Adoption levels

Before selecting optional modules, run the repository template's guided setup:

```console
python scripts/setup_assistant.py \
  --interactive \
  --output AI-SAFE2-SETUP-PLAN.md
```

It always includes the required core, then asks whether the repository needs
better planning, deterministic security, routine semantic review, specialized
security review, strategic independent review, or runtime evidence. It writes
a reviewable plan and does not install a service or add credentials. Follow
[Tool Setup and Capability Selection](TOOL-SETUP-GUIDE.md) for owner,
maintainer, acceptance, and rollback tasks.

### Level 1: Decision structure

Install the profile, policy, schemas, classifier, validator, and agent
instructions. Every PR receives a deterministic route, a CLI decision-routing
result, a revision-bound human decision record initialized to `hold`, and a
repository-specific explanation. These are required defaults in the copyable
repository template, not optional adapters.

### Level 2: Deterministic evidence

Map existing unit tests, integration tests, linters, CodeQL, Semgrep, Gitleaks,
builds, and smoke tests into evidence envelopes. These are the strongest
candidates for required merge gates because their completion criteria are
defined and repeatable.

The bundled evidence bridge validates and attaches evidence envelopes for the
same subject and revision. The CI mapper converts a validated execution receipt
into an envelope for explicitly named decision capabilities. Repository-specific
automation must still collect the native result and write the source
observation. Missing required evidence keeps the decision at `hold`.

Use the bundled CI execution receipt to make that repository-specific
automation truthful. Record environment preflight, build, test,
post-processing, and evidence-publication phases separately. Preserve actual
test counts and distinguish transport or harness failures from application
assertions. See [CI execution evidence and failure attribution](CI-EXECUTION-EVIDENCE.md).

### Attach product validation

Use the adopting repository's product workflow to collect the tested commit,
native test result, run URL, and test scope. Bind the evidence envelope to that
commit, PR identifier, and the decision record's policy digest. If the product
tests run on GitHub's merge checkout, keep that result with the merge
revision. Use an exact-head run for a decision about the PR head.

The product job should upload one `ci-execution-observation.json` artifact. The
observation must name the exact subject and revision, record each required
phase, include real test counts, and include phase timestamps. Then call the
starter's reusable workflow from a dependent job:

```yaml
  product-evidence:
    needs: product-tests
    permissions:
      actions: read
      contents: read
    uses: ./.github/workflows/ai-safe2-product-evidence.yml
    with:
      observation_artifact: product-ci-observation
      subject: ${{ format('pr-{0}', github.event.pull_request.number) }}
      base_revision: ${{ github.event.pull_request.base.sha }}
      head_revision: ${{ github.event.pull_request.head.sha }}
      capabilities_json: '["targeted-validation", "regression-validation"]'
      adapter_id: repository-product-tests
      adapter_name: Repository product tests
      adapter_version: 1.0.0
```

The reusable workflow checks out the exact head, classifies the change, creates
the decision skeleton, validates the observation, builds the receipt, maps only
the listed capabilities that the selected route requires, attaches the
envelope, reevaluates the record, and
uploads the complete evidence bundle. It fails after preserving the bundle if
the product evidence is `failed` or `unavailable`. A passing product result does
not satisfy semantic, security, specialist, rollback, or other evidence unless
the repository uses a separate evidence adapter built for that evidence type.
The generic CI mapper rejects those four capability classes.

A guarded product's initial canary attached evidence manually. Its enhanced
decision stayed at `hold` while semantic review was missing, and its critical
decision stayed at `hold` while specialist review was missing. Retain the
native result, source observation, receipt, envelope, and reevaluated record
together.

### Deploy scoped pull-request checks

The starter supplies risk routing, CLI decision evaluation, and the human
decision record. Integrate scoped execution into your existing CI workflow.
Keep the decision artifacts on every PR.

1. List the required checks and what each protects. Keep baseline security,
   secrets, and policy checks. Select a higher-risk tier for executable UI
   behavior, build and deployment settings, auth, policy, and ambiguous files.
2. Define which jobs apply to each change. Use link and asset checks for
   editorial updates, local routes and a rendered preview for approved static
   pages, an impact report for framework or policy prose, and product suites
   for solution changes. Require the most protective applicable checks for
   mixed changes.
3. Apply conditions to individual jobs. Publish a verdict against the
   candidate revision that shows the selected scope, the expected jobs and
   observed outcomes. A policy skip satisfies the applicability decision only.
   It does not count as test or review evidence.
4. Run in shadow mode with existing checks active. Retain hosted results from
   each applicable change type and one deliberate failure. Verify that a
   missing route or an unexpected skip fails the verdict and that an ordinary
   content update does not request an external AI review.
5. Have the repository owner require the verified verdict before enabling
   skips. If the ruleset requires individual matrix jobs, test what check
   names the host emits when a matrix is skipped. Require the verified matrix
   verdict before removing any per-leg requirement. Verify the ruleset and
   run a second set of representative PRs. Keep deployment approval and live
   hosting verification on their own gates.

See the [AI SAFE2 reference rollout](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/docs/engineering/PR-DECISION-EVIDENCE-WORKFLOW.md#ci-rollout)
for the source repository's variable, allowlist, and exception procedure.
Use the [upgrade steps](UPGRADE-BASELINE-AND-ACCEPTANCE.md#upgrade-an-existing-installation)
when adding this to an installed workflow.

### Level 3: Development methods

Add Superpowers or another structured method when the team needs better
problem framing, planning, test-first implementation, debugging, or completion
verification. Methods shape how work is done. They do not satisfy security or
release evidence by themselves.

### Level 4: Semantic and security reviewers

Enable Codex, Claude, Codex Security, Claude security review, PR-Agent,
Greptile, or other providers through bounded adapters. Record the provider,
version, data boundary, reviewed scope, result, limitations, and availability.

AI reviewers remain advisory unless an existing human-owned policy explicitly
uses a deterministic result as an enforcement input. Provider failure is never
approval.

### Level 5: Runtime evidence

For agentic systems, connect NEXUS, MCP controls, Sovereign Runtime, or another
runtime implementation. Source review cannot prove that identity, delegation,
tool calls, receipts, rollback, or stopping authority behaved correctly in the
deployed environment.

## Choosing optional modules

| Repository goal | Start with | Add when |
|---|---|---|
| Small application with low-impact releases | Standard routing and deterministic tests | Enhanced review when public APIs, data, or deployment behavior changes |
| Mobile application | Mobile profile, privacy, signing, permissions, API compatibility | Security review for auth, payments, storage, telemetry, or release automation |
| Game | Game profile, save/economy/authority/performance tests | Critical review for multiplayer authority, purchases, signing, or migrations |
| API or service | API profile, schema compatibility, authz, migration, rollback evidence | Security review for identity, secrets, tenant isolation, or infrastructure |
| Agent or MCP system | Agent/MCP profile, tool-surface and prompt-injection tests | Runtime receipts and enforcement when tools or delegated authority are enabled |
| Agent skill import or marketplace | Skill Onboarding profile, exact-byte admission, capability-envelope, and provider-package tests | Host enforcement and deployed identity evidence before protected actions are trusted |
| Major integration or release | Compare prior and current evidence | Strategic reviewer and named specialist for cross-cutting risk |

The game and Skill Onboarding profiles ship as bundled previews. Other profiles
in this table describe the intended modular structure, not delivered files.

## What installation does not do

- It does not change provider credentials, models, hooks, or MCP servers.
- It does not enable Codex, Claude, Greptile, or another external reviewer.
- It does not infer that a missing check passed.
- It does not make a compliance or certification determination.
- It does not merge, release, deploy, accept risk, or alter policy.
- It does not automatically discover upstream updates.
- The setup assistant does not create accounts, install external tools, add
  secrets, enable repository apps, change branch protection, or authorize a
  decision.

## Extending safely

1. Add a domain profile rather than editing core contracts.
2. Add a method module for planning or implementation behavior.
3. Add an adapter for a reviewer, scanner, or runtime producer.
4. Normalize its output into an evidence envelope.
5. For CI producers, emit a CI execution receipt before creating the evidence
   envelope; do not convert a generic wrapper exit code into a root cause.
6. Add hostile fixtures for timeout, stale revision, empty success, malformed
   output, and provider unavailability.
7. Pin the dependency and update it in an isolated pull request.
8. Add new documentation to the ownership map and name its canonical sources.
9. Keep authorization with a named human.

## What good adoption evidence looks like

An adoption is demonstrated when a real pull request:

- routes as expected for the changed paths;
- records the exact commit and policy version;
- preserves failed and unavailable providers truthfully;
- lists missing required capabilities;
- reaches `ready_for_human_decision` only when every requirement has produced
  evidence for that revision;
- records the final human decision separately.

A green installation check proves configuration and contract behavior. It does
not prove that every reviewer ran or that the application is secure.

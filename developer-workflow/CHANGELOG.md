# Changelog

## Unreleased

- Records the SkillGate service-key migration canary from policy rejection
  through redesign and owner merge. The create-only additive-migration control
  rejected `ALTER TABLE ... ADD COLUMN`; the implementation moved to a
  companion table and index, then passed 108 tests, deterministic security
  diff, and source rollback without weakening the control. Keeps hosted
  evidence bound to the final pull-request head rather than the merge commit.
- Records continued SkillGate adoption through guarded deletion and a
  main-compatibility repair. The evidence shows a successful stacked rollback,
  a failed main-base rollback caused by stale version-bound test data, and a
  GitHub artifact download blocked by the account egress limit. Adds guidance
  to keep a compact evidence summary inspectable outside retained artifacts.
- Records the permanent framework and SkillGate squash-merge revisions for the
  external canary. Keeps product evidence bound to the tested pull-request head
  and records the separate successful post-merge provenance run.
- Adds a reusable exact-head product-evidence workflow and deterministic CI
  receipt mapper. The adapter accepts only capabilities required by the current
  decision, rejects review and rollback capabilities, retains failure
  attribution, attaches the evidence, reevaluates the decision, and fails
  closed when product evidence was not produced. The reusable job maps only
  capabilities that both the adapter declares and the selected route requires.
- Keeps the mapper portable when an installer cannot preserve executable mode;
  the workflow invokes it explicitly through Python.
- Records the automated SkillGate exact-head canary: 59 tests passed, five
  machine capabilities attached, and the critical decision held for four
  missing independent capabilities. Preserves the final observation, receipt,
  route, decision, artifact IDs, digests, expiry, and two corrective run
  findings.
- Verifies the checked-out revision, selects the repository's configured
  profile, and indexes hosted artifacts with upload IDs, hashes, and requested
  retention. Documents how to attach a real test result and reevaluate the
  decision.

- Adds the 2026-12-02 SkillGate external canary evidence package with standard,
  enhanced, and critical route results from one baseline, exact run and
  artifact identifiers, evidence attachment, and a controlled `hold` result.
- Checks out the pull-request head explicitly in the starter contract workflow
  and removes stale placeholder risks when attached evidence is reevaluated.
- Records open adoption findings for automatic evidence attachment, CLI pin
  drift, expiring artifacts, and the public 1.1.0 admission package.
- Adds a Skill Onboarding preview profile for quarantine, exact-byte admission,
  read-only MCP, control API, provider-package, and offline-package changes.
- Documents that Developer Workflow routes source changes while SAFE2 admission
  receipts and host enforcement remain separate authority boundaries.
- Adds a stable clean-wheel verdict and documents the required-check migration
  before scoped CI can skip a matrix.
- Documents scoped PR checks, deployment in shadow mode, and the upgrade and
  rollback procedure. The framework repository is the reference implementation.
- Binds evidence attachment to the recorded policy and preserves human
  decisions. Rejects handoffs that report writes without a write boundary.
- Includes the evidence envelope schema in the repository export.
- Adds hosted package qualification and a clean local export installation
  canary. Release evaluation enforces the six mandatory evidence capabilities;
  decision evaluation preserves previously recorded residual risks.
- Adds project-type-aware setup guidance, a versioned product-profile contract,
  and an explicit catalog that separates the bundled game preview from planned
  mobile, API/service, AI-agent, and infrastructure profiles.
- Adds release qualification that remains at hold until local, hosted, canary,
  security, placeholder, and package-integrity evidence matches the candidate
  revision.
- Adds a documentation-ownership map and freshness validator for canonical,
  hand-authored, generated, historical, and vendored surfaces.
- Fails the local gate for unowned Markdown, stale generated mirrors, missing
  source files, unsafe paths, and missing interpretation notices.
- Adds an adversarial-assurance receipt and evaluator for property, mutation,
  and fuzz campaigns with explicit findings, skips, timeouts, failures, and
  unavailable tools.
- Adds a deterministic evidence bridge that verifies envelope schemas,
  canonical digests, subject identity, and revision before attachment.
- Adds review-provenance records for producer identity, inputs, author
  relationship, known overlap, and observed separation without claiming
  independent assurance.
- Adds agent execution-boundary and handoff contracts for scoped tools, admitted
  skills, concurrency, subagent depth, time, tool calls, stops, and authority.
- Validates handoff identity, starting revision, changed paths, skill admission,
  and stop-condition consistency without treating the handoff as completion
  proof.
- Adds a repository-owned pre-commit entry and local gate for contract tests,
  package validation, and a narrow strict-mypy boundary.
- Keeps hosted CI and security checks as separate revision-bound evidence.
- Adds a read-only project map with observable language, ecosystem,
  automation, instruction, documentation, and review-candidate evidence.
- Reuses AI SAFE2 CLI development plans and receipts instead of defining
  competing Developer Workflow contracts.
- Adds a revision-bound CI execution receipt, deterministic evaluator, and
  failure taxonomy that separates environment, build, transport, harness,
  application assertion, post-processing, and evidence-publication outcomes.
- Adds repository-template parity and regression cases for missing
  prerequisites, zero-test success, and tests that pass before a wrapper fails.
- Documents emulator preflight, canary execution, diagnostic order, and the
  boundary between a CI receipt and a general-purpose evidence bridge.
- Adds a schema-valid repository baseline that records observable facts without
  presenting configuration as proof that a check ran or a human reviewed it.
- Defines acceptance measures and an eight-PR upgrade sequence for execution,
  local validation, review independence, adversarial testing, documentation
  ownership, and release qualification.
- Reframes the package around the developer outcome and observable before/after
  change instead of starting with internal contracts.
- Adds an adoption guide, module-selection guidance, architecture diagram, and
  repository structure explanation.
- Adds a deterministic repository-specific workflow explainer.
- Publishes the installed workflow explanation in the starter pull-request job
  summary and as a retained artifact.
- Makes pinned AI SAFE2 CLI decision routing and a revision-bound human
  decision record required starter artifacts rather than optional setup.
- Clarifies which integrations are delivered, optional, manifest-only, or
  still require a repository-specific evidence bridge.
- Adds a goal-based setup assistant that always includes the required core and
  generates an explicit plan for selected planning, review, security,
  strategic-review, and runtime modules.
- Adds a task-oriented setup guide for OpenRouter/PR-Agent, Greptile,
  Superpowers, CodeQL, Semgrep, Gitleaks, specialized AI security reviewers,
  runtime adapters, credentials, acceptance tests, and upstream updates.

## 0.1.0 - 2026-10-08

Initial contract preview.

- Defines AI SAFE2 Core separately from the CLI and product workflows.
- Adds provider-neutral adapter and evidence contracts.
- Adds a game-development profile and dual Claude/Codex guidance.
- Places MCP Pro and Agency Check on the same evidence foundation while
  preserving their distinct professional and everyday decision experiences.
- Registers NEXUS, Sovereign Runtime, and Drift/Love Equation as adapters.
- Adds pinned-upstream and isolated-upgrade policy.
- Adds validation and decision-record generation scripts.
- Hardens terminal decision records so approvals and rejections require a
  named human, timestamp, and rationale.
- Adds deterministic, revision-bound evidence evaluation without granting
  merge or release authority.
- Makes the starter CI classify every pull request and retain its route as a
  replayable artifact.
- Defines canonical evidence-digest semantics and truthful failed/unavailable
  execution requirements.


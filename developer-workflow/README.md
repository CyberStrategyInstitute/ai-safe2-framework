<div align="center">

[![Area: Developer Workflow](https://img.shields.io/badge/Area-Developer_Workflow-0F766E?style=flat-square)](README.md)

# AI SAFE² Developer Workflow

<!-- ENTRY-ROUTES:START -->
**On this page:** [Adopt](#use-developer-workflow-with-v35) · [Install](#what-changes-after-installation)
<!-- ENTRY-ROUTES:END -->

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../README.md)
[Framework home](../README.md) | [Topic map](../docs/README.md) | [Mapping validation](../docs/ROSETTA-STONE-V35.md) | [Component status](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

### Replayable evidence and human-owned decisions for software delivery

[![AI SAFE²](https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square)](../README.md)
[![Developer Workflow](https://img.shields.io/badge/Developer_Workflow-v0.1.0-820F1A?style=flat-square)](docs/RELEASE-PLAN.md)
[![Minimum CLI](https://img.shields.io/badge/Minimum_CLI-1.1.1-808080?style=flat-square)](../safe2/README.md)

[Framework Home](../README.md) | [Documentation Map](../docs/README.md) | [CLI](../safe2/README.md) | [Architecture](docs/ARCHITECTURE.md) | [Adoption Guide](docs/ADOPTION-GUIDE.md) | [CI Evidence](docs/CI-EXECUTION-EVIDENCE.md) | [Tool Setup](docs/TOOL-SETUP-GUIDE.md) | [Game Quickstart](docs/GAME-DEVELOPER-QUICKSTART.md)

**Previous:** [← AI SAFE² CLI](../safe2/README.md) | **Next:** [NEXUS →](../NEXUS/)

</div>

---

Version: 0.1.0 contract preview

Minimum AI SAFE2 CLI: 1.1.1

This compatibility floor includes the public admission package required by a
canary for a guarded product. PyPI 1.1.0 does not contain `safe2.admission` or
advertise the `admission` extra. See [component versions](../docs/COMPONENT-VERSIONS.md).

AI SAFE2 Developer Workflow gives a software repository a visible,
provider-neutral decision process for pull requests and releases. It determines
what evidence a change needs, records what was actually produced for the exact
revision, and preserves the decision for the human who chooses whether to
merge or release.

It does not replace Claude, Codex, Superpowers, tests, scanners, or human
review. It gives those tools a common evidence contract and prevents silence,
provider failure, or a green wrapper from becoming approval.

<!-- V35-ADOPTION:START -->
![Build with criteria and evidence](../assets/delivery-evidence-v35.svg)

Plans, reviews and receipts support decisions. They do not authorize deployment.

## Use Developer Workflow with v3.5

**Source status: contract-preview.** Change routing and evidence receipts retain human merge/release decisions; v3.5 adoption guidance is explicit.

**Next:** Bind consequential plans to exact revision, target, delegated scope, success criteria and rollback. A plan or review cannot authorize a runtime effect.

[Review the adoption requirements](../docs/V35-ECOSYSTEM-ADOPTION.md) | [Current control contracts](../docs/CONTROLS-V3.5.md) | [Research rationale](../research/README.md) | [Source and published versions](../docs/COMPONENT-VERSIONS.md)
<!-- V35-ADOPTION:END -->

## What changes after installation

| Before | With the contract preview installed |
|---|---|
| Every change can receive the same review | Changes route to `standard`, `enhanced`, or `critical` requirements |
| Test and reviewer output is scattered | Evidence has a common status, producer, capability, and revision |
| A successful job can hide an absent review | `failed`, `unavailable`, and `not_requested` cannot satisfy required evidence |
| AI tools can appear to be decision-makers | Tools observe or recommend; a named human retains approval authority |
| Switching providers changes the process | Claude, Codex, scanners, and later adapters can change behind stable contracts |
| Review history explains what ran, not why | The route, evidence requirements, limitations, and human decision can be replayed |

This preview establishes that structure and includes deterministic adapters for
validating a CI execution receipt, mapping it to named decision capabilities,
attaching it to the same-revision decision record, and reevaluating the record.
Repository-specific automation must still collect the native result and create
the source observation. Missing required evidence keeps the decision at `hold`.

The starter verifies the checked-out revision, uses the repository's configured
profile, and uploads an artifact manifest with file hashes and the observed CLI
version. The reusable product-evidence workflow carries a repository-owned CI
observation into the decision record for the exact tested commit. Use the
[product evidence steps](docs/ADOPTION-GUIDE.md#attach-product-validation) to
configure the bounded capability mapping.

### Scope CI to the change

The framework repository includes a reference implementation for editorial,
static-web, framework, and solution changes. Its CI verdict shows the detected
scope, results, and which application suites scoped mode would skip. The
implementation starts in shadow mode with the full suite running.

The portable starter continues to use `standard`, `enhanced`, and `critical`
risk tiers and produce the CLI result and human decision record. To scope an
adopting repository's jobs, map those tiers and the changes in that project to
its checks using the [adoption and deployment steps](docs/ADOPTION-GUIDE.md#deploy-scoped-pull-request-checks).
For an existing install, follow the [upgrade and rollback steps](docs/UPGRADE-BASELINE-AND-ACCEPTANCE.md#upgrade-an-existing-installation).

## The workflow at a glance

```mermaid
flowchart LR
    A[Pull request] --> B[Classify changed paths]
    B --> C{Route}
    C -->|Standard| D[Targeted validation]
    C -->|Enhanced| E[Validation plus semantic review]
    C -->|Critical| F[Security, specialist, and rollback evidence]
    D --> G[Revision-bound evidence]
    E --> G
    F --> G
    G --> H{Required evidence present?}
    H -->|No| I[Hold with missing evidence]
    H -->|Yes| J[Ready for human decision]
    J --> K[Named human approves, rejects, or defers]
```

The workflow may prepare a decision. It cannot authorize one.

## What you receive

- stable adapter, evidence-envelope, decision-record, and workflow contracts;
- a candidate portable CI execution receipt that separates environment, build, test,
  post-processing, and evidence-publication outcomes;
- deterministic standard, enhanced, and critical change routes;
- required AI SAFE2 CLI decision routing and a revision-bound human decision
  record initialized to `hold` on every pull request;
- ready-to-customize game-development and Skill Onboarding profiles;
- a read-only starter GitHub workflow that emits a replayable route artifact;
- shared Claude and Codex repository instructions without replacing either
  provider's configuration;
- revision-bound evidence evaluation that can only reach
  `ready_for_human_decision`;
- an installation-explanation generator for the adopting repository;
- a guided setup assistant that starts with the required core and recommends
  optional planning, review, security, strategic-review, and runtime modules
  from explicit repository goals;
- manifests and boundaries for deterministic tools, AI reviewers, security
  reviewers, runtime systems, MCP Pro, Agency Check, Sovereign Runtime, and
  Drift/Love Equation integrations;
- an upstream dependency policy that favors pinned, isolated upgrades.

AI SAFE2 CLI decision routing and the human decision record are required core
capabilities. External reviewer and scanner execution remains opt-in.

The next release is governed by a measured
[upgrade baseline and acceptance contract](docs/UPGRADE-BASELINE-AND-ACCEPTANCE.md).
It distinguishes repository configuration from observed execution and does not
infer human-review enforcement from `CODEOWNERS` alone.

Use [project discovery](docs/PROJECT-DISCOVERY.md) to create a read-only map of
observed languages, ecosystems, automation, instructions, documentation entry
points, and paths that require human boundary review. Planning and receipts
remain owned by the AI SAFE2 CLI contracts.

Use the [local validation and type boundary](docs/LOCAL-VALIDATION-AND-TYPES.md)
to catch Developer Workflow contract, test, and strict-type failures before a
push. A local pass does not replace hosted revision-bound evidence.

Use [bounded agent execution](docs/BOUNDED-AGENT-EXECUTION.md) to name task
ownership, scope, allowed tools, admitted skills, budgets, stop conditions, and
the structured handoff expected from an agent. Existing CLI plans, skill-gate
evidence, task receipts, and development receipts remain the owning evidence.

Use the [evidence bridge and review-provenance
contract](docs/EVIDENCE-BRIDGE-AND-REVIEW-PROVENANCE.md) to attach validated,
same-revision evidence to a decision record and record known reviewer
dependence. Attachment does not run, evaluate, or authenticate a provider.

Use [adversarial software assurance](docs/ADVERSARIAL-SOFTWARE-ASSURANCE.md)
to report property, mutation, and fuzz campaigns without hiding findings,
skips, timeouts, failures, or unavailable tools. The evaluator reports the
campaigns; it does not run the tools or accept residual risk.

Use [documentation ownership and freshness](docs/DOCUMENTATION-OWNERSHIP.md)
to identify canonical, hand-authored, generated, historical, and vendored
surfaces. The local gate detects unowned Markdown and stale export mirrors.

Use [release qualification](docs/RELEASE-QUALIFICATION.md) to separate a built
candidate from a qualified release. Local, hosted, canary, security,
placeholder, and package-integrity evidence must match the candidate revision
before a named human makes the release decision.
Installing this pack does not call an external model, add credentials, or
change Claude or Codex settings.

## Choose the rigor your repository needs

The base package is intentionally small. Add modules according to the outcome
and risk boundary, not because every tool exists.

| Goal | Suggested module | What it contributes | Preview status |
|---|---|---|---|
| Consistent implementation planning and debugging | Superpowers methods | Brainstorming, plans, test-first work, debugging, verification | Optional external method |
| Contextual code-quality review | Codex or Claude code review | Semantic findings and a second engineering perspective | Adapter contract; execution is not bundled |
| Security-sensitive change review | Codex Security or Claude security review | Diff-focused vulnerability analysis and threat-boundary review | Adapter contract; execution is not bundled |
| Deterministic vulnerability and quality checks | CodeQL, Semgrep, Gitleaks, tests | Repeatable findings suitable for merge gates | External tools; normalize their output |
| Strategic integration or release review | Greptile or another reviewer | Selective repository-context review at major integration points | Optional advisory integration |
| Runtime authority and tool-call enforcement | NEXUS or another implementation | Enforcement evidence beyond source review | Separate runtime surface |
| Human-readable action review | Agency Check | Translates evidence into a bounded human decision card | Separate product surface |
| Agent skill supply-chain changes | Skill Onboarding profile | Routes quarantine, admission, MCP, control, provider, and packaging boundaries | Bundled preview; partial external canary for a guarded product with repair findings |

The table is a decision menu, not a claim that every integration executes in
this preview. See [Adoption and capability guide](docs/ADOPTION-GUIDE.md).

## Repository structure

```text
developer-workflow/
├── README.md                         Start here
├── profiles/                         Reusable domain routing profiles
├── schemas/                          Stable adapter, evidence, and decision contracts
├── scripts/                          Classify, validate, build, evaluate, explain
├── adapters/                         Integration registry and declared boundaries
├── repository-template/
│   ├── .ai-safe2/                    Repository policy and selected profile
│   ├── .github/                      PR template and read-only route workflow
│   ├── AGENTS.md                     Provider-neutral/Codex instructions
│   ├── CLAUDE.md                     Claude entry point to the same policy
│   └── scripts/                      Self-contained repository tools
├── tests/                            Contract and adversarial regression tests
└── docs/                             Architecture, adoption, integrations, gaps, releases
```

The CI execution evaluator is deliberately repository-owned after adoption.
It records explicit phase observations and test counts; it does not infer root
cause from a generic wrapper exit code. See
[CI execution evidence and failure attribution](docs/CI-EXECUTION-EVIDENCE.md).

An adopting repository should vendor only the files it needs, record the
upstream commit and local adaptations, and update through reviewed pull
requests. It does not need to copy the AI SAFE2 framework content.

## Five-minute game-developer setup

1. Install and verify AI SAFE2 in an isolated environment:

   ```console
   python -m pip install "ai-safe2[all]==1.1.1"
   safe2 --version
   safe2 self-check --strict
   ```

2. Copy `repository-template/` into the game repository.
3. Copy or adapt `profiles/game.json` as `.ai-safe2/profiles/game.json`.
4. Replace repository owners and example commands with real values.
5. Generate a goal-based setup plan. This asks what outcomes need help but
   does not install services or add credentials:

   ```console
   python scripts/setup_assistant.py \
     --interactive \
     --output AI-SAFE2-SETUP-PLAN.md
   ```

6. Validate and generate the repository-specific explanation:

   ```console
   python scripts/validate_workflow.py --root .
   python scripts/explain_workflow.py \
     --workflow .ai-safe2/workflow.json \
     --profile .ai-safe2/profiles/game.json \
     --output AI-SAFE2-DEVELOPER-WORKFLOW.md
   ```

7. Read the generated plan and explanation, confirm the paths, selected
   modules, and required evidence,
   then open a setup pull request. Claude and Codex continue to work as they
   did before.

See [Game Developer Quickstart](docs/GAME-DEVELOPER-QUICKSTART.md) and
[Tool Setup and Capability Selection](docs/TOOL-SETUP-GUIDE.md).

## Decision and provider states

The workflow never converts silence into success:

- `produced`: expected evidence exists for the exact subject revision;
- `unavailable`: the provider could not be reached or used;
- `failed`: the provider ran but did not complete correctly;
- `not_requested`: policy did not require the provider;
- `hold`: evidence or human judgment is still required;
- `ready_for_human_decision`: required evidence is present, but no merge or
  release has been authorized.

CI receipts additionally distinguish `environment_preflight`, `build`,
`test_transport`, `test_harness`, `application_assertion`, `postprocess`,
`evidence_publication`, and `unknown` failure classes. These classifications
explain the evidence boundary; they do not authorize a decision.

## Product boundary

```text
AI SAFE2 Core
  policy + evidence + decision state + provenance + replay contracts

Surfaces
  CLI | NEXUS | Skills | MCP | SDK/API

Product workflows
  Developer Workflow | MCP Pro | Agency Check | future domain workflows

Replaceable modules
  profiles | methods | reviewers | scanners | runtime adapters
```

The CLI is the supported operator and CI interface to AI SAFE2 Core. It is not
the architectural core. See [Architecture](docs/ARCHITECTURE.md).

## Benefits and tradeoffs

**Benefits:** proportionate review, truthful provider states, reduced provider
lock-in, revision-bound evidence, inspectable authority, and a clearer path to
stronger planning or security when the repository needs it.

**Tradeoffs:** teams must define real critical paths, maintain pins, map their
checks to capabilities, and keep a human decision owner. More rigorous routes
can add time and cost. The preview does not automatically make a repository
secure, compliant, or release-ready.

## Release status

Version 0.1.0 is a stable contract preview for controlled adoption. It does not
claim automatic provider execution, automatic certification, or independent
validation. See [Current State and Release Gap](docs/CURRENT-STATE-AND-GAPS.md).

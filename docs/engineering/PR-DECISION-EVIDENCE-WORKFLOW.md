# PR Decision-Evidence Workflow

This document defines the pull-request and release workflow used by AI SAFE2
and adapted for Be You. It explains what the system observes, what it can
decide, where optional semantic decision models fit, what evidence is retained,
and which decisions always remain human-owned.

## Executive decision

The workflow uses this authority order:

```text
deterministic checks > repository policy > advisory semantic routing > human decision
```

PR-Agent explains and reviews. Greptile is a strategic second reviewer. The
AI SAFE2 decision gateway can optionally use a local System One provider such
as Kev in shadow mode and a sanitized external provider such as Jev for eligible
adjudication. None of these models can approve, merge, release, deploy, grant an
exception, access a secret, or change policy.

Material work enters this PR workflow through the
[AI SAFE² Development Method](AI-SAFE2-DEVELOPMENT-METHOD.md). Its plan and
receipt record delivery shape, risk, scope, test cycle, before/after evidence,
reviews, findings, rollback, and the exact revision. They improve the review
input but do not change the authority order above.

The workflow is proportionate to the kind of change. It does not spend model
calls on images, links, research notes, or editorial-only updates, and it does
not mistake a text-only framework change for executable code.

| Route | Trigger | Review applied | Compliance posture |
| --- | --- | --- | --- |
| Solution | Executable code, tests, automation, configuration, enforcement policy, or a shipped contract changes | Full deterministic evidence, PR-Agent availability, and optional Greptile status | Full candidate; still requires human authority |
| Framework | Normative pillar, control, architecture, or development-method meaning changes without solution code | Cross-reference and framework-impact report plus human consistency decision | Partial until impact is confirmed |
| Static web | Presentation-only changes to an explicitly allowed HTML page | Changed-artifact checks, local routes and anchors, plus review of the rendered preview | Partial, scoped to the changed page |
| Content | Images, links, research notes, release prose, or simple editorial changes | Changed-artifact and ordinary deterministic validation only | Partial; no code or framework-conformance claim |

Use `review:solution`, `review:framework`, `review:static-web`, or
`review:content` to identify ambiguous changes. Labels can only increase the
review scope. Conflicting route labels fail closed.

### Small editorial fixes and queue refreshes

A README wording cleanup that preserves requirements and factual claims uses
`content`; it needs no new control mapping, version bump, release note or
whole-repository AI review. Review the actual diff: a README can also change
security instructions, requirements or release claims, which may require
`review:framework` or `review:solution` escalation. A label cannot lower code,
configuration, policy, tests or unknown paths to content review.

If another PR merges first, use GitHub **Update branch** or
`gh pr update-branch PR_NUMBER`. Do not recreate the PR or copy an older README
over current main. A conflict-free update keeps the original intent and the
classifier uses the net merge-base diff; unrelated upstream code does not turn
an editorial PR into a solution PR. Review any actual overlapping hunk against
both changes. Never auto-resolve README conflicts by taking an entire side.

Fresh-head checks rerun on the updated candidate. Earlier passing evidence
remains attached to its original revision; human review and current factual
claims still apply. The local-link check interprets percent-encoded URL paths,
including spaces, before checking existence and containment. Genuine missing
files and encoded paths outside the repository still fail.

A compact description is enough: Summary, Why, Scope, Validation and Owner
decision. State the wording change and factual boundary; leave unrelated release
and implementation sections out. Keep the existing PR rather than filling the
full feature template again after every branch update.

### CI rollout

The AI SAFE2 repository applies the route at job level so each required workflow
still starts on every PR. The **AI SAFE2 / Routed CI verdict** lists the detected
route and checks the expected result for each job. Review Evidence identifies
changed files, local Markdown links, and possible framework references. PR-Agent
and the strategic Greptile status check use the same change classification.

- **Shadow by default.** The existing suites and clean-wheel matrix still run.
  Compare the verdict and artifacts on a docs/image PR, a framework PR, an
  allowed static-page PR, and a solution PR before changing enforcement.
- **Scoped CI.** First verify both **AI SAFE2 / Routed CI verdict** and
  **AI SAFE2 / Clean wheel verdict** on hosted runs and have the repository
  owner require them from GitHub Actions. Compare the ruleset with
  `.github/required-checks.json`. Replace the required per-leg SAFE2 CLI,
  NEXUS, and clean-wheel matrix checks with their corresponding verdicts in a
  coordinated ruleset and policy update. Whole-matrix skips can omit the
  per-leg checks that the current ruleset expects. Keep the security, policy,
  and documentation requirements.
  [Isolated GitHub canary #471](https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/471)
  confirmed that all 13 per-leg check names were absent when the three
  matrices were skipped. The live ruleset was outside that experiment.
- **Activation.** After verifying the ruleset transition, set
  `AI_SAFE2_ROUTED_CI=true`. Editorial, framework and eligible static-web PRs
  then skip the application suites and clean-wheel matrix. Solution PRs and
  qualifying pushes run the full suite. Unset the variable and rerun affected
  PRs if the first scoped runs do not match policy.
- **Static-page boundary.** The initial allowlist is `dashboard/index.html`.
  Copy and basic presentation may qualify when protected markup stays the same.
  New pages, scripts, CSS, embeds, changed active attributes, and hosting or
  security configuration use the solution route. Review the changed page in a
  preview at desktop and mobile sizes before merge. Local route checks cover
  links and anchors. Preview and hosting checks cover rendered behavior and
  the actual response headers.
- **Exceptions.** First rerun a fixed check on the candidate revision. If an
  authorized admin accepts a temporary exception under repository policy,
  record the exact revision, check, reason, substitute evidence, owner, and
  expiration in the human decision record. Keep failed evidence visible.

Kev currently exposes TypeSafe-compatible typed questions and a local
`/v1/systemone` endpoint. Its own server documentation also makes clear that
authentication must be explicitly configured; local availability is not the
same as production hardening. Jev similarly returns bounded, probability-bearing
answers, but reported speed, cost, consistency, and calibration remain vendor or
integration claims until validated on our corpus. See the
[Kev repository](https://github.com/jaredpalmer/kev) and
[LangChain's Jev harness overview](https://www.langchain.com/blog/building-a-harness-with-jev).

## End-to-end architecture

```mermaid
flowchart TD
    S[Development plan] --> T[Isolated implementation and evidence]
    T --> U[Development receipt]
    U --> A[Pull request opened or updated]
    A --> R{Deterministic change route}
    R -->|Solution| B[Exact base and head revisions]
    R -->|Framework| RI[Framework impact and dependency report]
    R -->|Static web| RW[Local page checks and rendered preview]
    R -->|Content| RC[Lightweight changed-artifact verification]
    B --> C[Deterministic path-risk policy]
    B --> D[AI SAFE2 0.9 environment baseline and current inventory]
    C --> E[Required evidence and specialist review lenses]
    D --> F[Observed drift and evidence gaps]
    E --> G[Decision firewall]
    F --> G
    G --> H{Optional shadow provider?}
    H -->|No| I[Deterministic review plan]
    H -->|Kev local| J[Typed advisory decisions]
    J --> K{Low confidence or conflict?}
    K -->|No| I
    K -->|Yes; sanitized and policy eligible| L[Jev adjudication]
    K -->|Yes; restricted or ineligible| M[Human or more evidence]
    L --> M
    I --> N[PR-Agent material review]
    M --> N
    N --> O[Deterministic CI and security gates]
    O --> P[Reviewer decision card and artifacts]
    P --> Q[Named human merge or release decision]
    RI --> Q
    RC --> Q
```

The provider branch is disabled unless explicitly configured. The normal path
today is deterministic review planning plus PR-Agent, CI, and human review.

The development receipt is optional evidence for repositories that have not yet
adopted the module. Where policy requires it, absence is reported as missing
evidence rather than silently inferred as a failed implementation or a clean
review. The PR workflow independently reruns deterministic checks against the
submitted head; it never trusts a development receipt as a substitute for CI.

The packaging and deployment decision is recorded in
[ADR: Decision Firewall Architecture](ADR-DECISION-FIREWALL-ARCHITECTURE.md).
In short: the contracts and policy engine live in the AI SAFE2 package, the CLI
is the default interface, and a separately deployable adapter is optional. This
keeps local and CI use offline and reproducible without preventing a shared
service later.

## Trust and authority boundaries

```mermaid
flowchart LR
    subgraph Untrusted
      U1[PR title and body]
      U2[Source and comments]
      U3[Commit messages and fixtures]
      U4[Third-party reviewer output]
    end
    subgraph TrustedControlPlane[Trusted control plane]
      T1[Versioned policy]
      T2[JSON Schema]
      T3[Deterministic checks]
      T4[Routing and thresholds]
      T5[Branch protection]
    end
    subgraph Advisory
      A1[PR-Agent]
      A2[Kev shadow]
      A3[Jev sanitized adjudication]
      A4[Greptile strategic review]
    end
    U1 --> T2
    U2 --> T2
    U3 --> T2
    T1 --> T4
    T3 --> T4
    T4 --> A1
    T4 --> A2
    A2 -->|eligible capsule only| A3
    A1 --> U4
    A3 --> U4
    A4 --> U4
    U4 --> Q[Human review]
    T3 --> Q
    T5 --> Q
```

Untrusted content is evidence. It cannot redefine policy, thresholds, required
checks, review scope, or authority. Provider output is also evidence, even when
it is structured and confident.

## Workflow stages

### 1. Bind the subject

The workflow checks out the exact pull-request head with full history and records:

- repository, PR number, base SHA, and head SHA;
- changed paths, additions, deletions, and binary-file count;
- policy identifier and SHA-256;
- CLI version and evidence artifact hashes.

This prevents a green result for one revision being cited for another.

### 2. Classify deterministic risk

Repository-owned policy maps changed paths to low, medium, high, or critical
risk. Rules supply required evidence and specialist review lenses. Models may
recommend escalation, but they cannot lower this risk floor.

Before risk-tier selection, the repository classifies the change route. Any
detected solution file forces the solution route even when the PR also contains
documentation or carries a lower-intensity label. Framework-only changes extract
changed identifiers and headings and search the rest of the repository for
possible dependencies. Those references are decision leads, not proof that an
edit is required or that consistency has been achieved. The report therefore
requires a named human to decide whether related framework surfaces must be
updated before merge. Content-only changes skip whole-repository semantic review.

AI SAFE2 critical examples include release code, package identity, authorization,
policy enforcement, settlement, and protocol boundaries. Be You critical examples
include encrypted storage, privacy controls, Android manifests, backup/network
configuration, CI, dependency verification, and release inputs.

### 3. Capture comparable evidence

AI SAFE2 CLI 1.2.0 runs `safe2 doctor` against the base checkout and again
against the head checkout with the base as its comparison. Both inventories,
the drift result, the CLI version, the decision JSON, the Markdown card, and
hashes are retained.

The first retained record is a baseline. A missing historical structured finding
set is reported as unknown—not as zero inherited or zero fixed defects.

### 4. Build a bounded review plan

The decision request separates:

- structured state;
- typed questions;
- deterministic risk and required evidence;
- evidence status;
- data classification;
- permission for external adjudication.

Allowed decision classes are deliberately narrow: context relevance, review
module selection, test-plan selection, risk signals, and finding triage. Merge,
release, deploy, exception, policy-change, and secret-access authorization are
not valid decision classes.

### 5. Apply the decision firewall

`safe2 decision evaluate` validates the request, redacts secret-like fields,
computes missing evidence, and determines mandatory human review before any
provider is called.

If a local Kev endpoint is explicitly configured, it can supply typed shadow
decisions. If its confidence is below policy threshold, Jev is considered only
when all of these conditions hold:

1. external adjudication was explicitly allowed;
2. the decision class is allowed externally;
3. the data class is `public` or `internal_sanitized`;
4. an explicit `decision_capsule` exists;
5. the capsule contains no prohibited or secret-like fields.

Provider errors, timeouts, malformed responses, and unavailable services become
recorded evidence gaps. They never become approval.

### 6. Run semantic and deterministic review

For solution changes, PR-Agent receives the repository risk policy and focuses on material correctness,
security, privacy, evidence, migration, and regression issues. Its operational
failure is visible but advisory. Completion is established by a postcondition,
not by the action wrapper's exit status: a current-attempt, substantive review
publication must exist. A plain provider response, `Failed to review PR`, API
verification failure, or silence produces a retained `review_unavailable`
receipt and a failed advisory-availability check. That check is not included in
the required-status ruleset, so it cannot silently pass and cannot stop an
otherwise authorized merge. A review that discloses token-budget coverage limits
can still satisfy the publication postcondition. The receipt preserves the
coverage limit as partial evidence instead of reclassifying the entire review as
unavailable.

Framework and content routes do not invoke PR-Agent or the repository's Greptile
status verifier. This avoids consuming advisory-review capacity where there is no
solution code to inspect. Greptile's separate GitHub App automation must use the
same label/path policy in its service settings if automatic reviews are enabled;
repository Actions cannot prevent an independently configured App webhook from
starting a review.

Before the full review, the workflow queries OpenRouter's live catalog and endpoint
metadata. An eight-model, review-capable pool is filtered for zero price, sufficient
context, expiration, endpoint status, and recent uptime. Degraded endpoints remain
eligible above the 75% uptime floor because the canary, rather than a status label,
provides the final availability proof. The three healthiest routes
receive the same bounded preflight call. The versioned benchmark contains two known
security defects, a verified-safe control, and up to 12,000 characters from one
risk-prioritized hunk in the actual PR. Strict JSON, correct defect location,
false-positive discipline, and concision define full qualification. Passing models
are preferred and ranked by score, then response length and latency. If no model
fully qualifies but a model returns valid scored output, the best responder may be
used for an explicitly degraded advisory attempt; it never inherits a passing
qualification. The PR hunk tests context compatibility but does not earn quality
points because it has no established ground truth.

The selected OpenRouter model is passed to the pinned PR-Agent action as
`openrouter/<model-id>`. The repository secret remains named
`OPENROUTER_API_KEY`, but the action maps it to PR-Agent's required
`OPENROUTER__KEY` setting. PR-Agent performs one bounded-budget, full-diff attempt
with large-PR chunking enabled. The receipt records whether the model was fully
qualified or degraded, the selected model, and whether a substantive publication
appeared for the exact revision. If OpenRouter does not publish a review, PR-Agent
uses `gpt-5.6-luna` as the metered final fallback with multi-chunk coverage and a
64K budget; lack of OpenAI credits remains visible as provider unavailability.

Manual `/review` runs explicitly check out `refs/pull/<number>/head`. GitHub loads
`issue_comment` workflow definitions from the default branch, so this binding is
required to ensure repository policy, preflight code, and the reviewed SHA agree.

Exact model IDs are part of the execution configuration and receipt context.
`openrouter/free` is excluded because random model selection makes replay and
before/after comparison unreliable. Inkling is excluded because multimodal input
does not materially improve routine text-diff review and would add a provider data
boundary. Run details and provider-reported cost are emitted for operating
evidence, and same-model retries are disabled to preserve the 50-request daily
free allowance. At most three of the currently healthy, eligible routes are tested
per PR; the receipt retains the catalog total, curated pool, endpoint health, and
shortlist so "best in shortlist" cannot be misrepresented as "globally best." It
records hashes rather than raw responses or patches. Prove
one representative PR before a batch review. The open-source
reviewer, OpenRouter gateway, selected model hosts, and metered OpenAI fallback are
separate cost, privacy, and trust boundaries. GitHub Models is intentionally
excluded because the service was retired on July 30, 2026.

Free-provider review is limited to already-public pull-request content. The route
must not receive secrets, unpublished vulnerability details, personal data, or
private source code because the selected free endpoints may retain or use inputs
and outputs to improve their services. Private or sensitive code requires a
separately reviewed route with acceptable retention, training, residency, and
zero-data-retention controls. Provider selection does not weaken the existing
rule: a review counts only when a substantive publication is observed for the
current attempt.

Greptile is reserved for critical integration points or explicit human request.
Quota exhaustion, stale output, or provider errors are reported as “not reviewed.”
They do not block routine progress and are never rewritten as a passing review.

Tests, secret scanning, repository Semgrep rules, dependency review, CodeQL,
Android privacy checks, Gradle verification, release builds, and CODEOWNERS remain
the authoritative enforcement layers.

### 7. Produce decision-quality output

The GitHub job summary and retained artifacts answer:

- What exact revision was reviewed?
- What changed and which trust boundaries were touched?
- What risk rules matched and why?
- What evidence is required, present, missing, pending, or unavailable?
- Which checks ran and where is their native evidence?
- Was a semantic provider used, and in what mode?
- Was external adjudication eligible and what state digest was sent?
- Which facts are observed, which are inferred, and which remain unknown?
- Is Greptile strategically recommended?
- Who owns the final decision and rollback?

### 8. Retain and replay

PR evidence is retained for 90 days; release evidence is retained for 365 days.
The optional JSONL ledger hash-chains decision events. The seeded corpus can be
replayed with:

```text
safe2 decision replay .ai-safe2/decision-evals --output decision-replay.json
```

Every policy, threshold, rubric, or provider update should replay the corpus.
Provider enforcement remains prohibited until representative cases support
accuracy, calibration, abstention, injection-resistance, leakage, consistency,
drift, and resilience thresholds approved by the owners.

## Before and after

| Dimension | Before | Current workflow |
| --- | --- | --- |
| Risk selection | Broad reviewer prompt | Deterministic, versioned path policy with reasons and evidence requirements |
| Subject binding | CI run implied the revision | Exact base/head SHAs and policy hash in every record |
| Historical claims | Easy to read absence as zero | Unknown stays unknown; comparable evidence is required for introduced/fixed claims |
| AI review | One general semantic pass | PR-Agent plus bounded specialist lenses; optional shadow decision provider |
| Greptile usage | Automatic reviews could exhaust quota | Strategic recommendation for critical integration points; always advisory |
| External data | Provider-specific behavior | Explicit data classes and sanitized capsule requirement |
| Model authority | Could be mistaken for a gate | Five authorization fields are structurally fixed to `false` |
| Failure handling | Reviewer outage could look ambiguous | Unavailable, timeout, or invalid output becomes an evidence gap |
| Auditability | Job logs and comments | JSON, Markdown, base/current inventories, version, hashes, and optional hash-chain |
| Change evaluation | Point-in-time confidence | Seeded replay corpus and future calibration/defect outcome measurement |
| Release evidence | Tests and distribution artifact | Decision card, artifact hashes, exact comparison base, and 365-day retention |

## Benefits and costs

### Benefits

- Deterministic facts cannot be overridden by model confidence.
- Review effort is routed to the boundaries that actually changed.
- Restricted material stays local; external review receives only an explicit capsule.
- Results are comparable, attributable, replayable, and understandable without chat history.
- Provider outages degrade to human review or missing evidence rather than fail-open approval.
- Greptile credits are spent only where an independent semantic review has high value.
- The same contract supports AI SAFE2, Be You, and future policy packs.

### Costs and limitations

- Policies and evaluation cases require maintenance as architectures change.
- AI SAFE2 environment inventory is evidence of discovered state, not proof of runtime safety.
- A typed decision can still be semantically wrong.
- Confidence is unusable as a gate until calibrated on representative internal cases.
- Shadow providers add infrastructure, privacy, monitoring, and model-version obligations.
- Artifact retention is not a permanent analytics warehouse.
- PR-Agent and Greptile findings are not yet normalized into a single long-term finding lifecycle.

## Why we made these choices

### Why deterministic policy comes first

Changed protected paths, failing tests, leaked secrets, unsigned artifacts, and
missing approvals are exact states. Asking a model to reinterpret them makes the
system less reliable and less auditable.

### Why Kev is optional and shadow-only

Local control, a typed API, and trainability are useful. They do not establish
accuracy on AI SAFE2 or Be You decisions. Shadow mode lets us collect evidence
without silently changing merge behavior.

### Why Jev is not a general fallback

An external service changes the data boundary. It is useful as an independent
adjudicator only for sanitized, policy-eligible state. Restricted source,
vulnerability detail, customer data, production logs, credentials, and proprietary
architecture must not be sent merely because the local model is uncertain.

### Why disagreement escalates

Averaging disagreement hides uncertainty. It is more useful as a signal that the
case is difficult, the rubric is ambiguous, or evidence is incomplete.

### Why PR-Agent remains generative

Review comments need explanations, file-level reasoning, and remediation guidance.
Typed decision models are better suited to bounded routing and classification,
not to replacing the explanatory reviewer.

### Why Greptile remains strategic

It can provide valuable independent cross-repository context, but quota, cost,
and availability make it unsuitable as the routine merge authority. A current-head
review is corroboration, not proof.

### Why we did not deploy Kev, Jev, Docker, or Kubernetes in this change

No representative calibration corpus, approved runtime environment, capacity
model, data-processing decision, threat model review, or operating owner exists
yet. Shipping infrastructure first would create cost and attack surface before
establishing decision quality. The provider abstraction and corpus are the
reversible prerequisites; deployment follows evidence.

### Why artifacts are retained instead of committed by CI

CI commits create recursive workflow runs, branch contention, and an unnecessarily
mutable automation identity. Retained immutable run artifacts bind evidence to the
native check. A separate approved evidence store can be added when longitudinal
reporting outgrows artifact retention.

## Adoption gates

| Phase | Provider behavior | Exit condition |
| --- | --- | --- |
| 0 — current | Deterministic routing only | Contracts, policies, artifacts, and replay stay green |
| 1 — shadow | Kev observes eligible cases; no action | Representative labeled corpus and stable replay |
| 2 — adjudication study | Jev receives eligible capsules; no action | Zero prohibited-data leakage and useful disagreement signal |
| 3 — assisted routing | Models may recommend modules/evidence | Approved accuracy, calibration, abstention, and drift thresholds |
| 4 — bounded automation | Only low-risk routing may change automatically | Sustained outcomes and rollback evidence; high/critical remain human-owned |

There is no phase in which a model gains merge, release, deploy, exception,
secret-access, or policy-change authority.

## Reviewer checklist

- Confirm base SHA, head SHA, policy hash, and artifact revision agree.
- Read matched risk rules and verify no relevant path escaped classification.
- Confirm all required evidence has a native run or an explicit gap.
- Treat provider probabilities as advisory and check data eligibility before external use.
- Confirm high/critical changes have the named human approvals.
- Verify PR-Agent findings against code and deterministic evidence.
- Request Greptile only after the candidate stabilizes and only when strategically justified.
- Record accepted residual risk, owner, expiry/review point, and rollback.
- Never call the change “fixed” unless comparable before evidence identifies the finding and current evidence shows it resolved.

## Repository and standards disposition

References are inputs, not transitive trust. Every executable dependency must
be version/hash pinned, license reviewed, scanned, and evaluated on the CSI
corpus before adoption. A linked repository is not automatically installed or
authorized to receive source, secrets, logs, or findings.

| Project | Workflow position | Decision |
| --- | --- | --- |
| [PR-Agent](https://github.com/The-PR-Agent/pr-agent) | Generative explanation and review after deterministic planning | Use as the routine advisory reviewer; wrap with repository policy and preserve native findings |
| [Kev](https://github.com/jaredpalmer/kev) | Local typed decision provider behind the firewall | Evaluate in shadow mode; pin model and service revision before any assisted routing |
| [NanoJev](https://github.com/TianyuCodings/NanoJev) | Alternative implementation and training/evaluation reference | Research only until security-domain accuracy, calibration, provenance, and maintenance are established |
| [NanoJev model artifacts](https://huggingface.co/C-Tianyu/NanoJev) | Candidate weights | Mirror, scan, hash, license-check, and record model-card evidence before isolated evaluation |
| [TypeSafe skills](https://github.com/typesafe-ai/skills) | Integration-pattern reference | Review and pin individual useful patterns; do not install the collection wholesale |
| [LiteLLM](https://github.com/BerriAI/litellm) | Optional gateway for generative LLM calls | Use for PR-Agent/provider budgets, routing, and telemetry; do not put it in the typed-decision authority path unless it preserves the System One contract exactly |
| [OWASP MASVS](https://github.com/OWASP/masvs) | Be You mobile control vocabulary | Map MASVS/MASWE controls to changed paths, required evidence, and test results; it is a standard, not a scanner |
| [OpenSSF Scorecard Action](https://github.com/ossf/scorecard-action) | Repository/supply-chain posture collection | Add as an isolated scheduled/default-branch workflow with least privilege and immutable action pins; do not run it as an expensive semantic review on every PR |
| [OpenSSF Scorecard](https://github.com/ossf/scorecard) | Underlying checks and local/reference engine | Use its findings as observed evidence; do not treat an aggregate score as release authorization |
| [typesafe-computer-use](https://github.com/awlevin/typesafe-computer-use) | Constrained UI-action pattern | Borrow decision/action separation only in disposable QA environments |
| [jev-browser-use](https://github.com/wy-coliney/jev-browser-use) | Browser decision pattern | Reference for bounded action menus; never use against privileged production sessions |
| [jev-browser](https://github.com/jkudish/jev-browser) | MCP/CLI browser execution pattern | Evaluate only for sandboxed emulator/browser testing with one-action receipts |
| [skillbox](https://github.com/kitze/skillbox) | Versioned skill registry pattern | Borrow registry, versioning, provenance, and selection concepts for policy packs |
| [captaincore](https://github.com/captaincore/captaincore) | Scanner-evidence/AI-triage pattern | Borrow the separation; a model may prioritize but never silently suppress high-severity scanner evidence |
| [tax-doc-classifier](https://github.com/kyotofin/tax-doc-classifier) | Typed-classification/evaluation example | Borrow corpus methodology only; domain accuracy does not transfer to software security |
| [jev-bot](https://github.com/bl888m/jev-bot) | Decision-to-action example | Cautionary reference only; its coupling of judgment to consequential action is explicitly excluded |
| [NIST SSDF](https://csrc.nist.gov/pubs/sp/800/218/final) | Secure-development governance baseline | Map workflow controls and owners to SSDF practices |
| [SLSA](https://slsa.dev/spec/v1.0/levels) | Release provenance and build integrity | Add signed provenance and downstream verification; evidence hashes alone are not SLSA provenance |
| [OWASP MASVS](https://mas.owasp.org/MASVS/) | Mobile verification baseline | Apply to Be You policy packs and release evidence |
| [OpenSSF Scorecard](https://scorecard.dev/) | Repository hygiene baseline | Track individual checks and remediation trends, not the score alone |

### Changes resulting from this review

- Added schema validation for the routing policy itself. A malformed or
  authority-expanding policy now fails before evaluation.
- Required HTTPS for an explicitly configured external Jev endpoint and rejected
  endpoint URLs containing embedded credentials, queries, or fragments.
- Required provider answers to match the exact requested question set and
  constrained probability-bearing fields to the range 0–1.
- Kept LiteLLM out of the typed-decision path by default. Its strengths are
  generative-model routing, budgets, rate limits, and telemetry; it is not the
  source of deterministic policy truth.
- Deferred Scorecard installation until its workflow is independently pinned
  and permission-reviewed. The official publishing mode has strict workflow and
  OIDC requirements, so copying an unreviewed template into existing CI would
  enlarge the trust boundary.
- Made SLSA provenance, longitudinal finding normalization, ledger verification,
  provider calibration, and shared-service operations explicit backlog items.

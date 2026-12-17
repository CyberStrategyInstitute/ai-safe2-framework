# Agent runtime evidence record: control and standards mapping (proposal)

[Framework home](../README.md) | [Control contracts](CONTROLS-V3.5.md) | [Topic map](README.md) | [NEXUS tool mandate](../NEXUS/TOOL-MANDATE.md) | [Provider-text scan](../safe2/docs/PROVIDER-TEXT-SCAN.md)

Status: **proposal for review**. This note does not add, remove or renumber
AI SAFE2 controls or child clauses, does not change a requirements revision, and
does not define a normative format. It describes how a runtime evidence record
for agent-to-tool actions could map to existing v3.5 controls and to external
standards, so that implementers and reviewers can discuss one shape.

## Problem

An agent that calls paid or consequential tools through a tool broker leaves
evidence in several places: the agent's own log, the broker's run history, the
provider's receipt, and the gateway that enforced policy. None of these alone
shows who authorized the call, what limits applied, what the call cost, which
untrusted text the agent read, and whether the record itself can be trusted.
Existing logging standards cover parts of this. No published standard we know
of covers delegated authority, spend reconciliation and content taint for agent
actions in one record.

## The record

An **agent runtime evidence record** is one record per observation at an
enforcement point outside the acting model (a gateway in front of a tool
broker, for example). Records are canonicalized with RFC 8785 JCS, use integer
values only (money in micro-units with an ISO 4217 currency), are hash-chained
with a gap-free sequence number, and are signed by the enforcement point, never
by the agent.

| Field group | Purpose | Example fields |
| --- | --- | --- |
| Core | Ordering and completeness | record id, sequence number, timestamp, recording component, event type, record phase |
| Identity | Who acted for whom | principal, agent id and version, model id, session id, W3C trace context |
| Authority | Proof of delegation | mandate id and SHA-256, issuer, validity window, per-call and total caps, remaining budget |
| Action | What was done | action type, tool broker and endpoint, content-intent hash, input and output hashes, redacted arguments, upstream run and receipt ids |
| Economics | What it cost | currency, estimated, reserved, charged and variance micro-units, reservation id |
| Decision | Why it was allowed or denied | result, machine-readable reason codes, policy and control references, human review |
| Content | What untrusted text was read | taint ids, scanner name and version, verdict, finding classes |
| Outcome | Whether it worked | status, goal reference, assertions |
| Record protection | Properties of the record itself | confidentiality label, payload encryption key id, observation source, previous hash, hash, signature, signer key id, optional external timestamp |

The [NEXUS tool mandate](../NEXUS/TOOL-MANDATE.md) supplies the Authority
group (a `nexus-tool-mandate/0.1` object with a SHA-256 over its JCS body) and
the content-intent hash used to detect a second settlement of the same call.
The [`safe2 scan text`](../safe2/docs/PROVIDER-TEXT-SCAN.md) verdict and finding
classes are one way to fill the Content group.

## Mapping to AI SAFE2 v3.5 controls

| Control | How the record supports it | Evidence the record does not give |
| --- | --- | --- |
| A2.5 Semantic Execution Trace Logging | One append-only record per tool call with parameters (hashed or redacted) and evidence references | Agent reasoning that never reaches the enforcement point |
| P2.T3.1 Real-Time Activity Logging | Timestamped, hash-chained, signed records | Storage immutability; that depends on the deployment |
| P2.T3.7 Decision Traceability | Input and output hashes, upstream run and receipt ids, previous-hash links | Provenance inside the provider's systems |
| CP.13 Control Evidence Independence | Records are written and signed by the enforcement point; `observation_source` separates gateway, provider and agent reports | Whether an operator with key access altered the gateway |
| CP.12 Final-Effect Authorization | Authority and Decision groups show the mandate, caps and reason code checked before the call | Effects that bypassed the enforcement point; detect these by reconciliation |
| F3.6 Aggregate Consumable-Authority Ceiling | Reservation, settlement and remaining-budget fields; duplicate settlement detection by content-intent hash | Spend at providers outside the broker |
| P4.T8.5 Cost Tracking | Charged and variance micro-units reconciled to a provider receipt | Token costs inside the agent's own model provider |
| P4.T7.1 Human Approval Workflows | Human review fields bound to the decision record | Quality of the human review |
| P1.T1.10 Indirect Injection Surface Coverage | Content group records which provider text was scanned and the verdict | Injection in channels that were not scanned |
| M4.5 Tool-Misuse Detection Controls | Denied-argument and tool-not-in-mandate reason codes give misuse signals | Baselines; those are built from many records |
| P1.T1.5 Sensitive Data Masking | Hash-by-default content, redacted arguments, category-only data labels | Masking inside the tool provider |
| P4.T8.10 Compliance Logs | Retention class and legal-hold fields can be carried per record | The retention policy itself |

## CIA triad

| Property | Threat to the evidence | Mechanism in the record |
| --- | --- | --- |
| Confidentiality | The evidence store becomes a second copy of sensitive data | Hash by default; redacted arguments; per-record payload encryption with a key id that can be destroyed without breaking the chain; credential patterns rejected at write |
| Integrity | The agent or an administrator rewrites history | JCS plus SHA-256 chain, gap-free sequence, signature by the enforcement point, optional RFC 3161 or SCITT anchoring of the chain head |
| Integrity | The agent's self-report differs from what happened | Observation source on every record; reconciliation records comparing broker runs with gateway records |
| Integrity | Poisoned tool output steers the agent | Content scan verdict and taint ids before output reaches the agent |
| Availability | The gateway fails and work stops, or evidence is lost | Per-mandate choice of fail-closed (spend, personal data) or logged fail-open (read-only public data), recorded on each record; durable reservation store survives restart |
| Availability | A runaway agent exhausts the budget | Mandate caps, call limits and a freeze event |

## Standards crosswalk

Status descriptions reflect our reading on 2026-12-17 and should be rechecked
before citation.

| Standard | Relationship to the record | Gap the record fills |
| --- | --- | --- |
| IEEE 1849 (XES event streams) | Records can be exported as XES: trace = session, event = record, `concept:name` = event type, `org:resource` = agent | No authority, cost or signature semantics |
| IEEE 7001 (transparency of autonomous systems) | Records are the evidence behind transparency for auditors and investigators | 7001 states transparency goals, not a record format |
| IEEE P3709 (agentic AI framework, project) | A possible home for an evidence-record requirement | Public scope does not describe runtime audit records |
| IEEE P3394 (LLM agent interface, project) | Agent and tool identifiers can follow its interface terms; principal, mandate and trace references could travel on the interface | Interface scope, not logging |
| IEEE P3931 (agent description, discovery and registry, project) | Agent id and version can resolve to registry entries | Registry integrity, not runtime actions |
| ISO/IEC 24970 (AI system logging) | Field groups are intended to map to it once the text is available | Mapping not yet verified against the published text |
| OpenTelemetry GenAI semantic conventions | `gen_ai.agent.*`, `gen_ai.request.model`, `gen_ai.conversation.id` and an `execute_tool` span per call map to Identity and Action | Conventions are still in development; no cost, authority or tamper evidence |
| OCSF API Activity | SIEM export: actor = principal and agent, api = tool, status = decision | No agent-native fields |
| IETF draft-sharif-agent-audit-trail (individual Internet-Draft, not adopted) | Shares core names such as record id, principal, session id, action type, outcome, previous hash, signer key id, and mandatory JCS | No mandate, spend reconciliation, goal outcome or content taint fields |
| RFC 8785, RFC 3161, RFC 7638, W3C Trace Context | Canonical form, timestamps, key ids and trace linkage | None for this use |

## Exclusions and limits

- This is a mapping proposal. It does not claim that any implementation
  conforms to AI SAFE2 or to any standard listed here.
- The record shows what the enforcement point observed. Actions that bypass it
  are visible only through reconciliation against provider or broker records.
- Field names are illustrative. A normative schema, versioning rules and test
  vectors would be needed before the format could be adopted.
- Legal retention periods and admissibility depend on jurisdiction and sector
  and are out of scope.

## Open questions for review

1. Should the record become a v3.5 acceptance route for A2.5, CP.12, CP.13 and
   F3.6, or remain informative until an external standard exists?
2. Which body should hold the format: an IEEE working group, the IETF draft, or
   an OpenTelemetry semantic-convention proposal?
3. Should the provider-text scan finding classes be standardized as the Content
   group's vocabulary?

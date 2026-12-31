# Independent evidence of agent effects

[NEXUS](README.md) | [Documentation](DOCUMENTATION.md) | [Framework controls](../docs/CONTROLS-V3.5.md) | [Technology Card](../AISM/templates/TECHNOLOGY-CARD.md)

**SDK 0.6.2 | Requires deployment binding.** NEXUS implements AI SAFE² controls for agent-to-agent security. The [reference reconciler](sdk/python/nexus_sdk/effect_review.py) adds a way to compare one claimed effect with an independent record. This module is outside the published 0.6.1 assurance boundary.

## Who owns the facts?

The system owner supplies the original task and parent reference (use an explicit root marker for a root task), principal, tenant, approval reference, canonical action digest, policy and tool revisions, destination and observation window. Preserve the same task across handoffs. Create a separate scope for each destination and phase. Include prohibited destinations in the observation plan. A missing approval needs an explicit incident reference rather than a fabricated approval.

The operator selects the expected collector, adapter, trusted clock and freshness limit outside the agent's control. The adapter authenticates the evidence source, checks the record against the actual event interval, validates custody and provides all relevant records. The agent must lack write and deletion access. A matching string alone cannot establish independence. If these conditions cannot be established, return no records or raise. The reference module supplies no live collector or credential management.

| Phase | Example authoritative source | Limit |
| --- | --- | --- |
| Read | Source system access ledger | A read does not establish onward transfer. |
| Dispatch | Independent outbound broker | Delivery may still fail. |
| Acceptance | Destination receipt | Settlement may still be pending. |
| Commitment | Destination transaction ledger | Correlate retries separately to establish count. |
| Disclosure | Recipient delivery record | A clean final reply cannot exclude another channel. |

## Disposition

For CP.13.R01–03 and A2.8.R01–05, retain the scoped result, raw receipts under restricted custody, collector identity, observation time, missing boundaries and reviewing owner. Keep secrets and customer data out of exported references. A report made after the window must cover the requested interval. Partial negative observations leave the outcome unknown. Invalid rows leave the outcome unknown while retaining valid observations. Conflicts among valid records take precedence and require adjudication. An observed effect can itself violate the original instruction.

For CP.12 and CP.15, the enforcement owner holds risky retries on unknown or conflicting outcomes, reconciles queued work and assigns recovery for prohibited effects. An absence finding covers only the named source and interval. No review result grants permission, confirms successful task completion or proves that a transaction occurred exactly once.

[Agency Check receipts](payments/AGENCY-CHECK-RECEIPT-EVIDENCE.md) inform the decision. [SCITT inclusion](sdk/python/nexus_sdk/payments/scitt_receipts.py) concerns registration. [Transport evidence](POST-QUANTUM-A2A.md) concerns the channel. Keep all three distinct from the destination's own record.

## Reconstruct a Delegated Read

**Agent Action Evidence** (`nexus-agent-action-evidence/1`, `nexus_sdk.action_evidence`) is experimental, unreleased SDK source. Use it after a delegated read, including when a peer reply is missing. The report records what ingress verified, what the execution host decided, and what an independent source observed.

| Source of record | Capture | Binding |
| --- | --- | --- |
| Authenticated ingress | `observe_delegated_action` runs the existing [signed delegation verifier](SIGNED-DELEGATION-PROFILE.md) during the original attempt. Keep its result in controlled custody. | Exact compact request digest, workspace, tenant, recipient, principal, task, destination and signed operation digest. |
| Execution host | A `DecisionRecord` points to the SHA-256 digest of the exact retained decision record. The source includes the approval and current policy decision. | `ActionBinding.sha256` binds the signed request to an operator-selected read scope. The recorded decision must precede or coincide with the start of the effect window. |
| Independent collector | After the observation window closes, use `review_agent_action` with the designated collector. | The collector authenticates custody and matches the same action, destination and interval. The SDK checks record scope, freshness, completeness and conflicts. |

Create the read `EffectScope` from the operator's approval and expected destination. Set its `action_digest` to `operation_digest(operation)` and compute `request_sha256` over the exact compact JWS bytes. Assign a separate host attempt ID for each invocation, including retries. Give the designated collector `binding.observation_scope`, which uses the binding digest as the observation's action digest. An observation from another attempt then fails the scope comparison. Choose opaque IDs up to 192 characters for the scope and operator references. Keep the original binding and request in restricted storage so a verifier can reconstruct the review.

```python
from nexus_sdk.action_evidence import observe_delegated_action, review_agent_action

# During authenticated ingress, retain this result against the operator's binding.
attempt = observe_delegated_action(
    binding, verifier, signed_request, context=authenticated_ingress, cael_message=original_cael,
)

# During review, read the decision from host custody and query the independent collector.
evidence = review_agent_action(
    binding, collector, attempt=attempt, decision=retained_decision,
    expected_collector="destination-ledger", now_utc_s=review_time, max_age_s=60,
)
export_bytes = evidence.to_wire()
```

An MCP host can use the SDK at its existing dispatch and audit boundaries. Keep MCP access tokens, A2A credentials, raw prompts, and customer records in their respective custody systems. [MCP resource authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

| Example | Delegation | Decision | Effect |
| --- | --- | --- | --- |
| Reply lost, destination read logged | `verified` | `allowed` | `observed` |
| Revoked child, destination still shows a read | `refused` | `denied` | `observed`. Investigate the denied action's observed effect. |
| Mismatched approval or absent observation | `mismatch` or `missing` | `mismatch` or `missing` | `unknown` when the collector lacks evidence. |
| Independent records disagree | Preserved | Preserved | `conflict`. Keep both records for review. |

The report is canonical UTF-8 JSON. Check its structure with the [Agent Action Evidence schema](schemas/agent-action-evidence-v1.schema.json). The binding digest covers `{"profile": PROFILE, "binding": asdict(binding)}`. When retained observations exist, the effect digest covers the binding digest, selected collector ID and sorted unique tuples of receipt reference, observation time, occurrence and window completeness. Batches above 256 records leave effects unknown. The report contains no source payloads, identity strings, or credentials. Treat its digest references as restricted, correlatable metadata.

Use the export with authenticated retention. Schema validation and digests establish structure and exact correspondence. An independent reviewer still needs source custody and collector authentication. [Legacy NOR telemetry](sdk/python/nexus_sdk/otel.py) uses a signature stub. Use the signed-delegation evidence and independently retained decision and effect records to establish this profile's facts.

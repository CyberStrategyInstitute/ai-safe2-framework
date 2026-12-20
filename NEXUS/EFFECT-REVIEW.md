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

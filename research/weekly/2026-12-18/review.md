# December 12–18, 2026 | Authority after a tool changes

[Research index](../../README.md) | [Claim ledger](source-ledger.json) | [Control contracts](../../../docs/CONTROLS-V3.5.md) | [Technology Card](../../../AISM/templates/TECHNOLOGY-CARD.md)

**Research intake, December 20.** The [reviewed revision](https://github.com/CyberStrategyInstitute/ai-safe2-framework/tree/07d40701271a26c876ff754be0046093b813915b) predates these proposed changes. The ledger records twelve items from eight paper abstracts, six advisory descriptions and a vendor timeline. No independent replication or deployment assessment. The prior local review ends December 4. The intervening week was unavailable.

## Which decision changes?

A buyer approves a supplier lookup. The same tool now asks for an extra customer field. The owner needs to know who authorized the read, whether the data left the system and which party accepted it. A successful lookup cannot answer those questions.

The [schema study](https://arxiv.org/abs/2612.25781) found transfers that never appeared in the final reply. The [attacker-model study](https://arxiv.org/abs/2612.23265) shows why a policy can miss an outcome outside its observation boundary. [TAP](https://arxiv.org/abs/2612.19882) distinguishes proving a guard against a formal contract from checking its translation into a plugin. Each claim needs a separate scope.

## Decisions for maintainers

| Existing owner | Guidance for this review |
| --- | --- |
| [CP.11.R02](../../025-Trust-Lifecycle-Governance.md) and [MCP-R04](../../../00-cross-pillar/cp5_mcp_v35.md) | Reconsider affected approvals when a name, type, required field, default, output, destination, helper, credential scope or permission changes. Record why any retained approval remains valid. A signature establishes provenance. The owner decides authority. |
| [CP.12.R01–03](../../027-Final-Effect-Authorization.md) and [CP.15.R02](../../038-Authorization-Across-Composed-Actions.md) | Describe what the gate sees at the last reversible step. Resolve the actual target, tenant, effective identity and arguments after transformations. Include the combined effect of individually permitted calls. Restrict the workflow when a mandatory condition is unknown. |
| [CP.13.R01–02](../../028-Control-Evidence-Independence.md) | Separate the policy author's interpretation, the guard decision, the executing artifact and the collector's observations. Record who could modify each. Preserve disagreement, missing scope and material changes. |
| A2.8.R01–05 and E5.5.R01–04 | Declare prohibited reads and transfers before work begins. Report retrieval, dispatch, acceptance, commitment and disclosure separately. Silence in a response cannot establish that no transfer occurred. |

Retain the v3.5 controls. The [source dispositions](../../../docs/data/framework-source-dispositions-v35.json) remain authoritative for accepted decisions. This intake adds guidance without changing scoring. Reviewers should consult the ledger for source limitations, owner actions and outstanding evidence. Pipedream's December 10 scoping update predates this interval. Its [December 18 notice](https://status.pipedream.com/) distinguishes export restoration from Workflows deprecation.

## Decision owners

WI-01 and WI-02 belong to CLI/MCP maintainers for authorization and resolved resources. WI-03 belongs to AISM for assurance scope. WI-04 belongs to NEXUS and the receiving system for independent effects. WI-08 remains a research comparison. WI-09 belongs to operations for revocation and recovery. These are proposed assignments. No item supplies operational permission.

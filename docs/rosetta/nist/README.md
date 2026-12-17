# Start with NIST

<!-- REPOSITORY-ROUTES:START -->
[Framework home](../../../README.md) | [Rosetta Stone](../../ROSETTA-STONE-V35.md) | [All source families](../../ROSETTA-SOURCE-INDEX.md) | [Topic map](../../README.md) | [Component status](../../V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

Choose the edition your organization uses. For a worked comparison, follow [MANAGE 1.1](#manage-11) from a deployment decision to an agent action and its evidence.

| Starting point | What you can review |
| --- | --- |
| [NIST AI RMF 1.0](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf) | Read the original outcome before reusing a historical mapping. |
| [NIST SI RMF 2.0 initial public draft](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf) | Filter the [December 9, 2026 draft inventory](outcomes.csv) by function or outcome. |
| [Historical relationships](../../ROSETTA-SOURCE-INDEX.md) | The existing NIST_AI_RMF key groups 195 unreviewed relationships under a combined label. Keep the edition unresolved until the publisher text supports attribution. |

The draft inventory contains 72 identifiers (19 GOVERN, 18 MAP, 22 MEASURE, 13 MANAGE). All relationships await review. The row count measures inventory size. It cannot establish coverage or compliance. CSF and SP 800-53 have separate entries in the source index.

## MANAGE 1.1

**Risk owner.** Should a purchasing agent be allowed to place orders, or should it only recommend a supplier? Record the expected benefit, acceptable loss, readiness evidence and person who can withdraw authority.

| Edition | Decision in the NIST text, paraphrased |
| --- | --- |
| [AI RMF 1.0, PDF page 37](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) | Does the system meet its objectives, and should development or deployment proceed? |
| [SI RMF draft, PDF page 34](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf#page=34) | Should the organization authorize or reauthorize the system given its intended purpose and readiness for deployment or redeployment? |

**Proposed supporting relationship.** A system owner may authorize a purchasing workflow while restricting who can receive an order. CSI proposes the following checks as evidence for that decision. NIST does not prescribe this specific purchasing test.

| AI SAFE² v3.5 clause | What to verify in the [purchase example](procurement.md) |
| --- | --- |
| [CP.12.R01](../../CONTROLS-V3.5.md#cp-12) | Check the buyer, delegation, supplier, destination and remaining budget just before commitment. |
| [CP.12.R02](../../CONTROLS-V3.5.md#cp-12) | Require a fresh decision when the destination changes. |
| [CP.13.R01](../../CONTROLS-V3.5.md#cp-13) | Reconstruct the order from evidence the purchasing agent cannot rewrite. |

A correct refusal supports one safeguard. The owner still decides whether the system is ready and worth deploying. [NEXUS](../../../NEXUS/README.md) implements AI SAFE² controls for agent-to-agent security. Teams can use NEXUS or supply equivalent evidence from their own implementation.

## Review and reuse

CSI maintains [the worksheet](outcomes.csv) as a review aid outside the published mapping registry. Use edition and outcome together as the key. Filter control_candidates for a clause to find proposed relationships in reverse. A pipe separates clauses. Blank fields indicate missing review information. Existing CLI and explorer results still describe the historical registry.

1. Compare each edition independently. Record changed meaning, splits, combinations and retired outcomes. Preserve the prior IDs and record ambiguity.
2. Document scope, rationale and gaps. Have a second reviewer check the source, record their name and next review date, and retain objections. Keep the draft separate when NIST publishes a revision.
3. Before expanding to another family, reconcile the historical records, test both lookup directions in Markdown, CLI and explorer, and review observed pilot evidence with the owner. Reuse the same process for CSF and SP 800-53 next.

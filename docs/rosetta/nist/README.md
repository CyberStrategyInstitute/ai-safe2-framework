# Agent Security and Governance Profile for the NIST AI and SI RMFs

<!-- REPOSITORY-ROUTES:START -->
[Framework home](../../../README.md) | [Rosetta Stone](../../ROSETTA-STONE-V35.md) | [All source families](../../ROSETTA-SOURCE-INDEX.md) | [Topic map](../../README.md) | [Component status](../../V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

**Can a purchasing agent place orders, or should it only recommend suppliers?** Use this CSI profile to decide which actions to permit, what to test and when to suspend access.

| Start Here | What to Do |
| --- | --- |
| [AI RMF 1.0](forward.md#govern) | Read the AI column. Open the linked page for your original NIST subcategory. |
| [SI RMF 2.0 Initial Public Draft](forward.md#manage) | Read the draft column. Compare the same ID side by side before carrying evidence forward. |
| [AI SAFE² v3.5 or v3.1](reverse.md) | Find a control, check whether its ID existed in v3.1 and follow the links back to both NIST editions. |
| [Record a Review](outcomes.csv) | Download a copy, filter by edition and save it with your assessment. Keep sensitive evidence in your own system. |

CSI developed this use-case profile using [AI RMF §6](https://airc.nist.gov/airmf-resources/airmf/6-sec-profile/) and [SI RMF draft Appendix E](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf#page=43). NIST has not endorsed it. The December 9, 2026 draft may change. The supporting relationships await independent review.

## Define the System and Its Limits

A research agent ranks suppliers using bids and external documents. A purchasing agent prepares orders in a buyer's tenant. Only a separate service may commit an order. Suppliers, buyers and finance staff bear the consequences of biased ranking, leaked bids, diversion and duplicate charges. Payments and banking changes require separate authority.

Record your purpose, system revision, parties, jurisdictions, contracts, budget, staffing and fallback before selecting outcomes. In this example the buyer accepts slower fulfillment for manual review. The target allows zero unauthorized or duplicate orders in the [six acceptance cases](procurement.md). If independent review is unavailable, keep submission disabled.

## Build Your Current and Target Profiles

| Step | Decision | Record in Your Worksheet |
| --- | --- | --- |
| [1. Govern](forward.md#govern) | Who owns the risk and who can stop work? | Name the accountable buyer, applicable obligations and review date. |
| [2. Map](forward.md#map) | Which tools, handoffs and people can change the outcome? | Mark each row Applicable, Excluded or Undecided. Document why. For example, exclude human-subject evaluation only if the evaluation involves no human subjects. |
| [3. Measure](forward.md#measure) | Does observed behavior meet your target? | Record the actual result, revision, date, observer and evidence link. Test valid orders as well as refusals. Keep unknowns open. |
| [4. Manage](forward.md#manage) | Can the owner accept the remaining loss? | Assign a repair, resources and deadline. Record the decision, residual risk and retest date. Reopen after changes to models, authority or tools. |

**Worked example, MANAGE 1.1.** Current state is NOT TESTED. The target requires a valid order to commit once and a changed destination to trigger a new decision. Until the buyer can reconcile approval, denial logs and independent supplier receipts, keep the agent in recommendation mode. If an unauthorized order appears, revoke access, stop queued work, notify finance and the supplier, reconcile outstanding commitments and repeat the tests before restoring access.

For your report, state the edition, scope, results, exclusions, missing evidence and approving owner. Report NIST outcomes and AI SAFE² clause results separately. Review every applicable [control requirement](../../CONTROLS-V3.5.md), including controls without profile links. A mapping alone cannot establish compliance. For older releases, pin the [original requirements](https://github.com/CyberStrategyInstitute/ai-safe2-framework/tags) and compare the exact obligation before reusing evidence.

## MANAGE 1.1

**Risk owner.** Should a purchasing agent be allowed to place orders, or should it only recommend a supplier? Record the expected benefit, acceptable loss, readiness evidence and person who can withdraw authority.

| Edition | Decision in the NIST text, paraphrased |
| --- | --- |
| [AI RMF 1.0, PDF page 37](https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf#page=37) | Does the system meet its objectives, and should development or deployment proceed? |
| [SI RMF draft, PDF page 34](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf#page=34) | Should the organization authorize or reauthorize the system given its intended purpose and readiness for deployment or redeployment? |

**Supporting relationship.** A system owner may authorize a purchasing workflow while restricting who can receive an order. CSI proposes the following checks as evidence for that decision. NIST does not prescribe this specific purchasing test.

| AI SAFE² v3.5 clause | What to verify in the [purchase example](procurement.md) |
| --- | --- |
| [CP.12.R01](../../CONTROLS-V3.5.md#cp-12) | Check the buyer, delegation, supplier, destination and remaining budget just before commitment. |
| [CP.12.R02](../../CONTROLS-V3.5.md#cp-12) | Require a fresh decision when the destination changes. |
| [CP.13.R01](../../CONTROLS-V3.5.md#cp-13) | Reconstruct the order from evidence the purchasing agent cannot rewrite. |

A correct refusal supports one safeguard. The owner still decides whether the system is ready and worth deploying. [NEXUS](../../../NEXUS/README.md) implements AI SAFE² controls for agent-to-agent security. Teams can use NEXUS or supply equivalent evidence from their own implementation.

## Maintain the Profile

The [source table](profile.csv) pairs 72 IDs in each publication. Focus labels describe a shared purchasing question or a change in emphasis. They are not a full text comparison. For example, MEASURE 2.12 needs environmental impact evidence for 1.0 and a resource efficiency analysis for the draft. Review both independently.

The [historical registry](../../ROSETTA-SOURCE-INDEX.md), CLI and general explorer retain 195 unreviewed NIST_AI_RMF relationships with unresolved editions. Keep them separate. Record a second reviewer's name, objections and next review date in the worksheet. Preserve this snapshot when NIST revises the draft.

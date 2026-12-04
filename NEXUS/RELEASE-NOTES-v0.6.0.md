# NEXUS SDK v0.6.0: Denials That Hold

**Execution authority · Payment evidence · Guardian enforcement**

## Why it matters

An agent can ask to spend money. Your gateway still needs to decide whether it has authority, whether its evidence is fresh enough, and how much it can spend. NEXUS adds deterministic controls for those decisions and gives reviewers signed evidence they can verify afterward. It also fixes enforcement and scoring gaps found in the v0.5.0 evaluation.

## Before and after

| Area | v0.5.0 | v0.6.0 |
|---|---|---|
| Guardian argument checks | 24 evasions allowed (encoded traversal, `id_ed25519`, IMDS as decimal or hex IP, key bytes in arguments, `curl \| sh`) | All 24 denied. Arguments are decoded and normalized before matching; five built-in detectors always run |
| HEAR reasoning (ACT-3/4) | `"x"` was accepted | Reasoning under 40 characters or 5 words is denied |
| Undeclared ACT tier | Treated as low risk | Treated as ACT-4, so HEAR applies (**breaking**, see below) |
| ACT tier source | Asserted by the caller | Bound to the agent's registered AIM v0.3 when `GuardianPolicy(aim_registry=...)` is set. A higher claim is denied; a lower claim cannot skip HEAR |
| Remote Guardian without `httpx` | Quietly ran the local default policy | Treated as unavailable, so the configured fail mode applies |
| AgBOM chain | A component edited inside a stored version still verified | Verification recomputes hashes. A changed MCP tool manifest is quarantined until approved |
| OPA authz | Undefined for 9 of 13 inputs; a `request` label could downgrade a durable write; deny rules did not gate `allow` | Always defined; most restrictive scope wins; deny gates allow. Loads on OPA 0.65 and 1.x |
| `nexus-score --v03-checks` | "10/10 verified" from imports and file presence | Tests behavior; reports NOT ASSESSED when evidence is missing |

## What’s new for payment integrations

| Capability | What it gives you |
|---|---|
| Execution Authority State (`EvaluationState`) | Distinguishes established, not established, denied, and indeterminate outcomes. Only established authority permits execution. |
| Reversibility-Aware Freshness Policy (`FinalityFreshnessPolicy`) | Requires newer evidence as settlement becomes harder to reverse and records the applied limit in the runtime receipt. |
| Shared Budget Authority (`BudgetPartitionIssuer`) | Divides a parent spending limit into signed, holder-bound budgets that independent ledgers can enforce. |
| Transparency Statement Issuer (`SCITTSignedStatementIssuer`), Registration Service (`RFC9162TransparencyService`), and Receipt Verifier (`SCITTReceiptVerifier`) | Signs canonical payment evidence as RFC 9943 statements and provides reference registration and independent RFC 9942 inclusion receipt verification. |

See the [Sovereign Payment Gateway guide] and [payment threat model] for integration and evidence boundaries.

## Breaking change

Callers that omit `act_tier` now get ACT-4 treatment. Declare the tier, register the
agent's AIM v0.3, or restore the old behavior with `GuardianPolicy(treat_undeclared_tier_as=None)`.
`nexus-score --v03-checks` exits 1 on a failed check and 2 on missing evidence.

## Quick start

Check [PyPI] for availability before using the pinned install command. To evaluate the source candidate before publication, run `python -m pip install ./NEXUS` from a reviewed repository checkout.

```console
python -m pip install --upgrade nexus-a2a-sdk==0.6.0
python -c "import nexus_sdk; print(nexus_sdk.__version__)"
```

Install `nexus-a2a-sdk[scitt]==0.6.0` to use the Ed25519 statement and receipt features. Use the [deployment readiness guide] to check which controls and trust roots your environment still needs.

## Security boundaries

- Pattern detectors are a floor. Paraphrased or novel payloads can still pass.
- AgBOM signatures remain a stub until ML-DSA-65 signing ships.
- The MCP adapter (`adapters/mcp/adapter.py`) remains fail-closed scaffolding.
- A signed statement proves issuer provenance. A verified inclusion receipt proves registration with the selected service. The underlying claims still require evidence, and a production deployment needs a trusted service and a disclosure policy. The bundled in-memory transparency service is for reference use.

## Validation

The [change history] and [false-assurance assessment] document the maintainers' tests and limits. Package availability and uploaded file provenance are recorded on [PyPI].

[Sovereign Payment Gateway guide]: https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/34c5bd7f03e5f9a40d35c0da2efec108ca073325/NEXUS/payments/SOVEREIGN-GATEWAY.md
[payment threat model]: https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/34c5bd7f03e5f9a40d35c0da2efec108ca073325/NEXUS/payments/THREAT-MODEL.md
[deployment readiness guide]: https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/34c5bd7f03e5f9a40d35c0da2efec108ca073325/NEXUS/payments/DEPLOYMENT-READINESS.md
[change history]: https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/34c5bd7f03e5f9a40d35c0da2efec108ca073325/NEXUS/CHANGELOG.md
[false-assurance assessment]: https://github.com/CyberStrategyInstitute/ai-safe2-framework/tree/34c5bd7f03e5f9a40d35c0da2efec108ca073325/docs/assessments/2026-10-06-false-assurance
[PyPI]: https://pypi.org/project/nexus-a2a-sdk/

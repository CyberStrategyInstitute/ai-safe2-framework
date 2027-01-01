# `nexus-a2a-sdk`

<!-- REPOSITORY-ROUTES:START -->
[![Framework context: v3.5](https://img.shields.io/badge/Framework_Context-v3.5-F6921E?style=flat-square)](../../../README.md)
[Framework home](../../../README.md) | [Topic map](../../../docs/README.md) | [Mapping validation](../../../docs/ROSETTA-STONE-V35.md) | [Component status](../../../docs/V35-ECOSYSTEM-ADOPTION.md) | [Agent routes](../../../llms.txt)
<!-- REPOSITORY-ROUTES:END -->

**NEXUS Python SDK**: deterministic governance for agent, tool, and payment execution.

[![Version](https://img.shields.io/pypi/v/nexus-a2a-sdk)](https://pypi.org/project/nexus-a2a-sdk/)
[![License](https://img.shields.io/pypi/l/nexus-a2a-sdk)](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/NEXUS/LICENSE)
[![Python](https://img.shields.io/pypi/pyversions/nexus-a2a-sdk)](https://pypi.org/project/nexus-a2a-sdk/)

The Python SDK for [NEXUS](https://github.com/CyberStrategyInstitute/ai-safe2-framework/tree/main/NEXUS), an optional AI SAFE² reference implementation for governed agent actions.

## Install

The [published SDK 0.6.2](https://pypi.org/project/nexus-a2a-sdk/0.6.2/) includes the capabilities in the [release notes](../../RELEASE-NOTES-v0.6.2.md). For entries marked unreleased, use `pip install ./NEXUS` from a reviewed repository checkout. Record the checkout revision alongside the package version.

| What you need | Start here |
| --- | --- |
| Check the install | Run `python -c "import nexus_sdk; print(nexus_sdk.__version__)"` in the environment where you installed the SDK. |
| Connect to a known A2A HTTPS peer | Install the `a2a` extra and follow [Compatible Agent Route](../../POST-QUANTUM-A2A.md#connect-to-a-compatible-https-peer). Use the exact HTTPS `message:send` URL supplied by the peer operator. |
| Check peer capabilities before dispatch | Follow [Agent Route Check](../../POST-QUANTUM-A2A.md#check-an-agent-card-before-sending) in unreleased source. Check a supplied card offline and use `agent_card=` to enforce the check before sending. |
| Connect enrolled peers with post-quantum protection | Build the native transport from the same reviewed revision and run the [route check](../../POST-QUANTUM-A2A.md#check-a-protected-route-before-sending). See [installed qualification](../../POST-QUANTUM-A2A.md#qualify-an-installed-build) and [SDK runtime compatibility](../../POST-QUANTUM-A2A.md#check-sdk-runtime-compatibility). |
| Add an MCP tool decision | Use the [repository reference adapter](../../adapters/mcp/README.md) with a verified principal, policy data, and your deployment's tool dispatch path. |
| Sign and verify a child-agent request | Install the unreleased source with the `pq-evidence` extra and follow the experimental [Signed Delegation Profile](../../SIGNED-DELEGATION-PROFILE.md#use-the-sdk). |

```bash
pip install nexus-a2a-sdk

# Explicit A2A HTTPS compatibility
pip install "nexus-a2a-sdk[a2a]"

# RFC 9943 Signed Statements and Ed25519 verification
pip install "nexus-a2a-sdk[scitt]"

# Full production stack (embeddings + OPA + OpenTelemetry + SCITT signing)
pip install "nexus-a2a-sdk[full]"
```

## What's Included

| Module | What it does |
|:-------|:-------------|
| `nexus_sdk.cael` | CAEL envelope, APEM message types, JouleWork economic accounting |
| `nexus_sdk.memory` | Memory Vaccine: injection detection, drift scoring, provenance |
| `nexus_sdk.guardian` | Guardian Integration Profile: per-call argument inspection |
| `nexus_sdk.wire_json` | [Bounded JSON wire decoding and deterministic encoding](../../TOOL-MANDATE.md#read-a-mandate-from-the-wire) for integer-only contracts. Available in the current SDK source. |
| `nexus_sdk.delegated_operation` | [Signed Delegation Profile](../../SIGNED-DELEGATION-PROFILE.md) source implementation. Signs one bounded read and verifies the enrolled caller, original message, and time window. |
| `nexus_sdk.otel` | NOR output receipts, OpenTelemetry/OCSF audit export |
| `nexus_sdk.action_evidence` | [Agent Action Evidence](../../EFFECT-REVIEW.md#reconstruct-a-delegated-read). Correlates a signed read attempt with a host decision and independent effect evidence. Unreleased SDK source. |
| `nexus_sdk.agbom` | Dynamic Agent Bill of Materials with versioned component inventory and [cryptographic inventory links](../../POST-QUANTUM-A2A.md#link-transport-evidence-to-an-agbom). |
| `nexus_sdk.bridges` | Protocol bridges: MCP, ACS, A2A, LangChain, CrewAI, n8n, REST |
| `nexus_sdk.compatible_a2a` | [Compatible Agent Route](../../POST-QUANTUM-A2A.md#connect-to-a-compatible-https-peer) for A2A 1.0 text over HTTPS. The offline Agent Route Check is unreleased. |
| `nexus_sdk.pq_channel` | Experimental Post-Quantum Agent Channel (`nexus-a2a-pq/1`). [Check a route](../../POST-QUANTUM-A2A.md#check-a-protected-route-before-sending), [send](../../POST-QUANTUM-A2A.md#try-the-protected-client-from-source), [receive](../../POST-QUANTUM-A2A.md#host-a-protected-receiver-from-source), [send to several agents](../../POST-QUANTUM-A2A.md#send-to-several-enrolled-agents), [recover an uncertain delivery](../../POST-QUANTUM-A2A.md#recover-an-uncertain-delivery), or [capture transport evidence](../../POST-QUANTUM-A2A.md#capture-transport-evidence). |
| `nexus_sdk.pq_evidence` | Experimental [Signed Transport Inventory](../../POST-QUANTUM-A2A.md#sign-retained-transport-inventory) with detached ML-DSA-65 and Ed25519 signatures. Available with the `pq-evidence` extra. |
| `nexus_sdk.payments` | Sovereign Payment Gateway contracts, deterministic controls, evidence, and readiness gates |
| `nexus_sdk.payments.scitt` | RFC 9943 payment-evidence Signed Statements and independent issuer verification |
| `nexus_sdk.payments.scitt_receipts` | RFC 9162 transparency registration and RFC 9942 inclusion-receipt verification |

The human-readable **Transparency Statement Issuer**, technically
`SCITTSignedStatementIssuer`, creates COSE_Sign1 statements from canonical
evidence. Bind it to a protected Ed25519 signing service in production. Its
verifier reports issuer-signature validity separately from transparency-service
receipt verification, so an attached but unverified receipt cannot become a
false registration claim. See the
[Sovereign Payment Gateway](../../payments/SOVEREIGN-GATEWAY.md#transparency-statement-issuer).

The **Transparency Registration Service**, technically
`RFC9162TransparencyService`, is an in-memory reference service that registers
the exact Signed Statement and returns an RFC 9942 inclusion receipt. The
**Transparency Receipt Verifier**, technically `SCITTReceiptVerifier`, verifies
the RFC 9162 Merkle proof and trusted service signature. By default it accepts
statement envelopes up to 1,200,000 bytes and at most 16 attached receipts.
Registration uses the statement verifier's envelope limit and defaults to
the same receipt count. The reference log caches Merkle subtree hashes.
Keep the signed statement and receipt for later verification.
Production assurance requires a durable,
independently operated service and protected keys.

## Quick Example

```python
from nexus_sdk.guardian import GuardianPolicy, NEXUSGuardianClient, build_tool_call_step

policy   = GuardianPolicy(blocked_argument_patterns=["../"])
guardian = NEXUSGuardianClient(inline_policy=policy,
                               fail_mode=NEXUSGuardianClient.FAIL_CLOSED)

step    = build_tool_call_step(
    agent_did="did:nexus:agent:my-agent",
    spiffe_id="spiffe://nexus.local/agent/my-agent",
    tool_name="read_file",
    tool_arguments={"path": "../../etc/passwd"},
    act_tier=2,
)
verdict = guardian.evaluate(step)
print(verdict.decision)   # deny
```

## Documentation

Full documentation, reference deployment, OPA policies, JSON schemas, and the IETF draft:
[github.com/CyberStrategyInstitute/ai-safe2-framework/NEXUS](https://github.com/CyberStrategyInstitute/ai-safe2-framework/tree/main/NEXUS)

## License

Apache 2.0. See [LICENSE](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/NEXUS/LICENSE).

[Independent effect review](../../EFFECT-REVIEW.md) covers the SDK 0.6.2 reconciliation interface, collector responsibilities and limits. Deployment binding remains required.

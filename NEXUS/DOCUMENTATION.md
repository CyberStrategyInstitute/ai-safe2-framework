# NEXUS Documentation Map

This directory is the canonical home for NEXUS specifications, SDK guidance,
payment controls, integration notes, release records, and governance documents.
NEXUS-owned documentation must remain inside `NEXUS/` so people and agents can
discover the complete implementation from one boundary.

## Choose your path

| I need to… | Start here | Then verify with |
| --- | --- | --- |
| Understand what NEXUS protects | [Overview](README.md) | [Threat model](payments/THREAT-MODEL.md) |
| Install and integrate the SDK | [Python SDK](sdk/python/README.md) | [Examples](examples/) and SDK tests |
| Try or review post-quantum agent communication | [Post-Quantum Agent Channel](POST-QUANTUM-A2A.md) | [Sender enrollment](POST-QUANTUM-A2A.md#publish-live-sender-enrollment), [multi-agent delivery](POST-QUANTUM-A2A.md#send-to-several-enrolled-agents), [receiver state](POST-QUANTUM-A2A.md#keep-admission-state-across-restarts), and [transport evidence](POST-QUANTUM-A2A.md#capture-transport-evidence) |
| Correlate sender replies, refused requests, and independent dispatch records | [Multi-Agent Delivery Qualification](POST-QUANTUM-A2A.md#verify-multi-agent-delivery-evidence) | [Comparator](transport/qualification/review_delivery.py) and [SDK tests](sdk/python/tests/test_delivery_qualification.py) |
| Connect a compatible HTTPS peer | [Compatible Agent Route](POST-QUANTUM-A2A.md#connect-to-a-compatible-https-peer) | [Interop and release plan](RELEASE-PLAN-v0.6.1.md) |
| Check a peer's advertised route before sending a task | [Agent Route Check](POST-QUANTUM-A2A.md#check-an-agent-card-before-sending) | [Agent Card and HTTPS tests](sdk/python/tests/test_compatible_a2a.py) |
| Verify a claimed effect against an independent observation | [Independent Effect Review](EFFECT-REVIEW.md) | [0.6.2 release evidence](RELEASE-NOTES-v0.6.2.md) |
| Govern metered tool calls before spend | [Tool Mandate and durable tool budgets](TOOL-MANDATE.md) | [Mandate schema](schemas/tool-mandate-v0.1.schema.json) and SDK tests |
| Sign and verify a bounded child-agent request | [Signed Delegation Profile](SIGNED-DELEGATION-PROFILE.md) | [Payload schema](schemas/delegated-operation-v1.schema.json) and [SDK probe](examples/signed-delegation/verify_interop.py) |
| Protect agent-initiated payments | [Payment profile](payments/README.md) | [Gateway](payments/SOVEREIGN-GATEWAY.md) and [controls](payments/CONTROLS.md) |
| Decide whether a deployment is ready | [Deployment readiness](payments/DEPLOYMENT-READINESS.md) | [Sandbox readiness](payments/SANDBOX-READINESS.md) |
| Review security or assurance claims | [Security policy](SECURITY.md) | [Threat model](payments/THREAT-MODEL.md) and [Challenge Lab](payments/CHALLENGE-LAB.md) |
| Extend an adapter or payment rail | [Adapter guide](payments/ADAPTER-GUIDE.md) | [Hardening and extension](payments/HARDENING-AND-EXTENSION.md) |
| Review or submit standards contributions | [Standards contributions](standards/README.md) | [ETA crosswalk](standards/EXECUTION-AUTHORITY-CROSSWALK.md) and [submission plan](standards/SUBMISSION-PLAN.md) |
| Consume NEXUS with an agent | [Agent instructions](AGENTS.md) | [Machine manifest](nexus-docs.manifest.json) and [LLM index](llms.txt) |
| Publish an SDK version | [Release workflow](CONTRIBUTING.md#publish-an-sdk-release) | [GitHub Actions definition](../.github/workflows/publish-nexus.yml) |

## Status legend

Status is always expressed in text; color is supplemental and never carries
meaning by itself.

| Label | Meaning |
| --- | --- |
| **Implemented** | Code exists and its stated behavior is covered by repository tests |
| **Reference** | A working example or contract that still requires deployment-specific controls |
| **Requires binding** | The interface fails closed until an external verifier, signer, store, or rail is connected |
| **Experimental** | Useful for evaluation; compatibility or assurance may change |
| **Not production-assured** | No claim that the complete deployment boundary has passed production acceptance gates |

## Start here

- [NEXUS overview and installation](README.md)
- [Python SDK](sdk/python/README.md)
- [Changelog](CHANGELOG.md)
- [NEXUS v0.6.2 release notes](RELEASE-NOTES-v0.6.2.md) and [published SDK](https://pypi.org/project/nexus-a2a-sdk/0.6.2/)
- [NEXUS v0.6.1 release notes](RELEASE-NOTES-v0.6.1.md) and [release plan](RELEASE-PLAN-v0.6.1.md)
- [NEXUS v0.6.0 release notes](RELEASE-NOTES-v0.6.0.md)
- [NEXUS v0.5.0 release notes](RELEASE-NOTES-v0.5.0.md)
- [Security policy](SECURITY.md)
- [Contributing](CONTRIBUTING.md)

## Sovereign Payment Gateway

- [Payment integrity profile](payments/README.md)
- [Sovereign Payment Gateway](payments/SOVEREIGN-GATEWAY.md)
- [Controls](payments/CONTROLS.md)
- [Threat model](payments/THREAT-MODEL.md)
- [Deployment proof and readiness](payments/DEPLOYMENT-READINESS.md)
- [Policy parity](payments/POLICY-PARITY.md)
- [Agency Check receipt evidence](payments/AGENCY-CHECK-RECEIPT-EVIDENCE.md)
- [Recovery](payments/RECOVERY.md)
- [Sandbox readiness](payments/SANDBOX-READINESS.md)
- [Challenge Lab](payments/CHALLENGE-LAB.md)

## Protocol, policy, and assurance

- [Architecture and protocol overview](README.md#architecture)
- [Standards contributions](standards/README.md)
- [Execution-Time Authority crosswalk](standards/EXECUTION-AUTHORITY-CROSSWALK.md)
- [Compliance material](compliance/)
- [OPA policies](opa/)
- [Schemas](schemas/)
- [Governance](governance/GOVERNANCE.md)

## Next Protocol Work

| Sequence | Capability | Acceptance evidence |
| --- | --- | --- |
| 1 | **Agent Action Evidence**. Version and verify evidence that joins a request, the delegation and execution decision, and an independently observed effect. | A receiver can reconstruct an approved action, a revoked request, a lost reply, and an unresolved effect using redacted records from distinct trust sources. |
| 2 | **Multi-Agent Delivery Qualification**. Exercise direct delivery and recovery across independent hosts and mixed SDK versions. | Record which recipients received each request in fan-out and fan-in. Correlate child results and prove that retry, restart, and revocation stay within the original scope. |
| 3 | **Brokered Agent Delivery**. Evaluate a routed transport against independently addressed HTTPS. | Measure relay visibility, cross-domain membership changes, backpressure, and recovery before choosing a shared profile. |

The [historical release plan](RELEASE-PLAN-v0.6.1.md#next-work-after-v061)
records the original transport and evidence gaps. Treat these next checks as
planned work. Each release needs results tied to its tested artifacts.

## Integration guidance

- [Examples](examples/)
- [Legacy sovereign-runtime integrations](integrations/legacy-sovereign-runtimes/)

The legacy runtime pages describe older AI SAFE² shared-engine examples. They
are retained for discovery and migration context, but they are not claims that
those example engines implement the current NEXUS SDK or payment gateway.

## Repository boundary

The repository-level `docs/` directory remains the home of shared AI SAFE²,
AISM, CLI, evidence, and engineering documentation. A shared document may link
to NEXUS without becoming NEXUS-owned. A document whose primary title or subject
is NEXUS belongs under this directory.

Challenge-local NEXUS treatment material may remain beside the challenge that
executes it because its path is part of the challenge evidence boundary. Those
exceptions must link back to this documentation map and must not become a second
general-purpose NEXUS documentation tree.

[Independent effect review](EFFECT-REVIEW.md) covers the SDK 0.6.2 reconciliation interface, collector responsibilities and limits. Deployment binding remains required.

# NEXUS v0.6.1 release plan

[NEXUS documentation](DOCUMENTATION.md) · [Post-Quantum Agent Channel](POST-QUANTUM-A2A.md) · [SDK release procedure](CONTRIBUTING.md#publish-an-sdk-release)

**Target:** NEXUS v0.6.1. **Status:** In development. **Owner decision:** December 4, 2026. Use one feature and release PR for this wave after the existing NEXUS release-record and APAY PRs are resolved.

NEXUS carries agent requests and responses and correlates evidence of admission, delegated work, actions, and outcomes. The execution gateway applies policy where an action takes effect. The system that performs or settles an action provides outcome evidence. SAFE2 CLI and the core scanner assess controls. A task response is evidence of what the remote application reported. Confirmation of an external effect requires a separate observation from a trusted source.

## Protocol comparison

These are specification and source comparisons as of December 4, 2026. The qualification column describes tests or evidence still needed. A local transport test supports only the tested binding, implementations and topology.

| Surface | What the project provides | NEXUS decision and qualification |
| --- | --- | --- |
| [Agent2Agent 1.0](https://a2a-protocol.org/latest/specification/) | Agent Cards, versioned task operations, and HTTP+JSON, JSON-RPC and gRPC bindings. Send Message idempotency is optional. | Make 1.0 HTTP+JSON the first qualified binding. Test against an independent implementation, including discovery used by operators, explicit version handling, reply types, duplicates and loss of a reply. Scope JSON-RPC, gRPC, streaming and push operations separately. |
| [Agent2Agent 0.3](https://a2a-protocol.org/latest/specification/#36-protocol-versioning) | The current A2A spec preserves the 0.3 version boundary and defines how endpoints interpret the version header. | Record compatibility by peer, binding and version. Retain the legacy SDK entry point and test its established behavior. Use a separately enabled compatibility route for actual 0.3 peers once verified. |
| [IBM BeeAI Agent Communication Protocol](https://research.ibm.com/projects/agent-communication-protocol) | The ACP project joined A2A. Older deployments may still retain ACP-specific contracts. | Test a current BeeAI peer through A2A before considering a legacy ACP shim. Record the peer and binding used. |
| [Agent Network Protocol](https://github.com/agent-network-protocol/AgentNetworkProtocol) | Describes DID-based identity, distributed discovery and messaging with its own contracts. | Compare its identity and key rotation model against NEXUS enrollment. Before adding a bridge, prove the recipient uniquely maps to the correct trust domain and that an identity record cannot override route policy. |
| [AGNTCY SLIM](https://github.com/agntcy/slim) | A routed transport with reliable delivery, MLS group encryption and membership management. | Use it as the comparison point for relay privacy, group membership and multi-path delivery. A future integration needs relay-blind payload tests, member removal and retry evidence. The v0.6.1 protected route uses direct connections. |
| [AGNTCY Agent Directory / OASF](https://docs.agntcy.org/dir/records-validation/) | Content-addressed records and separately verifiable publisher ownership. | Map listing identity and artifact digest to the existing inventory. Require distinct operator admission and revocation for an installed or callable skill. |
| [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) | A separate agent-to-tool authorization layer. | Preserve the tool's identity, resource, action and observed result across the handoff. Keep tool credentials out of A2A transport metadata and payload logs. Establish interoperability against an actual MCP tool boundary. |
| [Agent Payments Protocol](https://github.com/google-agentic-commerce/AP2/blob/main/docs/ap2/specification.md) | Mandate contracts for agent-assisted checkout and payment. | Reuse the existing NEXUS AP2 bridge. Check mandated limits and final payee through APAY and retain independent settlement evidence. |
| [Agent Skills](https://agentskills.io/specification) and [looot](https://docs.looot.ai/get-started/what-is-loot) | Portable skill packages and a catalog with priced, callable jobs. | Begin with listing and price inspection. Require publisher verification, exact-byte admission where software runs locally, and user-approved cost, destination and data scopes before a live call. Record actual settlement and effect separately. |

## v0.6.1 acceptance

| ID | Priority | Delivery and release evidence |
| --- | --- | --- |
| N061-1 | First | The published 0.6.0 record landed on main in #474. The reviewed #425 changes were applied to that base for integration in #481. Agency Check receipt evidence stays advisory. Verify policy decisions and credential release are identical with and without it. |
| N061-2 | Release | Ship the opt-in **Post-Quantum Agent Channel** (`nexus-a2a-pq/1`) with transparent packaging and exact artifact evidence. Gate on independent TLS implementations, peer identity, rejection, rotation and revocation. Record the SDK and native binary distribution paths separately. |
| N061-3 | Release | Provide a deliberately selected **Compatible Agent Route** for constrained deployments that can use authenticated HTTPS but lack post-quantum TLS. Send only required task data to an operator-configured endpoint. Reject redirects, implicit protocol changes and authority-bearing metadata on this route. Never use it as fallback for a protected send. |
| N061-4 | Release | Document **Protected Route Recovery** using enrollment, readiness, durable admission and fencing. Test duplicate handling and preservation across restart. Qualify failover across two hosts with one enforcing admission history and one active writer before claiming redundant service. Record what remains unknown after an ambiguous delivery. |
| N061-5 | Release | Show a privacy-preserving, correlated multi-agent workflow. Record route, task and message identifiers, stage and evidence source. Use exact-byte or canonical digests where required by the underlying evidence contract. Keep prompts, keys, credentials and personal data out of default evidence. A missing executor receipt leaves the outcome unknown. |
| N061-6 | Release | Run compatibility, rejection and exact installed-artifact checks on the candidate. Record platforms, peer versions, tested topology, recovery behavior and unavailable gates. Align the component inventory, human and agent guides, release record and release notes. Publish using the merge-driven workflow and verify the indexed wheel and release tag. |

### Availability and trust boundaries

An austere deployment may have intermittent network access, older peers, or restrictive middleboxes. Support a known, authenticated compatible endpoint and explicit timeouts. Keep protected traffic on its enrolled profile. Let callers inspect route readiness without submitting a task. Hold ambiguous writes until the original admission or action is reconciled. Route selection operates within the user's configured peer and data limits. Availability through separate receivers requires a single authoritative admission history or a separately qualified shared-state design.

### Next work after v0.6.1

1. **Agent Action Evidence**. Replace the general action receipt's signature stub with a versioned verifier and scoped trust roots. Correlate request, delegation, admission, execution decision and independent effect evidence. Test a lost reply, revoked worker, malformed receipt and a mixed-version workflow.
2. **Brokered Agent Delivery**. Compare SLIM and MLS routing to independently addressed HTTPS. Test relay plaintext exposure, multi-domain membership changes, retry limits and backpressure before promoting a broker profile.
3. **Marketplace Admission**. Start with an offline catalog fixture and a no-spend partner canary. Separate catalog trust, exact artifact admission, access to private data, approval to spend and evidence of the actual paid result. Reuse SAFE2 skill admission and NEXUS APAY, and verify the marketplace contract before enabling live runs.

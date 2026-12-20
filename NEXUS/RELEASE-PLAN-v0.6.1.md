# Historical NEXUS v0.6.1 release plan

[NEXUS documentation](DOCUMENTATION.md) · [Post-Quantum Agent Channel](POST-QUANTUM-A2A.md) · [SDK release procedure](CONTRIBUTING.md#publish-an-sdk-release)

**Original target:** NEXUS v0.6.1. **Status:** [Released](RELEASE-NOTES-v0.6.1.md). **Owner decision:** December 4, 2026. Use one feature and release PR for this wave after the existing NEXUS release-record and APAY PRs are resolved.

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

### User and operator scenarios

| Situation | Expected result | Evidence |
| --- | --- | --- |
| First install | Import the wheel on the minimum supported Python version. Choose the compatible extra or build the protected transport only when needed. | [SDK install guide](sdk/python/README.md#install) and clean-wheel installation. |
| Known peer with incomplete setup | Use the configured HTTPS endpoint. A missing trust root, hostname mismatch, or redirect stops delivery. | Installed-wheel HTTPS suite, including the official A2A Python SDK 1.2.0 peer. |
| Experienced operator sends to several agents | Bound concurrent exchanges, correlate each route's result, and retain successful deliveries if another peer declines. Enrollment changes apply at the enforcing endpoint. | Installed protected-channel fan-out, rotation, and revocation tests. |
| Operator under time pressure gets an uncertain result | Reconcile the original message ID before a replacement. The protected profile keeps its configured TLS requirements, and the compatible route makes one send attempt. | Installed admission recovery and response handling tests. |
| Caller submits invalid or incomplete evidence | Reject malformed receipts with fixed diagnostic codes. Keep payment authorization unchanged. Use the deployment's MCP compartment and verified parent capabilities. | APAY and MCP release tests against OPA with a zero-skip check for both modules. |

The protected route pins the hybrid group for this profile. The queue deadline
controls when an exchange can start. Started exchanges have their own timeout.
Install the native executable in an operator-controlled directory, verify its
digest against the qualified build, and restrict the launching account's
permissions. The native process handles credentials and message bodies.

### Standards and release evidence

| Standard or protocol | Evidence for this release | Boundary |
| --- | --- | --- |
| [TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446.html), [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html), [FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), [FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) | The installed protected route is tested between its Rust TLS implementation and an independent OpenSSL peer. It requires `X25519MLKEM768` and ML-DSA-65 credentials. | The tests cover the named profile and peer configurations. Cryptographic module validation and deployment assurance require separate evidence. |
| [A2A 1.0](https://a2a-protocol.org/latest/specification/) | The installed wheel exchanges one text message with the official SDK over HTTPS. Local fixtures cover the explicit route, refusal and uncertain outcomes. | Qualification covers HTTP+JSON `message:send`. Other bindings and third-party deployments need their own interoperability results. |
| [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization) | Tests compare the repository tool-call decision adapter and OPA and check its use of verified deployment context. | The deployment supplies transport authorization, verified principals, fresh revocation data, and tool dispatch. |

The protected channel rejects an RSA workload credential in either local
transport role before network use. Its enrolled peers use ML-DSA-65
authentication and hybrid key agreement. The compatible HTTPS route uses the
configured HTTPS trust policy. Review the security of that peer separately,
including any classical certificates. Payment receipt signatures have their
own verification policy and retain their original algorithms.

### RSA and elliptic-curve audit disposition

| Surface | v0.6.1 decision |
| --- | --- |
| NEXUS Python dependency | Cryptography-enabled extras require `cryptography>=51.0.1`. The [qualification lock](sdk/python/requirements-lock.txt) records the resolved versions and distribution hashes. The installed-wire report identifies the Python TLS runtime and the cryptography library backend separately. |
| Protected agent transport | Require hybrid `X25519MLKEM768` key agreement and ML-DSA-65 workload authentication. RSA and other classical-only credentials fail the protected policy. |
| Compatible HTTPS and example gateways | Document the actual deployed TLS terminator, backend, trust roots, and observed negotiated algorithms before making a post-quantum claim. The compatibility route follows its HTTPS trust policy. |
| Long-lived signed artifacts | NEXUS SCITT and Agency Check verification use Ed25519 today. Prioritize a separate migration for skill-admission receipts, then report attestations, challenge records, and payment evidence. Coordinate issuer and verifier changes with their trust-store owners. |

Introduce a versioned signing profile that authenticates the algorithm and key
identifier and binds each trusted key to its issuer and permitted algorithm.
Test legacy verification, key rotation, and a dual-signing policy that
requires both signatures before retiring Ed25519-only issuance. Keep the
accepted legacy profiles explicit during the transition. Signed transport
inventory dual signatures provide a separate, already tested example.

### How to read skipped checks

The release workflow stops on skipped APAY, MCP, installed HTTPS, or
independent-wire cases within their qualification steps. The general SDK suite
can skip tests that need an installed peer or native transport because dedicated
jobs exercise those paths with their dependencies present. Static web and skill
scans apply when their owning surfaces change. Publishing jobs run on the
authorized event for the selected index. PyPI digest verification, index
installation, and the GitHub tag follow production upload.

A PR-Agent coverage notice identifies a partial review. Read its omitted-file
list and compare it with the final diff. Greptile records the reviewed commit
and file count. Both services report review evidence. Use isolated test results
and human review for release decisions.

Use the Greptile App's check links as the external review record. The repository
status workflow runs from the protected base and reads the candidate Git
objects for routing. Workflow changes take effect after the owner merges
them into the base.

### Next work after v0.6.1

1. **Agent Action Evidence**. Replace the general action receipt's signature stub with a versioned verifier and scoped trust roots. Correlate request, delegation, admission, execution decision and independent effect evidence. Test a lost reply, revoked worker, malformed receipt and a mixed-version workflow.
2. **Brokered Agent Delivery**. Compare SLIM and MLS routing to independently addressed HTTPS. Test relay plaintext exposure, multi-domain membership changes, retry limits and backpressure before promoting a broker profile.
3. **Marketplace Admission**. Start with an offline catalog fixture and a no-spend partner canary. Separate catalog trust, exact artifact admission, access to private data, approval to spend and evidence of the actual paid result. Reuse SAFE2 skill admission and NEXUS APAY, and verify the marketplace contract before enabling live runs.

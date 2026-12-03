# NEXUS post-quantum agent communication

[NEXUS documentation](DOCUMENTATION.md) · [NEXUS security policy](SECURITY.md) · [Framework home](../README.md)

**Status:** design awaiting owner approval. **Reviewed source:** `7d087c6d700c16ea42e8ce6b5250828ccadb6238`. The SDK publication is 0.6.0.

## What NEXUS protects today

| Surface | Observed implementation | Release implication |
| --- | --- | --- |
| Agent-to-agent transport | The A2A bridge uses HTTPX for discovery and task submission. It does not require a hybrid TLS group, verify the negotiated group, or bind a discovered endpoint to a post-quantum peer identity. | Transport security depends on the deployment and endpoint. SDK 0.6.0 provides no post-quantum transport guarantee. |
| CAEL envelopes and telemetry | CAEL, NOR and AgBOM have test-only signature implementations. CAEL’s signature field may name ML-DSA-65 even though it stores a hash-derived stub. | A field containing an algorithm name does not establish who signed a message or what they approved. |
| Docker reference gateway | The Compose `NEXUS_PQC_ENABLED` setting has no runtime consumer. The reference gateway exposes a development HTTP listener. | The setting does not activate encryption or peer authentication. |
| Payment transparency | The shipped SCITT issuer and receipt verifier use Ed25519. | These signatures provide classical authenticity. Long-lived statements and receipts need their own migration. |

Sources: [A2A bridge](sdk/python/nexus_sdk/bridges/__init__.py), [CAEL](sdk/python/nexus_sdk/cael.py), [NOR](sdk/python/nexus_sdk/otel.py), [AgBOM](sdk/python/nexus_sdk/agbom.py), [Compose](docker/docker-compose.yml), [payment transparency](payments/SOVEREIGN-GATEWAY.md#transparency-statement-issuer).

## Design decision

**Human name:** Post-Quantum Agent Channel. **Technical profile:** `nexus-a2a-pq/1` (proposed). Use a maintained TLS implementation with TLS 1.3 and only the RFC 10024 `X25519MLKEM768` group. Require mutual workload authentication with ML-DSA-65 and a post-quantum trust chain. Both endpoints verify the negotiated group, the certificate path, and the expected workload identity before accepting application data. Use dedicated trust roots and bind an operator-enrolled workload identity to the permitted NEXUS agent DID and peer endpoint. Treat Agent Cards and message-supplied identifiers as untrusted discovery data until they match that binding. [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html) · [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [RFC 9881](https://www.rfc-editor.org/rfc/rfc9881.html)

Expose the strict peer transport through the Python SDK. Keep the route explicit and fail closed if the runtime, peer, credential, or current enrollment cannot meet the profile. If the SDK or gateway uses a separate transport process, give each a distinct identity and protect its local connection. A TLS-terminating intermediary becomes a plaintext boundary. Keep strict traffic on a direct path or separately qualify an end-to-end recipient encryption profile before crossing an untrusted intermediary. The ML-DSA TLS handshake specification is still an Internet-Draft, even though ML-DSA and its X.509 identifiers are standardized. [IETF TLS ML-DSA draft status](https://datatracker.ietf.org/doc/draft-ietf-tls-mldsa/)

Use Rustls with AWS-LC as the proposed managed transport and stock OpenSSL as the independent interoperability peer. The loopback results below qualify this pair for SDK integration work. The SDK qualification gate requires mutual authentication with an all-ML-DSA chain, negotiated group and enrolled workload identity checks at both endpoints, and observed delivery in both client/server directions using supported builds. Go 1.27.4 remains useful for same-runtime tests. Reconsider it for production interoperability when an upstream release passes the cross-provider gate. [OpenSSL group controls](https://docs.openssl.org/3.5/man3/SSL_CTX_set1_curves/) · [Rustls 0.23.48](https://github.com/rustls/rustls/releases/tag/v%2F0.23.48) · [Rustls hybrid group](https://docs.rs/rustls/0.23.48/rustls/crypto/aws_lc_rs/kx_group/index.html)

The supported Python 3.14 runtime on the development host lacks APIs to set a hybrid-only group and inspect the negotiated group. A Python-native transport is a candidate once the supported runtime exposes those controls and passes the same peer tests. An externally configured mesh can protect a particular deployment boundary if it provides the same evidence for both peers and every termination point. [Python `ssl` documentation](https://docs.python.org/3.15/library/ssl.html)

## Required communication patterns

`nexus-a2a-pq/1` defines how agents exchange protected messages. Each agent can initiate or receive an exchange. Applications choose which agents participate, how work is assigned, and how results are combined. Peer authentication establishes which enrolled endpoint sent the message. Applications and execution gateways remain responsible for assessing agent output and deciding whether to act on it.

| Pattern | Acceptance scenario |
| --- | --- |
| One agent to one agent | A request and its reply reach the intended peers over an authenticated channel. |
| One agent to multiple agents | A parent dispatches tasks to several workers, including a nested sub-agent. Each receives only its own addressed payload. A timeout at one recipient produces a per-recipient result. |
| Multiple agents to one agent | The receiver attributes each reply to its sender and correlates it to the correct task. Retries and out-of-order replies do not create duplicate processing or complete the wrong task. |
| Swarm to swarm | Members of two separately administered swarms exchange messages in both directions. An enrolled agent can be added during the workflow. An unrelated or removed member cannot receive or inject new messages after the membership change takes effect, including on an open connection. |

Start with bounded fan-out over separate authenticated peer connections. Use existing CAEL message, task and parent identifiers where they fit. Bind delivery to the authenticated sender and intended recipient, correlate replies to the originating task, and define expiry, duplicate handling, bounded retries, and partial failure. Operators control which peers and trust domains are admitted. A shared task ID grants neither group membership nor execution authority. Keep task and message mappings compatible with the Agent2Agent specification and verify them with an independent client. [CAEL envelope](sdk/python/nexus_sdk/cael.py) · [Agent2Agent specification](https://a2a-protocol.org/latest/specification/#22-core-concepts)

A parent may host several sub-agents inside one runtime. Local handoffs can use that runtime's dispatch mechanism. Where a shared endpoint speaks for multiple sub-agents, its transport credential authenticates the endpoint, and the receiving operator must explicitly trust its attribution of individual senders. Require separate credentials and an isolation boundary when sub-agents need independently verifiable identity or confidentiality from one another.

### Membership changes on open connections

Check current membership at inbound dispatch and outbound release, including queued work and retries. Serialize each affected delivery decision with the local membership update. Keep unaffected members and groups available. Hold affected delivery when membership evidence is stale or unavailable. Record the applied revision and cutoff at each enforcing endpoint. Report a cross-domain cutoff only after the relevant endpoints acknowledge it. Messages handed off before the cutoff can still be in flight.

For store-and-forward or brokered topologies where the intermediary must remain blind, require a separately qualified end-to-end message profile. Bind the origin, intended recipient or group, message context, and expiry to the protected payload so an intermediary cannot silently redirect or impersonate a sender. Define membership changes and key rotation for group delivery, including what queued messages a removed member can still read. Measure pairwise delivery at the intended swarm size before choosing shared group keying. Evaluate MLS for large or changing groups. The MLS protocol is standardized, and its post-quantum cipher suites are still an IETF draft. [RFC 9420](https://www.rfc-editor.org/rfc/rfc9420.html) · [IETF post-quantum MLS draft](https://datatracker.ietf.org/doc/draft-ietf-mls-pq-ciphersuites/)

## Execution and evidence at the destination

An authenticated agent can request an unauthorized payment or send instructions that another agent mistakes for approval. For consequential actions, the existing execution gateway decides authority over the exact operation, recipient, amount, limits and current revocation state, and consumes the request ID durably. Verify settlement or other effects independently. Qualify post-quantum signing, timestamp or transparency evidence, and key rotation separately for retained approvals and receipts. Review privacy and retention at plaintext endpoints and in telemetry and backups. [RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html) · [Payment threat model](payments/THREAT-MODEL.md) · [Deployment readiness](payments/DEPLOYMENT-READINESS.md)

## Threat model and acceptance

| Threat | Required behavior | Evidence |
| --- | --- | --- |
| Traffic capture today and decryption later | Direct peers negotiate only the hybrid TLS 1.3 group. Disable early data and session resumption for the initial profile. | Record the negotiated parameters independently at both endpoints. Verify an exact message is accepted only on the strict path. |
| Downgrade, fake Agent Card, or impersonation | Reject classical-only peers, missing client certificates, classical leaf or issuer keys, unknown roots, wrong peer identity, expired certificates, and unauthorized redirects. Verify before request or handler dispatch. | Use negative tests with an independent receiver counter. Verify no protected body reaches the sink on rejected connections. |
| Removed member with an open connection | Recheck current membership at inbound dispatch and outbound release, including queued work. Hold affected delivery on stale membership. | Observe the acknowledged cutoff, the application sink, protected replies, and unaffected member delivery. Exercise open connections, reconnects, queued messages, and stale endpoints. |
| Replay, stale revocation, or an authorized peer exceeding authority | Apply the existing execution-time authorization checks independently of transport. Reject stale or revoked authority and duplicates, including concurrent attempts. | Test the exact gateway decision and external sink with fresh, expired, revoked and replayed requests. |
| Exposure through endpoints, audit systems, or intermediaries | Operators control trust roots, key custody, access, plaintext locations, and what telemetry stores. Receipts expose policy result and profile without logging secrets or message bodies. | Inventory the path and observe plaintext boundaries, configured retention, rotation, and recovery using synthetic evidence. |

## Implementation sequence

1. **Strict peer transport.** Add the managed transport, explicit SDK route, and endpoint identity binding. Require a clear refusal when the strict route is unavailable. Verify direct round trips with two independent implementations on the actual SDK request path, including both delivery and rejection at the receiving sink.
2. **Multi-agent delivery.** Qualify all four communication patterns for the direct profile before claiming multi-agent support. Exercise nested delegation, per-recipient failure and retry, reply correlation, live membership changes, and cross-domain isolation. Record supported concurrency and recipients under test. Keep any execution authorization checks at the destination.
3. **Relays and retained evidence.** Qualify payload protection across intermediaries for deployments that need it, including tests that a relay cannot read the payload and revoked recipients cannot receive newly protected messages. Qualify long-lived signing and verification for approvals and receipts independently of messaging. Publish supported runtimes, deployment boundaries, and tested capabilities with each profile.

## Local compatibility evidence

On Windows, an isolated Go 1.27.4 loopback probe used a synthetic ML-DSA-65 root and distinct ML-DSA-65 workload certificates. Both endpoints checked TLS 1.3, the negotiated `X25519MLKEM768` group, the chain and the enrolled URI before accepting application data. The peers exchanged one synthetic request and reply. The receiver received no application body in seven negative cases covering classical key exchange, a classical client key signed by the trusted root, wrong client and server identities, a missing or expired client certificate, and an untrusted chain. This probe exercised a single TLS implementation with test credentials. NEXUS bridge integration, replay and revocation enforcement, and deployment qualification remain pending.

| Loopback peers | Observed result |
| --- | --- |
| Stock Go 1.27.4 ↔ stock OpenSSL 3.5.7 | The OpenSSL client verified the Go server's ML-DSA-65 signature and negotiated `X25519MLKEM768`. Mutual authentication stopped both directions before application delivery. Go advertises ML-DSA for handshake signatures but excludes it from `signature_algorithms_cert`, the list used to select acceptable certificate signatures. |
| Go diagnostic build ↔ stock OpenSSL 3.5.7 | Restoring only the ML-DSA advertisement in `signature_algorithms_cert` let the peers complete mutual authentication and exchange synthetic application data with each runtime in both roles. The classical-only OpenSSL client still failed, and the seven Go rejection cases still passed. The diagnostic source overlay is disposable. |
| Stock OpenSSL 3.5.7 ↔ stock OpenSSL 3.5.7 | Both peers used ML-DSA-65 credentials under the synthetic root and exchanged HTTP data over `X25519MLKEM768`. A classical-only group and a missing client certificate returned no application response. This probe verified the server DNS name and the credential chain, with workload URI enforcement still to test on the OpenSSL side. |
| Rustls 0.23.48 (AWS-LC Rust bindings 1.19.0) ↔ stock OpenSSL 3.5.7 | Unmodified libraries exchanged HTTP data with both acting as client and server. The peers negotiated TLS 1.3 `X25519MLKEM768` and mutually authenticated with ML-DSA-65 credentials under one test root. Rustls checked a full handshake, the probe ALPN, and the enrolled leaf certificate in both roles. A classical-only peer, a missing client certificate, and a trusted client leaf that differed from enrollment reached no Rustls application handler. A trusted server leaf that differed from enrollment caused the Rustls client to withhold its request. |

The Rustls/OpenSSL result establishes stock-build interoperability for a direct Windows loopback exchange. The test used a certificate pin on the Rustls side, a chain check and server DNS verification on the OpenSSL client, and required client certificate verification on the OpenSSL server. The SDK still needs bilateral workload URI and NEXUS agent binding, credential rotation, revocation, multi-domain enrollment, all multi-agent scenarios, and platform qualification. [Go signature algorithm source](https://go.dev/src/crypto/tls/common.go)

In a separate Windows loopback comparison, two OpenSSL agents used distinct ML-DSA-65 leaf credentials under one root. Their Rustls receiver used a credential under a second root. After a local test operator removed one member, checking membership at session setup alone released a payload queued before the cutoff, admitted a new frame to the application, and returned a protected reply on that member's open TLS session. Checking at inbound dispatch and outbound release blocked all three paths, denied the removed peer on reconnect before application delivery, and preserved traffic for the other member. The probe used a local in-memory cutoff. SDK enforcement, distributed membership propagation, and recovery from stale or partitioned endpoints remain pending.

**Owner decision:** approve the proposed Rustls/AWS-LC transport, bilateral workload identity binding, and the multi-agent release criteria before reusable security code is introduced. Treat the change as architectural and critical under the repository development policy. Rollback disables the strict route and holds queued protected requests until the previous verified configuration is restored.

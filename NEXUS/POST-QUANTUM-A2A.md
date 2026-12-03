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

Use Go 1.27’s standard TLS and X.509 libraries in a dedicated peer transport integrated with the Python SDK. Keep the strict route explicit and fail closed if the runtime, peer, credential, policy or revocation evidence cannot meet it. Give the SDK and gateway separate identities and protected local connections to the transport process. A TLS-terminating intermediary becomes a plaintext boundary. Keep strict traffic on a direct path or separately qualify an end-to-end recipient encryption profile before crossing an untrusted intermediary. Verify independent interoperability before making a cross-provider claim. The ML-DSA TLS handshake specification is still an Internet-Draft, even though ML-DSA and its X.509 identifiers are standardized. [Go 1.27 release notes](https://go.dev/doc/go1.27) · [IETF TLS ML-DSA draft status](https://datatracker.ietf.org/doc/draft-ietf-tls-mldsa/)

The supported Python 3.14 runtime on the development host lacks APIs to set a hybrid-only group and inspect the negotiated group. A Python-native transport is a candidate once the supported runtime exposes those controls and passes the same peer tests. An externally configured mesh can protect a particular deployment boundary if it provides the same evidence for both peers and every termination point. [Python `ssl` documentation](https://docs.python.org/3.15/library/ssl.html)

## Major companion risk

**An authenticated agent can still lie, request an unauthorized payment, or send instructions that another agent mistakes for approval.** Bind the authenticated principal to transaction-specific execution authority. Each consequential request needs its own policy decision over the exact operation, recipient, amount and limits, current revocation state, and a request ID that is consumed durably. Verify the independent settlement or action result. Keep long-lived proofs verifiable beyond the session with real, separately held signing keys for delegation, approvals, receipts and signed evidence. Evaluate ML-DSA in the existing COSE and JOSE formats and define signer rotation, verification of retained records, and expiry before claiming long-term assurance. Review privacy and retention for plaintext endpoints, telemetry, archived messages, and backups. [RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html) · [Payment threat model](payments/THREAT-MODEL.md) · [Deployment readiness](payments/DEPLOYMENT-READINESS.md)

## Threat model and acceptance

| Threat | Required behavior | Evidence |
| --- | --- | --- |
| Traffic capture today and decryption later | Direct peers negotiate only the hybrid TLS 1.3 group. Disable early data and session resumption for the initial profile. | Record the negotiated parameters independently at both endpoints. Verify an exact message is accepted only on the strict path. |
| Downgrade, fake Agent Card, or impersonation | Reject classical-only peers, missing client certificates, classical leaf or issuer keys, unknown roots, wrong peer identity, expired certificates, and unauthorized redirects. Verify before request or handler dispatch. | Use negative tests with an independent receiver counter. Verify no protected body reaches the sink on rejected connections. |
| Replay, stale revocation, or an authorized peer exceeding authority | Apply the existing execution-time authorization checks independently of transport. Reject stale or revoked authority and duplicates, including concurrent attempts. | Test the exact gateway decision and external sink with fresh, expired, revoked and replayed requests. |
| Exposure through endpoints, audit systems, or intermediaries | Operators control trust roots, key custody, access, plaintext locations, and what telemetry stores. Receipts expose policy result and profile without logging secrets or message bodies. | Inventory the path and observe plaintext boundaries, configured retention, rotation, and recovery using synthetic evidence. |

## Implementation sequence

1. **Strict channel.** Add the managed peer transport, explicit SDK route, and identity binding. Wire one sending NEXUS agent to one receiving NEXUS agent. Require a clear refusal at the caller when the strict route is unavailable. Keep tests on the actual request path and inspect the receiving sink.
2. **Authority and evidence.** Connect the authenticated channel to execution guards and durable replay handling. Add purpose-bound post-quantum artifact signing, verification, key rotation, and timestamp or transparency evidence for retained approvals and receipts.
3. **Qualification.** Verify two independently implemented peers, credential rotation and revocation, retry and outages, and supported platform packaging. Pin the exact runtime and record the crypto profile on each verified deployment. Before adding external bridges or relays, test their identity, content transformation, and plaintext boundary explicitly.

## Local compatibility evidence

On Windows, an isolated Go 1.27.4 loopback probe used a synthetic ML-DSA-65 root and distinct ML-DSA-65 workload certificates. Both endpoints checked TLS 1.3, the negotiated `X25519MLKEM768` group, the chain and the enrolled URI before accepting application data. The peers exchanged one synthetic request and reply. The receiver received no application body in seven negative cases covering classical key exchange, a classical client key signed by the trusted root, wrong client and server identities, a missing or expired client certificate, and an untrusted chain. This probe exercised a single TLS implementation with test credentials. NEXUS bridge integration, replay and revocation enforcement, and deployment qualification remain pending.

**Owner decision:** approve the strict direct peer design before reusable security code is introduced. Treat the change as architectural and critical under the repository development policy. Rollback disables the strict route and holds queued protected requests until the previous verified configuration is restored.

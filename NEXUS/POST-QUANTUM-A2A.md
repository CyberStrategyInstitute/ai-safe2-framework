# NEXUS post-quantum agent communication

[NEXUS documentation](DOCUMENTATION.md) · [NEXUS security policy](SECURITY.md) · [Framework home](../README.md)

The [released NEXUS SDK 0.6.2](https://pypi.org/project/nexus-a2a-sdk/0.6.2/) includes the experimental [Post-Quantum Agent Channel](sdk/python/nexus_sdk/pq_channel.py). Check the [loopback tests](sdk/python/tests/test_pq_channel_loopback.py) and verify which routes use the channel in your deployment. The release comparison below uses NEXUS SDK 0.6.0 at `7d087c6d700c16ea42e8ce6b5250828ccadb6238`.

## Historical baseline for SDK 0.6.0

| Surface | Observed implementation | Release implication |
| --- | --- | --- |
| Agent-to-agent transport | The A2A bridge uses HTTPX for discovery and task submission. It does not require a hybrid TLS group, verify the negotiated group, or bind a discovered endpoint to a post-quantum peer identity. | Transport security depends on the deployment and endpoint. SDK 0.6.0 provides no post-quantum transport guarantee. |
| CAEL envelopes and telemetry | CAEL, NOR and AgBOM have test-only signature implementations. CAEL’s signature field may name ML-DSA-65 even though it stores a hash-derived stub. | A field containing an algorithm name does not establish who signed a message or what they approved. |
| Docker reference gateway | The Compose `NEXUS_PQC_ENABLED` setting has no runtime consumer. The reference gateway exposes a development HTTP listener. | The setting does not activate encryption or peer authentication. |
| Payment transparency | The shipped SCITT issuer and receipt verifier use Ed25519. | These signatures provide classical authenticity. Long-lived statements and receipts need their own migration. |

Sources: [A2A bridge](sdk/python/nexus_sdk/bridges/__init__.py), [CAEL](sdk/python/nexus_sdk/cael.py), [NOR](sdk/python/nexus_sdk/otel.py), [AgBOM](sdk/python/nexus_sdk/agbom.py), [Compose](docker/docker-compose.yml), [payment transparency](payments/SOVEREIGN-GATEWAY.md#transparency-statement-issuer).

## Try the protected client from source

The experimental source client sends an Agent2Agent 1.0 HTTP+JSON `SendMessage` to a fixed enrolled endpoint. Use an HTTPS peer configured to verify ML-DSA-65 client certificates and to serve the selected endpoint over hybrid TLS 1.3 and HTTP/1.1. The source client checks the negotiated profile and enrolled server identity before sending the task. The peer's client verification is part of its deployment configuration.

1. Install the SDK from the reviewed checkout with `python -m pip install ./NEXUS`.
2. Build the native transport with `cargo build --locked --release --manifest-path NEXUS/transport/Cargo.toml`. Use the resulting `nexus-pq-transport` binary, or `nexus-pq-transport.exe` on Windows.
3. Provision a workload certificate chain and protected key for the sender. Set up [Live Sender Enrollment](#publish-live-sender-enrollment), including the exact endpoint, workload URI, DID, and issuer root bundle for each recipient.

```python
from pathlib import Path

from nexus_sdk.bridges import NEXUSAIBridge
from nexus_sdk.pq_channel import PostQuantumAgentChannel

async def send(envelope: dict, directory: Path, executable: Path) -> dict:
    channel = PostQuantumAgentChannel(executable, sender_config=directory / "sender.json")
    return await NEXUSAIBridge().send_protected_task(envelope, "receiver", channel)
```

Pass absolute paths and a CAEL envelope whose sender and recipient DIDs match enrollment. `ProtectedChannelError.code` exposes a stable result. A timeout may follow delivery, so resolve task status before retrying. Keep this path independent of any classical route.

### Connect to a compatible HTTPS peer

**Compatible Agent Route** (`nexus-a2a-https/1`, `CompatibleAgentRoute`) is an opt-in client for Agent2Agent 1.0 HTTP+JSON peers in environments without the protected profile. Configure the exact HTTPS `message:send` operation yourself. Install the `a2a` extra. The route requires TLS 1.2 or later, verifies the server certificate and hostname, sends one text message and ID, and refuses redirects. Supply an operator-approved `ca_bundle` for private trust roots. Use a dedicated, minimum-scope bearer token if the peer requires one. Keep the same message ID in local records.

```python
from uuid import uuid4

from nexus_sdk.compatible_a2a import CompatibleAgentRoute


async def check_stock(message_id):
    route = CompatibleAgentRoute("https://partner.example/a2a/message:send")
    return await route.send_message("Check stock for item 427.", message_id=message_id)


message_id = uuid4()
```

Use the compatible route only for data and actions the operator has explicitly allowed on it. The SDK sends no NEXUS identity, delegation, policy, budget or trace metadata. Keep credentials and unnecessary personal data out of the text. Record the reply as peer-reported evidence. For an uncertain outcome, use the original message ID and the partner's own reconciliation procedure. This route sends no automatic retry and never receives a protected channel's failed traffic. [Agent2Agent HTTP+JSON binding](https://a2a-protocol.org/latest/specification/#11-httpjsonrest-protocol-binding)

The interoperability test starts the [official A2A Python SDK v1.2.0](https://github.com/a2aproject/a2a-python/releases/tag/v1.2.0) REST server with a test certificate. It verifies the received message ID and text and reads the peer's reply. Run it from the repository root with the public SDK and ASGI server dependencies installed in an isolated environment.

```sh
uv run --no-project --with pytest --with httpx --with cryptography \
  --with 'a2a-sdk[http-server]==1.2.0' --with uvicorn \
  python -m pytest NEXUS/sdk/python/tests/test_compatible_a2a.py \
  -k official_a2a_rest_binding_over_https -rs
```

Install the NEXUS source or add `NEXUS/sdk/python` to `PYTHONPATH` before running source tests. A skip means the independent peer was unavailable. A successful test covers the local HTTPS binding, selected message exchange and pinned SDK version.

### Check an Agent Card Before Sending

**Agent Route Check** (`CompatibleAgentRoute.check_agent_card`, unreleased SDK source) compares up to 64 KiB of UTF-8 Agent Card JSON against an operator-configured URL. It looks for one matching A2A 1.0 HTTP+JSON interface, default `text/plain` input, and compatibility with this client's tenant and extension limits. The check makes no network requests. It treats the card as a peer declaration and leaves authentication, freshness, access policy, and full Agent Card validation to the host. [A2A Agent Card and extension rules](https://a2a-protocol.org/latest/specification/#8-agent-discovery-the-agent-card)

For each chosen peer, obtain the card through a host-approved discovery path. Check it before resolving a route-specific credential. Pass the same card bytes to `send_message` to check again before TLS setup or sending. Keep per-peer checks separate in a fan-out. The result is safe to record with a local message ID because it contains only the status code.

```python
from nexus_sdk.compatible_a2a import AgentRouteStatus, CompatibleAgentRoute

route = CompatibleAgentRoute("https://partner.example/a2a/message:send")
status = route.check_agent_card(card_bytes)
if status is AgentRouteStatus.COMPATIBLE and host_has_authorized_this_send:
    result = await route.send_message(task_text, message_id=message_id, agent_card=card_bytes)
```

Use the enum's `.value` for a machine-readable result. A mismatch supplied to `send_message` raises `CompatibleRouteError` with `outcome_unknown=False`. The endpoint is selected by local configuration. The A2A route sends no NEXUS protection or delegation claims.

| Result | Meaning |
| --- | --- |
| `compatible` | The card advertises the configured text route. Apply local route and action policy before sending. |
| `invalid_agent_card` | The input exceeds the bound, is malformed, has duplicate members, or has invalid fields needed by the check. |
| `interface_mismatch` | The configured URL, A2A 1.0 version, and HTTP+JSON binding have no joint match. |
| `ambiguous_interface` | More than one interface matches. Require an unambiguous operator-approved route. |
| `tenant_required` | The advertised route needs a tenant field that this client cannot send. |
| `required_extension_unsupported` | The peer requires an A2A extension that this client cannot activate. Optional extensions remain inactive. |
| `text_input_not_advertised` | The card's default input modes omit `text/plain`. |

An MCP host can run this same SDK check before an authorized tool call dispatches A2A work. Keep MCP resource-bound tokens on the MCP side. The host may resolve a separate A2A credential for the approved peer. Keep card contents, credentials, and raw task text out of the route-check record. [MCP authorization](https://modelcontextprotocol.io/specification/2026-07-28/basic/authorization)

### Qualify an installed build

The NEXUS release workflow runs the full independent-wire suite on Linux against the wheel produced by that run. It builds the locked native transport from the same revision, verifies the test tool downloads by SHA-256, and retains the qualification report. Both package publishers require a passing result. This is a loopback qualification with test credentials. Separate-host deployments have their own qualification procedure.

**Installed Transport Qualification** (`verify_install.py`) checks an SDK wheel and native executable together. Use a local wheel built from the reviewed source, the compiled native transport, Python 3.15 with hybrid TLS controls, and a stock OpenSSL executable that supports ML-DSA. Build the wheel and executable from the same checkout, then install the wheel in an isolated environment with pytest and the evidence-signing dependency.

```sh
uv run --python 3.15 --isolated --no-project \
  --with "$wheel" --with pytest --with 'cryptography>=51.0' \
  python -I NEXUS/transport/qualification/verify_install.py \
  --wheel "$wheel" --transport "$transport" --openssl "$openssl"
```

Set the three variables to the local artifact paths. The runner checks installed SDK bytes against the wheel and runs the protected-route, wire, and signature suites with test credentials. Its final `NEXUS_PQ_INSTALL_QUALIFICATION` record reports the artifact hashes, runtime, and test counts. A missing prerequisite, skipped required case, or failed test leaves the gate on hold. Run the [performance benchmark](#reproduce-the-measurement) separately when measuring throughput.

This gate covers the artifacts, platform, and loopback path exercised in that run. Use the [separate-host procedure](#qualify-revocation-on-separate-hosts) for evidence across independent network boundaries.

The [Windows installed-build record](transport/qualification/windows-install-2026-12-03.json) identifies the tested source revision, wheel, executable, and OpenSSL build. The isolated install passed all 87 required cases.

### Check SDK runtime compatibility

**Native Runtime Compatibility** (`verify_install.py --mode native-runtime`) exercises a named route with the installed SDK and native transport on the selected Python version. Use it for agent applications on older Python runtimes. On each runtime, the SDK starts the sender and runs the receiver handler. The native executable handles TLS. The check verifies route readiness, actual delivery, duplicate refusal, and revocation against a destination ledger.

```sh
uv run --python 3.10 --isolated --no-project \
  --with "$wheel" --with pytest \
  python -I NEXUS/transport/qualification/verify_install.py --mode native-runtime \
  --wheel "$wheel" --transport "$transport" --openssl "$openssl"
```

The qualification record identifies this scope as `native-runtime`. Keep the default `independent-wire` gate on Python 3.15 for independent TLS peer and signature evidence. Both modes use local test credentials and an exact SDK wheel.

The [Windows runtime matrix](transport/qualification/windows-runtime-matrix-2026-12-03.json) records a passing protected-route check for each Python release from 3.10 through 3.14 and 88 passing independent-wire checks on Python 3.15. The matrix covers isolated installations on one Windows host.

### Prepare the certificate chain

**Certificate Chain Check** (`presented_workload_uri`) applies to the local and peer certificates in both transport roles. Configure the workload leaf first in the certificate PEM file, followed by the ML-DSA-65 intermediates it needs. Use one workload URI in the leaf. A receiver certificate also needs a DNS name or IP address that matches the enrolled endpoint. [TLS 1.3 certificates](https://www.rfc-editor.org/rfc/rfc8446.html#section-4.4.2) · [ML-DSA X.509 identifiers](https://www.rfc-editor.org/rfc/rfc9881.html#section-2)

Every transmitted certificate must use ML-DSA-65 for its public key and issuer signature. Keep classical certificates out of the transmitted chain, including unused extras that a path builder could otherwise skip. Configure the approved issuer anchors separately in the route's trust bundle. The transport also verifies the certificate path to that bundle, the enrolled peer identity, and any required leaf pins before delivering traffic.

A mixed or invalid local chain returns `invalid_configuration` before the sender connects or the receiver listens. A mixed peer chain fails during TLS. If a partner uses a different certificate profile, hold that route until both sides can establish the pinned profile.

### Publish Live Sender Enrollment

**Live Sender Enrollment** uses `init-sender`, `publish-sender`, and `PostQuantumAgentChannel(sender_config=...)`. Create a sender configuration such as `/srv/nexus/sender.json`.

```json
{
  "profile": "nexus-a2a-pq/1",
  "local_did": "did:nexus:sender",
  "local_uri": "spiffe://local.example/agents/sender",
  "certificate_chain": "/srv/nexus/tls/sender-chain.pem",
  "private_key": "/srv/nexus/tls/sender-key.pem",
  "state_db": "/srv/nexus/sender.sqlite3"
}
```

1. Run `nexus-pq-transport init-sender /srv/nexus/sender.json` once on persistent local storage. Use a separate database from the receiver-owned replay store.
2. Create a snapshot from the operator's recipient list. The example below publishes the initial route in a file with a two-minute lease.
3. Run `nexus-pq-transport publish-sender /srv/nexus/sender.json /srv/nexus/sender-enrollment.json`. Check the JSON acknowledgement for the sender identity, `status: sender_enrollment_applied`, the target `revision`, and `acknowledged_at_unix`. Renew the lease with a higher revision before it expires.

```python
import json
import time
from pathlib import Path

snapshot = {
    "revision": 1,
    "valid_until_unix": int(time.time()) + 120,
    "peers": [{
        "name": "receiver",
        "agent_did": "did:nexus:receiver",
        "workload_uri": "spiffe://peer.example/agents/receiver",
        "endpoint": "https://peer.example/message:send",
        "trust_bundle": "/srv/nexus/tls/peer-roots.pem",
    }],
}
Path("/srv/nexus/sender-enrollment.json").write_text(json.dumps(snapshot), encoding="utf-8")
```

Remove a route by publishing a higher revision without it. Publish an empty `peers` list to stop all sends from this store. A committed update preserves unchanged routes and breaks earlier connections for a removed or changed route. Re-enrolling the same route requires a new exchange. The native sender checks committed enrollment before dialing, before writing application data, and before releasing a reply to the SDK. The local SQLite transaction orders each guarded I/O operation with publication. Bytes handed off before the cutoff can still arrive. [SQLite rollback-journal locking](https://www.sqlite.org/lockingv3.html)

| SDK code | Operator or caller action |
| --- | --- |
| `sender_enrollment_unavailable` | Check the sender database, its lease, and the outcome of the last publication. |
| `recipient_enrollment_changed` | Check that the named route still maps to the intended peer. |
| `sender_enrollment_interrupted` | The sender may already have transmitted application data. Check the original operation before retrying. |

The store holds approved peer identities, endpoints, issuer bundles, revisions, and fingerprints. It accepts up to 1,024 routes with leases of at most five minutes and uses the local UTC clock. A rejected publication leaves the last committed enrollment in effect until it expires. Confirm the cutoff separately at every sender that can reach the peer. The SDK and native child use the launching account's permissions. Enforcing revocation against an untrusted caller requires a separately privileged transport that controls its own credentials, configuration, and publication.

The static `WorkloadCredentials` and `EnrolledAgentPeer` setup remains available for compatibility tests. Its routes are fixed by its local caller. Use `sender_config` for live revocation.

### Check a protected route before sending

**Protected Route Check** (`PostQuantumAgentChannel.check_route()`) verifies the protected path to an enrolled receiver without sending a task. It uses the existing read-only admission query with a fresh random ID and the expected sender and recipient DIDs. Success includes that ID, the receiver's enrollment revision, and locally observed TLS parameters. The receiver checks current membership and reads its admission store. The check reserves no admission record and starts no handler.

```python
result = await channel.check_route(
    "receiver",
    sender_did="did:nexus:sender",
    recipient_did="did:nexus:receiver",
)
```

From the reviewed checkout, operators can run the same check through the transport probe. This example uses POSIX shell syntax and live sender enrollment.

```sh
python NEXUS/transport/qualification/transport_probe.py check \
  --transport /srv/nexus/bin/nexus-pq-transport \
  --sender-config /srv/nexus/sender.json --peer receiver \
  --sender-did did:nexus:sender --recipient-did did:nexus:receiver
```

The command reports `route_check_passed` or `route_check_refused` with a reason code. A peer that lacks the admission-query extension returns `admission_recovery_unsupported`. This path sends only the query and performs no fallback. A successful check covers the route at the time of the observation. Each subsequent send applies the same transport and enrollment checks, and the destination still decides whether to admit the task.

### Send to several enrolled agents

**Protected Multi-Agent Delivery** is exposed as `PostQuantumAgentChannel.send_tasks()` and `NEXUSAIBridge.send_protected_tasks()`. Pass one CAEL envelope per route. Each envelope needs its own message ID and a recipient DID that matches the named enrollment. Each peer receives only its addressed payload.

```python
from uuid import uuid4

from nexus_sdk.bridges import NEXUSAIBridge

async def send_to_workers(channel, sender_did):
    deliveries = {
        name: {
            "sender": {"agent_did": sender_did},
            "recipient": {"agent_did": recipient_did},
            "message_id": str(uuid4()),
            "content": {"goal": goal},
        }
        for name, recipient_did, goal in (
            ("inventory", "did:nexus:inventory", "Check stock for item 427."),
            ("shipping", "did:nexus:shipping", "Estimate transit time for item 427."),
        )
    }
    return await NEXUSAIBridge().send_protected_tasks(deliveries, channel)
```

The returned dictionary is keyed by route and preserves the input order. Each result reports the request message ID, intended recipient DID when known, and a stable status. For live enrollment, the native sender verifies the intended DID against current enrollment before dialing. The SDK correlates each HTTP response to its own request. A message reply or task ID comes from the peer and is local to that peer's application.

| Result | Meaning |
| --- | --- |
| `reply_received` | The enrolled peer returned an A2A message or task with an ID. Read `response` for application status. |
| `not_sent` | A local check, queue deadline, or connection failure stopped the send. `code` explains the reason. |
| `peer_refused` | The authenticated receiver reported an admission refusal. |
| `outcome_unknown` | The exchange may have reached a handler. Use [delivery recovery](#recover-an-uncertain-delivery) before retrying. This includes a transport timeout and an already-admitted message ID. |

A batch supports up to 32 recipients and defaults to four simultaneous exchanges. Set `concurrency` from 1 to 16 per batch. `queue_timeout` defaults to 15 seconds and limits how long a request can wait to start. Each started exchange uses the channel timeout. The SDK makes one attempt per route and keeps successful results when another route fails.

For a nested handoff, use the receiving agent's own credentials and an explicitly enrolled child route. Set the new envelope's `parent_message_id` to the inbound request ID. Copy `thread_id` and `task_id` where the application needs lineage. These fields record the sender's stated context. Check any delegated authority where the action executes.

The sender uses A2A's request-side `ROLE_USER`, including when the sender is an agent. The receiver authenticates the workload certificate and enrolled DID and also accepts the earlier experimental request role. [A2A message roles](https://a2a-protocol.org/latest/specification/#415-role) · [A2A SendMessage](https://a2a-protocol.org/latest/specification/#1041-sendmessage)

The loopback wire suite runs from the SDK to the compiled transport and a separate OpenSSL server. Set `NEXUS_PQ_TEST_TRANSPORT` to the compiled binary and `NEXUS_PQ_TEST_OPENSSL` to the OpenSSL executable used to generate synthetic credentials. Run `python -m pytest NEXUS/sdk/python/tests/test_pq_channel_loopback.py` with Python 3.15 and OpenSSL with ML-DSA and hybrid TLS support. The receiver checks the actual HTTP request, hybrid group, and verified client certificate. An expired server credential, TLS 1.2, classical-only negotiation, wrong workload URI, and missing client authentication deliver zero request bytes to the application. An expired client credential produces zero calls at the native receiver. A redirect from the enrolled endpoint returns `response_rejected`, and the redirect target receives no connection.

## Capture transport evidence

**Protected Transport Evidence** (`ProtectedTransportEvidence`) records one endpoint's observation of a verified TLS session. It reports the TLS version, negotiated key exchange group and cipher suite, ALPN, full handshake, and the peer leaf certificate's public-key algorithm. The leaf algorithm field identifies the certificate key. The inventory has no field for the TLS CertificateVerify signature scheme or exact trust-chain path.

```python
exchange = await channel.send_task_with_evidence(envelope, "supplier")
response = exchange.response
cbom = exchange.transport_evidence.to_cyclonedx()
```

For fan-out and fan-in, call `channel.send_tasks(deliveries, collect_evidence=True)`. Each successful result has its own `transport_evidence`. At a nested handoff, collect the observation for each new outbound exchange using the receiving agent's own enrollment. For an inbound observation, set `handler.include_transport_evidence` to `true` in the [receiver configuration](#host-a-protected-receiver-from-source). Read `ReceivedProtectedMessage.transport_evidence` in the handler and use the same export method. The receiver supplies the observation through its local handler interface. A2A messages never supply it. Collection defaults to off.

The export is an unsigned CycloneDX 1.6 cryptographic bill of materials (CBOM). NEXUS leaves persistence and sharing to the operator. The export contains algorithm names and connection properties and omits agent identifiers, endpoint addresses, task content, certificates, and keys. Store the CBOM alongside the deployment inventory and record its association with the route, provider build and observation time in your own access-controlled records. [CycloneDX 1.6 JSON Reference](https://cyclonedx.org/docs/1.6/json/)

Use a native transport build that supports evidence with the matching SDK. If evidence is missing or malformed after a request starts, the SDK reports `transport_protocol_error`. The receiver may already have admitted the request. Use the original message ID for [delivery recovery](#recover-an-uncertain-delivery). Inspect the A2A response for task status and the execution gateway for authority or settlement evidence.

### Link transport evidence to an AgBOM

**Cryptographic Inventory Link** (`CryptoInventoryReference`) records the retained CBOM's locator and SHA-384 digest in the selected AgBOM component. The CycloneDX export represents it as an external reference of type `bom`.

```python
from nexus_sdk.agbom import CryptoInventoryReference

artifact = exchange.transport_evidence.to_cyclonedx_bytes()
artifact_path.write_bytes(artifact)
reference = CryptoInventoryReference.from_artifact(artifact_uri, artifact)
inventory.link_crypto_inventory(runtime_component.bom_ref, reference)
```

Use a credential-free HTTPS artifact URL or a lowercase UUID URN. For a private UUID URN, maintain the lookup in your own inventory. The SDK records the locator locally. The operator chooses how to store and share the file. Verify retrieved bytes with `reference.matches(stored_bytes)`. Preserve the exact bytes, including JSON whitespace.

Use a distinct stable locator for each route or evidence source tracked on a component. Repeating the same link returns the current version. Updating a locator replaces its active digest and keeps the earlier value in the manager's in-memory history. Save each relevant AgBOM export with its CBOM files for durable records. Use `inventory.unlink_crypto_inventory(runtime_component.bom_ref, artifact_uri)` to retire a locator from the active inventory. The hash binds the bytes to a recorded version. Source assurance and long-lived signatures require separate verification.

### Sign retained transport inventory

**Signed Transport Inventory** (`SignedTransportInventory`) pairs the exact CBOM bytes with a detached JWS carrying an ML-DSA-65 signature and an Ed25519 signature. Install the extra with `python -m pip install './NEXUS[pq-evidence]'` from the reviewed checkout. Supply two evidence-signing keys under the observer's control. Keep the evidence-signing keys separate from the workload TLS keys. [JWS detached content](https://www.rfc-editor.org/rfc/rfc7515.html#appendix-F) · [ML-DSA for JOSE](https://www.rfc-editor.org/rfc/rfc9964.html#section-5) · [Ed25519 for JOSE](https://www.rfc-editor.org/rfc/rfc9864.html#section-2.2)

```python
from nexus_sdk.pq_evidence import sign_transport_inventory, verify_transport_inventory

retained = sign_transport_inventory(
    exchange.transport_evidence,
    scope=archive_record_id,
    mldsa65=pq_signer,
    ed25519=classical_signer,
)
artifact_path.write_bytes(retained.artifact)
signature_path.write_bytes(retained.jws)

verify_transport_inventory(
    artifact_path.read_bytes(),
    signature_path.read_bytes(),
    expected_scope=expected_record_id,
    mldsa65=trusted_pq_public_key,
    ed25519=trusted_classical_public_key,
)
```

Choose an opaque archive record ID and store its route and observer association in the operator's inventory. At verification, obtain the expected ID and both public keys through trusted configuration. The protected JWS headers bind both signatures to the same key pair and archive scope. Each signature is required. A verifier with a replacement pair rejects artifacts signed under the retired pair. Verification returns on success and raises `TransportEvidenceError` if the proof cannot establish both signatures.

Keep detached proofs, original CBOM bytes, and the authorized key history together. Review historical authorization and revocation against a separately trusted record of time. Verification confirms that the pinned keys signed those exact bytes. The endpoint observation, execution authority, and payment settlement each require their own evidence.

## Host a protected receiver from source

The **Post-Quantum Receiver** serves A2A 1.0 `POST /message:send` over the same profile as the client. Start with loopback for evaluation. Provide absolute paths suited to the host and keep enrollment, issuer bundles, receiver state, and the handler executable under operator control.

```json
{
  "profile": "nexus-a2a-pq/1",
  "listen": "127.0.0.1:7443",
  "local_did": "did:nexus:receiver",
  "local_uri": "spiffe://peer.example/agents/receiver",
  "certificate_chain": "/srv/nexus/tls/receiver-chain.pem",
  "private_key": "/srv/nexus/tls/receiver-key.pem",
  "enrollment_file": "/srv/nexus/enrollment.json",
  "state_db": "/srv/nexus/receiver.sqlite3",
  "handler": {
    "executable": "/srv/nexus/venv/bin/python",
    "args": ["/srv/nexus/handle_message.py"]
  }
}
```

1. Set `state_db` to a new file in a receiver-controlled directory on persistent local storage. Run `nexus-pq-transport init-state /absolute/path/receiver.json` once. The command refuses to replace an existing file.
2. Publish the initial enrollment snapshot. Move any inline `peers` from an earlier experimental receiver configuration into this file. Write each update to a staging file in the same directory and atomically replace the active file.
3. Run `nexus-pq-transport serve /absolute/path/receiver.json`. Check stdout for the JSON `listening` record with the bound address. A missing, incompatible, or differently bound database prevents startup.

This example publishes revision 1 with a two-minute lease.

```python
import json
import time
from pathlib import Path

path = Path("/srv/nexus/enrollment.json")
snapshot = {
    "revision": 1,
    "valid_until_unix": int(time.time()) + 120,
    "peers": [{
        "agent_did": "did:nexus:sender",
        "workload_uri": "spiffe://local.example/agents/sender",
        "trust_bundle": "/srv/nexus/tls/sender-domain-roots.pem",
    }],
}
staged = path.with_suffix(".staging")
staged.write_text(json.dumps(snapshot), encoding="utf-8")
staged.replace(path)
```

The receiver selects the permitted issuer bundle for the presented workload and verifies the certificate chain before HTTP dispatch. It then checks that the message sender DID matches the authenticated enrollment and that the recipient DID matches the local receiver. It supplies those verified identities to the configured child over its standard input. A Python handler can use this adapter.

```python
from nexus_sdk.pq_channel import ReceivedProtectedMessage, run_protected_handler

def handle(message: ReceivedProtectedMessage) -> dict:
    return {"message": {
        "messageId": f"{message.message_id}-reply",
        "role": "ROLE_AGENT",
        "parts": [{"text": "Received"}],
    }}

run_protected_handler(handle)
```

Treat the A2A body as peer-supplied content. Check authority, action limits, and business-operation idempotency at the application or execution gateway. Reserve the child's stdout for its JSON result. The sender and receiver cap wire message bodies at 1 MiB. The receiver launches one child per admitted request and enforces a 10-second handler deadline and a 20-second connection deadline. `ReceivedProtectedMessage.enrollment_revision` identifies the local enrollment used to dispatch the request.

### Limit pending TLS handshakes

**Handshake Capacity Limits** bound the TCP connections waiting for TLS authentication. The receiver applies these settings before it has a verified sender DID.

| Receiver setting | Default and range |
| --- | --- |
| `handshake_ip_limit` | 8 pending handshakes per source IP. Accepts 1 through 16. |
| `handshake_timeout_ms` | 5,000 ms within the 20-second connection deadline. Accepts 250 through 10,000 ms. |

The receiver counts the socket's source IP and groups IPv4-mapped addresses with their IPv4 equivalents. Connections above the limit or beyond the deadline close before application admission. Completing TLS releases the pending slot. The authenticated sender's connection limit then applies. The startup `listening` record reports both handshake settings. The receiver still caps all connections at 16 per process.

Clients behind the same NAT or TCP proxy share the IP limit. Set the cap and deadline with the expected fan-in and network latency in mind. Use ingress controls for aggregate floods across multiple source addresses or receiver instances. The loopback test holds one pending connection, observes a refusal from the same source IP, and confirms an enrolled peer on another source IP still reaches its handler. After the pending connection expires, its source can complete an exchange again.

One optimized Windows loopback run used two sender DIDs sharing one source IP. It delivered 32 of 32 attempts at eight concurrent requests. At 16 concurrent requests it delivered 13 of 32, with 16 handshake refusals and three per-sender concurrency refusals. Use the [measured cases](transport/benchmarks/windows-handshake-limits-2026-12-03.json) to reproduce this local check. Measure your deployment paths before selecting limits.

### Limit capacity per sender

**Sender Capacity Limits** apply to the authenticated logical sender DID. Enrolled workloads that speak for the same DID share the limits, including across certificate rotation or reenrollment.

| Setting | Default and scope |
| --- | --- |
| `sender_connection_limit` | Four active connections per authenticated sender in a receiver process. Accepts 1 to 16. The process caps all connections, including TLS handshakes, at 16. |
| `sender_replay_capacity` | Half the receiver store's record capacity, rounded up. Accepts 1 through `replay_capacity`. New admissions and fences both count. |
| `replay_capacity` | 100,000 total records in the receiver store. Accepts 1 to 1,000,000 and includes records from earlier schemas. |

The startup `listening` record prints the effective limits. With `sender_concurrency_exhausted`, wait for an exchange to close. With `sender_replay_capacity_exhausted`, an operator must check the retained-record budget before admitting new IDs. An ordinary admission check consumes a connection and leaves the stored record count unchanged. Repeat queries and duplicate IDs stay available when a sender reaches its stored-record limit.

The receiver increments the sender and store counts in the same SQLite transaction that reserves the ID. Processes sharing a store share the persistent counts and should use the same replay settings. The per-DID connection limit applies per process after TLS authentication. The [handshake limit](#limit-pending-tls-handshakes) covers pending connections before authentication. [SQLite UPSERT](https://www.sqlite.org/lang_upsert.html) · [Tokio semaphore](https://docs.rs/tokio/latest/tokio/sync/struct.Semaphore.html)

### Keep admission state across restarts

The receiver commits a replay record before starting the handler. Use an opaque, unique A2A `messageId` such as a random UUID for each new request and preserve it on retry. The record is scoped to the receiver database, authenticated sender DID, and message ID. It survives certificate rotation and receiver restarts. The database stores receiver identity, enrollment revision and fingerprint, and SHA-384 digests of admission keys and sender counters. Keep the database and its SQLite journal private. Request bodies, replies, and raw message IDs stay out of the database.

| SDK code | Operator or caller action |
| --- | --- |
| `message_already_admitted` | The receiver previously reserved this ID. Check the original task or operation status before proceeding. A lost reply or handler failure can leave the outcome unknown. |
| `message_fenced` | The authenticated sender closed this ID to future admission before the receiver reserved it. |
| `handler_failed`, `handler_timeout` | Admission was recorded before the handler failed or timed out. Check the original task or operation status. |
| `receiver_state_unavailable` | Check database access, local storage, and receiver configuration. |
| `replay_capacity_exhausted` | The shared store is full. Contact the receiver operator. Existing IDs still return the duplicate result. |

Records remain in the store while message lifetimes are unbounded. Plan capacity for that retention. Restoring an older database restores older state and can permit previously refused work. Reconcile the current enrollment revision and in-flight requests before bringing a recovered receiver back online. Route one logical receiver through a single local state store. Independent state files on different hosts require a separate shared admission design. The store uses SQLite immediate write transactions and the `EXTRA` synchronization setting in rollback-journal mode. [SQLite transactions](https://www.sqlite.org/lang_transaction.html) · [SQLite synchronization](https://www.sqlite.org/pragma.html#pragma_synchronous)

### Rehearse a protected receiver handoff

**Protected Receiver Handoff** uses the existing admission store, current enrollment and an operator-controlled standby. The local qualification exercises recovery from an offline SQLite snapshot after the primary receivers stop. It checks that the standby refuses older enrollment, rejects an already admitted message, and accepts a fresh one.

1. Stop routing new work to the primary. Fence its listeners and handler dispatch so only the standby can accept new work after promotion. Mark unresolved application effects as unknown and reconcile them with the executor.
2. Take a consistent SQLite backup after draining or stopping the primary. Transfer it through an operator-approved path and record its digest and the latest acknowledged enrollment fingerprint. Verify the backup integrity and revision before opening the standby. If the current state is missing or the primary cannot be fenced, hold protected writes.
3. Start the standby with the approved receiver identity, current enrollment, and recovered store. Update only the affected named routes through the operator-controlled sender enrollment. Run the read-only route check before releasing traffic.
4. In a synthetic rehearsal, confirm old IDs do not dispatch again and fresh IDs reach the new destination. Retain the primary cutoff, backup digest, standby enrollment acknowledgement and sink observations. Repeat on independent hosts before claiming failover across hosts.

The procedure requires the most recent trusted admission state and a single active owner. A disconnected replica with its own admission database cannot establish what the original receiver admitted. [SQLite backup API](https://www.sqlite.org/backup.html)

### Recover an uncertain delivery

**Protected Delivery Recovery** gives the original authenticated sender two operations. Pass the original envelope or its sender DID, recipient DID, and message ID. The SDK sends only those identifiers and the profile. Recovery uses the same protected route and current enrollment as a send.

| Operation | What the receiver does |
| --- | --- |
| `check_admission(envelope, peer_name)` | Reads the sender's admission record. A `not_recorded` result is a point-in-time observation. An earlier send can still arrive. |
| `fence_admission(envelope, peer_name)` | Closes the original ID to future admission if no send reserved it. The same transaction that decides admission decides which operation wins. |

| Result | What the caller can conclude |
| --- | --- |
| `admitted` | The receiver reserved the ID. The handler could have started, failed, or completed. Check the application's task or business record before starting another operation. |
| `fenced` | The receiver closed the original ID before admission. A late original send to the same receiver store receives `message_fenced`. |
| `not_recorded` | A read found no record. Keep the original outcome unresolved until you obtain a fence or confirm the outcome through the application. |

Call `fence_admission` when you intend to discard the original transport attempt if it has yet to be admitted. After an authenticated `fenced` response, a caller can make one replacement attempt with a new message ID if the original and replacement use the same continuous receiver state and the action still has authority. Keep the same business operation ID for the application's idempotency checks. An unavailable or unsupported recovery route leaves the result unknown. The SDK gives the caller the decision and performs one exchange per call.

The reference routes use JSON POSTs at `/nexus/message-admission:check` and `/nexus/message-admission:fence`, derived from the enrolled `/message:send` endpoint. They return the profile, message ID, sender and recipient DIDs, admission result, and enrollment revision. A2A `GetTask` uses a task ID and retrieves application task state separately. [A2A HTTP operations](https://a2a-protocol.org/latest/specification/#113-url-patterns-and-http-methods)

Fences and admissions share the receiver's capacity and survive a restart. Stop older receiver processes before upgrading the experimental store to schema 3. The new receiver preserves schema 1 admissions and schema 2 decisions on startup. Earlier records already count toward the store limit. Sender-level counting begins with new records because old records contain only a combined sender and message digest. Handle a store restore or a move to an independent store through application reconciliation before retrying an uncertain operation.

### Verify a local revocation cutoff

Remove the peer in a higher revision and publish it with a lease of at most five minutes. Advance the revision for lease renewal and any change to issuer bundles or peers. Stage changed issuer bundles at new paths before publishing the revision that references them. The receiver checks the snapshot at handshake, application dispatch, and reply release. It also refreshes it on a one-second timer while idle. An empty peer list removes all access. Missing, expired, malformed, and rolled-back snapshots cause refusal. Rewriting the contents of an applied revision also causes refusal.

Capture the receiver's stderr in its process log. Look for `enrollment_applied` with the target `revision`, `applied_at_unix`, and `valid_until_unix`. A removed peer's open connection loses dispatch and reply access. Re-enrolling it requires a fresh handshake. The SDK surfaces `enrollment_changed` or `enrollment_unavailable` when the authenticated receiver reports either condition. A denial during handshake surfaces as `handshake_rejected`.

The acknowledgement follows persistence of the revision and its snapshot fingerprint, which includes the effective issuer roots. On restart, an older revision or different content under the same revision prevents startup. Publish a higher revision for lease renewals or issuer changes. Requests already passed to a handler may still have effects, so the execution gateway must check current authority separately.

### Track a fleet revocation cutoff

**Enrollment Cutoff Evidence** binds each sender or receiver acknowledgement to the applied publication. Use the existing `sender_enrollment_applied` or `enrollment_applied` status, the profile, the revision, and both SHA-384 fields.

| Field | Check |
| --- | --- |
| `publication_sha384` | Match the digest of the exact file approved for this instance. For example, use `Get-FileHash -Algorithm SHA384` on Windows, or `openssl dgst -sha384`. Compare hex values without regard to case. |
| `enrollment_sha384` | Preserve the committed fingerprint with the audit record. It binds the publication to the effective issuer trust material used by that local store. |
| `applied_at_unix`, `valid_until_unix` | Check when the revision applied and when the lease expires. Use synchronized clocks and obtain current evidence before relying on an earlier acknowledgement. |

Collect acknowledgements through an operator-controlled channel. Label each record with its sender or receiver instance. Different instances can have different revision numbers. Check your inventory against the collected records and treat missing, stale, or mismatched records as an incomplete cutoff. If an affected instance has yet to apply the update, isolate its affected route or keep the affected operation on hold. Confirm at the destination that a retired credential cannot reach the handler and current peers can still deliver.

The staggered cutoff test runs two receiver processes with separate stores and issuer roots on one host. The second receiver still accepts the old credential after the first has acknowledged its update. After each receiver applies its own update, it denies an open request and a reconnect with the old credential, then accepts the replacement and a healthy peer. The test checks acknowledgements against the actual publication files and durable stores, and checks which requests reached the handlers. Distributed publication, host isolation, and deployment-scale timing require their own evidence.

### Qualify revocation on separate hosts

**Transport Qualification Probe** (`transport_probe.py`) exercises the native sender and receiver with a fixed test message. It can also hold a request body on an independently authenticated OpenSSL connection so you can publish retirement after TLS starts and before application admission. Use isolated hosts, synthetic workload credentials, synchronized clocks, and a private test network. Record the source revision, executable hash, runtime, network path, and cutoff owner for each host.

Set up [live sender enrollment](#publish-live-sender-enrollment) for the old credential, its replacement, and a healthy peer. On each [test receiver](#host-a-protected-receiver-from-source), set `require_leaf_pins` to `true`, enroll the old and healthy client leaves, and start a fresh state store with a private directory for the qualification ledger. Configure the receiver's handler like this, using the installed SDK's Python interpreter and absolute paths.

```json
{
  "executable": "/srv/nexus/venv/bin/python",
  "args": [
    "/srv/nexus/source/NEXUS/transport/qualification/transport_probe.py",
    "receive", "--ledger", "/srv/nexus/qualification/ledger"
  ],
  "include_transport_evidence": true
}
```

Generate a fresh UUIDv4 for each probe and keep its ID with the expected outcome. The native send command uses only the named route from the sender's local store. This example uses POSIX shell syntax.

```sh
probe=./NEXUS/transport/qualification/transport_probe.py
id=$(python -c 'import uuid; print(uuid.uuid4())')
python "$probe" send \
  --transport /srv/nexus/bin/nexus-pq-transport \
  --sender-config /srv/nexus/qualification/old-sender.json \
  --sender-did did:nexus:lab-client --peer receiver-a \
  --recipient-did did:nexus:receiver-a --message-id "$id"
```

Use Python 3.15 with OpenSSL support for hybrid TLS and ML-DSA for the held request. Verify the receiver certificate fingerprint against your enrollment records before using the probe. Use an endpoint whose DNS name or IP appears in the receiver certificate.

```sh
id=$(python -c 'import uuid; print(uuid.uuid4())')
python "$probe" hold \
  --endpoint https://receiver-a.lab.example:7443/message:send \
  --peer-roots /srv/nexus/qualification/receiver-a-roots.pem \
  --peer-uri spiffe://receiver-a.lab.example/agent/receiver \
  --peer-leaf-sha384 "$receiver_a_leaf_sha384" \
  --certificate /srv/nexus/qualification/old-client-chain.pem \
  --key /srv/nexus/qualification/old-client-key.pem \
  --sender-did did:nexus:lab-client --recipient-did did:nexus:receiver-a \
  --message-id "$id"
```

1. Send with the old credential to both receivers. Require a `sender_reply` and exactly one matching `receiver_dispatch` at each intended receiver.
2. Hold a request at receiver A. On `request_held`, atomically publish the replacement leaf at A while leaving the healthy peer enrolled. Check A's acknowledgement against the intended publication, then type `release` and press Enter in the probe terminal. Complete publication and release within the receiver's 20-second connection deadline.
3. Require `held_request_refused` with `enrollment_changed` and zero handler records for that UUID. Reconnect with the old credential using a new UUID. Require a sender refusal and zero handler records for that attempt. Send with the replacement and healthy credentials and require one handler record each under A's new revision.
4. Verify the old credential still reaches receiver B while B is on its earlier revision. Repeat the held request and reconnect checks at B. Send with the replacement and healthy credentials to confirm B's update.

Compare each UUID across the sender terminal output and the destination's ledger. An incomplete probe, timeout, missing publication acknowledgement, missing ledger, or a positive control that fails leaves the test inconclusive. Preserve observed acknowledgements, terminal records, and ledger records together. The records contain workload DIDs and timing. Keep them in the test operator's evidence store. The repository test exercises these commands on one host. Record the actual hosts and network boundary before claiming separate-host qualification.

### Verify Multi-Agent Delivery Evidence

**Multi-Agent Delivery Qualification** (`review_delivery.py`, report `nexus-pq-delivery-review/1`) compares the operator's predeclared test cases with separately collected sender and receiver records. It runs offline. Use the existing [Transport Qualification Probe](#qualify-revocation-on-separate-hosts) with synthetic agents.

1. Create a UTF-8 JSON plan of the form `{"format":"nexus-pq-delivery-plan/1","cases":[...]}`. Give each case a fresh `message_id` (canonical UUIDv4), `sender_did`, `recipient_did`, `sender_host`, `receiver_host`, `enrollment_revision`, and `expect`. Use `reply`, `handshake_rejected`, `enrollment_mismatch`, `enrollment_changed`, or `message_fenced` as the expectation. Exercise one-to-one, fan-out, fan-in and swarm-to-swarm as separate runs with an explicit edge for every attempted exchange.
2. Collect terminal probe JSON records on each sender. Collect receiver dispatch records directly from each designated ledger. Create `{"format":"nexus-pq-delivery-observations/1","sources":[...]}`. Each source has `host`, `role` (`sender` or `receiver`), `complete` (Boolean), and `records` (array). Include an empty receiver record array for a complete ledger with zero dispatches. Mark partial or unavailable captures `complete: false`. Preserve raw source artifacts and attested routing state with the plan.
3. Run the comparator with the NEXUS SDK installed from the same reviewed checkout. Each input is limited to 64 KiB and each plan to 64 cases.

```sh
python NEXUS/transport/qualification/review_delivery.py \
  --plan planned-routes.json --observations endpoint-observations.json
```

| Report | Exit | Evidence |
| --- | --- | --- |
| `passed` | 0 | Every reply matches exactly one planned dispatch at the expected recipient and revision, with the same reply ID and matching protected TLS observations. Each expected refusal has the exact refusal, zero dispatches, and a passing positive control at the same receiver and revision. |
| `failed` | 1 | The collected records show a discrepancy, such as duplicate dispatch, wrong source, wrong reply binding, or dispatch on an expected refusal. |
| `inconclusive` | 2 | The reviewer lacks some evidence or the input is unusable. A timeout or a generic reply error cannot prove refusal. |

Record per-host runtime, wheel and executable digests, enrolled peer identity, and test network placement independently. The report binds the exact plan and observations by SHA-256. `declared_cross_host_cases` counts different labels in the supplied plan. Source authentication, physical separation, and deployment operation require separately retained evidence. Keep records in private custody and use synthetic payloads. Admission and application effects have separate meanings. [Protected Delivery Recovery](#recover-an-uncertain-delivery)

### Rotate an enrolled workload certificate

**Workload Certificate Rotation** uses the `leaf_sha384` list in sender and receiver enrollment entries. Each value is the 96-character SHA-384 fingerprint of the exact DER leaf certificate. The chain must still validate under the enrolled roots and match the expected workload URI. The sending transport checks the server's enrollment during TLS authentication before it presents its client certificate.

Set `"require_leaf_pins": true` in the local sender or receiver configuration when every route must name its approved certificates. A pin list accepts one to eight distinct values. The publishing path rejects malformed, empty, and null lists. Use the command below on a trusted copy of the peer's certificate. Keep the hexadecimal digits from the fingerprint output and remove the colons.

```sh
openssl x509 -in peer-leaf.pem -noout -fingerprint -sha384
```

1. Issue a fresh key and certificate for the enrolled workload URI. Verify both fingerprints with the enrollment owner.
2. Publish a higher revision listing both fingerprints. Confirm that each sender and receiver responsible for the peer has applied it.
3. Switch the workload to the new certificate and confirm a fresh protected exchange.
4. Publish a higher revision containing only the new fingerprint. Check the acknowledgements and a fresh exchange. A connection held under the earlier revision needs a new handshake when its enrollment changed.

During an emergency, publish only the replacement fingerprint or withdraw the route. The cutoff applies where that revision is enforced. Issuer-wide revocation and approvals or receipts signed with the retired key have their own lifecycle. [RFC 5280](https://www.rfc-editor.org/rfc/rfc5280.html)

The sender migrates its existing route store from schema 1 to 2 on first use. Stop older sender processes before upgrading. With `require_leaf_pins` enabled, previously unpinned routes stay on hold until the operator publishes their fingerprints.

### Roll over an issuer root

**Issuer Root Rollover** uses the `trust_bundle` field in sender and receiver enrollments. Keep each bundle scoped to the workloads its owners explicitly authorize. Keep leaf pinning enabled through the transition.

1. Issue replacement ML-DSA-65 workload certificates for the same enrolled identities. Approve the replacement root and leaf fingerprints through the operator's trusted channel.
2. For a planned rollover, stage a bundle containing both roots at a new path. Publish a higher revision with the overlap bundle and both leaf pins for each affected route. Match acknowledgements against the publications before changing credentials.
3. Switch to the replacement certificates and verify a fresh protected exchange. The native receiver loads its own certificate at startup, so restart it with its existing admission store and the new credential. Plan the receiver restart in the change window.
4. Stage a bundle containing the replacement root and publish it with only the current leaf pin. Verify the cutoffs at every affected sender and receiver. Check an old-credential reconnect and a replacement-credential exchange at the destination.

For suspected issuer compromise, withdraw the issuer and hold affected work until replacement routes are ready. See [fleet revocation checks](#track-a-fleet-revocation-cutoff) for incomplete rollouts and [delivery recovery](#recover-an-uncertain-delivery) for work sent before the cutoff.

## Design decision

**Human name:** Post-Quantum Agent Channel. **Technical profile:** `nexus-a2a-pq/1` (experimental source). Use a maintained TLS implementation with TLS 1.3 and only the RFC 10024 `X25519MLKEM768` group. Require mutual workload authentication with ML-DSA-65 and a post-quantum trust chain. Both endpoints verify the negotiated group, the certificate path, and the expected workload identity before accepting application data. Use dedicated trust roots and bind an operator-enrolled workload identity to the permitted NEXUS agent DID and peer endpoint. Treat Agent Cards and message-supplied identifiers as untrusted discovery data until they match that binding. [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html) · [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final) · [RFC 9881](https://www.rfc-editor.org/rfc/rfc9881.html)

Bind each enrolled workload URI to the roots authorized to issue it. Verify exactly one URI SAN and compare it to the enrolled URI. Require ML-DSA-65 for the workload key, certificate path and TLS proof of possession. Accept a refreshed leaf for the same identity under its approved roots, subject to current expiry and revocation state. Keep retirement of the old credential and changes to the trust roots explicit. A shared root pool by itself lets one organization issue a name from another organization's namespace. [SPIFFE X.509 workload identity](https://spiffe.io/docs/latest/spiffe-specs/x509-svid/)

Expose the strict peer transport through the Python SDK. Keep the route explicit and fail closed if the runtime, peer, credential, or current enrollment cannot meet the profile. If the SDK or gateway uses a separate transport process, give each a distinct identity and protect its local connection. A TLS-terminating intermediary becomes a plaintext boundary. Keep strict traffic on a direct path or separately qualify an end-to-end recipient encryption profile before crossing an untrusted intermediary. The ML-DSA TLS handshake specification is still an Internet-Draft, even though ML-DSA and its X.509 identifiers are standardized. [IETF TLS ML-DSA draft status](https://datatracker.ietf.org/doc/draft-ietf-tls-mldsa/)

The NEXUS source transport uses Rustls with AWS-LC and tests stock OpenSSL as an independent peer. The SDK qualification gate requires mutual authentication with an all-ML-DSA chain, negotiated group and enrolled workload identity checks at both endpoints, and observed delivery in both client/server directions using supported builds. Go 1.27.4 remains useful for same-runtime tests. Reconsider it for production interoperability when an upstream release passes the cross-provider gate. [OpenSSL group controls](https://docs.openssl.org/3.5/man3/SSL_CTX_set1_curves/) · [Rustls 0.23.48](https://github.com/rustls/rustls/releases/tag/v%2F0.23.48) · [Rustls hybrid group](https://docs.rs/rustls/0.23.48/rustls/crypto/aws_lc_rs/kx_group/index.html)

Python 3.15 exposes APIs to set and inspect the negotiated TLS group. The managed transport keeps the outbound route available to the SDK's supported Python versions. A Python-native implementation can qualify separately on runtimes that expose the required controls. An externally configured mesh can protect a particular deployment boundary if it provides the same evidence for both peers and every termination point. [Python `ssl` documentation](https://docs.python.org/3.15/library/ssl.html)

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

## Operational release gates

| Concern | Evidence required before making a deployment claim |
| --- | --- |
| Downgrade and interoperability | Exercise the strict path with independent peers, downgraded or unavailable peers, and unsupported versions. Keep a protected route bound to a versioned profile. Report an actionable refusal before dispatch if an endpoint lacks that profile. |
| Crypto agility and vendor dependency | Pin supported implementations and record their versions. Qualify each new profile and provider separately. Operators select tested profile versions through trusted configuration. Rollback holds protected work. Track changes and advisories for the TLS provider, issuer, keys and third-party dependencies. |
| Size, network behavior and side channels | Measure certificate and handshake bytes, latency, CPU, memory and failure rates at representative concurrency and across the middleboxes in scope. Bound payloads and timeouts. Inventory traffic metadata exposure, review key custody and provider side-channel evidence, and keep payloads, keys and private prompts out of logs. |
| Inventory and data lifetime | Use the [local transport CBOM](#capture-transport-evidence) for observed exchanges and [link retained artifacts to the AgBOM](#link-transport-evidence-to-an-agbom). Record path, owners, endpoints, termination points, provider versions, key custody, data sensitivity and required confidentiality lifetime in the deployment inventory. Include adjacent MCP/tool paths, KMS, model-weight storage and training pipelines with their own evidence status. Prioritize sensitive material that must remain confidential long after capture. |
| Signature and identity lifecycle | Keep workload authentication, software provenance and retained signatures independently verifiable. Use [Signed Transport Inventory](#sign-retained-transport-inventory) for transport observations. Qualify approvals and receipts against their own retention period and interoperability requirements. Test the relevant signer rotation, expiry, and revocation paths. |
| Setup for people and agents | Use named enrolled routes and one documented setup path. Publish stable failure codes, profile and peer evidence, examples, and the checks operators can run before enabling a route. Exercise misconfiguration, partial fan-out and version mismatches without sending payloads to unapproved endpoints. |

Use measured results to set limits and call out unknown coverage. [RFC 10024](https://www.rfc-editor.org/rfc/rfc10024.html) · [CycloneDX CBOM](https://cyclonedx.org/capabilities/cbom/)

Use AI SAFE² Pillar 2 to assign inventory ownership and track provenance. Apply CP.11 to credential rotation and revocation, CP.12 to consequential actions at the destination, and CP.13 to verify deployment claims with evidence from an independent observer. The local CBOM can be one input to that review. [Pillar 2](../02-audit-inventory/README.md) · [AI SAFE² control contracts](../docs/CONTROLS-V3.5.md#cp11-trust-lifecycle-governance)

Inventory tool connections and key management dependencies as their own paths. Validate the authorization chain on MCP routes under MCP-19. Record separately how each path protects traffic and how key stores, model weights, and training data are protected at rest. Use `NOT ASSESSED` when a path has no deployment evidence. [MCP-19 Authorization Chain Integrity](../00-cross-pillar/cp5_mcp_v35.md#mcp-19-authorization-chain-integrity)

## Measure the protected transport

The [loopback measurements](transport/benchmarks/windows-loopback-2026-12-03.json) record the native source revision, executable SHA-256, software versions, and repeat runs. The Windows 11 test host reported 16 logical CPUs. The test used an optimized build, OpenSSL 3.5.10, and synthetic workload identities.

The OpenSSL comparison counts complete TLS records in memory. It uses mutual authentication, disables session tickets, and sends two certificates per direction. It measures handshake time from both endpoints together. [Python SSL memory BIO](https://docs.python.org/3.15/library/ssl.html#memory-bio-support)

| OpenSSL TLS 1.3 profile | Total bytes per handshake | Leaf certificate | Handshake p50 |
| --- | ---: | ---: | ---: |
| X25519 with ECDSA P-256 | 2,838–2,842 | 503–504 bytes | 1.60–1.81 ms |
| X25519MLKEM768 with ML-DSA-65 | 31,948 | 5,596–5,599 bytes | 10.95–13.02 ms |

The NEXUS timing starts before the SDK launches the sender process and ends when the app reply returns. It includes active enrollment, the receiver's SQLite admission write, launching a Python handler, and a fixed 25 ms handler delay. The receiver records a digest at the handler so each successful reply can be checked against the actual received payload. CPU measurements cover the native receiver process. The memory figures sample the native receiver and its live handler children every 50 ms. [psutil process measurements](https://psutil.io/)

| Synthetic goal | Offered concurrent calls | Sender DIDs | Replies across both runs | Successful p95 |
| --- | ---: | ---: | ---: | ---: |
| 4 KiB | 1 | 1 | 40 of 40 | 518–571 ms |
| 4 KiB | 4 | 1 | 48 of 48 | 591–616 ms |
| 4 KiB | 8 | 1 | 32 of 64 | 742–796 ms |
| 4 KiB | 8 | 2 | 64 of 64 | 909–913 ms |
| 4 KiB | 16 | 2 | 32 of 64 | 1,071–1,090 ms |
| 256 KiB | 1 | 1 | 16 of 16 | 493–568 ms |

All overload refusals were `sender_concurrency_exhausted` and reached no handler. The two-sender, eight-concurrent case used 0.48–0.55 CPU seconds in the native receiver for 32 calls per run. The largest sampled working set was about 17 MiB for the native receiver and 75 MiB for the receiver plus live children.

The local TCP relay counted 25,540 TLS bytes for a complete 4 KiB goal exchange and 283,942 for a 256 KiB goal. A 4 KiB goal also reached its handler with the relay forwarding at most 512 bytes per read and sleeping after each chunk. The receiver accepted a 1,048,576-byte serialized message body. The sender refused a body of 1,048,577 bytes before delivery.

These samples describe one synthetic workload on Windows loopback. Qualify path MTU, VPNs, production middleboxes, independent hosts, and side-channel behavior before setting deployment targets.

### Reproduce the measurement

Build the release executable using the [source setup](#try-the-protected-client-from-source). Use Python 3.15 with OpenSSL that supports both the hybrid group and ML-DSA. Install the SDK and the optional benchmark requirements in the local test environment.

```sh
python -m pip install -e ./NEXUS pytest psutil==7.2.2
```

| Environment variable | Value |
| --- | --- |
| `NEXUS_PQ_BENCHMARK` | `1` |
| `NEXUS_PQ_TEST_TRANSPORT` | Absolute path to the release `nexus-pq-transport` executable |
| `NEXUS_PQ_TEST_OPENSSL` | Absolute path to the OpenSSL executable for synthetic test certificates |

```sh
python -m pytest NEXUS/sdk/python/tests/test_pq_channel_loopback.py -k test_measure_protected_transport -s
```

Read the `NEXUS_PQ_MEASUREMENT` JSON line. Repeat with a fresh process and credentials before using a timing figure in a deployment decision.

## Local compatibility evidence

On Windows, an isolated Go 1.27.4 loopback probe used a synthetic ML-DSA-65 root and distinct ML-DSA-65 workload certificates. Both endpoints checked TLS 1.3, the negotiated `X25519MLKEM768` group, the chain and the enrolled URI before accepting application data. The peers exchanged one synthetic request and reply. The receiver received no application body in seven negative cases covering classical key exchange, a classical client key signed by the trusted root, wrong client and server identities, a missing or expired client certificate, and an untrusted chain. This probe exercised a single TLS implementation before SDK integration.

| Loopback peers | Observed result |
| --- | --- |
| Stock Go 1.27.4 ↔ stock OpenSSL 3.5.7 | The OpenSSL client verified the Go server's ML-DSA-65 signature and negotiated `X25519MLKEM768`. Mutual authentication stopped both directions before application delivery. Go advertises ML-DSA for handshake signatures but excludes it from `signature_algorithms_cert`, the list used to select acceptable certificate signatures. |
| Go diagnostic build ↔ stock OpenSSL 3.5.7 | Restoring only the ML-DSA advertisement in `signature_algorithms_cert` let the peers complete mutual authentication and exchange synthetic application data with each runtime in both roles. The classical-only OpenSSL client still failed, and the seven Go rejection cases still passed. The diagnostic source overlay is disposable. |
| Stock OpenSSL 3.5.7 ↔ stock OpenSSL 3.5.7 | Both peers used ML-DSA-65 credentials under the synthetic root and exchanged HTTP data over `X25519MLKEM768`. A classical-only group and a missing client certificate returned no application response. This probe verified the server DNS name and the credential chain, with workload URI enforcement still to test on the OpenSSL side. |
| Rustls 0.23.48 (AWS-LC Rust bindings 1.19.0) ↔ stock OpenSSL 3.5.7 | Unmodified libraries exchanged HTTP data with both acting as client and server. The peers negotiated TLS 1.3 `X25519MLKEM768` and mutually authenticated with ML-DSA-65 credentials under one test root. Rustls checked a full handshake, the probe ALPN, and the enrolled leaf certificate in both roles. A classical-only peer, a missing client certificate, and a trusted client leaf that differed from enrollment reached no Rustls application handler. A trusted server leaf that differed from enrollment caused the Rustls client to withhold its request. |

The Rustls/OpenSSL result established stock-build interoperability for a direct Windows loopback exchange. The test used a certificate pin on the Rustls side, a chain check and server DNS verification on the OpenSSL client, and required client certificate verification on the OpenSSL server. [Go signature algorithm source](https://go.dev/src/crypto/tls/common.go)

In a separate Windows loopback comparison, two OpenSSL agents used distinct ML-DSA-65 leaf credentials under one root. Their Rustls receiver used a credential under a second root. After a local test operator removed one member, checking membership at session setup alone released a payload queued before the cutoff, admitted a new frame to the application, and returned a protected reply on that member's open TLS session. Checking at inbound dispatch and outbound release blocked all three paths, denied the removed peer on reconnect before application delivery, and preserved traffic for the other member. This probe used a local in-memory cutoff before SDK integration.

A separate workload identity probe ran nine cases with Rustls as client and the same nine with Rustls as server, using stock OpenSSL at the other end. With the roots scoped to the expected workload, Rustls accepted both the original credential and a reissued certificate with a fresh private key for the same URI. It blocked a sibling URI, a certificate with two URI names, a DNS-only certificate, the correct URI from the wrong issuer, a classical leaf under a post-quantum root, and a classical intermediate under a post-quantum root. When the test pooled both roots, the wrong issuer's certificate reached the application in both roles. This probe used synthetic credentials and exercised the URI and root policy. The rotation wire test below exercises retirement of a superseded leaf.

The maintained wire suite exercises the native NEXUS sender and receiver against stock OpenSSL. In each direction an all-ML-DSA-65 intermediate chain reaches the application. The tests require zero application deliveries for a mixed chain, an extra classical certificate, ambiguous or DNS-only identity, and the right workload URI from an unapproved issuer. A separate local-load test requires rejection before the sender connects or the receiver listens.

The outbound SDK wire test passed on Windows with Python 3.15.2 and OpenSSL 3.5.10 at the receiving endpoint. The receiver observed an A2A 1.0 request over `X25519MLKEM768`, verified the synthetic client certificate, and returned an application reply. The four original refusal cases delivered no application request. The multi-agent and revocation tests below cover additional local paths.

The native receiver wire test ran two NEXUS senders concurrently under separate synthetic trust roots and recorded their authenticated identities and distinct message IDs at the Python handler. An independent OpenSSL client also received a reply from the native receiver. Wrong issuer, wrong sender DID, wrong recipient DID, missing client certificate, classical-only key exchange, and TLS 1.2 attempts left the application sink untouched. An oversized outbound message was refused before dialing.

The live receiver tests acknowledged a higher revision, refused a removed member on reconnect, blocked an open connection waiting to send its request body, and withheld an in-progress handler's reply. An unaffected peer continued to receive replies. Re-enrollment restored access on a fresh connection while the earlier connection stayed blocked. A missing snapshot, a rolled-back revision, changed bytes under the same revision, and an expired lease prevented delivery. The durable-state wire test races two processes using one local store, restarts the receiver, and checks handler calls for repeated IDs. It also checks rejection of an older revision and a replaced issuer root on restart.

The four-agent wire test uses two separate issuer roots and checks each handler's observed sender, recipient, message ID, payload, and enrollment revision. It covers a nested handoff, fan-in, partial results after a timeout, duplicate refusal, and live replacement of an enrolled member. It also verifies eight concurrent addressed exchanges between two two-agent swarms. Every agent sends to both agents in the other domain, with a separate reply and transport observation for each route. This is Windows loopback evidence. Distributed cutoffs, application task reconciliation, and deployment-scale measurements remain open.

The separate OpenSSL sender-cutoff test holds connections at handshake and reply boundaries. A withdrawn and re-enrolled route receives no HTTP bytes on its earlier connection. A queued batch send skips the withdrawn route before opening a socket. A reply from a request that reached the peer before the cutoff is withheld from the SDK, and the healthy route continues. This test also checks lease expiry and rejected publication rollback.

The admission recovery wire test races a send and a fence through two native receivers sharing one store, then compares both responses with actual handler calls. It verifies that a second sender sees only its own records, a removed sender loses recovery access, a fence survives restart, and a prior-schema admission survives migration.

The quota wire tests used two certificates from different issuer roots enrolled under one sender DID. The fifth simultaneous connection was refused while an independent sender reached its handler. Two receiver processes raced for the last record in one sender's budget. Only one could reserve it, and the independent sender used the remaining store capacity after restart.

The credential rotation wire test used old and new ML-DSA-65 certificates under the same workload URIs. It ran once with one issuer and once with two independent issuers. Both credentials worked during overlap. For the issuer test, the old leaf pins stayed enrolled during the cutoff to isolate the effect of removing trust in the old root. The receiver blocked the open request and reconnect, and the sender withheld the request from the server on the retired root. The replacement credentials delivered successfully. The receiver still denied the old issuer after restart. This is local evidence with synthetic credentials. Qualify rollout timing separately across the hosts and trust domains in the deployment.

The owner approved implementation of the Rustls/AWS-LC transport, bilateral workload identity binding, and multi-agent release criteria on 2026-12-03. The change remains architectural and critical under the repository development policy. Rollback disables the strict route and holds queued protected requests until the previous verified configuration is restored.

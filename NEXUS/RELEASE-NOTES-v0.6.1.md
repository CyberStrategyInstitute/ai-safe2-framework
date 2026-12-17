# 🟠 NEXUS v0.6.1 | Protected agent routes and traceable delivery

**Post-quantum routes · Explicit HTTPS compatibility · Delivery recovery**

<p>
  <a href="#why-this-matters">Why It Matters</a> ·
  <a href="#before-and-after">Before and After</a> ·
  <a href="#whats-new">What's New</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#understand-the-result">Results</a> ·
  <a href="#security-boundaries">Security</a> ·
  <a href="#validation">Validation</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/pull/481">Release PR</a>
</p>

<p><strong>Explore NEXUS:</strong>
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/DOCUMENTATION.md">Start Here</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md">Agent Route Guide</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/RELEASE-PLAN-v0.6.1.md">Interoperability and Release Plan</a> ·
  <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/transport/qualification/windows-runtime-matrix-2026-12-03.json">Windows Evidence</a>
</p>

The release workflow builds and qualifies the merged revision before uploading to PyPI. It checks the published file hashes and installs the index-served wheel before creating the GitHub release.

<a id="why-this-matters"></a>
## 💡 Why should I care and use this now?

When an agent hands work to another agent, you need to see where the request went and decide whether it is safe to retry. NEXUS adds named routes for protected agent traffic, an explicitly selected HTTPS route for compatible partners, and outcomes your application can inspect.

<a id="before-and-after"></a>
## 🔄 Before → After

<table>
  <thead><tr><th>v0.6.0</th><th>v0.6.1</th></tr></thead>
  <tbody>
    <tr><td>The published SDK relied on deployment-provided A2A transport security.</td><td>The opt-in protected profile verifies the enrolled workload and requires negotiated post-quantum TLS before sending a task.</td></tr>
    <tr><td>The legacy A2A bridge used discovery and translated NEXUS metadata.</td><td>The compatible route uses an operator-selected HTTPS operation and sends only the selected text and its message ID.</td></tr>
    <tr><td>Delivery uncertainty depended on the application and its peer.</td><td>The protected route can query durable admission and fence an unadmitted request. The compatible route reports when a reply leaves delivery uncertain.</td></tr>
  </tbody>
</table>

<a id="whats-new"></a>
## 🧰 What's new?

<table>
  <thead><tr><th>Capability</th><th>Purpose</th><th>Documentation</th></tr></thead>
  <tbody>
    <tr><td>Post-Quantum Agent Channel</td><td>Protected direct messaging, scoped peer authentication, route checks and addressed multi-agent delivery.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md#try-the-protected-client-from-source"><code>PostQuantumAgentChannel</code></a></td></tr>
    <tr><td>Compatible Agent Route</td><td>Send a minimal A2A 1.0 text message over authenticated HTTPS to a known peer.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md#connect-to-a-compatible-https-peer"><code>CompatibleAgentRoute</code></a></td></tr>
    <tr><td>Protected Delivery Recovery</td><td>Inspect or fence the original admission after a lost reply and retain transport observations separately.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md#recover-an-uncertain-delivery"><code>check_admission</code> and <code>fence_admission</code></a></td></tr>
    <tr><td>Agency Check Receipt Evidence</td><td>Verify optional transaction-bound payment evidence for advisory review. Existing authorization and credential release decisions still apply.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/payments/AGENCY-CHECK-RECEIPT-EVIDENCE.md"><code>nexus-apay-acr/0.1</code></a></td></tr>
    <tr><td>MCP Tool Authorization</td><td>Check a tool operation against configured policy and verified parent capabilities before dispatch.</td><td><a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/adapters/mcp/README.md"><code>MCPAdapter.authorize_tool_call</code></a></td></tr>
  </tbody>
</table>

<a id="quick-start"></a>
## 🚀 Quick start

After the [0.6.1 package](https://pypi.org/project/nexus-a2a-sdk/0.6.1/) is available, install the SDK with the optional HTTPS transport.

```console
python -m pip install "nexus-a2a-sdk[a2a]==0.6.1"
python -c "import nexus_sdk; print(nexus_sdk.__version__)"
```

For the protected profile, build the native executable from the same reviewed source. Set up the enrolled peer, issuer chain and workload credentials. Run the read-only route check first. For a compatible peer, configure its exact HTTPS `message:send` operation and use a synthetic, low-impact task.

<a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md#check-a-protected-route-before-sending">Check a protected route</a> · <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/nexus-v0.6.1/NEXUS/POST-QUANTUM-A2A.md#connect-to-a-compatible-https-peer">Send to a compatible peer</a>

<a id="understand-the-result"></a>
## 🚦 Understand the result

<table>
  <thead><tr><th scope="col">Result</th><th scope="col">Meaning</th></tr></thead>
  <tbody>
    <tr><td>🟢&nbsp;<strong>Reply received</strong></td><td>The peer returned a task or message. Use its application status to determine what the peer reported.</td></tr>
    <tr><td>🟠&nbsp;<strong>Refused</strong></td><td>The local route or enrolled receiver declined the exchange. Read the specific reason code.</td></tr>
    <tr><td>⚪&nbsp;<strong>Outcome unknown</strong></td><td>Reconcile the original message ID with the receiver or executor before retrying.</td></tr>
  </tbody>
</table>

<a id="security-boundaries"></a>
## 🔐 Security boundaries

Protected and compatible routes are chosen explicitly. The protected route refuses a weaker profile. The compatible route verifies the HTTPS endpoint and refuses redirects. For consequential actions, use destination authorization and require observed outcome evidence from the acting system. Transport admission records that a request entered the receiver's admission path.

The Agency Check receipt signature does not cover the declared card state. Malformed receipts return fixed diagnostic codes without copying receipt fields into policy evidence. MCP tool dispatch and revocation snapshot freshness depend on the deployment. The deployment's established compartment governs calls even when the caller omits optional metadata.

Cryptography-enabled SDK extras now require `cryptography>=51.0.1`. Release qualification installs the hash-locked dependencies and records the installed backend. SCITT and Agency Check keep their Ed25519 formats, and compatible HTTPS and external gateways depend on the deployment's TLS configuration.

<a id="validation"></a>
## 🔎 Validation

The following results describe candidate tests. The production workflow repeats the installed-wheel qualification on the merged revision. See the [release workflow runs](https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/workflows/publish-nexus.yml) for the exact artifact and publication record.

<table>
  <thead><tr><th scope="col">Check</th><th scope="col">Result</th></tr></thead>
  <tbody>
    <tr><td>Post-quantum channel on Linux</td><td>All 88 tests passed with zero skips on Python 3.15.2 and OpenSSL 3.5.10. The installed wheel matched the distribution artifact by SHA-256. <a href="https://github.com/CyberStrategyInstitute/ai-safe2-framework/actions/runs/47284150638">Linux release qualification</a></td></tr>
    <tr><td>Post-quantum channel on Windows</td><td>Installed-wheel delivery passed on Python 3.10 through 3.14. The 88-test candidate suite on Python 3.15 included independent TLS and standby recovery on one host.</td></tr>
    <tr><td>Compatible HTTPS route</td><td>The installed wheel exchanged a task with the official A2A Python SDK v1.2.0. Local regression tests also covered redirects and certificate and hostname verification.</td></tr>
  </tbody>
</table>

Separate-host failover, brokered payload privacy, and marketplace integration remain unqualified.

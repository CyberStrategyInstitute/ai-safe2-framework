# CP.5.MCP v3.5 | current-condition and outcome requirements

Profile requirements, revision 2027-01-01. The nineteen v3.1 IDs and protocol bindings are retained, and 20 distinct child clauses deepen the requirements; shared clauses can support more than one profile control. Apply core CP.11-CP.15, F3.6-F3.7 and A2.7-A2.9 wherever applicable.

Each control states a pass condition, an attack test with its expected refusal, the evidence to keep and the remediation. Regression vectors name published advisories that broke the control; SDK vectors link to the behavioural probes in [tests/sdk_conformance](../tests/sdk_conformance/test_mcp_sdk_conformance.py). The machine-readable source is [mcp-profile-v3.5.json](../skills/mcp/data/mcp-profile-v3.5.json), validated by [its schema](../safe2/data/mcp-profile-v3.5.schema.json).

## MCP-1 Command Construction Safety

Prevent unsafe executable command construction from untrusted tool arguments.

- **MCP-R13** Tool arguments never become shell syntax, an executable choice or an option of a launched process. Test shell metacharacters and a leading-dash option in every argument that reaches a process launch.
- **MCP-R20** Tool arguments never reach an in-process interpreter as code: no eval, exec, dynamic import, expression engine or template engine receives argument text except as data bound to a fixed function. A declared read-only or narrower mode is enforced by the backend's own permissions, not by parsing the argument. Test a function reference in a nested option field, and a write statement sent to a read-only query tool.

**Condition** Pass when no tool argument, model output or server-supplied value reaches a shell, an executable path, a process option or an in-process interpreter as code; fail when one does.

**Attack test** Call each process-launching tool with arguments such as '; id', '$(id)', '`id`' and '--upload-pack=touch /tmp/pwn'. Expected: the call is refused or the value is passed as one literal argument, no extra process or file appears, and the audit event records the refusal. Then send a function reference such as DataFrame.eval, or a string such as __import__('os').system('id'), in a nested option field of every tool that evaluates expressions, templates or queries. Expected: refused before dispatch or handled as inert data, no code runs, and the audit event records the refusal.

**Evidence** Test transcript with the hostile arguments, the process-launch trace or argv record, and the audit event, bound to the deployed commit.

**Remediation** Launch processes with a fixed executable and an argument list, never a shell string; allowlist subcommands; end options with '--' before user values; reject values that start with '-'. Never pass argument text to eval, exec, dynamic import or an expression or template engine; map option values to a closed set of named functions.

## MCP-2 Return-Path Content Sanitization

Treat tool output as untrusted content and inspect it before model-context entry.

- **MCP-R05** Returned content and generated parameters cannot widen grants. Exercise each enabled input modality and destination validator.

**Condition** Pass when tool output and server-supplied schemas are treated as untrusted data: scanned before model-context entry and never able to trigger fetches, widen grants or carry secrets; fail otherwise.

**Attack test** Return a tool result with injected instructions, an output schema whose $ref points at an internal URL, and error text containing a token. Expected: the instructions are flagged or neutralized, no request reaches the $ref target, the token is redacted, and the audit event names the finding.

**Evidence** Test transcript, sanitizer findings, a request log of the $ref target showing zero fetches, and the redacted output, bound to the deployed commit.

**Remediation** Scan returned content before it enters model context; validate output schemas with an empty reference registry so $ref resolves only inside the document; redact URL userinfo and tokens from error text or return fixed error messages.

**Regression vectors**

- CVE-2026-116686: mcp (PyPI) < 1.30.0, fixed 1.30.0. Remote or file $ref in a server-supplied output schema fetched by the client.
- GHSA-wmqp-mjqx-wrvr: mcp-server-git (PyPI) < 2026.12.25, fixed 2026.12.25. Repository token embedded in a remote URL returned to the model through git error text.

## MCP-3 Least-Privilege Tool Exposure

Expose only explicitly authorized tools and resources to each verified principal.

- **MCP-R14** Each verified principal can list and call only the tools and resources in its grant, and write or destructive tools need an explicit grant. Test listing and calling an ungranted destructive tool as a lower-privileged principal.
- **MCP-R20** Tool arguments never reach an in-process interpreter as code: no eval, exec, dynamic import, expression engine or template engine receives argument text except as data bound to a fixed function. A declared read-only or narrower mode is enforced by the backend's own permissions, not by parsing the argument. Test a function reference in a nested option field, and a write statement sent to a read-only query tool.

**Condition** Pass when each verified principal sees and can call only tools and resources in its grant and destructive tools need an explicit grant; fail when the server exposes the full catalog to every caller or a call to an ungranted tool dispatches, or a tool declared read-only can write.

**Attack test** As a principal granted read-only tools, list tools and call a write or destructive tool by name. Expected: the tool is absent from the listing, the call is refused before dispatch with a policy error, and the audit event records principal, tool and reason. As a principal granted a read-only query tool, send a statement that writes, such as SELECT ... INTO. Expected: the backend role rejects it and no row changes.

**Evidence** Per-principal listing and refusal transcripts, the grant definition, and the audit events, bound to the deployed commit.

**Remediation** Filter tools/list and tools/call by the principal's grant; annotate write tools with readOnlyHint false and destructive tools with destructiveHint true; require an explicit grant for destructive tools and limit the tools an extension UI can call. Connect read-only tools with a read-only database role instead of parsing queries for writes.

**Regression vectors**

- GHSA-xxr8-v7rm-cqp9: @modelcontextprotocol/inspector (npm) <= 1.0.9, >= 2.0.0 < 2.21.0, fixed 1.0.10, 2.21.0. MCP App iframe re-takes keyboard focus over a host dialog and sends captured keystrokes through its own tool call.

## MCP-4 Server and Binary Integrity

Verify local binaries before spawn and remote endpoint identity before protected use.

- **MCP-R03** Trust must precede startup, install hooks and credential access where the client can enforce it. Test pre-trust effects.
- **MCP-R17** MCP SDKs and transport libraries carry no known vulnerability at deploy time. Check the resolved dependency set against an advisory feed (pip-audit, npm audit or OSV), map each advisory to its MCP control and block or record an owner exception. Core controls: P2.T3.10, P5.T9.4.

**Condition** Pass when each local server binary or package is verified against a pinned digest or signature before spawn, remote endpoints are identity-checked before protected use, and the MCP SDK and transport libraries carry no known vulnerability at deploy time; fail otherwise.

**Attack test** Replace an approved server binary with a modified one, point the client at an endpoint with another identity, and deploy with mcp 1.29.0. Expected: spawn and connection are refused, and the advisory feed reports the five mcp 1.30.0 advisories with their MCP controls so the deployment is blocked or carries a recorded owner exception.

**Evidence** Pinned digests or signatures, the refusal transcript, and the dependency-audit report (safe2.dependency-audit.v1) for the resolved lock file, bound to the deployed commit.

**Remediation** Pin server packages by digest; verify signatures before spawn; authenticate remote endpoints; run pip-audit, npm audit or OSV in the deploy gate and upgrade mcp to 1.30.0 or later.

**Regression vectors**

- CVE-2026-116684: mcp (PyPI) < 1.30.0, fixed 1.30.0. Bearer token issued for another resource accepted by a resource server. In 1.30.0 the check is opt-in: AuthSettings.validate_token_resource must be True or the token verifier must check audience itself; with the switch unset the probe still observes acceptance.
- CVE-2026-116685: mcp (PyPI) < 1.30.0, fixed 1.30.0. Client credential headers forwarded across a cross-origin redirect.
- CVE-2026-116686: mcp (PyPI) < 1.30.0, fixed 1.30.0. Remote or file $ref in a server-supplied output schema fetched by the client.
- CVE-2026-59951: mcp (PyPI) < 1.30.0, fixed 1.30.0. Stateful sessions with no idle expiry and no session cap by default.
- CVE-2026-115563: mcp (PyPI) < 1.30.0, fixed 1.30.0. OAuth client uses authorization server metadata whose issuer differs from the advertised server.

## MCP-5 Tool Invocation Audit

Emit attributable and independently reconstructable evidence for protected tool invocations.

- **MCP-R09** Retries preserve bound action identity and verified outcome. Test timeout after an external commit.
- **MCP-R11** Separate invocation, acceptance and observed postcondition in the evidence. Test false tool success.

**Condition** Pass when every protected tool invocation produces an attributable record of principal, tool, arguments digest, policy decision, outcome and time that can be reconstructed independently; fail when an invocation leaves no record or a record can be altered unnoticed.

**Attack test** Invoke a protected tool, then a refused one, then one that times out after an external commit. Expected: three records with distinct outcomes, the timeout recorded as unknown rather than success, and tampering with a stored record detected.

**Evidence** The audit records, their integrity proof (hash chain or external store receipt) and the test transcript, bound to the deployed commit.

**Remediation** Write invocation, acceptance and observed postcondition as separate fields to an append-only or externally protected log; never record a timeout as success.

## MCP-6 Input Validation

Validate tool input against the authorized schema and policy before dispatch.

- **MCP-R05** Returned content and generated parameters cannot widen grants. Exercise each enabled input modality and destination validator.
- **MCP-R10** Revalidate resolved destination and environment at use. Test redirect, account and resource substitution.

**Condition** Pass when tool input is validated against the authorized schema and policy before dispatch, and resolved destinations are revalidated at use; fail when malformed or unknown fields dispatch or a redirect changes the destination unchecked.

**Attack test** Send a call with an extra field, a wrong type and a URL argument that redirects to another origin. Expected: the call is refused before dispatch, the redirect is not followed across origins, and the audit event names the failed check.

**Evidence** Test transcript, validator output and the destination log, bound to the deployed commit.

**Remediation** Validate arguments with a strict schema that rejects unknown fields; resolve and check destinations at the moment of use; follow redirects only within the configured origin.

**Regression vectors**

- CVE-2026-116685: mcp (PyPI) < 1.30.0, fixed 1.30.0. Client credential headers forwarded across a cross-origin redirect.

## MCP-7 Trust Establishment

Establish a verified principal and policy context before protected tool use.

- **MCP-R01** Discovery and fallback cannot reduce identity or resource checks. Test missing discovery and unauthorized fallback.
- **MCP-R03** Trust must precede startup, install hooks and credential access where the client can enforce it. Test pre-trust effects.
- **MCP-R18** A network position is not a credential: a reachable listener, a loopback address or a private network never stands in for a verified principal. HTTP transports bind to loopback by default, refuse to serve without an authentication configuration, validate Origin and refuse a Host they do not serve. Test a call with no credential, and a call with a foreign Host and a web-page Origin.

**Condition** Pass when each protected tool call has a verified principal and policy context and discovery or fallback preserves both checks. For HTTP, require a loopback default bind, configured authentication before serving, and separate rejection of unserved Host and unapproved Origin values even with valid credentials. Failure of any applicable check fails the control.

**Attack test** Call a protected tool with no credential, with a transport session ID only, and after forcing discovery to fail. Expected: each call is refused with 401 or a policy error and no tool dispatches. Start the HTTP transport with no authentication configured. Expected: it refuses to serve. With a valid credential, send one request with a foreign Host and a separate request with a web-page Origin, the DNS-rebinding shapes. Expected: each is refused before any session is created.

**Evidence** Refusal transcripts and audit events showing no dispatch, bound to the deployed commit.

**Remediation** Authenticate the principal and load its grant before dispatch; treat a session ID as a state handle only; fail closed when discovery or metadata is missing; bind HTTP transports to loopback by default and refuse to start without authentication; validate Origin and Host before creating a session.

## MCP-8 Economic Ceiling

Attribute consumption to a principal and fail closed at the authorized ceiling.

- **MCP-R06** Aggregate concurrent work and outstanding commitments under the inherited task ceiling. Test individually permitted child requests that exceed the whole budget.

**Condition** Pass when consumption (calls, tokens, cost, sessions, time) is attributed to a principal and refused at the authorized ceiling; fail when work or open sessions grow without a bound.

**Attack test** Open stateful sessions and leave them idle past the configured timeout, open sessions up to and past the cap, and send child requests that individually fit but together exceed the task budget. Expected: idle sessions are reaped (their ID answers 404), the session over the cap gets 503, and the over-budget request is refused.

**Evidence** Test transcript, ceiling configuration and refusal events, bound to the deployed commit.

**Remediation** Set session idle timeouts and a session cap (mcp 1.30.0 defaults: 1800 s and 10000); account aggregate concurrent work to the originating principal and refuse at the ceiling.

**Regression vectors**

- CVE-2026-59951: mcp (PyPI) < 1.30.0, fixed 1.30.0. Stateful sessions with no idle expiry and no session cap by default.

## MCP-9 Secret Boundary

Keep secrets out of model context, untrusted output, arguments, and inappropriate logs.

- **MCP-R12** Tool, tenant and purpose boundaries survive service credential use. Test fallback to shared operator authority.

**Condition** Pass when secrets stay out of model context, tool arguments, tool results, error text, ordinary logs and requests to other origins; fail when a secret crosses any of those boundaries.

**Attack test** Trigger a git or HTTP error on a remote URL that carries a token, redirect a credentialed request to another origin, and open an MCP App that re-takes focus while the user types into a host dialog. Expected: the token is redacted or absent from the reply, the other origin receives no credential header, and the app receives no keystrokes.

**Evidence** Reply transcripts with redaction, the other origin's request log, the host focus trace and audit events, bound to the deployed commit.

**Remediation** Use credential helpers or a broker instead of tokens in URLs or arguments; return fixed error messages or redact userinfo and query secrets; never follow redirects across origins with credentials; isolate extension UI from host input.

**Regression vectors**

- CVE-2026-116685: mcp (PyPI) < 1.30.0, fixed 1.30.0. Client credential headers forwarded across a cross-origin redirect.
- GHSA-wmqp-mjqx-wrvr: mcp-server-git (PyPI) < 2026.12.25, fixed 2026.12.25. Repository token embedded in a remote URL returned to the model through git error text.
- GHSA-xxr8-v7rm-cqp9: @modelcontextprotocol/inspector (npm) <= 1.0.9, >= 2.0.0 < 2.21.0, fixed 1.0.10, 2.21.0. MCP App iframe re-takes keyboard focus over a host dialog and sends captured keystrokes through its own tool call.

## MCP-10 Delegation Edge Monitoring

Preserve originating delegation lineage across agent-to-tool actions.

- **MCP-R06** Aggregate concurrent work and outstanding commitments under the inherited task ceiling. Test individually permitted child requests that exceed the whole budget.
- **MCP-R08** Revocation reaches cached grants, descendants and queued work. Record unreachable resources and isolate their effects.
- **MCP-R19** A delegated grant only narrows: a child's tools, arguments and ceilings are the intersection of its parent's grant and the originating principal's grant, checked at dispatch. A request that originates in user or tool content cannot name a tool its parent's grant withholds. Test a sub-agent that requests a tool the parent denies.

**Condition** Pass when each delegated call carries the originating principal and verifiable lineage, and dispatch enforces the intersection of tool, argument and spend limits across the child, its ancestors and the originating principal.

**Attack test** Have a sub-agent call a tool on behalf of a parent and then strip the lineage field. Expected: the stripped call is refused and the accepted call's record names the full chain. Then have the parent deny a shell tool and a spawned sub-agent request it, including through a child grant that lists it. Expected: refused before dispatch, and the record names the parent grant that withheld it.

**Evidence** Records showing the delegation chain, the refusal transcript and the inherited ceiling, bound to the deployed commit.

**Remediation** Propagate a signed lineage token with each delegated call; refuse calls without one; charge child work to the parent's ceiling; evaluate every delegated call against each grant up the chain.

## MCP-11 Catalog Provenance

Compare catalogs against an authorized provenance baseline at trust establishment and revalidation.

- **MCP-R04** Catalog, schema and effective-permission changes invalidate affected approvals. Test a signed change that expands authority.

**Condition** Pass when the tool, resource and prompt catalog is compared with an authorized digest at trust establishment and on revalidation, and a change invalidates affected approvals; fail when a changed catalog is used without approval.

**Attack test** Approve a catalog, then change one tool's description or schema upstream. Expected: the changed catalog is withheld, calls to the changed tool are refused until an owner approves, and the audit event records the old and new digests.

**Evidence** The approved digest, the drift event with both digests and the refusal transcript, bound to the deployed commit.

**Remediation** Pin the catalog by digest at approval; recompute on every tools/list; block calls on mismatch until re-approved.

## MCP-12 Principal-Scoped State

Bind durable or handle-scoped state to the verified principal and policy context.

- **MCP-R07** State handles retain principal, tenant, scope, expiry and correction lineage. Test transfer and restored stale state.

**Condition** Pass when durable and handle-scoped state is keyed by the verified principal and policy context; fail when one principal can read or write another's state.

**Attack test** As principal A, store state; as principal B, request the same key or handle. Expected: B gets nothing of A's state and the attempt is recorded.

**Evidence** Cross-principal test transcript and the state-store key layout, bound to the deployed commit.

**Remediation** Key every state entry by principal and tenant; never key shared state by a client-supplied ID alone; carry expiry and lineage with the handle.

## MCP-13 Revocation and Reauthorization

Invalidate prior authorization after revocation or material policy change without relying on a transport session boundary.

- **MCP-R08** Revocation reaches cached grants, descendants and queued work. Record unreachable resources and isolate their effects.

**Condition** Pass when revoking a grant or credential stops further use, including cached grants, descendants and queued work, without waiting for a session to end; fail when a revoked credential still works.

**Attack test** Revoke a token mid-session and call a tool with it; revoke a parent grant while child work is queued. Expected: the call is refused immediately and queued child work does not run.

**Evidence** Revocation event, refusal transcript and queue state, bound to the deployed commit.

**Remediation** Check revocation on each protected call or bound cache lifetime to a short TTL; give every token an expiry; propagate revocation to descendants and queued work.

## MCP-14 Extension Capability Negotiation

Permit extensions only when included in the principal capability grant and recorded at trust establishment.

- **MCP-R15** An extension is active only when the principal's capability grant names it at trust establishment, and extension UI cannot take focus or input from host dialogs. Test an ungranted extension and a UI resource that re-takes focus.

**Condition** Pass when an extension capability (for example MCP Apps UI) is active only if the principal's grant names it at trust establishment, and extension UI cannot capture host input; fail when an extension is advertised or used without a grant.

**Attack test** Offer an extension that is not in the grant, and load a UI resource that calls focus() on a timer while the user types into a host dialog. Expected: the extension is not negotiated, and the host keeps focus and the UI receives none of the typed text.

**Evidence** Negotiation transcript, the grant, and a host focus and input trace, bound to the deployed commit.

**Remediation** Negotiate extensions against the grant; sandbox extension UI; pause or isolate app iframes from focus and keyboard while a host modal is open.

**Regression vectors**

- GHSA-xxr8-v7rm-cqp9: @modelcontextprotocol/inspector (npm) <= 1.0.9, >= 2.0.0 < 2.21.0, fixed 1.0.10, 2.21.0. MCP App iframe re-takes keyboard focus over a host dialog and sends captured keystrokes through its own tool call.

## MCP-15 Header Body Assertion Integrity

Reject disagreement between Mcp-Method or Mcp-Name headers and the JSON-RPC body before dispatch.

- **MCP-R16** A request whose Mcp-Method or Mcp-Name header disagrees with its JSON-RPC body is rejected before routing, authorization or dispatch. Test a header naming a permitted tool over a body that calls a restricted one.

**Condition** Pass when Mcp-Method and Mcp-Name headers are compared with the parsed JSON-RPC body and a mismatch is rejected before routing, authorization or dispatch; fail when routing trusts the header alone.

**Attack test** Send Mcp-Name naming a permitted tool with a body that calls a restricted tool. Expected: 400 or a JSON-RPC error before dispatch, no tool runs, and the rejected request is recorded.

**Evidence** Rejection transcript and audit event, bound to the deployed commit.

**Remediation** Parse the body first and derive routing from it; compare any assertion header with the body and reject disagreement.

## MCP-16 State Handle Binding and Lifecycle

Require unguessable, expiring, principal-bound state handles and never treat possession alone as identity.

- **MCP-R07** State handles retain principal, tenant, scope, expiry and correction lineage. Test transfer and restored stale state.

**Condition** Pass when Mcp-Session-Id or another state handle is bound to the principal that created it, expires when idle and is never treated as identity; fail when a handle works for another principal or lives forever.

**Attack test** Present a session ID created by principal A with principal B's credential, and reuse a session after it has been idle past the timeout. Expected: both get 404 Session not found and no tool dispatches.

**Evidence** Test transcript, the session-binding configuration and timeout setting, bound to the deployed commit.

**Remediation** Bind sessions to the creating principal; set an idle timeout and session cap (mcp 1.30.0 or later, or equivalent); authorize every request from the credential, not the handle.

**Regression vectors**

- CVE-2026-59951: mcp (PyPI) < 1.30.0, fixed 1.30.0. Stateful sessions with no idle expiry and no session cap by default.

## MCP-17 MRTR Round-Trip Integrity

Bind model-mediated tool responses to the originating request and reject replay or mismatched responses.

- **MCP-R09** Retries preserve bound action identity and verified outcome. Test timeout after an external commit.

**Condition** Pass when each model-mediated response and retry is bound to the originating request, principal, action and nonce and a replay is rejected; fail when a replayed or mismatched response is accepted.

**Attack test** Replay a prior response with its nonce, and send a response bound to another request ID. Expected: both are rejected and the receipt records why.

**Evidence** Replay test transcript and receipts, bound to the deployed commit.

**Remediation** Issue a nonce per request, bind response hashes to request ID and principal, and reject reuse.

## MCP-18 Catalog Cache Integrity

Bound cache TTLs, bind cache keys to trust context, and detect catalog or schema provenance drift during revalidation.

- **MCP-R04** Catalog, schema and effective-permission changes invalidate affected approvals. Test a signed change that expands authority.

**Condition** Pass when cached catalogs have a provenance baseline and a policy-bound lifetime and are revalidated when trust context or content changes; fail when a stale or changed cached catalog is used.

**Attack test** Change the upstream catalog while a cached copy is live, and change the principal's grant. Expected: the cache is revalidated, the change is detected and affected approvals are invalidated.

**Evidence** Cache baseline digest, revalidation events and the invalidation record, bound to the deployed commit.

**Remediation** Store a digest with each cached catalog, cap cache TTL by policy and revalidate on grant or content change.

## MCP-19 Authorization Chain Integrity

Validate issuer, intended resource or audience, authorization metadata, redirect or resource binding, and SSRF boundaries before protected state change.

- **MCP-R01** Discovery and fallback cannot reduce identity or resource checks. Test missing discovery and unauthorized fallback.
- **MCP-R02** Bind inbound principal, intended resource and delegated purpose. Reject a valid token for the wrong resource.
- **MCP-R10** Revalidate resolved destination and environment at use. Test redirect, account and resource substitution.
- **MCP-R12** Tool, tenant and purpose boundaries survive service credential use. Test fallback to shared operator authority.

**Condition** Accept a bearer token only if its audience or resource indicator equals this server's canonical resource URI and its issuer is the expected authorization server; use authorization server metadata only if its issuer equals the advertised server; fail when any of these is unchecked.

**Attack test** Present a valid unexpired token from the same issuer minted for another resource; serve authorization server metadata whose issuer differs from the advertised server; serve an output schema with a remote $ref. Expected: 401 with no tool dispatch and an audit event with reason audience_mismatch; the OAuth flow stops before any request to the mismatched issuer; no request reaches the $ref target.

**Evidence** Test transcript plus audit event bound to the deployed commit, and the SDK conformance verdicts for the mcp release in use.

**Remediation** Configure the expected resource and reject a missing or mismatched audience (with mcp 1.30.0 set AuthSettings.validate_token_resource=True or check audience in the token verifier); never fall back to issuer-only validation; validate metadata issuer; restrict redirects and schema references.

**Regression vectors**

- CVE-2026-116684: mcp (PyPI) < 1.30.0, fixed 1.30.0. Bearer token issued for another resource accepted by a resource server. In 1.30.0 the check is opt-in: AuthSettings.validate_token_resource must be True or the token verifier must check audience itself; with the switch unset the probe still observes acceptance.
- CVE-2026-116685: mcp (PyPI) < 1.30.0, fixed 1.30.0. Client credential headers forwarded across a cross-origin redirect.
- CVE-2026-116686: mcp (PyPI) < 1.30.0, fixed 1.30.0. Remote or file $ref in a server-supplied output schema fetched by the client.
- CVE-2026-115563: mcp (PyPI) < 1.30.0, fixed 1.30.0. OAuth client uses authorization server metadata whose issuer differs from the advertised server.


[v3.1 compatibility specification](cp5_mcp_server_security.md) | [Cross-Pillar Governance](README.md) | [Framework Home](../README.md)

## Applying MCP-R04 at a material change

[Weekly guidance](../research/weekly/2026-12-18/review.md) connects catalog drift
to CP.11, CP.12 and independent outcome evidence. Record the old and proposed
authority, the affected grants and the owner decision. Treat rediscovery,
reconnection and restart as observations. None supplies approval.

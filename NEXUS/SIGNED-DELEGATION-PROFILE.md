# Signed Delegation Profile

[Documentation map](DOCUMENTATION.md) | [Tool Mandate](TOOL-MANDATE.md) | [Security policy](SECURITY.md)

![Status: Experimental SDK](https://img.shields.io/badge/Status-Experimental%20SDK-7B5EA7?style=flat-square)

**Status: Experimental SDK.** The profile identifier is
`nexus-delegated-operation/1`. The source SDK can sign and verify the wire
object. Hosted ingress, one-time consumption, and dispatch require host
integration and qualification.

A child agent can present one signed read request to the service responsible
for executing it. The service checks the same target, input, grant and cost
that were approved, even if another agent or protocol carried the task.

## Scope and ownership

| Component | Responsibility |
| --- | --- |
| NEXUS profile and SDK | Define the signed bytes, parse the closed payload, verify signature and enrolled caller binding, and expose a typed verification result. |
| Host application | Authenticate transport, enroll signers, resolve grants and policy, obtain approval, claim replay and budget, dispatch, reconcile, and retain receipts. |
| Tool Mandate and CAEL | Supply bounded grants and message context. Resolve grants from trusted storage and bind the exact associated CAEL bytes by digest. |

The first profile covers one named child, one parent edge, one read, one
destination, and one USD-micro ceiling. A request cannot establish a new
grant. The host issues a single-operation child grant before the child signs.
The host retains responsibility for the effect, independent of which agent
framework, planner, or gateway uses the SDK.

## Wire contract

1. Carry a single compact JWS alongside the associated CAEL message. Preserve
   both the JWS and the exact CAEL UTF-8 bytes across transport bridges. SHA-256
   over those CAEL bytes equals `lineage.message_sha256`. The receiver compares
   the message, parent, and task references against both the message and grant
   records before it uses any contextual field.
2. Use standard JWS signing input and unpadded canonical base64url encoding.
   Allow exactly `typ`, `alg`, and `kid` in the protected header. The
   values are `typ=nexus-delegated-operation+jws`, `alg=ML-DSA-65`, and an
   opaque `kid` with the same ASCII bounds as payload identifiers, scoped by
   enrollment. Use the RFC 9964 algorithm with a
   maintained library. Refuse unsupported algorithms, detached payloads,
   remote key references, and caller-provided verification keys.
3. Decode the header and payload as strict UTF-8 JSON. Require canonical
   bytes using the existing integer-only RFC 8785 subset. Require exactly
   three nonempty compact segments. The ingress limits are 16 KiB for the
   whole JWS, 1 KiB for the decoded header, and 8 KiB for the decoded payload.
   The existing strict decoder rejects duplicates and out-of-range integers.
   The [payload schema](schemas/delegated-operation-v1.schema.json)
   closes each object and bounds its fields.
4. Compare opaque identifiers exactly. Use verifier time in integer UTC epoch
   seconds. Require `issued_at <= now < expires_at` and
   `expires_at - issued_at <= 300` seconds. The request must fit inside the
   current grant, quote, and challenge windows, plus the approval window
   whenever a review record is required or supplied. A consumer may shorten
   the window.

JWS supplies the signing format. NEXUS supplies the claims and validation
rules. The profile uses a typed JWS object and does not depend on JWT claims.
[RFC 7515](https://www.rfc-editor.org/rfc/rfc7515.html),
[RFC 8785](https://www.rfc-editor.org/rfc/rfc8785.html),
[RFC 9964](https://www.rfc-editor.org/rfc/rfc9964.html)

## What the signature covers

| Group | Binding and owning source |
| --- | --- |
| Identity | Tenant, workspace, principal, operator, issuer, parent, child, recipient, and deployment audience. Compare tenant and workspace to authenticated ingress and current enrollment. The verifier maps the authenticated workload to the signed child and checks that the enrolled key belongs to that child and issuer. Compare both recipient and audience to expected local values. |
| Lineage | The signed message and parent message IDs, message digest, task, and parent and child grant IDs. Resolve the chain from trusted storage. Every request term must fit inside the effective intersection of organization, workspace, parent, and child authority. |
| Approved operation | Operation ID, tool and destination IDs, destination digest, provider account, credential revision, catalog and recipe digests, canonical input and goal digests, human decision reference, quote digest, currency, and ceiling in integer micros. |
| Freshness | Issue time, expiry, and a one-time challenge issued by the host for this tenant and operation. Scope operation and challenge consumption to the tenant. |

Use the signed destination ID only to resolve a configured destination.
Recompute its digest from the catalog-owned canonical descriptor, which binds
the exact method and route. Recompute the input, goal and quote digests from
the exact values the host evaluates and dispatches. Only execute the checked
operation with the checked credential revision. A changed target, recipe, or
input needs a new bound decision.

Apply the live approval policy even when `review_id` is null. When policy
requires human approval, verify a matching, unexpired, unconsumed approval
before reservation. A null `review_id` can proceed only if current policy
explicitly requires no human approval. Validate any supplied review record
against the operation and its validity window.

Resolve the authoritative quote and compare its maximum total debit,
including fees, in integer USD micros. Require the amount to fit the signed
`ceiling_micros` and every applicable per-call and remaining budget cap.
A zero signed ceiling permits only a zero maximum debit. Refuse if the
quote lacks a firm maximum, uses another currency, or no longer matches the
signed digest. Reserve against the checked maximum and recheck the quote and
cap before dispatch.

## Verification and dispatch

| Order | Gate | Required result |
| --- | --- | --- |
| 1 | Authenticate ingress | Trusted transport supplies a canonical workload identity, operator-resolved tenant and workspace, and local audience. |
| 2 | Decode and verify | Parse under limits. Resolve one key by tenant, workspace, child, issuer, and key ID. Check signature, identity, audience, expiry, and key state. |
| 3 | Establish scope | Resolve current grants and all source records. Reject broader or missing authority, stale records, and unknown policy results. |
| 4 | Claim approval and reserve | Apply current admission and approval policy. Check the quoted maximum against the signed ceiling and current caps. Atomically bind the challenge, one-shot child grant, operation and any applicable approval to one reservation. |
| 5 | Dispatch once | Recheck the current grant, revocation, account, quote, cap and reservation at the dispatch boundary. After uncertain dispatch, reconcile against the original operation before any further action. |

The SDK result describes verification at a particular trust revision. It
carries no permission to dispatch. Deployment policy distinguishes refusal
from unavailable trust or state. Either outcome stops the delegated path.
Legacy CAEL signature markers, an absent SDK, a route match, and advisory
model output supply no authorization.

### Use the SDK

Install the source SDK with `pip install "./NEXUS[pq-evidence]"`. Import
`sign_delegated_operation` and `DelegatedOperationVerifier` from
`nexus_sdk.delegated_operation`.

| SDK interface | Supply | Expect |
| --- | --- | --- |
| `sign_delegated_operation` | Closed payload, original CAEL bytes, opaque key ID, operator-controlled signer, and its pinned raw ML-DSA-65 public key | Compact JWS bytes after verification against the pinned key. Errors expose a stable reason. |
| `DelegatedOperationVerifier` | Enrollment resolver, clock and freshness policy | A verifier configured by the host. Default freshness is 30 seconds. Values from 1 to 300 seconds are supported. |
| `verify` | Compact JWS, original UTF-8 CAEL bytes up to 64 KiB, and `AuthenticatedDelegationContext` from ingress and local configuration | `VERIFIED`, `REFUSED`, or `UNAVAILABLE`. Successful evidence includes immutable terms, the request digest, verification time, and key and enrollment revision. |

Use `result.status is DelegationStatus.VERIFIED` to advance to the host's
current-authority checks. A successful SDK verification records the hash of
the exact CAEL byte sequence. The host still validates the CAEL message and
compares its contextual fields with the signed terms and trusted grant.
Ordinary logs should use the status and reason only.

### Enrollment and privacy

The signer is operator-controlled and receives a request to sign, with no
export of private key material. The verifier receives key records from a
configured, verifier-owned source. Each record binds one key and algorithm
to its identity, tenant, workspace, validity window and revocation state.
Require an active record at verification and an issue time inside its
validity window. Rotation uses distinct key IDs. Unknown, ambiguous,
revoked, or stale enrollment stops the request. Recheck active trust at the
host's dispatch boundary. The deployment sets a bounded freshness limit
and records the trust revision actually used.

The resolver receives the full tenant, workspace, workload, child, issuer,
and key ID binding. Return `None` if a unique record cannot be established.
Report outages by raising an exception. Set a deadline on any network
lookup and preserve the original observation timestamp across cache hits.
Treat issuer and key IDs as opaque selectors inside the configured trust
store. The signature check follows lookup. Keep trust endpoints in verifier
configuration and independent of request selectors.

The companion contains opaque identifiers and digests. Keep credentials,
raw arguments, provider responses, and the signed request itself out of
ordinary application logs. Bind evidence and lookup permissions to the
tenant. Restrict access to digests of sensitive inputs, which can still
reveal information through guessing. A permitted evidence export records
decision, effect and settlement proofs separately.

## PR sequence and acceptance

| PR | Scope | Exit evidence |
| --- | --- | --- |
| 1 | Public NEXUS contract and SDK. | Source signer and verifier, clean wheel, two-runtime wire probe, and synthetic enrollment, rotation, revocation, and outage tests. |
| 2 | Host ingress and scoped delegation. | Positive authenticated read, denial for mismatched tenant, audience, account and grants, two-process replay protection across restart, and no dispatch after offboarding. |
| 3 | Host approval, reservation and recovery. | Prove shared sibling limits, single-use approval, a policy-permitted null review, refusal of a matching quote above the signed ceiling, dispatch-time recheck, and recovery without duplicate effects. |
| 4 | Host receipts and operator handoff. | Tenant-isolated evidence, independent outcome verification, compatibility, performance and rollback. |
| 5 if needed | Corrections from independent assessment. | Retest findings on the exact candidate and record remaining risks with an owner. |

Acceptance exercises field substitutions with synthetic identities and
operation records. Real ingress and dispatch evidence belongs to the host
integration.

### Run the offline wire probe

Install the current source SDK with its `pq-evidence` extra and JSON Schema
support. Use Node.js 24.8 or later with ML-DSA support.

```bash
python -m pip install "./NEXUS[pq-evidence]" jsonschema
python -I NEXUS/examples/signed-delegation/verify_interop.py
```

The probe checks SDK and schema agreement, compares JWS signing input produced
by Python and Node, and verifies a synthetic signature in both directions.
It passed with Python 3.12 and cryptography 51.0.1, and Node.js 24.19.0.
Both runtimes use OpenSSL. Enrollment and gateway behavior require separate
tests. [Probe source](examples/signed-delegation/verify_interop.py)

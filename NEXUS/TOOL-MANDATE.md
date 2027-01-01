# Tool Mandate and Durable Tool Budgets

For the signed wire binding between a child agent and one operation, see the
[Signed Delegation Profile](SIGNED-DELEGATION-PROFILE.md).

**Status: Experimental (contract) and Reference (stores). Not production-assured.**
Plane: agent-to-tool. The Tool Mandate object is included in [SDK 0.6.2](RELEASE-NOTES-v0.6.2.md). The strict wire reader is in unreleased SDK source.

An agent that calls metered tools through a tool broker spends money on every
call. This page describes four pieces that let a deployment decide each
metered tool call before any spend, and keep the spend record across restarts:

| Piece | Module | What it decides |
| --- | --- | --- |
| Tool Mandate (`nexus-tool-mandate/0.1`) | `nexus_sdk.tool_mandate` | Which tools or broker jobs, at which price class, within which caps, currency and time window |
| Argument deny-list | `GuardianPolicy(denied_arguments=...)` | Argument names a tool call must never carry (`ARG_FORBIDDEN`) |
| Content intent hash | `content_intent_hash(tool_id, input)` | Whether two calls ask for the same answer |
| Durable partition store and ledger | `nexus_sdk.payments.sqlite_partition_store` | Atomic allocation, reservation and settlement that survive a restart |

## Issue a mandate

A mandate is the record of what a human issuer approved. Its `sha256` is the
SHA-256 of the [RFC 8785](https://www.rfc-editor.org/rfc/rfc8785) canonical
JSON of every other field, so any later record that cites the digest cites
exactly these terms. Amounts are integers in micro-units (one millionth of the
currency's major unit) of one ISO 4217 currency. Floats are refused.

```python
from nexus_sdk import ToolMandate

mandate = ToolMandate.issue(
    mandate_id="mandate-example-0001",
    issuer_id="issuer-example",
    approval_ref="approval-record-example-0001",
    currency="USD",
    per_call_cap_micros=20_000,      # 0.02 USD
    total_cap_micros=100_000,        # 0.10 USD
    calls_max=5,
    valid_from="2026-12-17T00:00:00Z",
    valid_until="2026-12-17T06:00:00Z",
    allowed_tools=[
        "tool-broker.run:job:company.search:<=10000",  # job, price class 0.01 USD
        "page-reader.fetch",                             # exact endpoint
    ],
    denied_args={"page-reader.fetch": ["injectPageScript"]},
)
ToolMandate.from_dict(mandate.to_dict())  # strict validation, digest check
```

The JSON Schema is [`schemas/tool-mandate-v0.1.schema.json`](schemas/tool-mandate-v0.1.schema.json).
Schema validation checks shape only. `ToolMandate.from_dict` also checks the
digest, that the per-call cap does not exceed the total, and the time order.

## Read a mandate from the wire

In the current SDK source, pass the original UTF-8 request bytes to
`ToolMandate.from_json()`. NEXUS rejects duplicate object members before
checking the existing schema version and digest. Use
`require_canonical=True` when your wire contract requires the exact canonical
bytes. The default also accepts JSON whitespace and different member order.

```python
from nexus_sdk import ToolMandate

mandate = ToolMandate.from_json(request_bytes, require_canonical=True)
```

Applications with other schemas can use
`nexus_sdk.wire_json.decode_wire_json()` and `canonical_json()`. The decoder
accepts up to 64 KiB, 32 levels below the root and 10,000 values including
containers. It rejects floating-point numbers, integers outside the I-JSON
safe range, malformed UTF-8, and lone surrogates. Apply your schema and verify
the sender's identity and current authority separately. Log the outcome with
an operator-owned reason code and keep the original payload out of logs.

A valid digest proves the terms are intact. It does not prove that the issuer
was entitled to approve them or that `approval_ref` resolves to a real
approval. Signing the mandate and verifying the issuer belong to the deployment.

## Grant by endpoint, job or price class

`allowed_tools` accepts three grant forms. Each is additive to exact endpoint
identifiers; the existing capability and OPA grant model is unchanged.

| Grant | Covers |
| --- | --- |
| `page-reader.fetch` | That exact endpoint id only |
| `tool-broker.run:job:company.search` | That broker job at any price within the mandate caps |
| `tool-broker.run:job:company.search:<=10000` | That broker job when the quoted unit price is at most 10000 micros |

A job that no grant covers, or a call above the job's price class, is denied
with `SCOPE_OVERFLOW` (plus `TOOL_NOT_IN_MANDATE` or `PRICE_CLASS_EXCEEDED`).
A job grant never covers an endpoint id, and an endpoint grant never covers a job.

## Decide a call before spend

```python
from nexus_sdk import evaluate_tool_call

decision = evaluate_tool_call(
    mandate,
    tool_id="tool-broker.run:job:company.search",
    arguments={"domain": "example.com"},
    price_micros=8_000,          # quoted by the broker before the call
    currency="USD",
    spent_micros=ledger_spent,   # from the authoritative ledger, never the agent
    calls_used=ledger.calls_used,
)
if not decision.allowed:
    refuse(decision.reason_codes)
```

Every failing condition is reported. Reason codes:
`SCOPE_OVERFLOW`, `TOOL_NOT_IN_MANDATE`, `PRICE_CLASS_EXCEEDED`, `PRICE_UNKNOWN`,
`ARG_FORBIDDEN`, `ARGUMENTS_INVALID`, `TOOL_ID_INVALID`, `CURRENCY_MISMATCH`,
`PER_CALL_CAP_EXCEEDED`, `TOTAL_CAP_EXCEEDED`, `CALLS_EXHAUSTED`,
`MANDATE_NOT_YET_VALID`, `MANDATE_EXPIRED` and `CLOCK_INVALID`. An unknown price
is a denial, not a zero.

## Deny named arguments in Guardian

`GuardianPolicy` accepts a per-tool deny-list. The rule runs before argument
inspection and before any reservation, so a forbidden option never reaches a
broker or a ledger.

```python
from nexus_sdk import GuardianPolicy

policy = GuardianPolicy(denied_arguments=mandate.denied_args)
# A call to page-reader.fetch that carries injectPageScript, at any depth,
# in any letter case, or with a null value, returns DENY with ARG_FORBIDDEN.
```

Use `"*"` as the tool name to deny an argument for every tool. Arguments deeper
than the inspection bound return `ARGUMENTS_UNINSPECTABLE` rather than passing.
Without a deny-list, Guardian behavior is unchanged.

## Detect a duplicate paid answer

`content_intent_hash(tool_id, input)` is
`sha256(tool_id + "|" + JCS(input))`. Two calls with the same tool and the same
logical input produce the same hash, whatever the key order. Pass it to the
durable ledger when reserving.

## Keep budgets across restarts

`SQLiteAtomicPartitionStore` implements the same `allocate` contract as
`InMemoryAtomicPartitionStore`. `SQLitePartitionBudgetLedger` implements the
same reserve, commit, release, lookup and remaining-budget operations as
`PartitionBudgetLedger`, and adds `settle` (an alias of `commit`),
`settled_for_content_intent` and `calls_used`. Both use only the Python
standard library.

```python
from nexus_sdk.payments import (
    BudgetPartitionIssuer, SQLiteAtomicPartitionStore, SQLitePartitionBudgetLedger,
)

issuer = BudgetPartitionIssuer(store=SQLiteAtomicPartitionStore(path), authenticator=signer)
partition = issuer.issue(parent_scope_id=mandate.mandate_id, decision_point_id="gateway-1",
                         currency="USD", parent_ceiling_minor=mandate.total_cap_micros,
                         partition_ceiling_minor=mandate.total_cap_micros,
                         expires_at=mandate.valid_until)
ledger = SQLitePartitionBudgetLedger(path, partition=partition,
                                     decision_point_id="gateway-1", authenticator=signer)
reservation = ledger.reserve(transaction_intent_id=call_id, amount_minor=8_000, currency="USD",
                             content_intent_hash=decision.content_intent_hash,
                             mandate_sha256=mandate.sha256)
ledger.settle(reservation.reservation_id, settlement_id=broker_receipt_id)
```

Behavior that the tests pin:

- Every mutation runs in one `BEGIN IMMEDIATE` transaction. Concurrent writers,
  in threads or in separate store objects on the same file, cannot allocate
  above the parent ceiling or reserve above the partition ceiling.
- A restarted process sees every allocation and reservation. A reservation that
  would exceed the remaining budget is still refused after restart.
- A second reservation for a content intent that is already settled raises
  `DuplicateContentIntentError` with `reason_code="DUPLICATE_SETTLED"` and the
  earlier reservation, so the caller can read back the earlier result instead
  of paying again. An open reservation for the same intent raises
  `DUPLICATE_IN_FLIGHT`; releasing it allows a retry.
- A partial unique index allows one settled reservation per content intent per
  partition, so the database refuses a second settlement even from a writer
  that skipped the Python check.
- A partition presented with an id that is already stored with different terms
  is refused.

Amounts are integers in the unit the partition issuer fixed. Payment flows use
minor units; mandate-governed tool calls use micro-units. The `*_minor` names
are kept for interface parity with the in-memory ledger.

## Limits and residual risk

- Both stores are **Reference**: one SQLite file on one host. Backup,
  replication, access control and an availability decision remain the
  operator's. Cloning a partition's ledger file across hosts breaks the
  one-authoritative-ledger contract in the
  [Sovereign Payment Gateway](payments/SOVEREIGN-GATEWAY.md#shared-budget-authority).
- The mandate digest is integrity, not authenticity. Without an issuer
  signature, anyone who can write the mandate can rewrite it and its digest.
- The price used for a decision is the broker's quote. A broker that charges
  more than it quoted needs reconciliation against its receipt.
- The canonical JSON implementation covers the integer-only subset used here.
  It refuses floats instead of serializing them.
- No AI SAFE2 conformance, production readiness or release is claimed by this
  page.

## Related

- [Agent runtime evidence record mapping (proposal)](../docs/AGENT-RUNTIME-EVIDENCE-MAPPING.md)
  shows how mandate, reservation and settlement fields could appear in a
  signed per-call evidence record, and how that record maps to AI SAFE2
  controls and external standards.
- [Provider-text scan](../safe2/docs/PROVIDER-TEXT-SCAN.md) checks the text a
  tool provider returns before an agent reads it.

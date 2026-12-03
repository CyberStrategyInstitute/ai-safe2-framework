# Skill Admission Receipts

Status: implementation design for SAFE2 CLI source version 1.1.0.

## Decision boundary

`safe2 gate skill` remains a bounded static inspection. Skill admission adds a
separate promotion decision that binds an exact package, a named reviewer
authorization, an admission policy, invocation conditions, and a maximum
capability envelope. Neither operation certifies that a skill is safe.

The admission workflow is provider-neutral:

1. Keep a candidate outside every live skill or plugin directory.
2. Inventory every regular file without executing or loading the package.
3. Run the strict native skill gate over the same package.
4. Review the inventory, findings, requested invocation conditions, dependency
   locks, and capability envelope.
5. Record an authorization source that names the reviewed package digest.
6. Issue a signed admission receipt only if the current bytes still match the
   reviewed digest and the strict gate passes.
7. Before installation, loading, update, or invocation, verify the receipt,
   signer trust, expiry, revocation state, exact current bytes, and requested
   runtime capabilities.

An integration that cannot mediate the install, load, update, or invocation
boundary can use the receipt as evidence, but cannot claim enforcement.

## Command surface

```text
safe2 admission inventory CANDIDATE --output inventory.json
safe2 admission issue SOURCE CANDIDATE --private-key signer.pem --output receipt.json
safe2 admission verify RECEIPT CANDIDATE --trust-store trust.json \
  --revocations revocations.json
safe2 admission verify RECEIPT CANDIDATE --trust-store trust.json \
  --revocations revocations.json --runtime-request invocation.json
```

`inventory` produces an unsigned, deterministic inventory. `issue` requires an
Ed25519 private key and a source record whose `reviewed_package_digest` matches
the current inventory. `verify` requires an explicit trust store. A public key
embedded in a receipt is not a trust anchor.

## Fail-closed rules

Admission fails when any of these conditions apply:

- inventory coverage is incomplete, a symbolic link is present, a path is
  unsafe, or a file exceeds configured bounds;
- `SKILL.md` is absent;
- the strict static gate does not return `APPROVE`;
- any binary or unsupported-encoding file remains in the candidate;
- the reviewed digest does not match the current package digest;
- reviewer authorization is missing, expired, or not yet valid;
- the signature or trust-store binding is invalid;
- the receipt or trusted signing key is expired, revoked, or not yet valid;
- a current file is added, removed, or changed;
- the runtime request asks for a provider, harness, trigger, network host,
  filesystem scope, process execution, credential access, browser access, MCP
  tool, or side-effect class outside the receipt envelope.

These rules intentionally make an embedded executable unadmissible until a
separate, explicit binary-analysis contract and policy exist. Removing or
rewriting the executable into a reviewed derivative is the supported first
release path.

## Contract separation

The CLI owns portable local contracts and verification. A hosted Skill
Onboarding service may quarantine imports, create a remediated derivative,
collect independent scanner evidence, retain a transparency record, and expose
MCP or control APIs. The service must not weaken the CLI contracts or treat its
own model-facing MCP call as human approval.

Receipt types remain distinct:

- scan evidence describes observations;
- an admission receipt binds reviewed bytes and a maximum capability envelope;
- a runtime receipt records a particular mediated invocation;
- a transparency receipt proves log inclusion or checkpoint state.

One receipt must not be relabeled as another.

## Security and evidence limits

- A digest proves byte equality, not benign behavior.
- A valid signature proves control of a trusted key, not reviewer competence.
- Static approval does not test external URLs, future downloads, or runtime
  behavior.
- Capability verification is effective only when the harness or an external
  enforcement component denies requests that fail verification.
- Local revocation files and trust stores require their own controlled update
  process. This command verifies their declared state but does not distribute
  them.
- Hosted transparency, detonation, publisher identity proof, billing, and
  marketplace listing are outside this CLI change.

## Recovery

Disable the admission integration, revoke affected receipt identifiers or
signing keys, remove the promoted package from live harness directories, and
restore the last reviewed package whose bytes still verify. Reverting the CLI
change does not remove already installed skills.


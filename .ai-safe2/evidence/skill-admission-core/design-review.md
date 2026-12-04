# Design and threat-model review

The implemented contracts cover complete file inventory, review source,
admission receipt, trust store, revocation state, runtime request, and
verification result. Ed25519 signatures bind the receipt body. The verifier
requires current external trust and revocation inputs plus an exact current
package inventory.

The CLI never installs, loads, or invokes a skill. Every output fixes
authorization to false. A valid receipt means the reviewed bytes and declared
conditions match; it does not prove safety, compliance, publisher identity, or
runtime enforcement.


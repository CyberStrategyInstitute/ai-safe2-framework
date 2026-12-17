# Security review

This is an author self-review, not an independent security assessment.

The implementation keeps inventory, static scan, human review, signed
admission, runtime-envelope evaluation, and host enforcement as separate
states. It rejects unsafe paths, non-regular entries, hard links, path
collisions, incomplete coverage, unsupported active content under the strict
gate, untrusted signatures, invalid validity windows, stale revocations,
policy mismatch, byte drift, invocation mismatch, and capability escalation.

Issuance and verification inventory the candidate before and after scanning.
A concurrent mutation changes the result to denial. Trust stores and revocation
state are external inputs and cannot be learned from the candidate or receipt.

Residual risk remains in human review quality, signer and trust-store custody,
revocation distribution, scanner coverage, external dependencies, and the host
integration that must enforce verification immediately before each protected
action.


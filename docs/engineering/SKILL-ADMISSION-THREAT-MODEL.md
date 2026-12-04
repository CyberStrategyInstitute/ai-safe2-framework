# Skill Admission Threat Model

Status: design-time threat model. It is not penetration-test evidence or a
production conformance claim.

## Protected decisions

The protected actions are installing, updating, loading, and invoking an agent
skill. The protected objects are the complete skill package, its admission
receipt, trusted signing keys, revocation state, invocation conditions, and
maximum capability envelope.

## Trust boundaries

1. Untrusted package to quarantine inventory.
2. Inventory and scan evidence to human review.
3. Human review source to receipt signer.
4. Receipt, package, trust store, and revocations to verifier.
5. Verification result to the harness or external enforcement point.
6. Model-facing MCP tools to a separate control API for promotion or policy
   changes.

## Primary threats and required responses

| Threat | Required response |
| --- | --- |
| Prompt injection in `SKILL.md` or supporting files | Scan every text file, preserve findings, require strict approval, and never load the candidate into an agent context during admission. |
| Executable, DLL, archive, unsupported encoding, or polyglot content | Fail admission until an explicit analyzer and policy can produce reviewable evidence. |
| Path traversal, symbolic links, junctions, hard-link substitution, or special files | Resolve a bounded root, reject symbolic links and non-regular entries, inventory relative POSIX paths, and re-read at issuance and verification. |
| Time-of-check to time-of-use replacement | Inventory before scanning, re-inventory after scanning, deny if the complete inventories differ, bind the stable digest, and require the enforcing integration to verify immediately before the protected action. |
| Added, removed, renamed, or changed files after review | Recompute the complete inventory and reject any mismatch. |
| Forged or self-signed admission receipt | Require Ed25519 verification against an external trust store and policy-bound key identifier. |
| Stolen, expired, or revoked signing key | Enforce key validity windows and revocation records. Key custody and distribution remain operator responsibilities. |
| Reviewer approves different bytes | Require the review source to name the package digest and fail issuance on mismatch. |
| Capability escalation at runtime | Require the runtime request to be equal to or narrower than the signed envelope. Unknown capability fields fail validation. |
| Trigger hijacking or overbroad automatic invocation | Bind allowed providers, harnesses, and exact or prefixed trigger conditions. Empty broad defaults are not inferred. |
| Model-facing tool promotes its own candidate | Keep promotion, trust-store changes, key changes, and policy changes outside the model-facing MCP authority. |
| Replay of an old but valid receipt | Enforce package digest, validity windows, receipt revocation, policy identifier, and current trusted-key state. |
| Malicious revocation or trust-store downgrade | Treat those files as separate controlled inputs. The verifier never learns trust from the candidate or receipt. |
| Denial of service through package size or file count | Apply explicit file-count, per-file, and total-byte limits and report incomplete coverage as failure. |
| False assurance from a PASS or valid receipt | Emit explicit limitations and never claim safety, conformance, deployment, or authorization beyond the named admission conditions. |

## Residual risk

Static inspection cannot establish runtime behavior, external dependency
behavior, publisher identity, or absence of dormant logic. A valid receipt can
still bind a harmful package if review, policy, or signing-key custody fails.
Runtime restrictions require a real enforcement point. The first release does
not detonate code or deeply analyze PE, ELF, Mach-O, DLL, archive, or container
content, so such packages fail closed instead of receiving weaker approval.


# Skill Onboarding integration

AI SAFE2 Skill Onboarding is a local-first quarantine, remediation, admission,
and verification workflow for agent skills. Its hosted MCP surface exposes
read-only case and receipt status; owner and service mutations remain on a
separate authenticated control API.

## What the profile adds

The bundled preview profile routes changes according to the boundaries that can
alter whether untrusted instructions cross into an agent runtime:

- quarantine, inventory, path safety, and source preservation;
- prompt-injection and active-content handling;
- admission receipts, trust, expiry, revocation, and capability envelopes;
- model-facing MCP and separate control authority;
- identity, tenancy, replay, idempotency, and migrations;
- provider packages, OAuth metadata, offline packages, and dependencies.

Changes to those boundaries route to `critical`. Ordinary implementation and
test changes route to `enhanced`. Documentation outside public policy and
provider surfaces remains `standard` unless mixed with a higher-risk path.

## Evidence boundary

Developer Workflow routes the repository change and records what evidence is
present for the exact revision. It does not admit a skill. SAFE2 CLI owns the
exact-byte admission receipt, and the host integration owns the protected
install, load, update, or invocation action.

A rewriting skill may create a reviewable derivative. It cannot approve its own
output, select its trust root, widen its capability envelope, or treat an MCP
response as authorization.

## Current status

- Profile status: bundled preview with local routing fixtures and partial
  external adoption evidence.
- External private-repository canary: a guarded product routed separate
  standard, enhanced, and critical changes from one baseline. The canary required
  manual exact-head dispatch, evidence attachment, decision reevaluation, and a
  pinned source repair for the public admission dependency. See the
  [canary summary](../../evidence/product-canary-2026-12-02/README.md).
- Historical canary evidence: public AI SAFE2 CLI 1.1.0 was checked against its
  PyPI SHA-256.
  Its metadata omits the `admission` extra and its files omit
  `safe2.admission`. The canary's pinned-source repair supports its own
  test run. Keep the clean public install pending until a published wheel
  passes an admission import and invocation check in an isolated environment.
- Hosted service and provider acceptance: not tested.
- Production identity, signing-key custody, revocation distribution, retention,
  billing, and deployment: not configured by this profile.

Repositories adopting the profile must pin the Developer Workflow source
revision, preserve local adaptations, and retain the previous known-good
configuration for rollback.


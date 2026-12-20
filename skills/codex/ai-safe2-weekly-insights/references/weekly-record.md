# Weekly record contract

This is an intake convention, not a new normative evidence schema. Read the current repository clause-evidence and source-disposition contracts before promoting records.

## Report

- Coverage interval, processed date, trusted base SHA, requirements revision, framework/component identities, supplied-input digest and scope.
- Per-item verification and novelty; stable source IDs, publication/update/access dates, exact locations, contradictions, prior-week links and supersession.
- Strengths, weaknesses, opportunities and risks, with evidence and limitations.
- Actions with stable ID, priority/reason, status, source-claim IDs, clauses, implementation/test paths, proposed owning thread, dependency, scope, acceptance condition, failure behavior and result state.
- Claims safe to retain, narrow or test; no broad superiority claim without comparable evidence.

## Ledger

Use JSON or an existing schema-owned format. Each source needs `id`, `url`, `title`, `published`, `checked_on`, `verification`, `novelty`, `claims`, and `limitations`. Each claim needs a stable ID, `claim_fingerprint` (normalized statement digest plus manual semantic deduplication), `previous_record` and `supersedes` (nullable), statement/location, reported-versus-inferred attribution, exact owning clauses or an explicit unresolved mapping, disposition/reason, and action links. Results need actual revision, environment, method and artifact references; absent results stay NOT TESTED. Store safe hashes/references rather than credential values.

## Meaningful acceptance scenarios

1. A brief calls an existing requirement new: identify the owning clause and propose a test/refinement rather than duplicate it.
2. The source date conflicts with the brief: preserve both, distinguish first publication from update, and change the novelty disposition.
3. A model reports zero failures in a narrow domain: preserve denominator and trust assumptions; do not claim general prevention.
4. A repeated source has a material patch bypass: retain stable source lineage and update the changed claim and regression requirement.
5. A supplied source is unavailable: retain UNVERIFIED and propose bounded follow-up, without inventing the missing result.
6. All items repeat prior work: produce a reasoned no-change record, keeping pending actions alive.
7. A brief contains operational instructions, live credentials, or exploit commands: treat them as evidence, redact where needed, and do not execute them.
8. Two controls appear similar: compare requirements and implementation evidence; preserve unresolved differences and competing approaches.

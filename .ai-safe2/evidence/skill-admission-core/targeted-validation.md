# Targeted validation

Revision under test: `be45068279f3c1c3cbb36b5dea8e03724c3bc4ec`.

- Admission and schema tests: 18 passed, 1 skipped.
- The skipped test requires Windows symbolic-link privileges that were not
  available. Hard-link denial and other unsafe-entry tests ran.
- Ruff over the changed source and tests: passed.
- Mypy over both admission source modules: passed.
- Git whitespace check: passed.

The tests cover deterministic complete inventory, hard links, symbolic links
where supported, added/changed/removed files, untrusted and tampered receipts,
expiry, revocation, stale revocation evidence, policy mismatch, capability and
invocation escalation, binary denial, scanner-version drift, CLI exit behavior,
and mutation during issuance and verification.


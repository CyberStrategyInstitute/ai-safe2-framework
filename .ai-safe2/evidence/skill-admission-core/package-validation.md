# Installed package validation

Revision under test: `be45068279f3c1c3cbb36b5dea8e03724c3bc4ec`.

- Source distribution and wheel built successfully.
- `ai-safe2[admission]==1.1.0` installed into a new Python environment with 27
  resolved packages.
- `safe2 admission --help` exposed inventory, issue, keygen, and verify.
- `safe2 admission keygen` created a new Ed25519 private and public key pair.

The generated test key stayed in the temporary qualification environment and
is not committed or trusted for production.


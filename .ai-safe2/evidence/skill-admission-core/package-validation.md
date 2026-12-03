# Installed package validation

Revision under test: `798d31f6af363d261a8d4e2f68b5a4cd76ed7ebf`.

- Source distribution and wheel built successfully.
- `ai-safe2[admission]==1.1.0` installed into a new Python environment with 27
  resolved packages.
- `safe2 admission --help` exposed inventory, issue, keygen, and verify.
- `safe2 admission keygen` created a new Ed25519 private and public key pair.
- Installed-wheel qualification imported `safe2.admission`, required the
  `admission` extra in distribution metadata, and exercised the public
  admission command from outside the source checkout.
- Release-selection, publication, admission, and schema tests completed with
  56 passed and one platform-dependent skip. Changed release qualification
  files passed Ruff.
- The post-publication smoke installer now resolves runtime dependencies from
  the selected package index. It no longer uses `--no-index`, which caused the
  CLI 1.1.0 verification job to reject its already-published wheel when
  `anyio` was unavailable in the empty environment.

The generated test key stayed in the temporary qualification environment and
is not committed or trusted for production.


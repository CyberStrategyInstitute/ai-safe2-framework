# AI SAFE² CLI: Unreleased Changes

These changes are in source after CLI 1.2.0. They have not been published, and
no version number has been assigned. Maintainers move them into the next
versioned release notes when a release is cut.

## Added

- `safe2 scan text PATH [-o json] [--allow-host HOST]`: a provider-text scan
  for data an agent is about to read. It reports `COMMAND_IN_DATA`,
  `AGENT_INSTRUCTION`, `CREDENTIAL_PATTERN`, `OFF_ALLOWLIST_URL`,
  `HIDDEN_UNICODE` and `COVERAGE_GAP` findings with a gate verdict of
  `APPROVE`, `HOLD` or `DENY`. Schema: `safe2.provider-text-scan.v1`.
- `safe2 gate skill PATH -o json`: machine-readable gate output with `gate`,
  `findings[]` and `coverage`. Schema: `safe2.skill-gate.v1`. Exit codes are
  unchanged.

## Changed

- TG-013 reports HIGH instead of CRITICAL when an environment variable is used
  only as a local file path, or when every URL on the line is loopback. All
  other TG-013 matches stay CRITICAL.
- TG-010 explains loopback endpoints as "local service only". Severity is
  unchanged.

See [Provider-text scan and machine-readable skill gate](docs/PROVIDER-TEXT-SCAN.md).

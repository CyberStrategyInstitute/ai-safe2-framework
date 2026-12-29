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
- Project scans run five new CP.5.MCP construct checks (MCP-1 Python sinks,
  MCP-3 false effect annotations, MCP-11 runtime catalog mutation, MCP-12
  unscoped shared state, MCP-13 credentials without expiry). Scan metadata adds
  `advisory_controls` and `mcp_profile_static_coverage`.
- `safe2 schema` lists `mcp-profile-v3.5`, the contract for the MCP profile's
  per-control condition, attack test, evidence and remediation fields.
- `safe2 dependencies audit` maps MCP SDK advisories to MCP-4 and MCP-R17, and
  maps GHSA-wmqp-mjqx-wrvr and GHSA-xxr8-v7rm-cqp9 to their MCP controls.

## Changed

- TG-013 reports HIGH instead of CRITICAL when an environment variable is used
  only as a local file path, or when every URL on the line is loopback. All
  other TG-013 matches stay CRITICAL.
- TG-010 explains loopback endpoints as "local service only". Severity is
  unchanged.
- CP.5.MCP keyword-presence rules are now advisory. Their findings are still
  reported, marked `advisory: true`, but no longer lower the project score or
  appear in `controls_failed`, so scores for MCP projects can rise. A missing
  advisory hit is not evidence of conformance.

See [Provider-text scan and machine-readable skill gate](docs/PROVIDER-TEXT-SCAN.md).

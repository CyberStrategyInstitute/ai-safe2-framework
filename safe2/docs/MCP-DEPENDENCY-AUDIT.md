# MCP dependency advisory evidence

[CLI guide](../README.md) | [MCP profile](../data/mcp-profile-v3.5.json) | [Security policy](../../SECURITY.md)

## Scope

`safe2 dependencies audit` runs or imports advisory-provider output. It keeps
dependency advisories separate from source-pattern findings and maps relevant
advisory identifiers to AI SAFE² controls for triage. The mapping does not prove
that a deployment is exploitable, remediated, or conformant.

## Current MCP advisory mapping

Each MCP advisory maps to the profile controls whose `regression_vectors` name it
in [the MCP profile](../data/mcp-profile-v3.5.json). MCP SDK and transport
advisories also map to **MCP-R17**, the deploy-time clause that requires the
resolved dependency set to be checked against an advisory feed (pip-audit, npm
audit or OSV), with each advisory mapped to its MCP control and core controls
P2.T3.10 and P5.T9.4. `tests/test_mcp_profile_contract.py` keeps the profile and
this mapping in agreement.

| Advisory | Failure mode | Triage mapping | Behavioural evidence |
| --- | --- | --- | --- |
| CVE-2026-59951 | Stateful sessions have no idle expiry and no cap by default | P5.T9.4, MCP-4, MCP-8, MCP-16, MCP-R17 | Probe: an idle default session still answers after 31 virtual minutes on 1.29.0 and returns 404 on 1.30.0 |
| CVE-2026-116685 | Cross-origin redirect forwards custom credential headers | P5.T9.4, MCP-4, MCP-6, MCP-9, MCP-19, MCP-R10, MCP-R17 | Probe: X-Api-Key reaches another origin on 1.29.0, not on 1.30.0 |
| CVE-2026-116684 | Bearer token resource binding is not checked | P5.T9.4, MCP-4, MCP-19, MCP-R02, MCP-R17 | Probe: a same-issuer token for another resource gets 200 on 1.29.0 and 401 on 1.30.0 with `validate_token_resource=True` |
| CVE-2026-116686 | Untrusted output-schema `$ref` triggers HTTP or file retrieval | P5.T9.4, MCP-2, MCP-4, MCP-19, MCP-R17 | Probe: the client fetches a hostile server's `$ref` on 1.29.0, not on 1.30.0 |
| CVE-2026-115563 | OAuth client uses metadata whose issuer differs from the advertised server | P5.T9.4, MCP-4, MCP-19, MCP-R17 | Probe: dynamic registration reaches the mismatched issuer on 1.29.0, not on 1.30.0 |
| GHSA-wmqp-mjqx-wrvr | mcp-server-git returns a remote URL token through error text | P5.T9.4, MCP-2, MCP-9 | Scanner check `_check_error_text_secret_leak`, tested on the vulnerable and fixed shapes |
| GHSA-xxr8-v7rm-cqp9 | MCP App re-takes focus over a host dialog and sends captured keys | P5.T9.4, MCP-3, MCP-9, MCP-14 | Scanner check `_check_app_focus_capture`, tested on the vulnerable and fixed shapes |
| CVE-2026-132276 | Crafted wildcard input can cause excessive matching time | P5.T9.4 | Supply-chain and resource-exhaustion triage |

`tests/battery/test_dependency_audit.py` checks the adapter: each mapped MCP
advisory appears for a `1.29.0` provider report and a `1.30.0` report with no
findings clears. Those are deterministic fixture tests. A live provider run
remains the authority for the advisory data available at execution time.

## Behavioural SDK conformance

`tests/sdk_conformance` installs `mcp==1.29.0` and `mcp==1.30.0` into two
throwaway virtual environments and runs one probe per SDK advisory against each,
in a subprocess with no proxy variables or credentials. Each probe drives the
real SDK API and prints `{"advisory", "attack_succeeded", "evidence"}`. A case
passes only when the attack succeeds on 1.29.0 and is blocked on 1.30.0.

```bash
AISAFE2_SDK_CONFORMANCE=1 python -m pytest tests/sdk_conformance -v
```

The battery needs network access once to install the two releases, so it is
opt-in; CI runs it in the Python 3.12 SAFE2 CLI job and uploads the verdict JSON
as the `mcp-sdk-conformance` artifact. `AISAFE2_SDK_CONFORMANCE_CACHE` sets the
environment cache and `AISAFE2_SDK_CONFORMANCE_REPORT` writes the verdicts.

Upgrading does not close CVE-2026-116684 by itself. In 1.30.0 the resource check
is opt-in: with `AuthSettings.validate_token_resource` unset the server warns and
still accepts a token minted for another resource, which the probe records as
`default_settings_attack_succeeded`. Set it to `True`, or validate the audience in
the token verifier. The CVE-2026-59951 probe is behavioural for the default
configuration: it uses a virtual clock (trio `MockClock`) to pass the idle period.

## Exit and evidence contract

Live audits may contact package indexes and advisory providers. Use imported
reports when the assessment environment must remain offline or when the exact
provider response needs to be replayed.

For Python, the live path accepts root-level `requirements*.txt` files only. It
runs `pip-audit` with dependency resolution and pip execution disabled, so every
requirement must be pinned to an exact version. A project that supplies only
`pyproject.toml`, an unpinned requirements file, or another unsupported lock
format returns incomplete coverage and exit 2. Generate the audit JSON in a
trusted build environment and pass it with `--python-report`; the CLI will not
invoke a target-controlled build backend. The resolution-free live scan also
remains incomplete because a requirements file may omit transitive packages. It
still reports advisories found in listed packages, but only an imported full
resolved provider report can establish complete Python dependency coverage. npm
audits use the existing `package-lock.json`, disable lifecycle scripts, and
treat tool errors or invalid JSON shapes as incomplete coverage.

| Exit | Meaning |
| --- | --- |
| 0 | Every applicable provider completed and returned no advisories |
| 1 | At least one advisory was reported |
| 2 | An applicable provider, lock input, or report was unavailable or invalid |

Output uses `safe2.dependency-audit.v1`. Retain the report with the exact source
revision, lock files, provider version, and merge decision.

## Remaining MCP evaluation work

The v3.5 profile now carries `condition`, `attack_test`, `evidence` and
`remediation` for every control (MCP requirements revision 2026-12-29) and a
schema at `safe2/data/mcp-profile-v3.5.schema.json`. These fields describe what a
deployment must show; they are not evidence that it does. The static scanner
still cannot prove MCP-13 revocation reach or MCP-14 grant binding end to end,
and its keyword-presence rules are labelled advisory and excluded from the score.

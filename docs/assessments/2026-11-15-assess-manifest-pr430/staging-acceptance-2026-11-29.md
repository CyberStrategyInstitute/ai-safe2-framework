# PR #430 final-head staging acceptance, 2026-11-29

> **Observed integration evidence, not production approval.** This record summarizes one
> disposable-project run against Tarvin staging. It contains no bearer token, account email,
> absolute local path, local configuration digest, or raw customer content. The manifest is
> explicitly unsigned.

## Revision and scope

| Item | Observed value |
|---|---|
| AI SAFE2 framework code head | `915cc0a0d8c3deda507f72e5cbac256b97403afd` |
| CLI version | `1.1.0` |
| Manifest contract | `aisafe2-project-manifest/1` |
| Staging endpoint | `https://ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp` |
| Assessment id | `safe2-assessment-1c200bdd-c330-444a-a0ad-30ac0c18df48` |
| Completed at | `2026-11-29T18:08:51Z` |

The run followed two Windows corrections made after an earlier attempt exposed a real file-I/O
defect: directory handles now permit child publication while still withholding delete sharing,
and the Windows hard-link path no longer supplies a Python 3.14-unsupported keyword. The installed
wheel qualification now exercises this secure write/read round trip on every release operating
system.

## Observed result

| Check | Result |
|---|---|
| Local assessment | `REVIEW`, moderate evidence confidence |
| Manifest schema | Valid |
| Manifest signing | `false` |
| Runtime and cloud coverage | `not_assessed` |
| Network target | Fixed staging endpoint |
| Delivery | `sent` |
| Request attempts | 1 |
| HTTP response | 200 |
| Tarvin status | `ok` |
| Record applied | `true` |
| Returned source | `cli` |
| Synthetic project id | `proj_6e714a82f1505812` |
| Snapshot id | `snap_17943bcc5bb84132bfa1` |
| ACT result | `ACT-1`, because the disposable manifest declared no agents |
| Server summary | 0 found, 1 missing, 3 uncertain, 5 not applicable |
| Conflicts | None |

Tarvin returned one critical evidence gap: `MCP-4 Server and Binary Integrity` for the unpinned
`node_repl` MCP component under rule `GR-01`. A successful transport therefore did not become a
clean assessment.

## Retained evidence checks

The local bundle verified as `valid` with
`safe2.evidence.manifest.verify_assessment_bundle`. The local manifest SHA-256 was
`2ae77f273f59252692892389515f7922428a18e4721387581070115a66eb1bdf`. The redacted retained
staging-result SHA-256 was
`2e895bf98596a3a18c2f6a960c1a63338927545d78a59e9dd5c987c96588a6ad`.

A scan of every retained file found no `as2k_` bearer-token pattern. The runner removed
`SAFE2_MCP_PRO_STAGING_KEY` from its PowerShell process after the request. The raw local bundle is
not committed because it contains absolute local paths and digests for user-level configuration
files.

## Boundaries

- This proves the authenticated CLI-to-staging contract for the named synthetic fixture and exact
  framework code head. It does not establish production behavior.
- The fixture contained no agents, and runtime and cloud behavior were not assessed.
- The manifest is unsigned. `generator.name` and `manifest.source` classify the record but do not
  prove its provenance or authorize an action.
- The server-reported digest is its canonical manifest identity. The local file digest above binds
  the exact retained bytes; the two values serve different purposes.
- The heuristics catalog still requires its named human reviewer.
- Merge, production promotion, package publication, and release remain separate owner decisions.


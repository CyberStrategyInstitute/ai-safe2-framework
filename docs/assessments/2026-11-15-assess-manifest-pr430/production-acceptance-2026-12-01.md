# PR #430 production acceptance, 2026-12-01

## Result

The merged AI SAFE2 CLI source successfully submitted the disposable acceptance
fixture to Tarvin production. The server returned HTTP 200, `status: ok`, and
`applied: true`.

| Evidence | Observed value |
|---|---|
| Framework merge commit | `4ddca77eb2f42704caba23f07caf64476caf951b` |
| Tarvin production revision | `65531f68572928eddd243256f85b4e87668a81b7` |
| Tarvin deployment run | `https://github.com/CyberStrategy1/Tarvin/actions/runs/46586375407` |
| Project record | `proj_ac327399d5468bf1` |
| Snapshot | `snap_9544aec38ba94f5eb6f6` |
| Posture digest | `368e26e2d9e196aa0b04835f95f05c56944e8ec13ab8decd8918c43709581225` |
| Assessment disposition | `REVIEW` |
| Evidence confidence | `MODERATE` |
| Static violations | `0` |
| Manifest schema | valid |
| MCP executable integrity | `verified_lock` |
| Server result | 0 missing, 0 gaps, 0 conflicts, 4 uncertain, 5 not applicable |

The local acceptance bundle remains outside the repository at
`_production_acceptance_results/run-20261201-010348-ca667e35`. The bearer token
was removed from the PowerShell session and was not present in the saved result.

## Retained artifact digests

| Artifact | SHA-256 |
|---|---|
| `production-post-result.json` | `8df21b5096030e40c5b528ad8976cd12426da564150571de53d5378fc5c61343` |
| `aisafe2-project-manifest-1.json` | `fdfa3919544ed7b5e7905b0fc41e49a4374932ff2b2a019077718ad61a286995` |
| `manifest-collection-notes.json` | `99f2e472ba1cc806de2affb1f6be17236792d58522e81b7f44bff5f7d792f465` |
| `assessment.json` | `ec6b8ea4f04b4d2cf585bfee75f075afe7b7a30ba3e64916bd03163a1a8934b3` |

## Limits

- The fixture retained the historical subject name `safe2-pr430-staging-acceptance`.
  The target and returned endpoint establish that this run reached production.
- The manifest was unsigned. The server trusted the declared generator name.
- Stable project identifiers remain deferred, as approved by the owner.
- Runtime and cloud behavior were not assessed.
- This synthetic acceptance does not establish customer-system conformance,
  certification, or deployment authorization.


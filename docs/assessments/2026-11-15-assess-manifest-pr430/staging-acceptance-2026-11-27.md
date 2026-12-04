# PR #430 live staging acceptance, 2026-11-27

> **Observed integration evidence, not production approval.** This record summarizes a
> disposable-project run. It does not contain the bearer token, account email, absolute local
> paths, local configuration digests, or raw customer content. The manifest remains unsigned.

## Revisions and deployment

| Component | Revision or deployment |
|---|---|
| AI SAFE2 framework PR #430 | `b33bf53f9b0240391f1e66f680f9aac2a235b1fd` |
| Validated implementation head | `aedcfd330989bc27d5364b3dc2459534ebe758c5` |
| CLI version reported by manifest | `1.1.0` |
| Tarvin `main` | `65531f68572928eddd243256f85b4e87668a81b7` |
| Staging deployment run | `46059106098`, successful |
| Cloudflare staging version | `964e2bc5-32d6-48c8-b6c1-5a26cbe034db` |
| Staging endpoint | `https://ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp` |

## Observed result

The disposable-project run completed at `2026-11-27T20:29:04Z`.

| Check | Result |
|---|---|
| Local assessment | `REVIEW`, moderate evidence confidence |
| Manifest contract | `aisafe2-project-manifest/1`, schema valid |
| Network target | Fixed staging endpoint |
| Request attempts | 1 |
| HTTP response | 200 |
| Tarvin status | `ok` |
| Record applied | `true` |
| Server classification | `manifest.source: cli` |
| Synthetic project id | `proj_6e714a82f1505812` |
| Snapshot id | `snap_fecbc43197124b4a8879` |
| ACT result | `ACT-1`, because the disposable manifest declared no agents |
| Server summary | 0 found, 1 missing, 3 uncertain, 5 not applicable |
| Conflicts | None |
| Signing | `false`; the manifest is explicitly unsigned |

Tarvin reported one critical gap: `MCP-4 Server and Binary Integrity` for the unpinned
`node_repl` MCP server. That finding is expected from the observed fixture and demonstrates that
the hosted evaluator returned an actionable result instead of treating a successful post as a
clean assessment.

## Retained evidence checks

The local evidence bundle verified as `valid` with
`safe2.evidence.manifest.verify_assessment_bundle`. The local manifest file SHA-256 was
`4d0891b0a24047a6751a873800becf1af3f3ff20c14766801f441ed53487f98d`. The retained redacted
staging result SHA-256 was
`d398160045bae8eb900fc00b9e80caafc31098944fe78e28c8713bdd903326c9`.

A scan of every retained file found no `as2k_` bearer-token pattern. The runner removed
`SAFE2_MCP_PRO_STAGING_KEY` from its PowerShell process after the request.

The raw local bundle is intentionally not committed because it includes absolute local paths and
digests for two user-level harness configuration files. The manifest includes no file contents,
prompts, secret values, commands, or tool arguments.

## Earlier attempts retained as negative evidence

| Attempt | Network request | Result |
|---|---|---|
| Fixture omitted required config fields | No | Local validation stopped before manifest creation |
| Runner supplied a pre-existing output directory | No | Local evidence-overwrite guard stopped the run |
| Valid manifest with a free-tier staging account | Yes, one request | Authenticated HTTP 200 with `pro_required`; no record applied |
| Entitled account after same-revision staging redeploy | Yes, one request | `applied: true`, CLI source classification, snapshot created |

The sequence shows that configuration errors and evidence-path collisions failed locally, account
authorization failed without a write, and only the entitled, valid request created a snapshot.

## Remaining boundaries

- The fixture is synthetic and contained no agents. It does not establish production behavior for
  a real customer repository.
- Runtime and cloud behavior were `not_assessed`.
- The manifest is unsigned. `generator.name` supports record classification, not provenance or
  authorization.
- The heuristics catalog still needs its named human reviewer.
- Production promotion, framework merge, package publication, and release remain separate owner
  decisions.

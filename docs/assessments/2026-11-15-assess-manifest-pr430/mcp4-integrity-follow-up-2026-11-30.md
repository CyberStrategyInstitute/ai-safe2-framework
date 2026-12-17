# PR #430 MCP-4 executable-integrity follow-up, 2026-11-30

> **Implementation and staging evidence, not production approval.** This follow-up addresses the
> `MCP-4 Server and Binary Integrity` gap returned by Tarvin staging on 2026-11-29. Tarvin staging
> accepted the final code revision on 2026-11-30. Merge and production promotion remain owner
> decisions.

## What the earlier result meant

The staging result was not caused by an unsigned AI SAFE2 manifest or the absence of a stable
project identifier. Tarvin rule `GR-01` found that the user-level `node_repl` stdio MCP server had
no verified package or executable digest. Manifest signing identifies the manifest producer;
MCP-4 identifies the executable or remote endpoint used by the MCP client. They are separate
trust questions.

## Added control

`safe2 mcp pin-executable` creates a project-local
`.safe2/mcp-integrity-lock.json` only after `--accept-current` is supplied. The lock binds:

- the exact MCP server name;
- the exact configured command locator through its configuration digest;
- the executable name and SHA-256;
- the capture time.

`safe2 assess --manifest` emits a non-null `pinned_digest` only when the configured command,
configuration digest, resolved executable, and current executable bytes all match. Missing,
malformed, changed, ambiguous, or unreadable inputs fail closed to an unpinned result. The command
does not start the executable and does not claim that matching bytes are benign.

## Observed local result

The configured `node_repl.exe` was 41,425,656 bytes. Windows reported a valid Authenticode
signature from `OpenAI OpCo, LLC`. Its accepted SHA-256 was
`9ccecba571310d10fdd318d384b1e38e511edf655f5cbb26178695b82958f98b`.

The disposable staging fixture then produced:

| Field | Result |
|---|---|
| MCP server | `node_repl` |
| Integrity status | `verified_lock` |
| Manifest `pinned_digest` | `9ccecba571310d10fdd318d384b1e38e511edf655f5cbb26178695b82958f98b` |
| Manifest schema | Valid |
| Network post | Not requested in this offline run |

## Final staging acceptance

The hosted run used code head
`89d0f40b757313548e6d085d915f7ea7007564a0`. The staging service returned HTTP 200 with
`status: ok` and `applied: true`. The posted manifest was schema-valid and contained:

| Field | Result |
|---|---|
| MCP server | `node_repl` |
| Integrity status | `verified_lock` |
| Manifest `pinned_digest` | `9ccecba571310d10fdd318d384b1e38e511edf655f5cbb26178695b82958f98b` |
| Tarvin project | `proj_6e714a82f1505812` |
| Tarvin snapshot | `snap_cd7a04a4fd6143cd9a2e` |
| Tarvin disposition counts | 0 found, 0 missing, 4 uncertain, 5 not applicable |
| Tarvin gaps and conflicts | None returned |
| Manifest signature | Unsigned; open owner decision |

The first local scan in that run reported one A2.4 static finding against an earlier generated
preflight manifest stored inside the disposable fixture. It was not a source or deployment
configuration finding. After that disposable folder was removed, a clean offline rerun reported
zero static violations, retained the same pinned digest, and reported `verified_lock`. The local
runner now removes that exact disposable preflight folder before future staging runs.

## Validation and limits

- Focused integrity, changed-config, changed-binary, malformed-lock, repin, and CLI-consent tests:
  **5 passed**.
- Documentation, schema, and repository-navigation tests: **124 passed**.
- Hosted checks passed on the final code head across Python 3.11 through 3.14, Linux, macOS,
  Windows, CodeQL, NEXUS, security, schema, generated-content, and repository-consistency jobs.
- Full local Windows run: **2,412 passed, 31 skipped, 13 failed**. The 13 failures were known
  environment constraints outside this change: five unavailable symlink-privilege cases, four
  Windows long-path cases, two CRLF/schema-byte checks, one POSIX file-mode assertion, and one
  missing optional FastAPI package. Hosted cross-platform CI remains required.
- The local lock is a trust decision and change detector. It is not publisher revocation checking,
  malware analysis, runtime attestation, or proof that the executable used after assessment is the
  same process image.
- The AI SAFE2 manifest remains unsigned. Signing and key custody remain a separate open decision.
- Production promotion, package publication, and merge remain owner decisions.

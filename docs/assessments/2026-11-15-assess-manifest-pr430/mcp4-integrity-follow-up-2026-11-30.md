# PR #430 MCP-4 executable-integrity follow-up, 2026-11-30

> **Implementation and offline test evidence, not production approval.** This follow-up addresses
> the `MCP-4 Server and Binary Integrity` gap returned by Tarvin staging on 2026-11-29. Hosted
> staging must be rerun against the final committed revision before the gap can be described as
> changed in Tarvin.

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

## Validation and limits

- Focused integrity, changed-config, changed-binary, malformed-lock, repin, and CLI-consent tests:
  **5 passed**.
- Documentation, schema, and repository-navigation tests: **124 passed**.
- Full local Windows run: **2,412 passed, 31 skipped, 13 failed**. The 13 failures were known
  environment constraints outside this change: five unavailable symlink-privilege cases, four
  Windows long-path cases, two CRLF/schema-byte checks, one POSIX file-mode assertion, and one
  missing optional FastAPI package. Hosted cross-platform CI remains required.
- The local lock is a trust decision and change detector. It is not publisher revocation checking,
  malware analysis, runtime attestation, or proof that the executable used after assessment is the
  same process image.
- The AI SAFE2 manifest remains unsigned. Signing and key custody remain a separate open decision.
- Production promotion, package publication, and merge remain owner decisions.

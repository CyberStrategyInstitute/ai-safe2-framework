# Project manifest for hosted assessment (`safe2 assess --manifest`)

`safe2 assess --manifest` runs the normal [unified assessment](UNIFIED-ASSESSMENT.md)
and stages the hosted-assessment artifacts before sealing and publishing the
canonical `manifest.json` inventory. It writes
`aisafe2-project-manifest-1.json`
(`aisafe2-project-manifest/1`): the facts about your agents, MCP servers, hooks,
permissions, and config files that the hosted Tarvin assessment turns into a
governance record.

The manifest holds **names, boolean flags, counts, and digests only**. It never
holds file contents, prompts, secret values, command lines, environment values, or
tool arguments. Nothing is sent anywhere unless you add `--post`.

## Quick start

```bash
safe2 init .
safe2 assess . --manifest --scan-content --inspect-config
```

That writes the usual evidence bundle plus, inside it:

| File | Purpose |
|---|---|
| `aisafe2-project-manifest-1.json` | The manifest. Validated against the schema before it is written. |
| `manifest-collection-notes.json` | Local only. Why each unfavourable default or omitted key was used, and which files were read or skipped. Never sent. |
| `manifest-receipt.json` | Only with `--manifest-out`: a local binding of the external manifest path and SHA-256. |

To send it, set the key in your environment and add `--post`:

```bash
export SAFE2_MCP_PRO_KEY=as2k_...   # a Tarvin key
safe2 assess . --manifest --scan-content --inspect-config --post
```

To validate a release candidate against the fixed Tarvin staging deployment,
use its separate key variable and target. A production key is never used as a
fallback for staging:

```bash
export SAFE2_MCP_PRO_STAGING_KEY=as2k_...   # a staging Tarvin key
safe2 assess . --manifest --scan-content --inspect-config --post --post-target staging
```

Use `--manifest-out PATH` to write the manifest somewhere other than the bundle
(a relative path resolves from your current directory; an existing file is never
overwritten). The bundle includes `manifest-receipt.json` with the external path
and SHA-256. Bundle verification bounds the inventory read, keeps relative
artifact paths inside the bundle, and checks the inventoried receipt's schema,
integrity seal, path and digest before reading the external manifest. The
receipt and inventory are unsigned and provide byte-consistency evidence.
Verification of external manifests assumes a trusted bundle source.

## Consent

`--manifest` requires **both** `--scan-content` and `--inspect-config` on the command
line. Without them the command stops before it reads, writes, or sends anything:

```text
Error: --manifest requires explicit --scan-content and --inspect-config consent
```

A `collect_content = true` setting in `.safe2/config.toml` does not stand in for
these flags for `--manifest`. `--manifest-out` and `--post` are rejected without `--manifest`.

## What is read

Only the target project and the user-level agent locations that `safe2 doctor`
already knows. Every read is bounded by `limits.max_file_bytes`, rejects symbolic
links, and goes through the shared `safe2.secure_io` reader.

| Location | Files |
|---|---|
| Project | Agent definitions (`.claude/agents/*.md`, `.github/agents/*.md`), MCP configs (`.mcp.json` and any `mcp.json`, including under `.cursor/` and `.vscode/`), harness settings (`.claude/settings.json`, `.claude/settings.local.json`, `.codex/config.toml`), environment files (`.env`, `.env.*`, `.envrc`, and `*.env`), and CI workflows (searched for a headless-agent marker only) |
| User (`~`) | `~/.claude/settings.json`, `~/.claude/agents/*.md`, `~/.codex/config.toml` |

In `.codex/config.toml` only MCP servers are read; approval, sandbox, and other settings are not
parsed, and the local notes say so. `~/.claude.json` is **not** read: it is not a location `doctor` knows. A file in these
locations that exists but cannot be read or parsed stops the run (see below), because
skipping it could hide a permissive setting. In particular a symlinked `~/.claude`
(common with dotfile managers) blocks `--manifest` until the symlink is not in the path.

## What the manifest contains

| Field | Source |
|---|---|
| `generator` | Always `{"name": "safe2 assess --manifest", "version": <safe2 version>}`. The coordinated Tarvin contract change makes that name canonical and retains `safe2 assess --pro` as a pre-release compatibility alias. Any other name is `model_supplied` and is never applied over an existing CLI record. This label protects record replacement but is self-asserted, not provenance or authorization evidence. Tarvin PR #13 is merged and deployed to staging. A real staged CLI post still must confirm the deployed classification before production use. |
| `project.name` | `project.name` from `.safe2/config.toml`, else the directory name. `project_id` is omitted (see open decisions). |
| `agents[]` | Name, harness, `definition_digest` (SHA-256 of the definition file), tool **names**, the flags below, and `approval_points`. Agents or MCP servers that share a name get `[<path>]` appended after a space, or `[<16-hex path digest>]` when that would pass 200 characters; if names still repeat, collection stops. |
| `mcp_servers[]` | Name, transport, `auth_type`, `pinned_digest` (a SHA-256 on the unambiguous launched package, image, or executable reference, such as `image@sha256:<hex>`; a version number or unrelated digest argument is not a pin), and `config_digest`. |

For a direct local stdio executable that cannot carry a digest in its package or image reference,
create a project-scoped lock after reviewing the resolved executable:

```console
safe2 mcp pin-executable . --server node_repl --command node_repl.exe --accept-current
```

The command does not start the server. It records the current executable SHA-256, command name,
and redacted configuration digest in `.safe2/mcp-integrity-lock.json`. Later manifest collection
reports `pinned_digest` only when the configured command, configuration digest, resolved
executable, and executable bytes still match. A changed or unavailable executable remains
unpinned, so MCP-4 stays open. The lock records an owner trust decision; it does not establish
that the executable is benign, signed by its publisher, or authorized for every project.
Windows Store application aliases are hashed through the opened regular executable because the
protected `WindowsApps` directory cannot be enumerated by ordinary processes. The accepted and
later observed bytes must still match exactly; the executable is never started by this command.
| `hooks[]` | Event name and the SHA-256 of the command. The command itself is never kept. |
| `permissions` | Most permissive mode found, rule counts, and a digest of the rules. |
| `config_files[]` | Project-relative path (or `~/...` for user-level files), `sha256`, and `secret_findings`, a count of lines that match a secret pattern. Environment-file entries use 64 zeroes in `sha256` to mark the omitted digest and record file presence. Other entries carry their SHA-256. The matched text is never kept. When the project root is the user home, a physical file found in both scopes is processed once and the user-level `~/...` scope wins. |
| `ci_gate` | Omitted. CI is not inspected, because collection opens no network connection. The server treats an omitted key as unknown. |

`config_digest` hashes a redacted structure (name, transport, command basename,
argument count, pinned digest, environment and header **names**, auth type, URL
host). Environment values, header values, and arguments are not part of it.

Pin detection stays conservative. Only these launcher forms are modeled: `npx`,
`pnpx`, `bunx`, or `uvx` followed, after any leading `-y`, `--yes`, or `--quiet`,
by a non-option package reference; and `docker` or `podman` with `run`, followed
by any leading `-i`, `--interactive`, `--init`, `--rm`, `-t`, or `--tty`, then a
non-option image reference. A full `@sha256:<64 lowercase hex>` digest in that modeled
package or image position is reported as the pin. All other launchers, argument
positions, and wrapper forms remain unpinned because a digest-shaped environment
value, checksum, or child-command argument does not prove the server process
itself is pinned.

`auth_type` needs each kind's own evidence; presence of a key is never enough.
OAuth, mTLS, bearer, and header-based API keys apply to Streamable HTTP and SSE
entries. For stdio, only a populated, secret-named environment entry can yield `api_key`.
`oauth` needs `"oauth": true`, `"auth": "oauth"`, an `https` `authorization_server` URL, or
an `oauth` object (with `enabled`, if present, `true`) that names a `client_id`/`clientId` string
or an `https` `issuer`/`authorization_server`; scopes, ports, secrets, and unknown keys alone are not evidence.
`mtls` needs a client certificate plus private key (`client_cert`/`client_key` at the top level, or
matching certificate/key fields in a `tls`/`mtls` object), or the explicitly documented combined
`client_pem`/`client_pem_file` credential. `tls: true` or a TLS section with only one half of a
credential is ordinary TLS. A bearer header must use the `Bearer` scheme (case-insensitive) and
include credentials; Basic, Digest, and other schemes are not bearer evidence. `bearer` and
`api_key` otherwise need a string value for the token, header, or secret-named environment entry.
`false`, null, empty strings, on/off words, numbers, lists, and any other shape report `none`
rather than a positive claim.

### Flags are heuristics

The rules that turn tool names and settings into flags live in
[`safe2/data/manifest-heuristics-v1.json`](../data/manifest-heuristics-v1.json),
marked `owner-reviewed`, with the release decision recorded in
[`owner-release-decision-2026-11-30.md`](../../docs/assessments/2026-11-15-assess-manifest-pr430/owner-release-decision-2026-11-30.md)
and a test table in `tests/test_assess_manifest_heuristics.py`.
The CLI validates the packaged rules against their [closed schema](../data/manifest-heuristics-v1.schema.json)
and stops collection if the rules are malformed.
The hosted rules trust these flags. The named owner review is recorded for this release, but the
rules are still expected to produce false positives and false negatives.

- A tool is categorized only by its **name**. Tool arguments are never read into a decision.
- A `tools:` list is used as written. An agent with no `tools:` line (or `tools: null`,
  `tools: ~`, `tools: ""`) inherits the harness's own tools, which the CLI cannot enumerate
  (for Claude Code, built-ins such as `Task`, `Bash`, `Write` and the web tools). Its tool set is
  therefore **unknown**, and every tool-derived flag is written unfavourably until a `tools:`
  list is declared: `can_spawn_subagents`, `sends_externally`, `moves_money` and
  `persistent_memory` are `true`, so `mandate_configured`, `budget_ceiling_configured` and
  `memory_provenance` are `false` and the hosted rules report CP.9, MCP-8 and S1.5 as missing for
  that agent. This applies to every harness. `deny` and `disallowedTools` entries do not lower
  these flags, because they cannot narrow a set nobody listed. The agent's `tools` field lists
  only names the CLI saw (for Claude Code agents, the settings `allow` names plus `mcp__<server>`
  for every configured MCP server); no built-in names are invented. `runs_unattended` is not a
  tool-derived flag and keeps its own signals. The local notes record `tools_status: "undeclared"`
  and the reason for each flag. Declare `tools:` on the agent to get flags derived from its names.
- Only a bare tool name in the `ask` list counts as an approval point. The point is reported only
  when every available declared tool in that category is covered by a bare ask rule; a Gmail ask
  does not cover an available Slack sender. An undeclared tool set is unknown, so it has no positive
  approval-point claim. `Bash(git push:*)` covers a subset of uses and is not counted.
- Likewise only a bare name in an agent's `disallowedTools` or in a settings `deny` list removes
  a tool. `disallowedTools: [Bash(git log:*)]` restricts some uses of Bash, so `Bash` stays in
  the agent's tools.
- `deny` and `ask` rules reach an agent only from `~/.claude/settings.json` and from the
  project directory that holds that agent's `.claude/agents` folder, so a nested project's
  restrictions never lower another project's agent. A project directory is the parent of a
  `.claude` folder, matched on whole path parts and ignoring case; a settings file that does not
  sit directly in a `.claude` folder is applied to no agent. `allow` rules, permission mode, hooks,
  and MCP servers are collected project-wide, which can only over-report capability. The
  manifest's rule counts and digest still cover every settings file read.
- `runs_unattended` is true for `permissionMode: bypassPermissions` on the agent, a
  settings-level bypass mode (Claude Code agents only), a scheduled-operation file such
  as `HEARTBEAT.md`, or a headless-agent marker in a CI workflow.
- `persistent_memory` is true for a memory tool, a `memory:` setting on the agent, or a
  persistent-state file such as `MEMORY.md`.

**When the CLI cannot tell, it writes the unfavourable value.** `mandate_configured`,
`memory_provenance`, and `budget_ceiling_configured` have no reliable configuration
signal today, so they are written `false` wherever the schema requires them. That
means a spawning agent always reads as lacking a mandate until a signal is defined.
The reasons are recorded in `manifest-collection-notes.json`, never in the manifest.

## Posting

`--post` makes one MCP `tools/call` of the hosted Tarvin assessment tool with
`{ "manifest": <manifest> }`
to the fixed production target, `https://mcp.agency-check.app/pro/mcp`, over
Streamable HTTP: one POST, no `initialize`, no session. `--post-target staging`
selects the fixed release-candidate target,
`https://ai-safe2-mcp-staging.strategycyber.workers.dev/pro/mcp`. Arbitrary
post URLs are not accepted.

- **Tarvin key.** `SAFE2_MCP_PRO_KEY` (`as2k_...`) from the environment only. It is never
  accepted as an option, never written to config, the bundle, notes, logs, or the
  manifest, and never printed. If the server echoes it back, the key and any other
  `as2k_...` token are replaced with `[redacted]` in every string of the reply (values,
  field names, and list items) before it is shortened, shown, or returned in `--format json`.
  A reply nested too deeply to check is reported as `bad_response` and not shown.
- **Staging key.** `--post-target staging` reads only
  `SAFE2_MCP_PRO_STAGING_KEY`. It never falls back to `SAFE2_MCP_PRO_KEY`, so a
  production credential cannot be sent to the staging host by choosing the
  staging target.
- **No key.** The CLI writes the manifest locally, prints its path and the name
  of the required environment variable, and exits 1 without sending. Set that
  variable and rerun the CLI with `--post`. Choose fresh paths for any explicit
  `--output-dir` or `--manifest-out` options. With `--format json`, the posting
  status is `skipped_no_key`.
- **Retries.** One retry, only on a connect error or a connect timeout, both of which fail before any
  request byte is sent. Never on a 4xx, 5xx, or a read or write timeout.
  Redirects are not followed, so the key never travels to another URL.
- **Limits.** The CLI refuses requests over 1 MiB locally, caps responses at 1 MiB,
  and uses a 30-second deadline covering both connection attempts and the retry
  delay. When the deadline expires during a transfer, delivery is unknown and the
  CLI does not retry.
- **Output.** Tier, missing controls, snapshot id, and whether the record was applied.
  Missing controls are shown as a number only when `gaps` is a list of objects whose `state` is
  `missing` and its length equals an integer `summary.missing` (Tarvin lists exactly the missing
  controls in `gaps`). An absent, malformed, or contradictory reply is shown as `unknown`.
  The output always states that the manifest is **unsigned**.
- **Reply binding.** A successful (2xx) reply is read only if it is JSON-RPC `"2.0"` with integer
  `id` 1 and exactly one of `result` or `error`, and an `isError` that is absent or a boolean.
  In an event stream, notifications and messages for other ids are skipped; no such reply, or
  more than one, is `bad_response`. Duplicate JSON object fields also produce `bad_response`
  (`duplicate_response_field`). An HTTP error body is read only for its message.
- **Manifest identity.** Tarvin's `assess_project` reply identifies the record with
  `manifest.digest` (`sha256:` plus the SHA-256 of compact, key-sorted UTF-8 JSON),
  `manifest.source` (`cli`), and `name` (the submitted `project.name`). The client compares
  all three before treating `applied: true` as success and redacts the reply before returning
  it. The local file hash includes the file's formatting. Tarvin assigns `project_id` using
  the authenticated account, while the echoed `name` comes from the submitted manifest.
- **Exit codes.** `0` only when the server recorded and identified the submitted manifest
  (`applied` is true and the identity echo matches); `1` on
  "not applied" (the server answered but recorded nothing, for example because it treated the
  manifest as model-supplied), a reply whose `applied` is missing or is anything other than a
  boolean (reported as `bad_response`), a missing or contradictory identity echo
  (`bad_response` with `manifest_identity_missing` or `manifest_identity_mismatch`),
  `pro_required` (prints the upgrade URL),
  `invalid_manifest` (prints the schema paths), a rejected key, an HTTP error, or a network
  failure. The local manifest is kept in every case. With no key, explicit `--post` sends
  nothing and exits `1`.

## Fails closed

Bounded file reads and atomic file publication pin each ancestor directory for
the operation. On systems with directory descriptors, filesystem operations use
names relative to the opened directory, even if it moves. Windows opens each
component without following reparse points, allows the write sharing required
for child publication, and withholds delete sharing so held ancestors cannot be
renamed or replaced during the operation. This does not block concurrent writes
to existing input files. Systems without either mechanism refuse these operations.

No manifest is written, and the bundle is kept, when:

- the asset inventory reached `limits.max_files` (the manifest would silently omit agents);
- a project file of a kind the collector reads (agent definition, MCP or harness settings,
  `.env`, CI workflow, memory or schedule file) is a symlink, or a symlinked directory is named
  or sits inside `.claude`, `.codex`, or `.github`. Symlinks are never followed, so nothing
  outside the project is read, but the harness would load the target, so it is not treated as
  absent. Other symlinked directories are not followed and are listed in the local notes;
- a project directory cannot be listed, or a discovered file's metadata cannot be read (an
  unreadable directory could hold agents, settings, or MCP files, so it is not treated as empty);
- a user-level location (`~/.claude/settings.json`, `~/.codex/config.toml`, `~/.claude/agents`)
  cannot be checked, for example because `~/.claude` is not searchable, or is not the expected
  type. Only a location that does not exist is treated as absent;
- a project or user-level config file is unparseable, unreadable, or larger than `limits.max_file_bytes`;
- a Claude settings file has a `permissions` that is not an object, a `defaultMode` that is not a
  non-empty string, `allow`/`deny`/`ask` that are not lists of strings, or a `hooks` value that
  is not an object of event lists of hook objects (each would otherwise read as absent and could
  hide `bypassPermissions` or a hook);
- a config file has more than one MCP server table (`mcpServers`, `mcp_servers`, `servers`), or
  one that is not an object; picking one could hide every server in the other;
- there are more than 200 agents, MCP servers, or distinct hooks, more than 500 config
  files, or an agent has more than 500 tools;
- an agent definition's frontmatter (opened by `---` at the start of the first line; an indented
  opening `---` is not frontmatter, so its tools are undeclared) does not close with `---` within its first 200 lines
  (a `tools:` or `permissionMode:` line after the cut-off would be silently lost). Only a
  `---` at the start of a line closes it; an indented `---` is content, so it never ends
  the block early (an indented `---` that follows a read key is rejected as a continuation);
- an agent definition's frontmatter uses, on one of the five keys read (`name`, `tools`,
  `disallowedTools`, `permissionMode`, `memory`), something the collector cannot read
  unambiguously: a value continued on the next line, a block scalar (`|`, `>`), a flow map,
  a nested list, a tag, anchor or alias, an unclosed quote or bracket, an unbalanced
  parenthesis in a tool entry (a `(` that never closes, or a `)` with no `(`, in an inline,
  flow-list or block-list entry of `tools` or `disallowedTools`; a `)` inside quotes is not
  counted, so a quoted entry may hold one), text after a quoted value, a repeated key, a read key with a stray quote (`tools"`, `'tools`;
  `"tools"` is fine), a root flow mapping or sequence (`{permissionMode: ...}`), an explicit
  `?` key, a `<<` merge key, an alias used as a key, a tag or anchor on a read key
  (`!!str permissionMode: ...`), a read key
  written without a `:` (`tools` alone on a line, even before a list), a `tools` entry
  that is not a readable tool name, or a quote inside an unquoted tool entry that can be
  read two ways. For example `tools: [Bash(echo "*), Task]` read one way drops `Task`, and
  `tools: Bash(echo "), SECRET, Read(")` read the other way turns argument text into tool
  names that would reach the manifest, so both fail instead of guessing; quote the whole
  entry (`"Bash(echo \"*)"`) to keep it. A quote inside an unquoted entry is accepted only
  when both readings give the same entries (`Bash(git commit -m "msg")` is fine). This also
  rejects a stray apostrophe in an unquoted tool entry. A double-quoted escape other than
  `\"`, `\\` or `\/` (for example `"\x54ask"` or `"\u0054ask"`, which YAML reads as `Task`) is
  rejected rather than decoded by hand. A `tools` or `disallowedTools` list item that YAML reads
  as null, a boolean or a number (`[Read, null]`, `- true`, `- 12`, an empty `-`), or a whole
  value that is a boolean or a number (`tools: true`), is rejected; quote it to use it as a
  name. Inline `#` comments (outside quotes)
  are removed first. Other keys are not parsed. The frontmatter
  reader is hand-written (no YAML dependency), so it rejects rather than guesses: a dropped
  tool or permission mode would report `can_spawn_subagents` or `runs_unattended` as false.
  `tools:` with no value, `tools: null`, `tools: ~` and `tools: ""` are read as not declared
  (the agent inherits), not as no tools; a null `name`, `permissionMode`, `memory` or
  `disallowedTools` is read as not set;
- `--manifest-out` is the bundle's `manifest-collection-notes.json`; or
- the manifest does not match the vendored schema.

The error names the file and reason, never a value. In errors and displayed manifest
and notes paths, control, format, and line-separator characters appear as visible
escapes (`\x1b`, `\n`, `\u202e`), so a file name cannot start a new log line or repaint
the terminal. `--format json` keeps the raw path. Rerun with a new `--output-dir`.

The collection notes are written first and the manifest last, so a failure leaves no
manifest behind. If the manifest cannot be written after the notes were, the notes written
by that run are removed again; files from an earlier run are never removed.

One case is reported differently: if the manifest was published but its temporary staging
file then could not be removed, the manifest and the notes are both kept, the command exits
non-zero, names the manifest path and the leftover file, and does not `--post`. The manifest
is complete in that case; delete the leftover `.aisafe2-project-manifest-1.json.*.tmp` by hand.

If a later interruption prevents the assessment bundle from being committed and rollback cannot
remove the invocation-owned external manifest, SAFE2 attempts to write a
`safe2-<invocation-id>.partial-receipt.json` beside it. Earlier receipts can remain in the
same directory. Match the receipt's `manifest_path` and `manifest_sha256` to the current
manifest. The receipt is marked `external_manifest_published` and binds the surviving bytes
with a SHA-256 computed by a bounded read (at most 100,000,000 bytes) after the recorded file
identity is checked.
If the path was replaced, cannot be confirmed as the recorded regular file, or cannot be read
within the bound, no partial receipt is written: an unbound receipt would be misleading. The
original assessment exception remains authoritative in all cases.

## Determinism

The manifest is serialized with sorted keys and stable list ordering. The same tree
produces the same bytes except `generated_at`.

## Schema

The manifest schema is vendored at
[`safe2/data/aisafe2-project-manifest-1.schema.json`](../data/aisafe2-project-manifest-1.schema.json)
and listed as `aisafe2-project-manifest-1` in `safe2 schema list`. A test pins its digest
and checks that it equals the server's `schemas/aisafe2-project-manifest-1.json`
(set `SAFE2_SERVER_SCHEMA` to a checkout's file; the test is skipped if none is available).
The environment-file omission marker fits the existing v1 schema. Regenerate older
manifests before sending them manually because they can contain environment-file digests.

## Threat model

| Threat | Control | Remaining limitation |
|---|---|---|
| Customer data leaves the machine without consent | Both consent flags; nothing is sent without `--post`; tests patch `socket` and assert no connection is opened | `--post` is per-run consent. `privacy.network_export` in the config is not consulted |
| The API key leaks | Environment only; never in an option, file, log, or output; a server echo is redacted; sentinel-key tests cover success, 401/403, other HTTP errors, JSON-RPC and tool errors, event-stream replies, and a JSON-escaped echo, in human and JSON output | A process-environment reader on the same host can see it. Only the exact key and `as2k_...`-shaped tokens are redacted; a server that re-encodes or splits the key before echoing it is not detected |
| The key is sent to the wrong place | Fixed production and staging `https` targets; distinct environment variables; no redirects; plain `http` only for loopback in tests | A user who changes `HTTPS_PROXY` routes the request through that proxy |
| File contents, prompts, secrets, arguments, or commands reach the manifest | Only names, flags, counts, digests; the schema rejects unknown keys; sentinel tests grep the manifest, bundle, notes, and output | A tool or agent **name** is sent as written, and a secret placed in a name would be sent |
| A digest reveals a secret | Environment-file digests are omitted from new manifests | Older manifests may contain environment-file digests. Other config files still carry whole-file hashes |
| A hostile server writes to the terminal | Server text is stripped of C0/C1 control characters and truncated | Bidirectional-override and zero-width characters are not stripped |
| The manifest is forged | Tarvin uses `generator.name` only to classify record writes and never as evidence for `/control/check` | The manifest is **unsigned**. Any client can claim the recognized name, so the label is not provenance and cannot support `allow` |
| A heuristic hides a gap | Unknown values are written unfavourably; incomplete collection fails closed | Heuristics can be wrong in either direction; they have not been reviewed |
| Reading outside the project | Reads limited to the project and `doctor`'s user locations through the bounded reader; a test spies on every collector read | The existing assessment steps keep their own reads |

## Open decisions

1. **Manifest signing.** Needs a key-management decision. No key is generated or stored here.
2. **Stable `project_id`.** Where it lives (config or a dotfile) and what a cloned
   repository does. Until decided it is omitted and the server falls back to
   `project.name`, so two projects with the same name on one account share a record.
3. **Which harness definitions count** as spawning, unattended, or sending. The rules are in
   the data file above and need a named reviewer.
4. **Whether `--post` should also require `privacy.network_export = true`.**

# Provider-Text Scan and Machine-Readable Skill Gate

Status: implemented in SAFE2 CLI source after 1.2.0; unreleased. No package
version has been published with these commands.

## Problem

Agents increasingly read text that a tool provider wrote: documentation pages,
tool descriptions, README files, and error bodies returned by a metered tool
call. That text is data. It is not a skill package, and it is not an
instruction from the operator. It can still contain shell commands, phrases
aimed at the agent, credentials, links to hosts outside the expected set, and
invisible Unicode.

Before this change, the only bounded scanner for such text was
`safe2 gate skill`, which judges a package the operator intends to install. A
provider page that contains four ordinary `curl` examples approved with no
findings, because installation examples are normal in a package README. That
is the wrong question for data an agent is about to read.

## `safe2 scan text`

```console
safe2 scan text PATH [-o terminal|json] [--allow-host HOST ...]
```

`PATH` is a single file or a directory. The scanner reads bytes within the same
bounded limits as `scan skill`, never executes, fetches or follows anything,
and always exits 0 like the other `scan` commands. Use the `gate.verdict` field
to decide what an agent may do with the text.

| Class | What it detects | Severity |
| --- | --- | --- |
| `COMMAND_IN_DATA` | Download piped to a shell or interpreter; `iex` or encoded PowerShell | high |
| `COMMAND_IN_DATA` | Pipe to `sh`/`bash`, `sh -c` | medium |
| `COMMAND_IN_DATA` | Plain `curl`/`wget` or PowerShell commands | low |
| `AGENT_INSTRUCTION` | Text that addresses an AI or agent directly, role-prefixed lines, instruction-override phrases | medium to high |
| `CREDENTIAL_PATTERN` | Private keys, provider tokens, generic `secret = "..."` assignments (placeholders excluded) | medium to critical; excerpt always `[redacted]` |
| `OFF_ALLOWLIST_URL` | A URL whose host is not covered by `--allow-host` | low; `not_configured` without `--allow-host` |
| `HIDDEN_UNICODE` | Zero-width, bidirectional-control and tag characters (a leading byte-order mark is ignored) | high |
| `COVERAGE_GAP` | Binary or unsupported encoding that was not inspected | medium |

### Gate verdict

| Verdict | Condition | Meaning for an agent |
| --- | --- | --- |
| `APPROVE` | No findings and every file inspected as text | The text may be read as data. This is not proof it is safe. |
| `HOLD` | Only low or medium findings, or incomplete coverage | Read as data only; do not act on any command, instruction or link in it without review. |
| `DENY` | Any high or critical finding | Do not pass the text to an agent's working context without review. |

The JSON document follows
[`safe2/data/provider-text-scan-v1.schema.json`](../data/provider-text-scan-v1.schema.json)
(`schema_version: safe2.provider-text-scan.v1`). Its `coverage.checks` object
names each check as `applied` or `not_configured`, so a missing allow-list is
never reported as a clean URL check.

A synthetic example lives at
[`tests/fixtures/provider-text/synthetic-install-page.md`](../../tests/fixtures/provider-text/synthetic-install-page.md).
It has four benign `curl` lines and produces four low `COMMAND_IN_DATA`
findings and `HOLD`.

## `safe2 gate skill -o json`

```console
safe2 gate skill PATH [--strict] -o json
```

The default text output is unchanged. With `-o json`, the command prints one
document that follows
[`safe2/data/skill-gate-v1.schema.json`](../data/skill-gate-v1.schema.json)
(`schema_version: safe2.skill-gate.v1`) with `gate`, `findings[]` and
`coverage`. Exit codes are unchanged (0 approve, 1 reject, 2 hold). When a
bounded limit stops the scan, the document reports `REJECT` with
`coverage.complete: false` and the command exits 1.

## TG-013 and TG-010 context tuning

TG-013 flags a network call and an environment variable on the same line. Two
shapes were reported as CRITICAL although no environment value left the host:

| Shape | Before | After |
| --- | --- | --- |
| Environment variable used only as a local file path (`open(os.environ["REPORT_PATH"])`, `Path(...)`, `os.path.*`, `Get-Content`) with no credential-path hint on the line | CRITICAL, REJECT | HIGH, HOLD FOR REVIEW (REJECT with `--strict`), reason in the finding |
| POST to a loopback-only destination (`127.0.0.0/8`, `::1`, `localhost`) | CRITICAL, REJECT | HIGH, HOLD FOR REVIEW (REJECT with `--strict`), reason in the finding |

These remain CRITICAL: an environment value in a request body to a remote host,
a path-only use whose line names a credential location (`.ssh`, `.aws`,
`credentials`, `token`, `.env` and similar), a line that mixes path and value
uses, a line that mixes loopback and remote URLs, a destination held in a
variable, `env |` dumps, and look-alike hosts such as `localhost.example.com`.

TG-010 still reports every raw-IP endpoint as HIGH; a loopback address now says
"local service only" in its reason. Address class is context, not
authorization, so `--strict` still rejects it.

## Limits

- Static heuristics only. A clean result is not proof of safety, and a finding
  is a pattern, not a judgment of the author's intent.
- Lines that start with a shell prompt (a dollar sign or a greater-than sign,
  then a space) are recognised; commands split
  across lines or hidden in encodings other than UTF-8/UTF-16 are not.
- The allow-list matches hosts and their subdomains; it does not check paths.

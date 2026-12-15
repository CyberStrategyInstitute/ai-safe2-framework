# AI SAFE² CLI 1.2.0: Dependency Evidence and Scanner Enforcement

## Why this release

The public 1.1.1 package works, including `safe2.admission`, but its PyPI page
reused repository-oriented instructions. External acceptance also found scanner
policy, precision, coverage, and dependency-vulnerability gaps. Version 1.2.0
repairs the public installation path and adds a provider-backed dependency audit
that distinguishes advisory evidence from static source findings.

## Before and after

| Before 1.2.0 | With 1.2.0 |
| --- | --- |
| Package instructions mixed public installation with source-checkout status. | The PyPI page provides explicit core, complete, admission, and audit installation paths with absolute links. |
| Project help and MCP documentation mixed 161-control and 173-control descriptions. | Current project commands identify the 173-control v3.5 catalog. |
| Scanner YAML settings could be accepted without being applied consistently. | Unsupported settings fail loudly, and control policy applies across regex, structural, credential, and Python-AST findings. |
| Tier 3 could pass a high score with blocking findings. | Tier gates apply score, severity, governance-gap, and ACT-tier rules and name the failure condition. |
| Build output and ignored source could distort or silently narrow results. | Git ignore rules remove ignored build output; ignored eligible source, configured exclusions, and submodules become explicit coverage gaps. |
| The static version list could miss a newly vulnerable package version. | `safe2 dependencies audit` runs or imports pip-audit and npm-audit evidence, preserves provider coverage, and fails closed when required evidence is unavailable. |
| `mcp 1.29.0` and `1.30.0` could receive indistinguishable dependency results. | Battery tests require all five GitHub-reviewed MCP advisories to fail for 1.29.0 and clear for a provider report with no 1.30.0 findings. |
| MCP-15 and MCP-17 checks existed but were not registered. | Both checks are active and have fail/pass regression cases. |

## Quick start

```console
python -m pip install --upgrade "ai-safe2[all]==1.2.0"
safe2 --version
safe2 self-check --strict
safe2 dependencies audit . --output dependency-audit.json
safe2 gate project . --tier Tier3
```

Install only the dependency-audit provider when the rest of the optional suite
is not needed:

```console
python -m pip install --upgrade "ai-safe2[audit]==1.2.0"
```

The dependency command exits 0 for complete provider evidence with no findings,
1 when advisories are present, and 2 when applicable coverage is incomplete or
the required provider is unavailable. A clear report is not proof that a
dependency is safe or that a mapped AI SAFE² control conforms.

The live Python audit accepts exactly pinned root-level requirements files and
disables dependency resolution and package builds. Projects that only provide
`pyproject.toml` import provider JSON created in a trusted build environment.
The resolution-free live scan reports advisories in listed packages but remains
incomplete because a requirements file may omit transitive packages. Complete
Python coverage requires an imported full resolved provider report. npm
lifecycle scripts are disabled. Provider failures and malformed output produce
incomplete coverage instead of a clean result.

Project scanner policy can tighten built-in tier requirements but cannot weaken
them silently. Disabled controls, lowered severities, exclusions,
less-sensitive entropy settings, and lower score penalties mark coverage as
reduced and fail the gate by default. Test files remain visible for credential
formats. The scanner covers Git tracked files and non-ignored untracked files;
ignored build output is not read. Any ignored eligible source is reported as
reduced coverage rather than a clean scan.

## Publication controls

Merging the reviewed release pull request adds one immutable 1.2.0 release
record. The main-branch workflow rebuilds and tests the package, publishes
through PyPI trusted publishing, verifies served files against reviewed digests,
installs the PyPI-served wheel, runs installed-package checks, tags the exact
revision, and creates the GitHub release.

Publication confirms reviewed-byte delivery and installed-package behavior. It
does not establish framework conformance, deployment authorization,
certification, exploitability, or effectiveness in an untested environment.

## Links

- [PyPI package](https://pypi.org/project/ai-safe2/)
- [Complete CLI guide](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/README.md)
- [Release workflow](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/CLI-RELEASE-WORKFLOW.md)
- [Security policy](https://github.com/CyberStrategyInstitute/ai-safe2-framework/security/policy)

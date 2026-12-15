# AI SAFE² CLI 1.1.2: Public Installation and Release UX Repair

## Why this release

The 1.1.1 package works, including `safe2.admission`, but its PyPI page reused a
repository-oriented README. That left stale prepublication wording and relative
links that do not resolve correctly on PyPI. Version 1.1.2 repairs the public
installation path and corrects project-scanner defects found during external
workflow acceptance.

## Before and after

| Before 1.1.2 | With 1.1.2 |
| --- | --- |
| The package page led with source-checkout context. | Public installation is the first supported path. |
| Relative documentation links could resolve under `pypi.org/project/ai-safe2/`. | Every package-page documentation link uses an explicit GitHub or PyPI URL. |
| Text still said to install after publication succeeded. | Instructions describe the package as published only after the guarded workflow completes. |
| Core, complete, and admission installs were difficult to compare. | All three install choices are copyable and version-pinned. |
| GitHub releases could be created without becoming the latest release. | A verified 1.1.2 GitHub release is marked latest after PyPI byte verification. |
| Project help and MCP documentation mixed 161-control and 173-control descriptions. | Current project commands and documentation identify the 173-control v3.5 catalog. |
| The documented scanner YAML was not loaded and users could not add exclusions. | `scan`, `score`, and `gate` accept `--config` and repeatable `--exclude` options through one shared engine; project gates require caller acknowledgment of reduced coverage. |
| Tier 3 could pass a score of 90 or more despite blocking findings. | Tier gates apply score, severity, governance-gap, and configured ACT-tier rules. |
| Test directories were skipped and `.gitignore` was not applied. | Tests remain covered for credential formats; Git projects honor ignored paths and still scan non-ignored untracked files. |
| Recovery, card-number, and adversarial-CI rules produced avoidable false results. | Boundary-aware regression cases cover each reported defect. |
| Accepted configuration could appear active without affecting every finding source. | Unsupported keys fail loudly, and control policy applies across regex, structural, credential, and Python-AST findings. |
| Ignored source and checked-out submodules could disappear from a clean-looking result. | The result marks both conditions as reduced coverage, and the gate fails unless the CI caller explicitly acknowledges that gap. |
| A failed tier gate could report only a generic score failure. | Gate output names the blocking score, severity, governance, or ACT condition. |

## Quick start

```console
python -m pip install --upgrade "ai-safe2[all]==1.1.2"
safe2 --version
safe2 self-check --strict
safe2 start .
```

For a strict project gate with explicit local policy:

```console
safe2 gate project . --tier Tier3
```

Local hooks remain bypassable. Use hosted checks and revision-bound receipts as
merge evidence. If repository settings cannot enforce required checks, make that
evidence an explicit maintainer merge condition.

Project scanner policy can tighten built-in tier requirements but cannot weaken
them. A gate fails when configuration or ignore rules reduce supported-file
coverage unless the CI caller explicitly adds `--allow-reduced-coverage`.

## Publication controls

Merging the reviewed release pull request adds one immutable 1.1.2 release
record. The main-branch workflow then rebuilds and tests the package, publishes
through PyPI trusted publishing, verifies both served files against the reviewed
digests, installs the PyPI-served wheel, runs installed-package checks, tags the
exact revision, and creates the GitHub release.

Publication confirms the reviewed bytes were served and exercised. It does not
establish framework conformance, deployment authorization, certification, or
effectiveness in an untested environment.

## Links

- [PyPI package](https://pypi.org/project/ai-safe2/)
- [Complete CLI guide](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/README.md)
- [Release workflow](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/CLI-RELEASE-WORKFLOW.md)
- [Security policy](https://github.com/CyberStrategyInstitute/ai-safe2-framework/security/policy)

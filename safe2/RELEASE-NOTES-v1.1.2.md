# AI SAFE² CLI 1.1.2: Public Installation and Release UX Repair

## Why this release

The 1.1.1 package works, including `safe2.admission`, but its PyPI page reused a
repository-oriented README. That left stale prepublication wording and relative
links that do not resolve correctly on PyPI. Version 1.1.2 repairs the public
installation path without changing CLI command or evidence semantics.

## Before and after

| Before 1.1.2 | With 1.1.2 |
| --- | --- |
| The package page led with source-checkout context. | Public installation is the first supported path. |
| Relative documentation links could resolve under `pypi.org/project/ai-safe2/`. | Every package-page documentation link uses an explicit GitHub or PyPI URL. |
| Text still said to install after publication succeeded. | Instructions describe the package as published only after the guarded workflow completes. |
| Core, complete, and admission installs were difficult to compare. | All three install choices are copyable and version-pinned. |
| GitHub releases could be created without becoming the latest release. | A verified 1.1.2 GitHub release is marked latest after PyPI byte verification. |

## Quick start

```console
python -m pip install --upgrade "ai-safe2[all]==1.1.2"
safe2 --version
safe2 self-check --strict
safe2 start .
```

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

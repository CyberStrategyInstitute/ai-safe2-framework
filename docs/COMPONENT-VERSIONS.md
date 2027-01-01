# Component versions and publication boundaries

Framework, implementation, schema, protocol, and publication versions are
independent. This map describes the current source tree. PyPI publication
versions were verified on 2026-12-20 and are a dated observation.

| Component | Source version | Published package / availability | Authority |
| --- | --- | --- | --- |
| AI SAFE² framework | 3.5.0 | Repository normative documents | `ai-safe2.manifest.json` |
| AI SAFE² CLI | 1.2.1 | Last verified observation: [Published CLI 1.2.0 on PyPI](https://pypi.org/project/ai-safe2/1.2.0/). | Root `pyproject.toml`, `safe2/__init__.py` |
| NEXUS SDK and Sovereign Gateway scaffold | 0.6.2 | [Published SDK 0.6.2 on PyPI](https://pypi.org/project/nexus-a2a-sdk/0.6.2/). [GitHub release](https://github.com/CyberStrategyInstitute/ai-safe2-framework/releases/tag/nexus-v0.6.2). See [Unreleased](../NEXUS/CHANGELOG.md#unreleased) for source additions since the tag. | `NEXUS/pyproject.toml`, SDK `__version__` |
| Core Gateway, north-south provider proxy | 3.0.0 | Repository reference component; no package publication asserted | `gateway/main.py` |
| MCP knowledge server | 3.1.0 | Repository package metadata; publication not asserted | `skills/mcp/pyproject.toml` |
| Developer Workflow | 0.1.0 | Contract preview; minimum CLI 1.1.1 for a guarded product's admission canaries | `developer-workflow/VERSION`, manifest |

The Developer Workflow's CLI minimum and 1.1.1 installation pin are
intentional. Version 1.1.0 cannot run the admission canary from a public wheel
because its package metadata and wheel omit that surface.
Local Docker image tags and source release notes do not establish container or
package publication.

## Checks and maintenance

`scripts/check_framework_version_labels.py` checks framework labels and named
MCP controls. Its historical/component exceptions intentionally preserve old
evidence identities. It did not previously check CLI badges, pip pins, runtime
defaults, Docker labels, or publication status.

`scripts/check_component_versions.py` adds source/runtime/manifest comparisons,
current component claim checks, published installation pins, and source-build
deployment metadata. It runs in the unfiltered consistency workflow on PRs and
main pushes. Its negative tests mutate stale badges, pins, defaults, and
metadata. Historical controls and protocol identifiers remain unchanged.

The reviewed inventory is `.ai-safe2/component-versions.json`. Its publication
versions are separate from source metadata. The scheduled/manual release audit
runs `python scripts/check_component_versions.py --check-pypi`; a package-index
failure is an error, not evidence of a valid publication. After an authorized
release, verify PyPI, then update the inventory, published install commands,
status text, and this map together. Do not infer publication from a source bump.

Keep `ai-safe2-controls-v3.0.json` and its packaged mirror byte-identical. The
v3.5 taxonomy has 173 controls; the v3.1 catalog remains a compatibility artifact. Core Gateway v3.0 is not a
stale framework label, and `CP.5.APAY/0.4`, `nexus-agbom/0.3`, schema filenames,
and NEXUS-A2A compatibility bindings retain their independent contract versions.

## Licensing scope

The root MIT code and CC BY-SA 4.0 documentation defaults apply unless a
subdirectory designates otherwise. NEXUS has its own Apache-2.0 license and
notices; Developer Workflow has its own license. This map clarifies existing
scope and does not relicense anything. Check destination-path terms when
copying or packaging files.

Repository skill source descriptions already name framework v3.1. An older
installed copy outside the repository is a separate installation and is not
updated by changing these source files.

## Publication handoff

After each upload, the release owner checks both package indexes with
`python scripts/check_component_versions.py --check-pypi`. Record the observation
date, update the inventory and published links together, and preserve old receipts.
An unavailable index leaves publication unverified. Developer Workflow follows
its own [reviewed lock](../developer-workflow/upstreams.lock.json) and cooldown.
Change that install pin in a separate dependency review.

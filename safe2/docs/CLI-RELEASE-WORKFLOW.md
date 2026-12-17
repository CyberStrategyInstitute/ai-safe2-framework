# AI SAFE2 CLI release workflow

This workflow applies the NEXUS release baseline to `ai-safe2`. A maintainer
reviews one release pull request. Merging that pull request is the publication
decision. No separate GitHub release must be created first.

## Release contract

1. Set the source version consistently in the package and component metadata.
2. Add `safe2/releases/<version>.json` using `safe2-cli-release/v1`.
3. Add `safe2/RELEASE-NOTES-v<version>.md` with no placeholders.
4. Open the release pull request and let the hosted qualification checks finish.
5. Merge only after the release owner approves the exact revision and evidence.

Local commit and push hooks are advisory because a user can pass `--no-verify`.
The release decision must use hosted qualification results and evidence bound to
the exact revision being merged. If repository settings cannot require those
checks, the maintainer applies the same rule procedurally and does not treat a
local hook as enforcement.

The release record is immutable. A pull request may add exactly one record, its
version must match `pyproject.toml`, and the version must not already exist on the
target package index.

## What merge does

On the trusted `main` branch, the workflow:

1. selects the newly added release record;
2. reruns the full CLI and scanner tests;
3. checks component metadata and packaged examples;
4. builds one wheel and one source distribution;
5. installs and exercises the wheel outside the source tree;
6. creates decision evidence and SHA-256 checksums;
7. publishes through PyPI trusted publishing;
8. waits for PyPI to serve both files with the exact built digests;
9. downloads the served wheel, compares its bytes, installs it, and runs smoke checks;
10. tags the exact built commit as `safe2-cli-v<version>` and creates the GitHub
    release as `AI SAFE² CLI v<version>` with the verified distribution and
    checksum record. Product-specific tags distinguish CLI releases from AI SAFE²
    framework, NEXUS, and other component releases in the same repository.

An ordinary merge without a new release record does not publish. Pull requests
build and validate but cannot publish. Only the two publish jobs receive an OIDC
identity token.

## TestPyPI

Run the workflow manually with `target=testpypi` to exercise the same build and
verification path against TestPyPI. A manual run never publishes to production
PyPI and never creates a production tag or GitHub release.

## Failure and recovery

- If qualification fails before upload, fix the pull request. Nothing was published.
- If upload succeeds but verification fails, do not upload replacement bytes under
  the same version. Inspect the package index, the retained build, and checksums.
- If PyPI is eventually consistent, rerun the failed verification job. The workflow
  checks whether the exact files are already present before any new release attempt.
- PyPI versions and release records are immutable. Ship a new patch version for a
  code or metadata correction.
- If tag or GitHub release creation fails after verified publication, rerun that job.
  It accepts an existing tag only when it points to the exact built commit.

## Version policy

- Patch: compatible fixes, evidence corrections, or hardening.
- Minor: backward-compatible commands, schemas, or integrations.
- Major: incompatible command, assessment, scoring, or data-contract changes.

Publication proves only that the reviewed bytes were built, published, retrieved,
and exercised as recorded. It does not establish framework conformance,
certification, deployment authorization, or effectiveness in an untested system.

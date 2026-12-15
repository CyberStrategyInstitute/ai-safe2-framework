# AI SAFE² CLI

AI SAFE² CLI inventories agent systems, captures bounded evidence, checks
explicit claims, screens skills, supports AI Sovereign Maturity assessments,
and produces machine-readable evidence plus human-readable Decision Cards.
It supports decisions. It does not certify compliance, authorize deployment,
or take action on a person's behalf.

[![PyPI](https://img.shields.io/pypi/v/ai-safe2?color=F6921E)](https://pypi.org/project/ai-safe2/)
[![Python](https://img.shields.io/pypi/pyversions/ai-safe2?color=005696)](https://pypi.org/project/ai-safe2/)
[![License](https://img.shields.io/pypi/l/ai-safe2?color=15803D)](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/LICENSE-MIT)

## Install

Use an isolated Python 3.11 through 3.14 environment.

Complete feature set:

```console
python -m pip install --upgrade "ai-safe2[all]==1.2.0"
safe2 self-check --strict
```

Core commands only:

```console
python -m pip install --upgrade "ai-safe2==1.2.0"
```

Skill admission only:

```console
python -m pip install --upgrade "ai-safe2[admission]==1.2.0"
safe2 admission --help
```

Dependency audit only:

```console
python -m pip install --upgrade "ai-safe2[audit]==1.2.0"
safe2 dependencies audit . --output dependency-audit.json
```

The live Python audit requires exactly pinned root-level `requirements*.txt`
files. It disables dependency resolution and package builds. For projects that
only provide `pyproject.toml`, generate `pip-audit` JSON in a trusted build
environment and import it with `--python-report`. Invalid or unavailable
provider evidence returns incomplete coverage and exit 2. The resolution-free
live scan also remains incomplete because a requirements file may omit
transitive packages. It reports advisories in listed packages, but complete
Python coverage requires an imported full resolved provider report.

## Start safely

Preview the local assessment plan before allowing content inspection:

```console
safe2 start .
safe2 start . --execute
```

The first command writes nothing. The second performs the approved bounded
workflow. Add `--scan-content` or `--inspect-config` only after reviewing the
scope. Network, cloud, account, and remote-system access require separate,
explicit authorization.

## Common workflows

| Need | Command |
| --- | --- |
| Verify the installation | `safe2 self-check --strict` |
| Inventory a multi-agent environment | `safe2 doctor . --assess` |
| Assess a project | `safe2 assess . --scan-content --inspect-config` |
| Screen a skill without executing it | `safe2 gate skill PATH --strict` |
| Audit Python and npm dependencies | `safe2 dependencies audit PATH` |
| Bind reviewed skill bytes | `safe2 admission --help` |
| Query a framework requirement | `safe2 framework query --control CP.12` |
| Run a Challenge Lab workflow | `safe2 challenge --help` |

## Documentation and support

- [Complete CLI guide](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/README.md)
- [Guided start](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/GUIDED-START.md)
- [Installation self-check](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/INSTALLATION-CHECK.md)
- [Command reference](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/safe2/docs/README.md)
- [Security policy](https://github.com/CyberStrategyInstitute/ai-safe2-framework/security/policy)
- [Release history](https://github.com/CyberStrategyInstitute/ai-safe2-framework/releases)
- [Report an issue](https://github.com/CyberStrategyInstitute/ai-safe2-framework/issues)

AI SAFE² Framework documentation and individual repository paths may use
licenses different from the CLI code. Review the
[licensing map](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/main/docs/LICENSING.md)
before copying or redistributing repository content.

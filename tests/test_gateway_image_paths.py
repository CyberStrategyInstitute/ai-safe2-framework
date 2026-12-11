"""Every root Dockerfile build input must trigger the Gateway image workflow.

The Gateway Image workflow is path-filtered. If a file the Dockerfile copies is
missing from either filter, renaming or deleting it can break `docker build`
without the smoke test running.
"""

from __future__ import annotations

import re
import shlex
from pathlib import Path

import pytest
import yaml  # fail closed: a missing parser must not skip this check

ROOT = Path(__file__).resolve().parents[1]
DOCKERFILE = ROOT / "Dockerfile"
WORKFLOW = ROOT / ".github" / "workflows" / "gateway-image.yml"


def _copy_sources() -> list[str]:
    sources: list[str] = []
    for raw in DOCKERFILE.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line.upper().startswith("COPY "):
            continue
        args = [a for a in shlex.split(line[5:]) if not a.startswith("--")]
        assert len(args) >= 2, f"unparseable COPY: {raw!r}"
        sources.extend(args[:-1])
    return sources


def _filters() -> dict[str, list[str]]:
    data = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    # PyYAML (YAML 1.1) loads the bare key `on` as boolean True.
    triggers = data.get("on", data.get(True))
    assert isinstance(triggers, dict), "workflow triggers missing"
    out: dict[str, list[str]] = {}
    for event in ("push", "pull_request"):
        paths = (triggers.get(event) or {}).get("paths")
        assert isinstance(paths, list) and paths, f"{event}.paths missing or empty"
        out[event] = paths
    return out


def _glob_regex(pattern: str) -> re.Pattern[str]:
    # GitHub Actions path globs: `**` crosses directories, `*` does not.
    parts = re.split(r"(\*\*|\*)", pattern)
    body = "".join(
        ".*" if p == "**" else "[^/]*" if p == "*" else re.escape(p) for p in parts
    )
    return re.compile(rf"\A{body}\Z")


def _covered(source: str, patterns: list[str]) -> bool:
    probe = source.rstrip("/")
    if source.endswith("/"):
        probe += "/sub/any-file"
    return any(_glob_regex(pat).match(probe) for pat in patterns)


def test_dockerfile_has_copy_sources() -> None:
    sources = _copy_sources()
    assert "pyproject.toml" in sources
    assert all(not s.startswith(("/", "..")) for s in sources), sources


@pytest.mark.parametrize("event", ["push", "pull_request"])
def test_every_copy_source_triggers_workflow(event: str) -> None:
    patterns = _filters()[event]
    assert "Dockerfile" in patterns
    missing = [s for s in _copy_sources() if not _covered(s, patterns)]
    assert not missing, f"{event}.paths does not cover Dockerfile inputs: {missing}"

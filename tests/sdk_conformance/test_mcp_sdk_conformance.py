"""Behavioural conformance battery for the MCP Python SDK advisory cluster fixed in mcp 1.30.0.

Each advisory has one probe script under ``probes/``. The battery installs the
vulnerable release (mcp 1.29.0) and the fixed release (mcp 1.30.0) into two
throwaway virtual environments and runs every probe against both, each in its
own subprocess with a minimal environment (no proxy variables, no credentials).
A probe exercises the real SDK API and prints one JSON verdict:
``{"advisory", "attack_succeeded", "evidence"}``.

A case passes only when the attack succeeds on 1.29.0 AND is blocked on 1.30.0.
A probe that cannot tell the two versions apart fails the case; the criterion is
never relaxed to make a case pass.

The battery needs network access once, to install the two SDK releases, so it is
opt-in: set ``AISAFE2_SDK_CONFORMANCE=1``. Environments are cached under
``AISAFE2_SDK_CONFORMANCE_CACHE`` (default: the system temp directory). Set
``AISAFE2_SDK_CONFORMANCE_REPORT`` to a file path to keep the verdict table as
JSON evidence.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import venv
from pathlib import Path

import pytest

from safe2.commands.dependencies import _ADVISORY_CONTROLS as ADVISORY_CONTROLS

VULNERABLE = "1.29.0"
FIXED = "1.30.0"
PROBE_DIR = Path(__file__).resolve().parent / "probes"
# trio supplies the virtual clock the CVE-2026-59951 probe uses to pass 31 idle minutes instantly.
EXTRA_PACKAGES = ("trio>=0.25",)

ADVISORIES = {
    "CVE-2026-116684": "probe_cve_2026_116684.py",
    "CVE-2026-116685": "probe_cve_2026_116685.py",
    "CVE-2026-116686": "probe_cve_2026_116686.py",
    "CVE-2026-59951": "probe_cve_2026_59951.py",
    "CVE-2026-115563": "probe_cve_2026_115563.py",
}

ENABLED = os.environ.get("AISAFE2_SDK_CONFORMANCE") == "1"

requires_opt_in = pytest.mark.skipif(
    not ENABLED,
    reason="MCP SDK behavioural conformance is opt-in because it installs mcp 1.29.0 and "
    "1.30.0 from PyPI; set AISAFE2_SDK_CONFORMANCE=1 to run it",
)

_RESULTS: dict[str, dict[str, dict]] = {}


def _cache_root() -> Path:
    configured = os.environ.get("AISAFE2_SDK_CONFORMANCE_CACHE")
    base = Path(configured) if configured else Path(tempfile.gettempdir()) / "aisafe2-sdk-conformance"
    return base / f"py{sys.version_info.major}{sys.version_info.minor}"


def _interpreter(env_dir: Path) -> Path:
    if os.name == "nt":
        return env_dir / "Scripts" / "python.exe"
    return env_dir / "bin" / "python"


def _installed_version(python: Path) -> str | None:
    if not python.exists():
        return None
    probe = subprocess.run(
        [str(python), "-I", "-c", "import importlib.metadata as m, trio; print(m.version('mcp'))"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    return probe.stdout.strip() if probe.returncode == 0 else None


def _sdk_environment(version: str) -> Path:
    env_dir = _cache_root() / f"mcp-{version}"
    python = _interpreter(env_dir)
    if _installed_version(python) == version:
        return python
    venv.EnvBuilder(with_pip=True, clear=True).create(env_dir)
    install = subprocess.run(
        [str(python), "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
         f"mcp=={version}", *EXTRA_PACKAGES],
        capture_output=True,
        text=True,
        timeout=900,
        check=False,
    )
    if install.returncode != 0:
        pytest.fail(f"could not install mcp=={version}: {install.stderr[-2000:]}")
    installed = _installed_version(python)
    if installed != version:
        pytest.fail(f"expected mcp {version} in {env_dir}, found {installed}")
    return python


@pytest.fixture(scope="session")
def sdk_pythons() -> dict[str, Path]:
    return {version: _sdk_environment(version) for version in (VULNERABLE, FIXED)}


@pytest.fixture(scope="module", autouse=True)
def _conformance_report():
    yield
    target = os.environ.get("AISAFE2_SDK_CONFORMANCE_REPORT")
    if target and _RESULTS:
        document = {
            "schema": "aisafe2.mcp-sdk-conformance.v1",
            "vulnerable_version": VULNERABLE,
            "fixed_version": FIXED,
            "python": f"{sys.version_info.major}.{sys.version_info.minor}",
            "pass_rule": "attack succeeds on the vulnerable release and is blocked on the fixed release",
            "results": _RESULTS,
        }
        Path(target).write_text(json.dumps(document, indent=2, sort_keys=True), encoding="utf-8")


def _minimal_environment() -> dict[str, str]:
    """Probes need no network and no credentials: pass only what an interpreter needs to start."""
    keep = ("PATH", "SYSTEMROOT", "TEMP", "TMP", "TMPDIR", "LANG", "LC_ALL")
    env = {key: os.environ[key] for key in keep if key in os.environ}
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    return env


def _run_probe(python: Path, script: str) -> dict:
    completed = subprocess.run(
        [str(python), "-I", str(PROBE_DIR / script)],
        capture_output=True,
        text=True,
        timeout=180,
        env=_minimal_environment(),
        check=False,
    )
    lines = [line for line in completed.stdout.splitlines() if line.strip()]
    if completed.returncode != 0 or not lines:
        pytest.fail(
            f"{script} did not produce a verdict (exit {completed.returncode}): "
            f"{completed.stderr[-2000:]}"
        )
    return json.loads(lines[-1])


@requires_opt_in
@pytest.mark.parametrize("advisory", sorted(ADVISORIES))
def test_attack_succeeds_on_129_and_is_blocked_on_130(advisory: str, sdk_pythons) -> None:
    script = ADVISORIES[advisory]
    verdicts = {version: _run_probe(python, script) for version, python in sdk_pythons.items()}
    _RESULTS[advisory] = {
        version: {
            "attack_succeeded": verdict.get("attack_succeeded"),
            "evidence": verdict.get("evidence"),
        }
        for version, verdict in verdicts.items()
    }

    for verdict in verdicts.values():
        assert verdict["advisory"] == advisory
        assert isinstance(verdict["attack_succeeded"], bool)
    assert verdicts[VULNERABLE]["attack_succeeded"] is True, (
        f"{advisory}: the probe did not reproduce the attack on mcp {VULNERABLE}, so it proves "
        f"nothing about the fix: {verdicts[VULNERABLE]['evidence']}"
    )
    assert verdicts[FIXED]["attack_succeeded"] is False, (
        f"{advisory}: the attack still succeeds on mcp {FIXED}: {verdicts[FIXED]['evidence']}"
    )


def test_every_probed_advisory_maps_to_mcp_controls() -> None:
    for advisory in ADVISORIES:
        controls = ADVISORY_CONTROLS[advisory]
        assert any(control.startswith("MCP-") for control in controls), advisory

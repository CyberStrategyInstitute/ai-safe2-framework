from __future__ import annotations

import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
README = ROOT / "safe2" / "PYPI-README.md"


def test_package_uses_a_public_install_readme() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    assert project["readme"] == "safe2/PYPI-README.md"
    text = README.read_text(encoding="utf-8")
    assert f"ai-safe2[all]=={project['version']}" in text
    assert "safe2 self-check --strict" in text
    assert "after PyPI publication succeeds" not in text
    assert "pip install -e" not in text


def test_pypi_readme_has_no_relative_links_or_images() -> None:
    text = README.read_text(encoding="utf-8")
    destinations = re.findall(r"!?\[[^]]*\]\(([^)]+)\)", text)
    assert destinations
    assert all(target.startswith(("https://", "http://", "#")) for target in destinations)


def test_package_metadata_exposes_support_routes() -> None:
    urls = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"][
        "urls"
    ]
    assert {"Homepage", "Repository", "Documentation", "Issues", "Changelog", "Security"} <= set(
        urls
    )

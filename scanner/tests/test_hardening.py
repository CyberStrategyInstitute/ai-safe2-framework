"""Regression tests for scanner quality and bounded execution."""

import shutil
import subprocess
from pathlib import Path

import pytest

from safe2.engines.project import fails, tier_fail
from scanner.scanner import StaticScanner

ROOT = Path(__file__).resolve().parents[2]


def test_function_declaration_is_not_treated_as_model_load(tmp_path: Path) -> None:
    (tmp_path / "models.py").write_text(
        "def load_model(name: str):\n    return name\n", encoding="utf-8"
    )

    result = StaticScanner().scan_project(str(tmp_path))

    assert not any(v.control_id == "A2.3" for v in result.violations)


def test_markdown_and_generated_environments_are_skipped(tmp_path: Path) -> None:
    (tmp_path / "README.md").write_text("eval(user_input)\n", encoding="utf-8")
    generated = tmp_path / ".uv-cache"
    generated.mkdir()
    (generated / "unsafe.py").write_text("eval(user_input)\n", encoding="utf-8")
    evidence_workspace = tmp_path / ".safe2"
    evidence_workspace.mkdir()
    (evidence_workspace / "unsafe.py").write_text("eval(user_input)\n", encoding="utf-8")
    named_environment = tmp_path / ".venv-acceptance"
    named_environment.mkdir()
    (named_environment / "unsafe.py").write_text("eval(user_input)\n", encoding="utf-8")
    named_cache = tmp_path / ".uv-acceptance-cache"
    named_cache.mkdir()
    (named_cache / "unsafe.py").write_text("eval(user_input)\n", encoding="utf-8")

    result = StaticScanner().scan_project(str(tmp_path))

    assert result.meta["scanned_files"] == 0
    assert result.violations == []


def test_scan_stops_at_configured_file_limit(tmp_path: Path) -> None:
    for index in range(3):
        (tmp_path / f"module_{index}.py").write_text("value = 1\n", encoding="utf-8")

    result = StaticScanner(max_files=2).scan_project(str(tmp_path))

    assert result.meta["scanned_files"] == 2
    assert result.meta["scan_truncated"] is True
    assert result.meta["max_files"] == 2


def test_config_exclusions_and_severity_override_are_applied(tmp_path: Path) -> None:
    (tmp_path / "skip.py").write_text("eval(user_input)\n", encoding="utf-8")
    (tmp_path / "keep.py").write_text("eval(user_input)\n", encoding="utf-8")
    config = tmp_path / "scanner.yaml"
    config.write_text(
        "exclusions:\n  file_patterns: [skip.py]\n"
        "control_overrides:\n  P1.T2.1:\n    severity_override: LOW\n",
        encoding="utf-8",
    )

    result = StaticScanner(config_path=str(config)).scan_project(str(tmp_path))

    assert not any(Path(v.file_path).name == "skip.py" for v in result.violations)
    assert any(v.control_id == "P1.T2.1" and v.severity == "LOW" for v in result.violations)
    assert result.meta["config_loaded"] is True
    assert result.meta["coverage_reduced"] is True
    assert fails(result, "Tier1", None) is True
    assert fails(result, "Tier1", None, allow_reduced_coverage=True) is False


def test_shipped_default_config_loads() -> None:
    scanner = StaticScanner(config_path=str(ROOT / "scanner/config/default_rules.yaml"))

    assert scanner.config["thresholds"]["Tier3"]["require_no_governance_gaps"] is True
    assert scanner.rules


def test_unsupported_config_settings_fail_loudly(tmp_path: Path) -> None:
    config = tmp_path / "scanner.yaml"
    config.write_text("act_tier_detection:\n  sensitivity: relaxed\n", encoding="utf-8")

    with pytest.raises(ValueError, match="unsupported scanner config setting"):
        StaticScanner(config_path=str(config))


def test_command_line_exclude_glob_is_applied(tmp_path: Path) -> None:
    (tmp_path / "generated.py").write_text("eval(user_input)\n", encoding="utf-8")

    result = StaticScanner(exclude=("generated.py",)).scan_project(str(tmp_path))

    assert result.meta["scanned_files"] == 0


def test_gitignore_is_respected_but_nonignored_untracked_files_are_scanned(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / ".gitignore").write_text("ignored.py\n", encoding="utf-8")
    (tmp_path / "ignored.py").write_text("eval(user_input)\n", encoding="utf-8")
    (tmp_path / "visible.py").write_text("eval(user_input)\n", encoding="utf-8")

    result = StaticScanner().scan_project(str(tmp_path))

    names = {Path(v.file_path).name for v in result.violations}
    assert "ignored.py" not in names
    assert "visible.py" in names
    assert result.meta["ignored_supported_files"] == 1
    assert result.meta["coverage_reduced"] is True
    assert fails(result, "Tier1", None) is True


def test_ignored_ineligible_catalog_does_not_reduce_coverage(tmp_path: Path) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    (tmp_path / ".gitignore").write_text("generated.schema.json\n", encoding="utf-8")
    (tmp_path / "generated.schema.json").write_text("{}\n", encoding="utf-8")

    result = StaticScanner().scan_project(str(tmp_path))

    assert result.meta["ignored_supported_files"] == 0
    assert result.meta["coverage_reduced"] is False


def test_checked_out_submodule_is_reported_as_reduced_coverage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    if shutil.which("git") is None:
        pytest.skip("git is unavailable")
    subprocess.run(["git", "init", str(tmp_path)], check=True, capture_output=True)
    original_run = subprocess.run

    def fake_run(command, *args, **kwargs):
        if "--stage" in command:
            return subprocess.CompletedProcess(command, 0, stdout=b"160000 abcdef 0\tvendor\0", stderr=b"")
        return original_run(command, *args, **kwargs)

    monkeypatch.setattr("scanner.scanner.subprocess.run", fake_run)

    result = StaticScanner().scan_project(str(tmp_path))

    assert result.meta["unscanned_submodules"] == 1
    assert result.meta["coverage_reduced"] is True
    assert fails(result, "Tier1", None) is True


def test_known_secret_in_test_directory_is_still_reported(tmp_path: Path) -> None:
    tests = tmp_path / "tests"
    tests.mkdir()
    token = "ghp_" + "A" * 36
    (tests / "test_credentials.py").write_text(f'TOKEN = "{token}"\n', encoding="utf-8")

    result = StaticScanner().scan_project(str(tmp_path))

    assert any(v.control_id == "P1.T1.4_ADV" for v in result.violations)


def test_control_override_applies_to_direct_secret_finding(tmp_path: Path) -> None:
    token = "ghp_" + "D" * 36
    (tmp_path / "settings.py").write_text(f'TOKEN = "{token}"\n', encoding="utf-8")
    config = tmp_path / "scanner.yaml"
    config.write_text(
        "control_overrides:\n  P1.T1.4_ADV:\n    severity_override: LOW\n",
        encoding="utf-8",
    )

    result = StaticScanner(config_path=str(config)).scan_project(str(tmp_path))

    assert any(v.control_id == "P1.T1.4_ADV" and v.severity == "LOW" for v in result.violations)


def test_tier3_blocks_high_finding_even_when_score_is_above_90(tmp_path: Path) -> None:
    token = "ghp_" + "B" * 36
    (tmp_path / "settings.py").write_text(f'TOKEN = "{token}"\n', encoding="utf-8")

    result = StaticScanner().scan_project(str(tmp_path))

    assert result.score >= 90
    assert tier_fail(result, "Tier3") is True


def test_project_config_cannot_weaken_tier3_policy(tmp_path: Path) -> None:
    token = "ghp_" + "C" * 36
    (tmp_path / "settings.py").write_text(f'TOKEN = "{token}"\n', encoding="utf-8")
    config = tmp_path / "scanner.yaml"
    config.write_text(
        "thresholds:\n"
        "  Tier3:\n"
        "    min_score: 0\n"
        "    block_on_severity: []\n"
        "    require_no_governance_gaps: false\n"
        "    require_act_tier_max: ACT-4\n",
        encoding="utf-8",
    )

    result = StaticScanner(config_path=str(config)).scan_project(str(tmp_path))

    assert result.score >= 90
    assert tier_fail(result, "Tier3") is True


def test_entropy_and_scoring_reductions_fail_gate_without_explicit_acknowledgment(
    tmp_path: Path,
) -> None:
    (tmp_path / "app.py").write_text("value = 1\n", encoding="utf-8")
    config = tmp_path / "scanner.yaml"
    config.write_text(
        "entropy:\n"
        "  threshold: 9.0\n"
        "  min_token_length: 100\n"
        "scoring:\n"
        "  CRITICAL: 0\n"
        "  HIGH: 0\n",
        encoding="utf-8",
    )

    result = StaticScanner(config_path=str(config)).scan_project(str(tmp_path))

    assert result.meta["coverage_reduced"] is True
    assert set(result.meta["coverage_reduction_reasons"]) >= {
        "raised entropy threshold",
        "raised entropy minimum token length",
        "lowered CRITICAL score penalty",
        "lowered HIGH score penalty",
    }
    assert fails(result, "Tier1", None) is True
    assert fails(result, "Tier1", None, allow_reduced_coverage=True) is False


def test_unknown_scoring_key_fails_loudly(tmp_path: Path) -> None:
    config = tmp_path / "scanner.yaml"
    config.write_text("scoring:\n  BLOCKER: 0\n", encoding="utf-8")

    with pytest.raises(ValueError, match=r"scoring\.BLOCKER"):
        StaticScanner(config_path=str(config))


def test_controls_catalog_is_not_scanned_as_application_input(tmp_path: Path) -> None:
    (tmp_path / "ai-safe2-controls-v3.5.json").write_text(
        '{"example": "4111111111111111"}', encoding="utf-8"
    )

    result = StaticScanner().scan_project(str(tmp_path))

    assert result.meta["scanned_files"] == 0

"""Contract tests for the machine-usable CP.5.MCP v3.5 profile fields."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from safe2.commands.dependencies import _ADVISORY_CONTROLS
from safe2.contracts import validate_artifact
from scanner.rules import mcp_profile

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "skills/mcp/data/mcp-profile-v3.5.json"
MIRRORS = (ROOT / "safe2/data/mcp-profile-v3.5.json", ROOT / "dashboard/public/data/mcp-profile-v3.5.json")
FIELDS = ("condition", "attack_test", "evidence", "remediation")


def _profile() -> dict:
    return json.loads(CANONICAL.read_text(encoding="utf-8"))


def _controls() -> dict[str, dict]:
    return {control["id"]: control for control in _profile()["controls"]}


def test_profile_copies_are_byte_identical() -> None:
    canonical = CANONICAL.read_bytes()
    for mirror in MIRRORS:
        assert mirror.read_bytes() == canonical, mirror


def test_profile_satisfies_its_schema() -> None:
    assert validate_artifact("mcp-profile-v3.5", _profile()) == []


@pytest.mark.parametrize("field", FIELDS)
def test_schema_rejects_a_control_without_each_field(field: str) -> None:
    broken = copy.deepcopy(_profile())
    del broken["controls"][0][field]
    violations = validate_artifact("mcp-profile-v3.5", broken)
    assert violations and violations[0]["validator"] == "required"


def test_schema_rejects_a_control_without_requirements() -> None:
    broken = copy.deepcopy(_profile())
    broken["controls"][0]["requirements"] = []
    assert validate_artifact("mcp-profile-v3.5", broken)


def test_every_control_has_fields_and_a_child_requirement() -> None:
    controls = _controls()
    assert sorted(controls, key=lambda value: int(value.split("-")[1])) == [
        f"MCP-{number}" for number in range(1, 20)
    ]
    for control in controls.values():
        assert control["requirements"], control["id"]
        for field in FIELDS:
            assert len(control[field]) >= 20, (control["id"], field)


def test_previously_empty_controls_gain_their_own_requirements() -> None:
    controls = _controls()
    expected = {"MCP-1": "MCP-R13", "MCP-3": "MCP-R14", "MCP-14": "MCP-R15", "MCP-15": "MCP-R16"}
    for control_id, clause_id in expected.items():
        own = controls[control_id]["requirements"][0]
        assert own["id"] == clause_id
        assert own["owners"] == [control_id]


def test_in_process_interpreter_clause_is_shared_by_command_and_privilege_controls() -> None:
    controls = _controls()
    for control_id in ("MCP-1", "MCP-3"):
        clause = next(item for item in controls[control_id]["requirements"] if item["id"] == "MCP-R20")
        assert clause["owners"] == ["MCP-1", "MCP-3"]
        for word in ("in-process interpreter", "eval", "read-only", "backend"):
            assert word in clause["requirement"]
    assert "in-process interpreter" in controls["MCP-1"]["condition"]
    assert "DataFrame.eval" in controls["MCP-1"]["attack_test"]
    assert "SELECT ... INTO" in controls["MCP-3"]["attack_test"]


def test_dependency_advisory_clause_links_core_controls() -> None:
    clause = next(
        item for item in _controls()["MCP-4"]["requirements"] if item["id"] == "MCP-R17"
    )
    assert clause["core_controls"] == ["P2.T3.10", "P5.T9.4"]
    core = json.loads((ROOT / "safe2/data/ai-safe2-controls-v3.5.json").read_text(encoding="utf-8"))
    core_ids = {item["id"] for item in core["pillar_controls"] + core["cross_pillar_controls"]}
    assert set(clause["core_controls"]) <= core_ids
    for word in ("pip-audit", "npm audit", "OSV", "deploy time"):
        assert word in clause["requirement"]


def test_shared_clauses_are_identical_and_listed_under_every_owner() -> None:
    controls = _controls()
    clauses: dict[str, dict] = {}
    for control in controls.values():
        for clause in control["requirements"]:
            assert control["id"] in clause["owners"]
            assert clauses.setdefault(clause["id"], clause) == clause
    for clause in clauses.values():
        holders = {
            control_id
            for control_id, control in controls.items()
            if any(item["id"] == clause["id"] for item in control["requirements"])
        }
        assert holders == set(clause["owners"]), clause["id"]
    assert sorted(clauses) == [f"MCP-R{number:02d}" for number in range(1, 21)]


def test_regression_vectors_agree_with_the_dependency_audit_mapping() -> None:
    for control in _controls().values():
        for vector in control.get("regression_vectors", []):
            mapped = _ADVISORY_CONTROLS[vector["id"].upper()]
            assert control["id"] in mapped, (vector["id"], control["id"])


def test_mcp_sdk_advisories_carry_the_deploy_time_clause() -> None:
    sdk = {
        vector["id"]
        for control in _controls().values()
        for vector in control.get("regression_vectors", [])
        if vector["package"] == "mcp"
    }
    assert sdk == {
        "CVE-2026-116684",
        "CVE-2026-116685",
        "CVE-2026-116686",
        "CVE-2026-59951",
        "CVE-2026-115563",
    }
    for advisory in sdk:
        assert "MCP-R17" in _ADVISORY_CONTROLS[advisory]


def test_regression_vectors_point_at_existing_probes_and_scanner_checks() -> None:
    registered = {rule.check_fn for rule in mcp_profile.MCP_PROFILE_RULES if rule.check_fn}
    for control in _controls().values():
        for vector in control.get("regression_vectors", []):
            if "conformance_probe" in vector:
                assert (ROOT / vector["conformance_probe"]).is_file(), vector["id"]
            if "scanner_check" in vector:
                module, function = vector["scanner_check"].split("::")
                assert module == "scanner/rules/mcp_profile.py"
                assert getattr(mcp_profile, function) in registered, vector["id"]
            assert "conformance_probe" in vector or "scanner_check" in vector, vector["id"]


def test_mcp19_carries_the_audience_example_and_opt_in_note() -> None:
    mcp19 = _controls()["MCP-19"]
    assert "audience or resource indicator equals this server's canonical resource URI" in mcp19["condition"]
    assert "audience_mismatch" in mcp19["attack_test"]
    vector = next(item for item in mcp19["regression_vectors"] if item["id"] == "CVE-2026-116684")
    assert "validate_token_resource" in vector["note"]

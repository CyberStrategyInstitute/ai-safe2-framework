"""Project (173-control) scan engine.

Thin re-export of the existing scanner/ package (StaticScanner, ScanResult,
ISO42001Report) plus the tier-fail policy logic that used to live inline in
scanner/cli.py's `scan` command. Pulling it out here lets both
`safe2 scan project` and `safe2 gate project` share one policy
implementation instead of two copies drifting apart.
"""

from __future__ import annotations

from pathlib import Path

from scanner.report import ISO42001Report  # noqa: F401
from scanner.scanner import ScanResult, StaticScanner

DEFAULT_CONTROLS_JSON = (
    Path(__file__).resolve().parent.parent / "data" / "ai-safe2-controls-v3.5.json"
)


def run_scan(
    path: str,
    controls_json: str | None = None,
    max_files: int = 10_000,
    config_path: str | None = None,
    exclude: tuple[str, ...] = (),
) -> ScanResult:
    """Run the 173-control static audit against a project path.

    Falls back to the controls JSON bundled with the safe2 package if the
    caller didn't supply one and StaticScanner's own relative-path lookup
    (which assumes a repo checkout layout) doesn't find one either.
    """
    resolved = controls_json
    if resolved is None and DEFAULT_CONTROLS_JSON.exists():
        resolved = str(DEFAULT_CONTROLS_JSON)
    scanner = StaticScanner(
        controls_json=resolved,
        max_files=max_files,
        config_path=config_path,
        exclude=exclude,
    )
    return scanner.scan_project(path)


def tier_failure_reasons(result: ScanResult, tier: str) -> list[str]:
    """Return each score, severity, governance, or ACT policy failure."""
    defaults = {
        "Tier1": {"min_score": 50, "block_on_severity": ["CRITICAL"]},
        "Tier2": {"min_score": 70, "block_on_severity": ["CRITICAL", "HIGH"]},
        "Tier3": {
            "min_score": 90,
            "block_on_severity": ["CRITICAL", "HIGH", "MEDIUM"],
            "require_no_governance_gaps": True,
            "require_act_tier_max": "ACT-2",
        },
    }
    baseline = defaults[tier]
    configured = result.meta.get("gate_policy", {}).get(tier, {}) or {}
    policy = dict(baseline)
    policy["min_score"] = max(
        float(baseline["min_score"]), float(configured.get("min_score", baseline["min_score"]))
    )
    policy["block_on_severity"] = sorted(
        set(baseline.get("block_on_severity", [])) | set(configured.get("block_on_severity", []))
    )
    policy["require_no_governance_gaps"] = bool(
        baseline.get("require_no_governance_gaps") or configured.get("require_no_governance_gaps")
    )
    rank = {"ACT-1": 1, "ACT-2": 2, "ACT-3": 3, "ACT-4": 4}
    baseline_max = baseline.get("require_act_tier_max")
    configured_max = configured.get("require_act_tier_max")
    if baseline_max and configured_max:
        policy["require_act_tier_max"] = min(
            (baseline_max, configured_max), key=lambda value: rank.get(value, 0)
        )
    else:
        policy["require_act_tier_max"] = baseline_max or configured_max
    reasons: list[str] = []
    if result.score < float(policy["min_score"]):
        reasons.append(f"score {result.score}/100 is below {policy['min_score']}")
    blocked = set(policy.get("block_on_severity", []))
    present = sorted({finding.severity for finding in result.violations if finding.severity in blocked})
    if present:
        reasons.append("blocking finding severity: " + ", ".join(present))
    if policy.get("require_no_governance_gaps") and result.governance_gaps:
        reasons.append(f"{len(result.governance_gaps)} governance gap(s)")
    maximum = policy.get("require_act_tier_max")
    estimated = result.act_estimate.get("estimated_tier")
    if maximum and estimated and rank.get(estimated, 0) > rank.get(maximum, 0):
        reasons.append(f"estimated {estimated} exceeds permitted {maximum}")
    return reasons


def tier_fail(result: ScanResult, tier: str) -> bool:
    """Apply score, severity, governance, and ACT limits for a selected tier."""
    return bool(tier_failure_reasons(result, tier))


def fails(
    result: ScanResult,
    tier: str,
    fail_under: float | None,
    *,
    allow_reduced_coverage: bool = False,
) -> bool:
    if result.meta.get("scan_truncated"):
        return True
    if result.meta.get("coverage_reduced") and not allow_reduced_coverage:
        return True
    if fail_under is not None:
        return result.score < fail_under
    return tier_fail(result, tier)

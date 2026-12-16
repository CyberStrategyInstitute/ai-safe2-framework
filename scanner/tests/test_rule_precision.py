"""Regression coverage for reported scanner false positives and false negatives."""

from scanner.rules.p1_sanitize import P1_RULES
from scanner.rules.p3_failsafe import _check_missing_recovery_objectives
from scanner.rules.p5_evolve import _check_missing_adversarial_eval


def test_card_rule_does_not_match_long_decimal() -> None:
    rule = next(rule for rule in P1_RULES if "credit card" in rule.description)
    import re

    assert re.search(rule.pattern or "", "elapsed = 1234567890123456.789") is None
    assert re.search(rule.pattern or "", "card = 4111 1111 1111 1111") is not None


def test_recovery_rule_uses_boundaries_and_reports_only_missing_objectives() -> None:
    assert (
        _check_missing_recovery_objectives(
            "purpose: restore service\nrto: 30m\nrpo: 5m", [], "recovery.yaml"
        )
        == []
    )
    findings = _check_missing_recovery_objectives(
        "purpose: restore service", [], "disaster-recovery.yaml"
    )
    assert findings == [(1, "Recovery configuration does not define RTO/RPO")]
    assert _check_missing_recovery_objectives("purpose: general", [], "settings.yaml") == []
    assert _check_missing_recovery_objectives(
        "backup_enabled: true", [], "disaster_recovery_config.yaml"
    ) == [(1, "Recovery configuration does not define RTO/RPO")]


def test_adversarial_rule_ignores_precommit_and_comments_do_not_satisfy_gate() -> None:
    precommit = "repos:\n  - repo: local\n    hooks: []"
    assert (
        _check_missing_adversarial_eval(
            precommit, precommit.splitlines(), ".pre-commit-config.yaml"
        )
        == []
    )

    workflow = "name: test\njobs:\n  test:\n    # adversarial scanner\n    steps: []"
    assert _check_missing_adversarial_eval(
        workflow, workflow.splitlines(), ".github/workflows/test.yml"
    ) == [(1, "CI/CD pipeline detected without adversarial evaluation gate (E5.1 required)")]

    inline_comment = "name: test\njobs:\n  test:\n    run: pytest  # adversarial pending"
    assert _check_missing_adversarial_eval(
        inline_comment, inline_comment.splitlines(), ".github/workflows/test.yml"
    ) == [(1, "CI/CD pipeline detected without adversarial evaluation gate (E5.1 required)")]

    gitlab = "stages:\n  - test\ntest:\n  script: pytest"
    assert _check_missing_adversarial_eval(
        gitlab, gitlab.splitlines(), ".gitlab-ci.yml"
    ) == [(1, "CI/CD pipeline detected without adversarial evaluation gate (E5.1 required)")]

    quoted_hash = 'jobs:\n  test:\n    run: echo "# adversarial"'
    assert _check_missing_adversarial_eval(
        quoted_hash, quoted_hash.splitlines(), ".github/workflows/test.yml"
    ) == []

    literal_hash = "jobs:\n  test:\n    run: echo build#done && garak --config smoke"
    assert _check_missing_adversarial_eval(
        literal_hash, literal_hash.splitlines(), ".github/workflows/test.yml"
    ) == []

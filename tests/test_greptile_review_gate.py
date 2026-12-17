import io
import json
import sys
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

import yaml

SCRIPT = Path(__file__).parents[1] / "scripts" / "verify_greptile_review.py"
SPEC = spec_from_file_location("verify_greptile_review", SCRIPT)
assert SPEC and SPEC.loader
MODULE = module_from_spec(SPEC)
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)
evaluate = MODULE.evaluate
ROOT = Path(__file__).parents[1]


def actor(login="greptile-apps[bot]"):
    return {"user": {"login": login}}


def test_rejects_missing_current_head_review():
    result = evaluate(
        head_sha="b" * 40,
        reviews=[actor() | {"commit_id": "a" * 40, "body": "Full prior review"}],
        issue_comments=[],
        review_comments=[],
    )
    assert not result.ok
    assert "current head" in result.reason


def test_rejects_quota_message_even_when_review_event_exists():
    review = actor() | {
        "id": 7,
        "commit_id": "b" * 40,
        "submitted_at": "2026-09-23T12:00:00Z",
        "body": "The account has reached the 50-credit limit. Upgrade your plan.",
    }
    result = evaluate(
        head_sha="b" * 40,
        reviews=[review],
        issue_comments=[],
        review_comments=[],
    )
    assert not result.ok
    assert "did not complete" in result.reason


def test_rejects_provider_check_when_free_review_credits_are_exhausted():
    result = evaluate(
        head_sha="b" * 40,
        reviews=[],
        issue_comments=[],
        review_comments=[],
        check_runs=[
            {
                "app": {"slug": "greptile-apps"},
                "name": "Greptile Security",
                "conclusion": "neutral",
                "output": {
                    "title": "Security paused",
                    "summary": "Your organization used all free review credits this billing period.",
                },
            }
        ],
    )
    assert not result.ok
    assert "free review credits" in result.reason


def test_accepts_substantive_review_of_current_head():
    review = actor() | {
        "id": 7,
        "commit_id": "b" * 40,
        "submitted_at": "2026-09-23T12:00:00Z",
        "body": "Greptile review summary for this revision. " * 4,
    }
    inline = actor() | {"pull_request_review_id": 7, "body": "Validate this boundary."}
    result = evaluate(
        head_sha="b" * 40,
        reviews=[review],
        issue_comments=[],
        review_comments=[inline],
    )
    assert result.ok
    assert "1 inline" in result.reason


def test_completed_review_can_discuss_quota_and_rate_limits():
    review = actor() | {"id": 7, "commit_id": "b" * 40}
    inline = actor() | {"pull_request_review_id": 7, "body": "Document the review quota exceeded state."}
    result = evaluate(
        head_sha="b" * 40,
        reviews=[review],
        issue_comments=[],
        review_comments=[inline],
        check_runs=[{
            "app": {"slug": "greptile-apps"},
            "name": "Greptile Review",
            "conclusion": "success",
            "output": {"summary": "Reviewed the rate limit and quota handling."},
        }],
    )
    assert result.ok


def test_reads_provider_check_from_later_page(monkeypatch):
    class Page(io.BytesIO):
        def __init__(self, checks, link=""):
            super().__init__(json.dumps({"check_runs": checks}).encode())
            self.headers = {"Link": link}

    check = {
        "app": {"slug": "greptile-apps"},
        "name": "Greptile Review",
        "conclusion": "neutral",
        "output": {"summary": "Your organization used all free review credits."},
    }
    next_url = "https://api.github.com/repos/example/project/commits/example/check-runs?page=2"
    pages = iter([Page([], f'<{next_url}>; rel="next"'), Page([check])])
    monkeypatch.setattr(MODULE.urllib.request, "urlopen", lambda *_args, **_kw: next(pages))
    checks = MODULE.GitHubClient(repository="example/project", token="fixture").get_check_runs("b" * 40)
    result = evaluate(
        head_sha="b" * 40, reviews=[], issue_comments=[], review_comments=[], check_runs=checks
    )
    assert checks == [check]
    assert not result.ok
    assert "free review credits" in result.reason


def test_security_review_alone_does_not_complete_code_review():
    result = evaluate(
        head_sha="b" * 40,
        reviews=[actor() | {"commit_id": "b" * 40, "body": "Security review published. " * 5}],
        issue_comments=[],
        review_comments=[],
        check_runs=[{
            "app": {"slug": "greptile-apps"},
            "name": "Greptile Security",
            "conclusion": "success",
        }],
    )
    assert not result.ok
    assert "code review is missing" in result.reason


def test_provider_file_count_is_evidence_when_clean_review_has_no_comments():
    result = evaluate(
        head_sha="b" * 40,
        reviews=[],
        issue_comments=[],
        review_comments=[],
        check_runs=[{
            "app": {"slug": "greptile-apps"},
            "name": "Greptile Review",
            "head_sha": "b" * 40,
            "conclusion": "success",
            "output": {"summary": "Greptile has reviewed the Pull Request.\n\n94 files reviewed, 0 comments added."},
        }],
    )
    assert result.ok
    assert "94 files reviewed" in result.reason


def test_stale_provider_summary_cannot_complete_current_head():
    result = evaluate(
        head_sha="b" * 40,
        reviews=[],
        issue_comments=[],
        review_comments=[],
        check_runs=[{
            "app": {"slug": "greptile-apps"},
            "name": "Greptile Review",
            "head_sha": "a" * 40,
            "conclusion": "success",
            "output": {"summary": "Greptile has reviewed the Pull Request.\n\n94 files reviewed, 0 comments added."},
        }],
    )
    assert not result.ok


def test_workflow_does_not_turn_missing_review_into_success():
    workflow_path = ROOT / ".github" / "workflows" / "greptile-required.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)
    job = workflow["jobs"]["current-head-review"]

    assert job["name"] == "Greptile / Current-head review"
    assert "--advisory" not in workflow_text


def test_workflow_uses_trusted_base_and_reads_head_as_data():
    path = ROOT / ".github" / "workflows" / "greptile-required.yml"
    workflow = yaml.safe_load(path.read_text(encoding="utf-8"))
    trigger = workflow.get("on") or workflow[True]
    assert set(trigger) == {"pull_request_target"}
    assert trigger["pull_request_target"]["branches"] == ["main"]
    assert all(value == "read" for value in workflow["permissions"].values())
    steps = workflow["jobs"]["current-head-review"]["steps"]
    checkout, = [step for step in steps if step.get("uses", "").startswith("actions/checkout@")]
    assert checkout["with"]["ref"] == "${{ github.event.pull_request.base.sha }}"
    assert checkout["with"]["persist-credentials"] is False
    assert checkout["with"]["fetch-depth"] == 0
    fetch = next(step for step in steps if step["name"] == "Fetch the candidate as Git data")
    assert 'git rev-parse FETCH_HEAD' in fetch["run"]
    assert 'git checkout' not in fetch["run"]
    route = next(step for step in steps if step.get("id") == "route")
    assert '--base HEAD --head "$HEAD_SHA"' in route["run"]
    assert '--classification-only' in route["run"]


def test_greptile_review_remains_non_required_advisory_context():
    policy = json.loads(
        (ROOT / ".github" / "required-checks.json").read_text(encoding="utf-8")
    )
    context = "Greptile / Current-head review"

    assert context in policy["advisory_contexts"]
    assert context not in {
        check["context"] for check in policy["required_status_checks"]
    }

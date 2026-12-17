import json
import re
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "pr-agent.yml"
CONFIG = ROOT / ".pr_agent.toml"
PREFLIGHT_POLICY = ROOT / ".ai-safe2" / "pr-agent-preflight-policy.json"


def _workflow_value(name: str) -> str:
    text = WORKFLOW.read_text(encoding="utf-8")
    match = re.search(rf"^\s{{6}}{re.escape(name)}:\s+(.+)$", text, re.MULTILINE)
    assert match, f"missing {name} from PR-Agent job policy"
    return match.group(1).strip().strip("'")


def test_provider_chain_is_pinned_and_consistent():
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["config"]
    policy_candidates = json.loads(PREFLIGHT_POLICY.read_text(encoding="utf-8"))["candidate_pool"]
    workflow_candidates = json.loads(_workflow_value("PR_AGENT_FREE_MODEL_POOL"))
    workflow_fallbacks = json.loads(_workflow_value("PR_AGENT_FALLBACK_MODELS"))

    assert workflow_candidates == policy_candidates
    assert len(workflow_candidates) == 8
    assert len(set(workflow_candidates)) == 8
    assert config["model"] == workflow_fallbacks[0]
    assert config["fallback_models"] == []
    assert "openrouter/free" not in [*workflow_candidates, *workflow_fallbacks]
    assert all(model != "openrouter/auto" for model in [*workflow_candidates, *workflow_fallbacks])
    assert workflow_fallbacks == ["gpt-5.6-luna"]


def test_provider_policy_preserves_bounded_attempts_and_evidence():
    config = tomllib.loads(CONFIG.read_text(encoding="utf-8"))["config"]
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert config["num_retries"] == 0
    assert config["retry_same_model_on_timeout"] is False
    assert config["ai_timeout"] == 75
    assert config["max_model_tokens"] == 64000
    assert config["output_run_details"] is True
    assert config["output_run_cost"] is True
    assert "provider_policy:" in workflow
    assert "fallback_models: JSON.parse(process.env.FALLBACK_MODELS)" in workflow
    assert "request_timeout_seconds: Number(process.env.REQUEST_TIMEOUT_SECONDS)" in workflow
    assert "free_max_model_tokens: Number(process.env.FREE_MAX_MODEL_TOKENS)" in workflow
    assert "openai_max_model_tokens: Number(process.env.OPENAI_MAX_MODEL_TOKENS)" in workflow
    assert "id: pr-agent-free" in workflow
    assert "id: free-publication" in workflow
    assert "id: pr-agent-openai" in workflow
    assert 'PR_AGENT_FREE_MAX_MODEL_TOKENS: "16000"' in workflow
    assert 'PR_AGENT_FREE_MAX_CALLS: "1"' in workflow
    assert "config.reasoning_effort: medium" in workflow
    assert "OPENROUTER__KEY: ${{ secrets.OPENROUTER_API_KEY }}" in workflow
    assert "config.model: openrouter/${{ steps.preflight.outputs.selected_model }}" in workflow
    assert "preflight_qualified: process.env.PREFLIGHT_QUALIFIED === 'true'" in workflow
    assert "free_coverage_mode: 'pr_agent_full_diff_single_pass'" in workflow
    assert "timeout-minutes: 5" in workflow
    assert "fallback_invoked: fallbackInvoked" in workflow
    assert "active_failure_count: activeFailures.length" in workflow
    assert "provider_execution:" in workflow
    assert "selected_model: modelMatch?.[1] || null" in workflow
    assert "final_model: observedModels.at(-1) ||" in workflow
    assert "freeReviewProduced ? process.env.SELECTED_FREE_MODEL : null" in workflow
    assert "id: preflight" in workflow
    assert "steps.preflight.outputs.available == 'true'" in workflow
    assert "steps.preflight.outputs.selected_model" in workflow
    assert '"qualified": str(bool(receipt.get("qualified"))).lower()' in (
        (ROOT / "scripts" / "pr_agent_preflight.py").read_text(encoding="utf-8")
    )
    assert "preflight_receipt_sha256" in workflow


def test_pr_agent_uses_pinned_cli_without_docker_hub():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "PR_AGENT_SOURCE_COMMIT: 1d01f24f455bb879c1d9c557ad7de3d72dcc7975" in workflow
    assert '"pr-agent @ git+https://github.com/The-PR-Agent/pr-agent.git@${PR_AGENT_SOURCE_COMMIT}"' in workflow
    assert 'python -m pr_agent.cli --pr_url "$PR_URL" review' in workflow
    assert "GITHUB__USER_TOKEN: ${{ github.token }}" in workflow
    assert "OPENAI__KEY: ${{ secrets.OPENAI_KEY }}" in workflow
    assert "uses: the-pr-agent/pr-agent@" not in workflow
    assert "pragent/pr-agent" not in workflow


def test_unrelated_pr_comments_cannot_cancel_an_active_review():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "!startsWith(github.event.comment.body, '/review')" in workflow
    assert "github.run_id || 'review'" in workflow
    assert "cancel-in-progress: true" in workflow


def test_manual_review_checks_out_the_pull_request_revision():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "github.event.pull_request.head.sha" in workflow
    assert "format('refs/pull/{0}/head', github.event.issue.number)" in workflow
    assert "persist-credentials: false" in workflow


def test_unavailable_free_review_cannot_suppress_fallback():
    import yaml

    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    steps = {step.get("id"): step for step in workflow["jobs"]["review"]["steps"]}
    assert "steps.preflight.outputs.qualified == 'true'" in steps["pr-agent-free"]["if"]
    assert "PREFLIGHT_QUALIFIED" in steps["free-publication"]["env"]
    assert "failureMarkers.some" in steps["free-publication"]["with"]["script"]
    assert "reviewMarkers.some" in steps["free-publication"]["with"]["script"]
    assert "steps.free-publication.outputs.produced != 'true'" in steps["pr-agent-openai"]["if"]


def test_coverage_disclosure_does_not_erase_substantive_review_evidence():
    workflow = WORKFLOW.read_text(encoding="utf-8")

    assert "!normalized.includes('not included in this review')" not in workflow
    assert "const coverageLimited = normalized.includes('not included in this review');" in workflow
    assert "if (coverageLimited) partial.push(evidence);" in workflow
    assert "if (substantiveReview) substantive.push(evidence);" in workflow

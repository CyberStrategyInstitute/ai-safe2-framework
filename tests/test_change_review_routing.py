import subprocess
from pathlib import Path

import pytest

from scripts.classify_pr_change import changed_paths, classify, framework_impact, lightweight_validation, verified_static_pages


def test_solution_change_cannot_be_downgraded_by_label():
    value = classify(["safe2/cli.py", "README.md"], ["review:content"])
    assert value["route"] == "solution"
    assert value["pr_agent_required"] is True


def test_normative_framework_text_uses_impact_route():
    value = classify(["00-cross-pillar/CONTROL.md"])
    assert value["route"] == "framework"
    assert value["compliance_posture"] == "partially_compliant"


def test_research_images_and_editorial_text_use_lightweight_route():
    value = classify(["research/025-Trust-Lifecycle-Governance.md", "assets/diagram.png", "README.md"])
    assert value["route"] == "content"
    assert value["pr_agent_required"] is False
    assert value["greptile_eligible"] is False


def test_framework_label_escalates_ordinary_documentation():
    value = classify(["docs/CONCEPT.md"], ["review:framework"])
    assert value["route"] == "framework"


@pytest.mark.parametrize("path", ["dashboard/new.html", "assets/image.svg", "docs/interactive.mdx",
                                  "00-cross-pillar/interactive.mdx", "deployment/unknown.conf"])
def test_active_or_unclassified_artifacts_stay_on_solution_route(path):
    assert classify([path], ["review:content"])["route"] == "solution"


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(
        ["git", "-C", str(root), "-c", "user.name=Fixture", "-c", "user.email=fixture@example.test",
         "-c", "commit.gpgsign=false", *args], text=True,
    ).strip()


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ("<p>Updated copy</p>", "static_web"),
        ('<p class="different">Original copy</p>', "solution"),
        ("<p>Original copy</p><style>p { color: blue; }</style>", "solution"),
        ("<p>Original copy</p><script>console.log('changed')</script>", "solution"),
        ('<p>Original copy</p><iframe src="about:blank"></iframe>', "solution"),
    ],
)
def test_dashboard_change_checks_markup_at_both_revisions(tmp_path, changed, expected):
    git(tmp_path, "init", "-q")
    page = tmp_path / "dashboard/index.html"
    page.parent.mkdir()
    prefix = "<!doctype html><html><body><script>console.log('existing')</script>"
    suffix = "</body></html>"
    page.write_text(prefix + "<p>Original copy</p>" + suffix, encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    page.write_text(prefix + changed + suffix, encoding="utf-8")
    git(tmp_path, "commit", "-qam", "candidate")
    paths = changed_paths(tmp_path, "HEAD~1", "HEAD")
    web = verified_static_pages(tmp_path, "HEAD~1", "HEAD", paths)
    assert classify(paths, ["review:content"], static_pages=web)["route"] == expected


def test_mixed_web_and_framework_use_solution_route():
    page = "dashboard/index.html"
    assert classify([page, "00-cross-pillar/CONTROL.md"], static_pages={page})["route"] == "solution"


def test_framework_impact_includes_removed_identifiers(tmp_path):
    git(tmp_path, "init", "-q")
    path = "00-cross-pillar/CONTROL.md"
    control = tmp_path / path
    control.parent.mkdir()
    control.write_text("CP.123 applies here.\n", encoding="utf-8")
    reference = tmp_path / "README.md"
    reference.write_text("See CP.123 for details.\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    control.write_text("Updated wording.\n", encoding="utf-8")
    git(tmp_path, "commit", "-qam", "candidate")
    result = framework_impact(tmp_path, "HEAD~1", "HEAD", classify([path], ["review:content"]))
    assert result["status"] == "human_impact_confirmation_required"
    assert result["references"][0]["path"] == "README.md"


def test_conflicting_route_labels_are_rejected():
    try:
        classify(["README.md"], ["review:framework", "review:content"])
    except ValueError as error:
        assert "Only one" in str(error)
    else:
        raise AssertionError("conflicting route labels must fail closed")


@pytest.mark.parametrize("target", [
    "assets/AI%20SAFE2%20Architecture.png",
    "assets/AI%20SAFE2%20Architecture.png?raw=true#preview",
])
def test_editorial_validation_decodes_url_paths(tmp_path, target):
    asset = tmp_path / "assets/AI SAFE2 Architecture.png"
    asset.parent.mkdir()
    asset.write_bytes(b"fixture")
    (tmp_path / "README.md").write_text(f"![Architecture]({target})", encoding="utf-8")
    assert lightweight_validation(tmp_path, classify(["README.md"]))["status"] == "passed"


@pytest.mark.parametrize("target", [
    "assets/missing%20image.png", "../outside.png", "%2e%2e/outside.png",
    "%252e%252e/outside.png", "assets/%FF.png",
])
def test_editorial_validation_rejects_missing_or_escaping_url_paths(tmp_path, target):
    (tmp_path / "README.md").write_text(f"![Architecture]({target})", encoding="utf-8")
    value = lightweight_validation(tmp_path, classify(["README.md"]))
    assert value["status"] == "failed"
    assert value["missing_local_references"] == [{"source": "README.md", "target": target}]


def test_refresh_with_unrelated_main_change_keeps_editorial_scope(tmp_path):
    git(tmp_path, "init", "-q")
    (tmp_path / "README.md").write_text("Original copy.\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "base")
    git(tmp_path, "branch", "trusted-base")
    (tmp_path / "README.md").write_text("Cleaner copy.\n", encoding="utf-8")
    git(tmp_path, "commit", "-qam", "editorial")
    git(tmp_path, "branch", "editorial")
    git(tmp_path, "checkout", "-q", "trusted-base")
    (tmp_path / "upstream.py").write_text("value = 1\n", encoding="utf-8")
    git(tmp_path, "add", ".")
    git(tmp_path, "commit", "-qm", "unrelated main change")
    git(tmp_path, "checkout", "-q", "editorial")
    git(tmp_path, "merge", "--no-edit", "trusted-base")
    paths = changed_paths(tmp_path, "trusted-base", "HEAD")
    assert paths == ["README.md"]
    assert classify(paths)["route"] == "content"

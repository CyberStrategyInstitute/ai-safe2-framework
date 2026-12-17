#!/usr/bin/env python3
"""Route solution, framework, static-web, and editorial changes."""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
from html.parser import HTMLParser
from pathlib import Path
from typing import Any
from urllib.parse import unquote

ROUTE_LABELS = {
    "review:solution": "solution",
    "review:framework": "framework",
    "review:content": "content",
    "review:static-web": "static_web",
}

ROUTE_RANK = {"content": 0, "static_web": 1, "framework": 2, "solution": 3}
STATIC_PAGES = {"dashboard/index.html"}
PASSIVE_TAGS = set("html body div span p h1 h2 h3 h4 h5 h6 section main header footer ul ol li strong em b i br hr small article figure figcaption".split())
PASSIVE_ATTRS = {"title", "lang", "role", "aria-label"}
PROTECTED_TEXT_TAGS = {"script", "style", "iframe", "object", "template", "svg", "noscript", "textarea"}

SOLUTION_PREFIXES = (
    ".github/",
    ".ai-safe2/",
    ".semgrep/",
    "aisafe2_mcp_tools/",
    "challenges/",
    "config/",
    "dashboard/",
    "examples/",
    "gateway/",
    "nexus/",
    "safe2/",
    "scanner/",
    "scripts/",
    "skills/",
    "tests/",
)
SOLUTION_NAMES = {
    ".gitleaks.toml",
    ".pr_agent.toml",
    "agents.md",
    "pyproject.toml",
}
SOLUTION_EXTENSIONS = {
    ".c",
    ".cc",
    ".cpp",
    ".cs",
    ".go",
    ".java",
    ".js",
    ".jsx",
    ".mjs",
    ".ps1",
    ".py",
    ".rb",
    ".rs",
    ".sh",
    ".sql",
    ".ts",
    ".tsx",
}
FRAMEWORK_PREFIXES = (
    "00-cross-pillar/",
    "01-sanitize-isolate/",
    "02-audit-inventory/",
    "03-fail-safe-recovery/",
    "04-engage-monitor/",
    "05-evolve-educate/",
    "aism/",
    "docs/engineering/",
    "forge-act/",
)
CONTENT_EXTENSIONS = {
    ".avif",
    ".bmp",
    ".gif",
    ".ico",
    ".jpeg",
    ".jpg",
    ".pdf",
    ".png",
    ".svg",
    ".webp",
}
TEXT_EXTENSIONS = {".md", ".rst", ".txt"}
IDENTIFIER = re.compile(
    r"\b(?:AI[- ]?SAFE2|SAFE2|AISM|EFA|NEXUS|P[1-5]|CP)[-_. :]*[A-Z0-9][A-Z0-9_.-]*\b",
    re.IGNORECASE,
)
MARKDOWN_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")


def _git(root: Path, *args: str, strip: bool = True) -> str:
    output = subprocess.run(
        ["git", "-C", str(root), *args],
        check=True,
        capture_output=True,
        text=True,
        encoding="utf-8",
    ).stdout
    return output.strip() if strip else output


def changed_paths(root: Path, base: str, head: str) -> list[str]:
    output = _git(root, "diff", "--name-only", "--no-renames", "-z", f"{base}...{head}", strip=False)
    return sorted(path for path in output.split("\0") if path)


def has_special_file_changes(root: Path, base: str, head: str) -> bool:
    raw = _git(root, "diff", "--raw", "--no-renames", "-z", f"{base}...{head}")
    fields = raw.split("\0")
    return any(
        mode not in {"000000", "100644"}
        for entry in fields[::2] if entry
        for mode in entry.lstrip(":").split()[:2]
    )


class PageSurface(HTMLParser):
    """Record markup and data beyond the approved presentation-only subset."""

    def __init__(self) -> None:
        super().__init__()
        self.events: list[tuple[Any, ...]] = []
        self.protected_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if self.protected_text or tag not in PASSIVE_TAGS or any(name not in PASSIVE_ATTRS for name, _ in attrs):
            self.events.append(("start", self.get_starttag_text()))
        if tag in PROTECTED_TEXT_TAGS:
            self.protected_text.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if self.protected_text or tag not in PASSIVE_TAGS:
            self.events.append(("end", tag))
        if self.protected_text and self.protected_text[-1] == tag:
            self.protected_text.pop()

    def handle_data(self, data: str) -> None:
        if self.protected_text or "<" in data:
            self.events.append(("data", data))

    def handle_comment(self, data: str) -> None:
        self.events.append(("comment", data))

    def handle_decl(self, decl: str) -> None:
        self.events.append(("declaration", decl))

    def handle_pi(self, data: str) -> None:
        self.events.append(("processing instruction", data))


def verified_static_pages(root: Path, base: str, head: str, paths: list[str]) -> set[str]:
    merge_base = _git(root, "merge-base", base, head)
    verified: set[str] = set()
    for path in STATIC_PAGES.intersection(paths):
        before, after = PageSurface(), PageSurface()
        try:
            for revision, parser in ((merge_base, before), (head, after)):
                if _git(root, "ls-tree", revision, "--", path).split(" ", 1)[0] != "100644":
                    break
                parser.feed(_git(root, "show", f"{revision}:{path}", strip=False))
                parser.close()
            else:
                if not before.protected_text and not after.protected_text and before.events == after.events:
                    verified.add(path)
        except (subprocess.CalledProcessError, UnicodeError, ValueError):
            continue
    return verified


def classify(paths: list[str], labels: list[str] | None = None, *, static_pages: set[str] | None = None) -> dict[str, Any]:
    normalized = [path.replace("\\", "/") for path in paths]
    lowered = [path.lower() for path in normalized]
    requested = {ROUTE_LABELS[label.lower()] for label in (labels or []) if label.lower() in ROUTE_LABELS}
    if len(requested) > 1:
        raise ValueError("Only one review route label may be used.")

    web = sorted(set(normalized) & (static_pages or set()) & STATIC_PAGES)
    solution = sorted(
        path
        for path, low in zip(normalized, lowered)
        if path not in web and (low in SOLUTION_NAMES
        or low.startswith(SOLUTION_PREFIXES)
        or Path(low).suffix in SOLUTION_EXTENSIONS
        or Path(low).name in {"dockerfile", "makefile"})
    )
    framework = sorted(
        path for path, low in zip(normalized, lowered)
        if low.startswith(FRAMEWORK_PREFIXES) and Path(low).suffix in TEXT_EXTENSIONS
    )
    content = sorted(
        path
        for path, low in zip(normalized, lowered)
        if (Path(low).suffix in (CONTENT_EXTENSIONS - {".svg"}) | TEXT_EXTENSIONS
            or low == "docs/page_map.json") and path not in framework
    )
    solution = sorted(set(solution) | (set(normalized) - set(web + framework + content)))

    override = next(iter(requested), None)
    detected = "framework" if framework else "static_web" if web else "content"
    if solution or (framework and web):
        route = "solution"
        reason = "Executable, unknown, or mixed framework and web changes need full review."
        if override and override != route:
            reason += f" The {override} label cannot lower a detected solution change."
    elif override and ROUTE_RANK[override] > ROUTE_RANK[detected]:
        route = override
        reason = f"The PR explicitly selected the {override} review route."
    elif framework:
        route = "framework"
        reason = "Normative framework or development-method material changed without solution code."
    elif web:
        route = "static_web"
        reason = "Approved static HTML changed without changing its protected markup."
    else:
        route = "content"
        reason = "Only editorial, research, link, image, or other non-solution material changed."

    return {
        "schema_version": "ai-safe2.change-route.v1",
        "route": route,
        "full_review_required": route == "solution",
        "pr_agent_required": route == "solution",
        "greptile_eligible": route == "solution",
        "compliance_posture": "full_candidate" if route == "solution" else "partially_compliant",
        "reason": reason,
        "labels": labels or [],
        "paths": normalized,
        "detected": {"solution": solution, "framework": framework, "content": content, "static_web": web},
    }


def lightweight_validation(root: Path, result: dict[str, Any]) -> dict[str, Any]:
    if result["route"] not in {"content", "static_web", "framework"}:
        return {"required": False, "status": "not_applicable", "missing_local_references": []}
    root = root.resolve()
    checked: list[str] = []
    missing: list[dict[str, str]] = []
    for relative in result["paths"]:
        path = root / relative
        if not path.is_file():
            continue  # Deletion is a valid content change and has no links to inspect.
        checked.append(relative)
        if path.suffix.lower() not in {".md", ".mdx"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        for target in MARKDOWN_LINK.findall(text):
            clean = target.strip("<>").split("#", 1)[0]
            if not clean or re.match(r"^(?:[a-z]+:|//|#)", clean, re.IGNORECASE):
                continue
            # Markdown destinations are URLs: split literal query/fragment
            # delimiters before decoding the path exactly once. Check containment
            # after decoding so encoded traversal never bypasses the boundary.
            try:
                clean = unquote(clean.split("?", 1)[0], errors="strict")
            except UnicodeDecodeError:
                missing.append({"source": relative, "target": target})
                continue
            if not clean:
                continue
            candidate = (path.parent / clean).resolve()
            try:
                candidate.relative_to(root)
            except ValueError:
                missing.append({"source": relative, "target": target})
                continue
            if not candidate.exists():
                missing.append({"source": relative, "target": target})
    return {
        "required": True,
        "status": "passed" if not missing else "failed",
        "checked_paths": checked,
        "missing_local_references": missing,
        "scope": "Changed content files and their local Markdown targets only.",
    }


def framework_impact(root: Path, base: str, head: str, result: dict[str, Any]) -> dict[str, Any]:
    if result["route"] != "framework":
        return {"required": False, "status": "not_applicable", "references": [], "identifiers": []}
    changed = set(result["paths"])
    tokens: set[str] = set()
    for path in changed:
        tokens.add(Path(path).stem.lower())
        if Path(path).suffix.lower() in TEXT_EXTENSIONS:
            diff = _git(root, "diff", "--unified=0", f"{base}...{head}", "--", path)
            for line in diff.splitlines():
                if line.startswith(("+", "-")) and not line.startswith(("+++", "---")):
                    tokens.update(match.group(0).lower() for match in IDENTIFIER.finditer(line))
                    if line[1:].startswith("#"):
                        heading = re.sub(r"^#+\s*", "", line[1:]).strip().lower()
                        if len(heading) >= 8:
                            tokens.add(heading)
    tokens = {token for token in tokens if len(token) >= 4}
    references: list[dict[str, Any]] = []
    searchable = TEXT_EXTENSIONS | {".json", ".yaml", ".yml"}
    for candidate in root.rglob("*"):
        relative = candidate.relative_to(root).as_posix()
        if (
            not candidate.is_file()
            or relative in changed
            or candidate.suffix.lower() not in searchable
            or any(part in {".git", ".venv", ".uv-cache", ".pytest_cache"} for part in candidate.parts)
        ):
            continue
        try:
            text = candidate.read_text(encoding="utf-8").lower()
        except (OSError, UnicodeDecodeError):
            continue
        matched = sorted(token for token in tokens if token in text)
        if matched:
            references.append({"path": relative, "matched_identifiers": matched[:10]})
    return {
        "required": True,
        "status": "human_impact_confirmation_required" if references else "contained_change_candidate",
        "changed_framework_paths": sorted(changed),
        "identifiers": sorted(tokens),
        "references": references[:100],
        "references_truncated": len(references) > 100,
        "claim_boundary": "Reference discovery identifies possible dependencies; it does not prove semantic consistency.",
    }


def render(result: dict[str, Any]) -> str:
    impact = result["framework_impact"]
    lines = [
        "# Proportionate Change Review",
        "",
        f"**Route:** `{result['route']}` Â· **Compliance posture:** `{result['compliance_posture']}`",
        "",
        result["reason"],
        "",
    ]
    if result["route"] == "solution":
        lines += [
            "PR-Agent and the optional strategic Greptile status check apply. Deterministic CI remains authoritative.",
        ]
    elif result["route"] in {"content", "static_web"}:
        lines += [
            "Only changed-artifact and normal deterministic validation apply. Whole-repository AI review is intentionally skipped.",
            f"Lightweight validation: `{result['lightweight_validation']['status']}`.",
        ]
        for row in result["lightweight_validation"]["missing_local_references"]:
            lines.append(f"- Missing local target `{row['target']}` referenced by `{row['source']}`")
    else:
        lines += [
            "## Framework impact",
            "",
            f"Impact status: `{impact['status']}`",
            "",
        ]
        if impact["references"]:
            lines += ["Possible existing dependencies not changed in this PR:", ""]
            lines.extend(f"- `{row['path']}`" for row in impact["references"])
        else:
            lines.append("No textual cross-references were discovered outside the changed files.")
        lines += [
            "",
            impact["claim_boundary"],
            "A named human must confirm whether discovered dependencies require aligned edits before merge.",
        ]
    lines += ["", "## Changed paths", ""]
    lines.extend(f"- `{path}`" for path in result["paths"])
    return "\n".join(lines) + "\n"


def _labels(value: str | None) -> list[str]:
    if not value:
        return []
    parsed = json.loads(value)
    if parsed is None:
        return []
    if not isinstance(parsed, list) or not all(isinstance(item, str) for item in parsed):
        raise ValueError("--labels-json must be a JSON array of strings")
    return parsed


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--base", required=True)
    parser.add_argument("--head", required=True)
    parser.add_argument("--labels-json")
    parser.add_argument("--json-output", type=Path)
    parser.add_argument("--markdown-output", type=Path)
    parser.add_argument("--classification-only", action="store_true")
    args = parser.parse_args()
    root = args.root.resolve()
    paths = changed_paths(root, args.base, args.head)
    labels = _labels(args.labels_json)
    web = verified_static_pages(root, args.base, args.head, paths)
    result = classify(paths, labels, static_pages=web)
    if any("\\" in path for path in paths) or has_special_file_changes(root, args.base, args.head):
        result.update(
            route="solution",
            full_review_required=True,
            pr_agent_required=True,
            greptile_eligible=True,
            compliance_posture="full_candidate",
            reason="Special file modes or ambiguous repository paths need full review.",
        )
    if args.classification_only:
        print(result["route"])
        return 0
    result["framework_impact"] = framework_impact(root, args.base, args.head, result)
    result["lightweight_validation"] = lightweight_validation(root, result)
    payload = json.dumps(result, indent=2) + "\n"
    if args.json_output:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(payload, encoding="utf-8")
    if args.markdown_output:
        args.markdown_output.parent.mkdir(parents=True, exist_ok=True)
        args.markdown_output.write_text(render(result), encoding="utf-8")
    output = os.environ.get("GITHUB_OUTPUT")
    if output:
        with Path(output).open("a", encoding="utf-8") as handle:
            handle.write(f"route={result['route']}\n")
            handle.write(f"full_review_required={str(result['full_review_required']).lower()}\n")
            handle.write(f"compliance_posture={result['compliance_posture']}\n")
            handle.write(
                f"validation_passed={str(result['lightweight_validation']['status'] != 'failed').lower()}\n"
            )
    print(payload, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

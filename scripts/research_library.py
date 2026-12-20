"""Build the research library and reject stale filenames, links and metadata."""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from collections import defaultdict
from pathlib import Path
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LIB = ROOT / "research"
START = "<!-- RN:START -->"
END = "<!-- RN:END -->"


def filename(number, title):
    slug = re.sub(r"[^A-Za-z0-9]+", "-", title.replace("²", "2")).strip("-")
    if len(slug) < 8 or re.search(r"(?i)(?:^|-)(?:v[0-9]+|c[0-9]+)(?:-|$)", slug):
        raise ValueError(f"Use a descriptive research title for {number}")
    return f"{number}-{slug}.md"


def records():
    data = json.loads((LIB / "notes.json").read_bytes())
    decisions = json.loads((ROOT / "safe2/data/framework-requirements-v3.5.json").read_bytes())["decisions"]
    by_path = {d["research_path"]: d for d in decisions}
    rows = {}
    for item in data:
        number = item["number"]
        if not re.fullmatch(r"[0-9]{3}", number) or number == "000":
            raise ValueError(f"Invalid number {number}")
        name = filename(number, item["title"])
        if not re.fullmatch(r"[A-Za-z]+(?: [A-Za-z]+)*", item["topic"]):
            raise ValueError(f"Use a readable topic for {number}")
        path = "research/" + name
        if number in rows or not all(item[k].strip() for k in ("title", "topic", "release", "status")):
            raise ValueError(f"Duplicate ID or incomplete metadata for {number}")
        row = dict(item, id=f"AI-SAFE2-RN-{number}", path=path, decision=None, clauses=[])
        if item["status"] == "Decision record" and path not in by_path:
            raise ValueError(f"Missing decision for {number}")
        if path in by_path:
            d = by_path[path]
            row.update(decision=d["review_id"], controls=[d["control_id"]],
                       clauses=[c["id"] for c in d["clauses"]], status=d["status"])
            row["decision_title"] = d["title"]
            row["source"] = d["source"]
            row["observations"] = d["supporting_observations"]
        rows[number] = row
    if len(by_path) != len(decisions):
        raise ValueError("Duplicate decision research path")
    if len({r["title"].casefold() for r in rows.values()}) != len(rows):
        raise ValueError("Duplicate topic title")
    if set(by_path) - {r["path"] for r in rows.values()}:
        raise ValueError("A decision points outside the registered library")
    ordered = dict(sorted(rows.items()))
    values = list(ordered.values())
    for i, row in enumerate(values):
        row["previous"] = values[i - 1]["path"] if i else None
        row["next"] = values[i + 1]["path"] if i + 1 < len(values) else None
    return ordered


def control_link(control, prefix="../"):
    anchor = re.sub("[^a-z0-9]+", "-", control.lower())
    return f"[{control}]({prefix}docs/CONTROLS-V3.5.md#{anchor})"


def header(row):
    number = row["number"]
    controls = ", ".join(map(control_link, row["controls"])) or "No current ID indexed"
    decision = row["decision"] or "Original report"
    nav = [f"[{key.title()}](./{Path(row[key]).name})" for key in ("previous", "next") if row[key]]
    return "\n".join([
        START, f"**{row['id']}** · {row['topic']} · [Library](README.md#rn-{number})" + "".join(" · " + item for item in nav),
        "", f"Framework record: {row['release']} | {decision} | {row['status']}",
        "", f"First repository record: {row['first_commit_date'] or 'unknown'} · "
        f"Publication: {row['publication_date'] or 'see original record if dated'} · "
        f"Content review: {row['last_content_review'] or 'unrecorded'}",
        "", f"Controls: {controls} | [Catalog](catalog.json) | [Related notes](README.md#{row['topic'].lower().replace(' ', '-')})",
        END,
    ])


def library(rows):
    current = (LIB / "README.md").read_text(encoding="utf8")
    intro = current.split("## How to Read the Research Library")[0]
    sections = [intro.rstrip(), "", "## How to Read the Research Library", "",
        f"Browse {len(rows)} notes by [topic](#by-topic), [release](#by-release) or [control](#by-control). "
        "[Find a former filename](legacy-paths.md) · [Machine catalog](catalog.json) · [Contribute](contributing.md)", "",
        "Use the [v3.5 control contracts](../docs/CONTROLS-V3.5.md) and [MCP profile](../00-cross-pillar/cp5_mcp_v35.md) "
        "for current requirements. Original dates, IDs and claims remain in the notes. "
        "Historical mentions do not establish current coverage. Decision records describe requirements or supporting analysis, not deployment results.",
        "", "## By Topic", ""]
    topics, releases, controls = defaultdict(list), defaultdict(list), defaultdict(list)
    for n, row in rows.items():
        link = f"[{n}](./{Path(row['path']).name})"
        topics[row["topic"]].append(row)
        releases[row["release"]].append(link)
        for c in row["controls"]:
            controls[c].append(link)
    sections += [" · ".join(f"[{k}](#{k.lower().replace(' ', '-')})" for k in sorted(topics)), ""]
    for key in sorted(topics):
        sections += ["### " + " ".join(w if w in {"and", "of", "to", "in"} else w.capitalize() for w in key.split()), ""]
        for row in topics[key]:
            n = row["number"]
            suffix = f" · {row['decision']} · {row['status']}" if row["decision"] else ""
            sections.append(f'- <a id="rn-{n}"></a>[{n} · {row["title"]}](./{Path(row["path"]).name}){suffix}')
        sections.append("")
    sections += ["## By Release", "", "Release groups use the earliest matching repository snapshot among the reviewed framework tags. "
                 "The tag date may differ from publication. The last group includes later v3.5 changes.", ""]
    for k, links in releases.items():
        sections += [f"**{k}**", "", " · ".join(links), ""]
    sections += ["## By Control", "", "Decision notes link to their primary owner. Older notes use explicit references to current IDs. "
                 "Check the original meaning before reusing a historical citation.", "", "| Control | Notes |", "| --- | --- |"]
    for c, links in sorted(controls.items()):
        sections.append(f"| {control_link(c)} | {' · '.join(links)} |")
    sections += ["", "## Repository Navigation", "", "[Framework Home](../README.md) | [Cross-Pillar Governance](../00-cross-pillar/README.md) | [AISM](../AISM/) | [NEXUS](../NEXUS/) | [Examples](../examples/) | [Challenge Lab](../challenges/)", ""]
    return "\n".join(sections)


def outputs(rows):
    yield LIB / "README.md", library(rows)
    payload = dict(schema_version="1.0", framework_context="3.5", owner="AI SAFE² research maintainers",
                   interpretation="Navigation only. Original claims and dates remain in the reports.",
                   notes=list(rows.values()))
    yield LIB / "catalog.json", json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    old = ["# Former research filenames", "", "[Research library](README.md)", "",
           "Search for the old name to find the current report. GitHub does not redirect old main-branch file URLs. "
           "Links to the historical commit still open the original report.", "",
           "| Previous path | Current note |", "| --- | --- |"]
    for n, r in rows.items():
        for alias in r["aliases"]:
            old.append(f"| [{alias}](https://github.com/CyberStrategyInstitute/ai-safe2-framework/blob/{r['legacy_commit']}/research/{alias}) | [{n} · {r['title']}](./{Path(r['path']).name}) |")
        if not r["decision"]:
            p = ROOT / r["path"]
            body = p.read_text(encoding="utf8")
            body = re.sub(r"\n\n<!-- RN:START -->.*?<!-- RN:END -->", "", body, flags=re.S)
            body = re.sub(r"^# .+$", lambda m: m[0] + "\n\n" + header(r), body, count=1, flags=re.M)
            yield p, body
    yield LIB / "legacy-paths.md", "\n".join(old) + "\n"

def validate(rows):
    files = set(subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT).decode().split("\0")) - {""}
    expected = {r["path"] for r in rows.values()}
    extras = {"README.md", "template.md", "legacy-paths.md", "contributing.md", "technology-contribution-examples.md"}
    actual = {p.relative_to(ROOT).as_posix() for p in LIB.glob("*.md") if p.name not in extras}
    if actual != expected:
        raise ValueError(f"Unregistered or missing notes: {actual ^ expected}")
    aliases = [a for row in rows.values() for a in row["aliases"]]
    if any(not r["aliases"] or not r["aliases"][0].startswith(n + "_")
           for n, r in rows.items() if int(n) <= 87):
        raise ValueError("Original note numbers and aliases must stay together")
    if not {f"{i:03}" for i in range(1, 88)}.issubset(rows):
        raise ValueError("The original 87 filename aliases must remain available")
    if len(aliases) != len(set(aliases)):
        raise ValueError("Duplicate legacy filename")
    old = re.compile(r"(?=[0-9]{3}_)(?:" + "|".join(map(re.escape, aliases)) + ")", re.I)
    errors = []
    for name in sorted(files):
        path = ROOT / name
        if not path.is_file():
            continue
        raw = path.read_bytes()
        if b"\0" in raw[:8192]:
            continue
        text = raw.decode("utf8", "replace")
        if name not in {"research/notes.json", "research/catalog.json", "research/legacy-paths.md"}:
            match = old.search(unquote(text)) if "_" in text else None
            if match:
                errors.append(f"{name}: obsolete {match[0]}")
        if name in expected and header(rows[path.name[:3]]) not in text:
            errors.append(f"{name}: stale header")
        for ref in re.findall(r"research/([0-9]{3}[-_][a-zA-Z0-9_.-]+[.]md)", unquote(text)):
            if ref in aliases and name == "research/legacy-paths.md":
                continue
            if "research/" + ref not in expected:
                errors.append(f"{name}: unregistered research path {ref}")
        if not name.endswith(".md"):
            continue
        for link in re.findall(r"\]\(([^)\n]+)\)", text):
            if not name.startswith("research/") and "research/" not in link:
                continue
            url = urlsplit(link.split(" ")[0])
            dest = unquote(url.path)
            if url.netloc or url.scheme:
                if url.netloc != "github.com" or "/ai-safe2-framework/blob/main/" not in dest:
                    continue
                dest = "/" + dest.split("/blob/main/", 1)[1]
            target = ((ROOT / dest[1:]) if dest.startswith("/") else path.parent / dest) if dest else path
            target = target.resolve()
            if not target.is_relative_to(ROOT) or not target.exists():
                errors.append(f"{name}: missing {link}")
                continue
            if target.is_file() and target.relative_to(ROOT).as_posix() not in files:
                errors.append(f"{name}: untracked or incorrectly cased {link}")
            if url.fragment and target.suffix == ".md":
                body = target.read_text(encoding="utf-8-sig")
                headings = re.findall(r"^#+ (.+)$", body, re.M)
                ids = {re.sub(r"[^\w -]", "", h.lower()).replace(" ", "-") for h in headings}
                ids.update(re.findall(r'<a (?:id|name)="([^"]+)"', body))
                if unquote(url.fragment) not in ids:
                    errors.append(f"{name}: missing anchor {link}")
    if errors:
        raise ValueError("\n".join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    rows = records()
    for path, content in outputs(rows):
        if args.check:
            if not path.exists() or path.read_text(encoding="utf8") != content:
                raise ValueError(f"Stale research projection: {path}")
        else:
            path.write_text(content, encoding="utf8", newline="\n")
    if args.check:
        validate(rows)
    print(f"Research library: {len(rows)} notes")


if __name__ == "__main__":
    main()

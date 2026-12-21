"""Build both NIST profile directions and the deployment worksheet."""
import csv
import io
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "docs/rosetta/nist"
AI = "https://nvlpubs.nist.gov/nistpubs/ai/NIST.AI.100-1.pdf"
SI = "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.2400-101.ipd.pdf"


def render():
    contracts = (ROOT / "docs/CONTROLS-V3.5.md").read_text(encoding="utf8")
    controls = {key: (anchor, title, change) for key, anchor, title, change in re.findall(
        r"^\| \[([^]]+)\]\(#([^)]+)\) \| ([^|]+) \| (\w+) \|", contracts, re.M)}
    with (BASE / "profile.csv").open(encoding="utf8") as stream:
        rows = list(csv.DictReader(stream))
    counts = {"GOVERN": [7, 3, 2, 3, 2, 2], "MAP": [6, 3, 5, 2, 2],
              "MEASURE": [3, 13, 3, 3], "MANAGE": [4, 4, 2, 3]}
    expected = [f"{fn} {cat}.{i}" for fn, sizes in counts.items()
                for cat, size in enumerate(sizes, 1) for i in range(1, size + 1)]
    if [r["outcome"] for r in rows] != expected or len(controls) != 173:
        raise ValueError("Check edition IDs, order and framework control inventory")
    reverse = defaultdict(list)
    nav = "[Use the Profile](README.md) · [NIST to AI SAFE²](forward.md) · [AI SAFE² to NIST](reverse.md) · [Worksheet](outcomes.csv)"
    forward = ["# NIST Outcomes to AI SAFE² v3.5", "", nav, "",
               "Choose the column for your edition. Each focus is a CSI summary for purchasing agents. Open the linked publisher page for the full subcategory. Matching IDs do not imply equivalent obligations. Each control supplies partial support. Check organizational duties separately.", "",
               " · ".join(f"[{fn}](#{fn.lower()})" for fn in counts), ""]
    output = io.StringIO()
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow("edition outcome review prior_edition_ids meaning_change relationship control_candidates rationale reviewer next_review source focus system_revision applicability reason risk owner current target evidence result remediation due_date residual_risk decision".split())
    for row in rows:
        key = row["outcome"]
        fn, num = key.split()
        if num == "1.1":
            forward.extend([f"## {fn}", "", "| Outcome | AI RMF 1.0 | SI RMF 2.0 Draft | Supporting Controls | Evidence to Request |",
                            "| --- | --- | --- | --- | --- |"])
        slug = key.lower().replace(" ", "-").replace(".", "-")
        links = []
        for cid in row["controls"].split():
            parent = cid.split(".R")[0]
            anchor = controls[parent][0]
            if ".R" in cid and f"**{cid}**" not in contracts:
                raise ValueError(cid)
            links.append(f"[{cid}](../../CONTROLS-V3.5.md#{anchor})")
            reverse[parent].append(f"[{key}](forward.md#{slug})" + (f" ({cid})" if parent != cid else ""))
        if not links or not all(row.values()):
            raise ValueError(key)
        ai = AI + "#page=" + str(int(row["ai_page"]))
        si = SI + "#page=" + str(int(row["si_page"]))
        first, second, action = row["ai_focus"], row["draft_focus"], row["review_action"]
        forward.append(f'| <a id="{slug}"></a>{key} | [{first}]({ai}) | [{second}]({si}) | {", ".join(links)} | {action} |')
        if key.endswith(f"{len(counts[fn])}.{counts[fn][-1]}"):
            forward.extend(["", nav, ""])
        for edition, focus, url in [("AI RMF 1.0", first, ai), ("SP2400-101.IPD", second, si)]:
            prior = key if url == si else ""
            delta = (f"{first} to {second}" if first != second else "Shared focus only") if prior else ""
            writer.writerow([edition, key, "Pending independent review", prior, delta, "Supporting",
                             row["controls"].replace(" ", "|"), action, "", "", url, focus, "",
                             "Undecided", "", "", "", "", "", "", "NOT TESTED", "", "", "", ""])
    back = ["# AI SAFE² Controls to NIST Outcomes", "", nav, "",
            "Find a control ID. Each linked row shows both editions and the evidence request. Retained means the ID existed in v3.1. Recheck changed requirements. A blank relationship leaves applicability open.", "",
            "| Control | v3.5 vs v3.1 | AI RMF 1.0 and SI RMF 2.0 Draft |", "| --- | --- | --- |"]
    for cid, (anchor, title, change) in controls.items():
        refs = ", ".join(reverse[cid]) or "No direct profile link"
        back.append(f"| [{cid}](../../CONTROLS-V3.5.md#{anchor}) {title} | {change} | {refs} |")
    return {"forward.md": "\n".join(forward), "reverse.md": "\n".join(back) + "\n", "outcomes.csv": output.getvalue()}


if __name__ == "__main__":
    for name, content in render().items():
        path = BASE / name
        if "--check" in sys.argv:
            if path.read_text(encoding="utf8") != content:
                sys.exit(f"Stale profile file {name}")
        else:
            path.write_text(content, encoding="utf8", newline="\n")

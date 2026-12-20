#!/usr/bin/env python3
"""Normalize AI SAFE² v3.5 navigation shells for examples. Use research_library.py for research notes.

This script deliberately does not rewrite technical bodies. It adds or refreshes
bounded UX blocks so historical findings, publication dates, component versions,
and implementation details remain intact while repository navigation and current
framework context stay consistent. Existing line-ending style is preserved.
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
RESEARCH = ROOT / "research"

TOP_START = "<!-- AI-SAFE2-UX:START -->"
TOP_END = "<!-- AI-SAFE2-UX:END -->"
BOTTOM_START = "<!-- AI-SAFE2-UX-FOOTER:START -->"
BOTTOM_END = "<!-- AI-SAFE2-UX-FOOTER:END -->"

BADGE_VERSION = "https://img.shields.io/badge/AI_SAFE%C2%B2-v3.5-F6921E?style=flat-square"
BADGE_EXAMPLE = "https://img.shields.io/badge/Surface-Example-820F1A?style=flat-square"
BADGE_RESEARCH = "https://img.shields.io/badge/Surface-Research-820F1A?style=flat-square"
BADGE_CONTEXT = "https://img.shields.io/badge/Context-v3.1_Current-808080?style=flat-square"

EXAMPLE_METADATA_OVERRIDES = {
    "langflow-sovereign-runtime": (
        "Langflow",
        "Sovereign runtime defense package for the Langflow visual builder.",
    ),
    "slowmist-overlay": (
        "SlowMist / OpenClaw",
        "Threat-intelligence overlay mapping SlowMist OpenClaw security practices to AI SAFE² controls.",
    ),
}


def read_exact(path: Path) -> str:
    return path.read_bytes().decode("utf-8")


def write_exact(path: Path, text: str) -> None:
    path.write_bytes(text.encode("utf-8"))


def newline_for(text: str) -> str:
    return "\r\n" if "\r\n" in text else "\n"


def adapt_newlines(block: str, newline: str) -> str:
    return block.replace("\r\n", "\n").replace("\n", newline)


def replace_or_insert(text: str, start: str, end: str, block: str, *, prepend: bool) -> str:
    newline = newline_for(text)
    block = adapt_newlines(block, newline)
    pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), re.DOTALL)
    if pattern.search(text):
        return pattern.sub(lambda _: block, text, count=1)
    stripped = text.lstrip("\ufeff")
    if prepend:
        return block + newline + newline + stripped
    return stripped.rstrip() + newline + newline + block + newline


def apply_example_metadata_override(path: Path, text: str) -> str:
    override = EXAMPLE_METADATA_OVERRIDES.get(path.parent.name)
    if not override:
        return text
    stack, description = override
    newline = newline_for(text)
    stack_line = f"<!-- stack: {stack} -->"
    desc_line = f"<!-- description: {description} -->"
    if re.search(r"<!--\s*stack:\s*.+?\s*-->", text, re.IGNORECASE):
        text = re.sub(r"<!--\s*stack:\s*.+?\s*-->", stack_line, text, count=1, flags=re.IGNORECASE)
    else:
        text = stack_line + newline + text
    if re.search(r"<!--\s*description:\s*.+?\s*-->", text, re.IGNORECASE):
        text = re.sub(r"<!--\s*description:\s*.+?\s*-->", desc_line, text, count=1, flags=re.IGNORECASE)
    else:
        text = desc_line + newline + text
    return text


def example_top() -> str:
    return f"""{TOP_START}
[![AI SAFE² v3.5]({BADGE_VERSION})](../../README.md)
[![Surface: Example]({BADGE_EXAMPLE})](../README.md)
[![Context: v3.1 Current]({BADGE_CONTEXT})](../../docs/REPOSITORY-UX-STANDARD.md)

[Framework Home](../../README.md) | [Examples Index](../README.md) | [Cross-Pillar Governance](../../00-cross-pillar/README.md) | [AISM](../../AISM/) | [NEXUS](../../NEXUS/) | [Dashboard](https://cyberstrategyinstitute.github.io/ai-safe2-framework/dashboard/)

> **Current framework context:** AI SAFE² v3.5. This example may preserve historical component versions or earlier framework references where they describe when the implementation was created. For current conformance, use the v3.5 framework and applicable profile requirements.
{TOP_END}"""


def example_footer() -> str:
    return f"""{BOTTOM_START}
---

### Repository navigation

[Examples Index](../README.md) | [Framework Home](../../README.md) | [Cross-Pillar Governance](../../00-cross-pillar/README.md) | [NEXUS](../../NEXUS/) | [Scanner](../../scanner/README.md) | [MCP Profile](../../00-cross-pillar/cp5_mcp_server_security.md)

_AI SAFE² v3.5 | Cyber Strategy Institute_
{BOTTOM_END}"""


def normalize_examples() -> list[Path]:
    changed: list[Path] = []
    for path in sorted(EXAMPLES.glob("*/README.md")):
        original = read_exact(path)
        text = apply_example_metadata_override(path, original)
        text = replace_or_insert(text, TOP_START, TOP_END, example_top(), prepend=True)
        text = replace_or_insert(text, BOTTOM_START, BOTTOM_END, example_footer(), prepend=False)
        if text != original:
            write_exact(path, text)
            changed.append(path)
    return changed


def main() -> int:
    changed = normalize_examples()
    print(f"Normalized {len(changed)} documentation surface(s).")
    for path in changed:
        print(path.relative_to(ROOT).as_posix())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

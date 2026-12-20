"""Check README topic headings and links to published HTML pages."""
from pathlib import Path
import re
import subprocess
import sys

from markdown_it import MarkdownIt

ROOT = Path(__file__).resolve().parents[1]
SITE = "https://cyberstrategyinstitute.github.io/ai-safe2-framework/"
MINOR = set("a an and as at by for from in into of on or the to via with without vs nor but per".split())
KEEP = set("safe2 npm pip uv npx pnpm pytest aiSafe2 iOS macOS eBPF eCommerce pypi".split())


def title(text):
    first = True

    def word(match):
        nonlocal first
        value = match[0]
        if value.startswith(("`", "<", "](")):
            return value
        start = first or text[:match.start()].rstrip().endswith((":", "|", "/", ".", "?", "!"))
        first = False
        if value in KEEP or not value.isalpha() or not value.isascii() or value.isupper():
            return value
        if not start and value.lower() in MINOR:
            return value.lower()
        if value.islower():
            return value.capitalize()
        return value

    return re.sub(r"`[^`]*`|<[^>]+>|\]\([^)]+\)|\w+(?:[./]\w+)*(?:'[a-z]+)?", word, text)


def headings(text):
    lines = text.splitlines(keepends=True)
    for token in MarkdownIt().parse(text):
        if token.type != "heading_open":
            continue
        i = token.map[0]
        if lines[i].startswith("#"):
            lines[i] = title(lines[i])
    return "".join(lines)


def main():
    failed = []
    template = (ROOT / ".github/RELEASE_TEMPLATE.md").read_text(encoding="utf8")
    sections = re.findall(r"^## .*", template, re.M)
    for folder, minimum in [("safe2", (1, 2, 1)), ("NEXUS", (0, 6, 2))]:
        for notes in (ROOT / folder).glob("RELEASE-NOTES-v*.md"):
            version = notes.stem.split("-v")[-1]
            if not re.fullmatch(r"\d+\.\d+\.\d+", version):
                continue
            if tuple(map(int, version.split("."))) < minimum and not (folder == "safe2" and version == "1.1.1"):
                continue
            body = notes.read_text(encoding="utf8")
            if any(section not in body for section in sections) or 'REPLACE_WITH' in body:
                failed.append(f"{notes.name} needs the release template")
            if re.search(r'<table(?! width="100%")|\]\((?!https://)|href="(?!https://|#)', body):
                failed.append(f"{notes.name} needs full-width tables and portable URLs")
    for name in subprocess.check_output(["git", "ls-files", "*.md", "llms.txt"], cwd=ROOT).decode().splitlines():
        p = ROOT / name
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf8")
        if p.name == "README.md" and 'tests' not in p.parts and not name.startswith(("tests/", "challenges/001-", "docs/assessments/", "NEXUS/integrations/legacy-")):
            updated = headings(text)
            if text != updated:
                if "--fix" in sys.argv:
                    p.write_text(updated, encoding="utf8")
                else:
                    failed.append(name + " needs title case")
        for link in re.findall(r'(?:\]\(|href=")([^)"\s]+\.html)(?=[?#")])', text):
            if "://" not in link or "github.com/CyberStrategyInstitute/ai-safe2-framework/blob/" in link:
                failed.append(name + " needs a Pages link for " + link)
            if link.startswith(SITE) and not (ROOT / link[len(SITE):]).is_file():
                failed.append(name + " missing HTML page " + link)
    if failed:
        sys.exit("\n".join(failed))


if __name__ == "__main__":
    main()

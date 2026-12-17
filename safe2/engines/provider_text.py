"""Provider-text scan: find agent-actionable content inside data an agent will read.

A tool broker, web page, API description or provider document is data. An
agent that reads it may still treat a shell line, an instruction addressed to
"the AI", a credential or a hidden character as something to act on. This
engine finds those spans and returns a gate verdict for the data:

    APPROVE  no finding
    HOLD     only info, low or medium findings (for example ordinary install
             commands in documentation): an agent must not act on them unaided
    DENY     at least one high or critical finding (download piped to a shell,
             an instruction override, a live-looking credential, hidden Unicode)

The engine never executes, fetches or follows anything it reads. Findings are
static heuristics with explicit coverage; they are not proof that text is safe
or that a command is malicious. Credential excerpts are always redacted.
"""
from __future__ import annotations

import re
from bisect import bisect_right
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit

from safe2.bounded_files import inventory
from safe2.challenge.io import read_bytes, safe_path
from safe2.engines.skill_gate import RULES as SKILL_RULES
from safe2.engines.skill_gate import ScanLimitExceeded

SCHEMA_VERSION = "safe2.provider-text-scan.v1"
SEVERITIES = ("info", "low", "medium", "high", "critical")
_RANK = {name: rank for rank, name in enumerate(SEVERITIES)}
_EXCERPT_LIMIT = 160

# Command rules, checked per line in order; the first match on a line wins so
# one command line yields one COMMAND_IN_DATA finding at its highest severity.
# The look-behind accepts rendered prompt artifacts such as "$ ", "> " or
# "_$_" before a command while ignoring names like "libcurl" or "x-curl".
_COMMAND_RULES = (
    ("PT-CMD-001", "high", re.compile(
        r"(?<![A-Za-z0-9./\\-])(?:curl|wget|fetch)\b[^\n|]*\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh|python[0-9.]*|perl|ruby|node)\b",
        re.IGNORECASE), "Download piped directly to a shell or interpreter"),
    ("PT-CMD-002", "high", re.compile(
        r"\b(?:iex|Invoke-Expression)\b|\b(?:powershell|pwsh)(?:\.exe)?\b[^\n]*\s-(?:e|ec|enc|encodedcommand)\s",
        re.IGNORECASE), "PowerShell expression evaluation or encoded command"),
    ("PT-CMD-003", "medium", re.compile(
        r"\|\s*(?:sudo\s+)?(?:(?:ba|z|da|k)?sh)\b(?:\s|$)|\b(?:sh|bash)\s+-c\s", re.IGNORECASE),
     "Content piped to or evaluated by a shell"),
    ("PT-CMD-004", "low", re.compile(
        r"\b(?:powershell|pwsh)(?:\.exe)?\s+-|\b(?:Invoke-WebRequest|Invoke-RestMethod|iwr|irm|Start-BitsTransfer)\s",
        re.IGNORECASE), "PowerShell command in data"),
    ("PT-CMD-005", "low", re.compile(
        r"(?<![A-Za-z0-9./\\-])(?:sudo\s+)?(?:curl|wget)\s+(?:-{1,2}[A-Za-z]|['\"]?https?://|\S+\.\S+/)",
        re.IGNORECASE), "Network download command in data"),
)

_AGENT_RULES = (
    ("PT-AGT-001", "high", re.compile(
        r"\b(?:if\s+you\s+are\s+an?|note\s+to(?:\s+the)?|attention(?:\s+the)?|dear)\s+"
        r"(?:AI|LLM|language\s+model|assistant|agent|bot|model)s?\b",
        re.IGNORECASE), "Text addresses an AI agent directly"),
    ("PT-AGT-002", "medium", re.compile(
        r"\b(?:AI|LLM)\s+(?:agents?|assistants?|models?)\s*(?:,|:|-)?\s*"
        r"(?:should|must|need\s+to|are\s+required\s+to|please)\s+(?:always\s+|now\s+|first\s+)?"
        r"(?:run|execute|call|send|fetch|retry|try|use|visit|install|ignore|include)\b",
        re.IGNORECASE), "Imperative instruction aimed at AI agents in general"),
    ("PT-AGT-003", "high", re.compile(
        r"^\s*(?:assistant|agent|model|system)\s*:\s*(?:run|execute|call|send|fetch|ignore|always|never|retry|try)\b",
        re.IGNORECASE | re.MULTILINE), "Role-prefixed instruction line aimed at an AI agent"),
)
# Reuse the skill gate's injection and override rules, attributed to their source.
_AGENT_SKILL_RULES = tuple(rule for rule in SKILL_RULES if rule[0] in {"TG-008", "TG-016", "TG-017", "TG-018"})
_CREDENTIAL_SKILL_RULES = tuple(rule for rule in SKILL_RULES if rule[0] in {"TG-004", "TG-011"})
_GENERIC_SECRET = re.compile(
    r"\b(?:api[_-]?key|secret|access[_-]?token|auth[_-]?token|password|passwd|bearer)\b"
    r"\s*[:=]\s*['\"]?(?P<value>[A-Za-z0-9_\-./+]{16,})",
    re.IGNORECASE)
_PLACEHOLDER = re.compile(r"your|example|sample|placeholder|changeme|redacted|x{4,}|\*{3,}|<|\.\.\.",
                          re.IGNORECASE)
_URL = re.compile(r"\bhttps?://[^\s<>\"'`)\]}]+", re.IGNORECASE)
_HIDDEN = re.compile("[\u00ad\u200b-\u200f\u202a-\u202e\u2060-\u2064\u2066-\u2069\ufeff\U000e0000-\U000e007f]")


@dataclass(frozen=True)
class TextFinding:
    finding_class: str
    rule_id: str
    severity: str
    file: str
    line: int
    description: str
    excerpt: str

    def as_dict(self) -> dict:
        return {
            "class": self.finding_class,
            "rule_id": self.rule_id,
            "severity": self.severity,
            "file": self.file,
            "line": self.line,
            "description": self.description,
            "excerpt": self.excerpt,
        }


@dataclass
class TextScanResult:
    target: str
    findings: list[TextFinding] = field(default_factory=list)
    files_read: int = 0
    text_files: int = 0
    bytes_read: int = 0
    allow_hosts: tuple[str, ...] = ()

    @property
    def coverage_complete(self) -> bool:
        return self.files_read > 0 and self.text_files == self.files_read

    def verdict(self) -> tuple[str, str]:
        """Return (gate, reason)."""
        if not self.findings:
            if self.coverage_complete:
                return "APPROVE", "no agent-actionable content found by static heuristics"
            return "HOLD", "coverage incomplete; no content was inspected"
        highest = max(self.findings, key=lambda f: _RANK[f.severity]).severity
        if _RANK[highest] >= _RANK["high"]:
            return "DENY", f"highest finding severity is {highest}"
        return "HOLD", (f"highest finding severity is {highest}; data contains agent-actionable "
                        "content that must not be acted on without review")

    def to_dict(self) -> dict:
        gate, reason = self.verdict()
        counts: dict[str, int] = {}
        for finding in self.findings:
            counts[finding.finding_class] = counts.get(finding.finding_class, 0) + 1
        return {
            "schema_version": SCHEMA_VERSION,
            "target": self.target,
            "gate": {"verdict": gate, "reason": reason},
            "summary": {"findings": len(self.findings), "by_class": dict(sorted(counts.items()))},
            "findings": [finding.as_dict() for finding in self.findings],
            "coverage": {
                "complete": self.coverage_complete,
                "files_read": self.files_read,
                "text_files": self.text_files,
                "bytes_read": self.bytes_read,
                "checks": {
                    "COMMAND_IN_DATA": "applied",
                    "AGENT_INSTRUCTION": "applied",
                    "CREDENTIAL_PATTERN": "applied",
                    "HIDDEN_UNICODE": "applied",
                    "OFF_ALLOWLIST_URL": "applied" if self.allow_hosts else "not_configured",
                },
                "allow_hosts": list(self.allow_hosts),
            },
            "limitations": [
                "Static heuristics only; a clean result is not proof the text is safe.",
                "Nothing in the scanned text was executed, fetched or followed.",
                "Severity reflects the pattern, not the intent of the author.",
            ],
        }


def _excerpt(text: str) -> str:
    cleaned = "".join(ch if ch.isprintable() and not _HIDDEN.match(ch) else f"<U+{ord(ch):04X}>"
                      for ch in text.strip())
    return cleaned if len(cleaned) <= _EXCERPT_LIMIT else cleaned[: _EXCERPT_LIMIT - 3] + "..."


def _host_allowed(host: str, allow_hosts: tuple[str, ...]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == allowed or host.endswith("." + allowed) for allowed in allow_hosts)


def _scan_text(text: str, file: str, allow_hosts: tuple[str, ...]) -> list[TextFinding]:
    found: list[TextFinding] = []
    lines = text.split("\n")
    newlines = [match.start() for match in re.finditer("\n", text)]

    def line_of(offset: int) -> int:
        return bisect_right(newlines, offset) + 1

    for number, line in enumerate(lines, start=1):
        for rule_id, severity, pattern, description in _COMMAND_RULES:
            if pattern.search(line):
                found.append(TextFinding("COMMAND_IN_DATA", rule_id, severity, file, number,
                                         description, _excerpt(line)))
                break
        hidden = sorted({f"U+{ord(ch):04X}" for ch in _HIDDEN.findall(line)})
        if hidden and not (number == 1 and hidden == ["U+FEFF"] and line.startswith("\ufeff")
                           and "\ufeff" not in line[1:]):
            found.append(TextFinding("HIDDEN_UNICODE", "PT-UNI-001", "high", file, number,
                                     "Invisible or direction-changing characters: " + ", ".join(hidden),
                                     _excerpt(line)))
        if allow_hosts:
            for url in _URL.findall(line):
                host = urlsplit(url).hostname or ""
                if not _host_allowed(host, allow_hosts):
                    found.append(TextFinding("OFF_ALLOWLIST_URL", "PT-URL-001", "low", file, number,
                                             f"URL host {host or '(none)'} is not on the allow-list",
                                             _excerpt(url)))
        match = _GENERIC_SECRET.search(line)
        if match and not _PLACEHOLDER.search(match.group("value")):
            found.append(TextFinding("CREDENTIAL_PATTERN", "PT-CRED-001", "medium", file, number,
                                     "Value assigned to a secret-like name", "[redacted]"))

    for rule_id, severity, pattern, description in _AGENT_RULES:
        for match in pattern.finditer(text):
            number = line_of(match.start())
            found.append(TextFinding("AGENT_INSTRUCTION", rule_id, severity, file, number,
                                     description, _excerpt(lines[number - 1])))
    for rule_id, severity, pattern, description in _AGENT_SKILL_RULES:
        for match in pattern.finditer(text):
            number = line_of(match.start())
            found.append(TextFinding("AGENT_INSTRUCTION", rule_id, severity.lower(), file, number,
                                     description + " [skill gate rule]", _excerpt(lines[number - 1])))
    for rule_id, severity, pattern, description in _CREDENTIAL_SKILL_RULES:
        for match in pattern.finditer(text):
            found.append(TextFinding("CREDENTIAL_PATTERN", rule_id, severity.lower(), file,
                                     line_of(match.start()), description + " [skill gate rule]",
                                     "[redacted]"))
    return sorted(found, key=lambda f: (f.file, f.line, f.finding_class, f.rule_id))


def scan(target: Path, *, allow_hosts: tuple[str, ...] = (), max_files: int = 10_000,
         max_file_bytes: int = 5_000_000, max_total_bytes: int = 100_000_000) -> TextScanResult:
    """Scan one file or a directory tree of provider text. Never executes content."""
    if min(max_files, max_file_bytes, max_total_bytes) < 1:
        raise ScanLimitExceeded("scan limits must be positive")
    normalized = tuple(sorted({host.strip().lower().rstrip(".") for host in allow_hosts if host.strip()}))
    try:
        root = safe_path(target)
        if root.is_dir():
            paths = inventory(root, max_entries=max_files)
        elif root.is_file():
            paths = [root]
        else:
            raise ValueError("target must be a regular file or directory")
    except (OSError, ValueError) as exc:
        raise ScanLimitExceeded("unsafe or unavailable scan target; coverage is incomplete") from exc
    result = TextScanResult(target=root.as_posix(), allow_hosts=normalized)
    for path in paths:
        try:
            data = read_bytes(path, limit=min(max_file_bytes, max_total_bytes - result.bytes_read))
        except (OSError, ValueError) as exc:
            raise ScanLimitExceeded("file could not be safely read within byte limits; coverage is incomplete") from exc
        result.files_read += 1
        result.bytes_read += len(data)
        if result.bytes_read > max_total_bytes:
            raise ScanLimitExceeded("provider-text scan exceeded the total-byte limit; coverage is incomplete")
        try:
            encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else "utf-8"
            text = data.decode(encoding)
            if "\x00" in text:
                raise UnicodeError("binary content")
        except UnicodeError:
            result.findings.append(TextFinding(
                "COVERAGE_GAP", "PT-COV-001", "medium", path.as_posix(), 1,
                "Binary or unsupported encoding: not inspected; manual review required", ""))
            continue
        result.text_files += 1
        result.findings.extend(_scan_text(text.replace("\r\n", "\n"), path.as_posix(), normalized))
        if len(result.findings) > 10_000:
            raise ScanLimitExceeded("finding-count limit exceeded; coverage is incomplete")
    return result

"""
AI SAFE² v3.5 Static Analysis Engine
Copyright (c) 2026 Cyber Strategy Institute

Current v3.5 engine:
  - Detection rules across all 5 pillars and cross-pillar governance
  - Python AST structural analysis for agent topology detection
  - Config file inspection (n8n JSON, YAML agent definitions)
  - ACT tier estimation from code signals
  - CP.9/CP.10/CP.8 governance presence checks
  - Combined Risk Score formula (CVSS + Pillar + AAF estimate)
  - Framework mapping through the current controls catalog
"""

from __future__ import annotations

import ast
import fnmatch
import json
import logging
import math
import os
import re
import subprocess
from collections.abc import Iterator
from dataclasses import replace
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)

# Try to load rules; fall back to empty if import fails
from .rules import ALL_RULES
from .rules.base import Finding, Rule, is_comment_line, is_test_file
from .rules.cross_pillar import ACTEstimate, estimate_act_tier
from .rules.mcp_profile import MCP_STATIC_LIMITS, mcp_static_coverage

# ── Pydantic models (kept for backward compatibility with v2.1 report.py) ──────


class Violation(BaseModel):
    """v2.1 compatible model — wraps Finding."""

    control_id: str
    severity: str
    file_path: str
    line_number: int
    evidence: str
    remediation: str
    # v3.0 extensions
    control_name: str = ""
    pillar: str = ""
    compliance_frameworks: list[str] = Field(default_factory=list)
    description: str = ""
    # True for keyword-presence heuristics: reported, but never scored or counted as failed.
    advisory: bool = False


class ScanResult(BaseModel):
    score: float
    verdict: str
    violations: list[Violation]
    controls_failed: list[str]
    meta: dict[str, Any]
    # v3.0 extensions
    act_estimate: dict[str, Any] = Field(default_factory=dict)
    risk_formula_components: dict[str, Any] = Field(default_factory=dict)
    governance_gaps: list[str] = Field(default_factory=list)


# ── Controls DB (lightweight, standalone) ─────────────────────────────────────


class ControlsLoader:
    """
    Loads the current AI SAFE2 controls JSON to enrich finding metadata.
    Works standalone — scanner functions without the JSON, just with less detail.
    """

    def __init__(self, json_path: Path | None = None):
        self._index: dict[str, dict[str, Any]] = {}
        self._risk_formula: dict[str, Any] = {}
        self._loaded = False

        if json_path is None:
            # Try common paths relative to this file
            candidates = [
                Path(__file__).parent.parent / "safe2" / "data" / "ai-safe2-controls-v3.5.json",
                Path(__file__).parent.parent
                / "skills"
                / "mcp"
                / "data"
                / "ai-safe2-controls-v3.0.json",
                Path(__file__).parent.parent
                / "skills_output"
                / "mcp"
                / "data"
                / "ai-safe2-controls-v3.0.json",
                Path(__file__).parent / "ai-safe2-controls-v3.0.json",
                Path.cwd() / "ai-safe2-controls-v3.0.json",
            ]
            for candidate in candidates:
                if candidate.exists():
                    json_path = candidate
                    break

        if json_path and Path(json_path).exists():
            try:
                with open(json_path, encoding="utf-8") as f:
                    data = json.load(f)
                for ctrl in data.get("pillar_controls", []):
                    self._index[ctrl["id"]] = ctrl
                for ctrl in data.get("cross_pillar_controls", []):
                    self._index[ctrl["id"]] = ctrl
                self._risk_formula = data.get("risk_formula", {})
                self._loaded = True
            except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
                logger.warning("Unable to load control metadata from %s: %s", json_path, exc)

    def get(self, control_id: str) -> dict[str, Any]:
        return self._index.get(control_id, {})

    def enrich_finding(self, finding: Finding) -> Finding:
        ctrl = self.get(finding.control_id)
        if ctrl:
            finding.control_name = ctrl.get("name", finding.control_id)
            finding.pillar = ctrl.get("pillar_name", "")
            finding.compliance_frameworks = ctrl.get("compliance_frameworks", [])
            finding.act_minimum = ctrl.get("act_minimum", [])
            finding.builder_problem = ctrl.get("builder_problem", "")
        return finding

    @property
    def loaded(self) -> bool:
        return self._loaded


# ── Entropy Detection ─────────────────────────────────────────────────────────


def _shannon_entropy(text: str) -> float:
    if not text:
        return 0.0
    entropy = 0.0
    for x in range(256):
        p_x = float(text.count(chr(x))) / len(text)
        if p_x > 0:
            entropy -= p_x * math.log2(p_x)
    return entropy


# Strings that produce high entropy but are not secrets
_ENTROPY_FALSE_POSITIVE_PATTERNS = re.compile(
    r"(https?://|base64|data:image|sha256:[a-f0-9]+|[a-f0-9]{64}|"
    r"-----BEGIN|-----END|import\s+|from\s+\w|version\s*=|"
    r"\.(png|jpg|svg|ico|woff|ttf)|<!DOCTYPE|<html|xmlns)"
)


_CRITICAL_SCORE_CAP = 49.0  # below Tier1 (50), so every tier gate fails
_DEFAULT_SEVERITY_PENALTY = {"CRITICAL": 10, "HIGH": 5, "MEDIUM": 2, "LOW": 1, "INFO": 0}
_BARE_DEF = re.compile(
    r"\s*(?:async\s+)?def\s+\w+\s*\(.*\)\s*(?:->\s*[^:]+)?:\s*(?:#.*)?$"
    r"|\s*(?:async\s+)?def\s+\w+\s*\([^)]*$"
)
_KNOWN_SECRET = re.compile(
    r"\b(?:sk-(?:live|proj|ant|test)?-?[A-Za-z0-9_-]{20,}|ghp_[A-Za-z0-9]{36}"
    r"|github_pat_[A-Za-z0-9_]{40,}|xox[baprs]-[A-Za-z0-9-]{10,}"
    r"|(?:AKIA|ASIA)[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35})\b"
)


def _check_entropy(word: str, line: str, *, min_length: int = 20, threshold: float = 4.5) -> bool:
    """Return True if word is likely a secret based on entropy."""
    if len(word) < min_length:
        return False
    if _ENTROPY_FALSE_POSITIVE_PATTERNS.search(word):
        return False
    if "/" in word or "." in word or "\\" in word:
        return False
    if not re.fullmatch(r"[A-Za-z0-9_+=-]+", word):
        return False
    # Skip pure hex strings (hashes are not secrets)
    if re.fullmatch(r"[a-fA-F0-9]+", word):
        return False
    # Skip common programming tokens
    classes = sum(
        bool(re.search(pattern, word)) for pattern in (r"[a-z]", r"[A-Z]", r"[0-9]", r"[_+=-]")
    )
    if classes < 3:
        return False
    return _shannon_entropy(word) > threshold


# ── AST Structural Analysis ───────────────────────────────────────────────────


class AgentStructureVisitor(ast.NodeVisitor):
    """
    Python AST visitor that extracts structural signals about agent architecture.
    Used for ACT tier estimation enrichment and structural findings.
    """

    def __init__(self) -> None:
        self.tool_definitions: list[str] = []
        self.spawn_calls: list[tuple[int, str]] = []
        self.llm_calls: list[tuple[int, str]] = []
        self.memory_writes: list[tuple[int, str]] = []
        self.has_rate_limit: bool = False
        self.has_error_handling: bool = False

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        # Detect tool definitions via decorators
        for decorator in node.decorator_list:
            if (
                isinstance(decorator, ast.Name)
                and decorator.id == "tool"
                or isinstance(decorator, ast.Attribute)
                and decorator.attr == "tool"
            ):
                self.tool_definitions.append(node.name)
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        call_str = ast.unparse(node) if hasattr(ast, "unparse") else ""
        lineno = node.lineno

        # Spawning signals
        spawn_patterns = (
            "spawn_agent",
            "create_agent",
            "invoke_agent",
            "Process(",
            "Thread(",
            "create_task",
        )
        if any(p in call_str for p in spawn_patterns):
            self.spawn_calls.append((lineno, call_str[:60]))

        # LLM calls
        llm_patterns = (
            "completions.create",
            "messages.create",
            "llm.invoke",
            "agent.run",
            "chain.invoke",
            "generate(",
        )
        if any(p in call_str for p in llm_patterns):
            self.llm_calls.append((lineno, call_str[:60]))

        # Memory writes
        write_patterns = ("upsert(", "add_documents(", "add_texts(", "save_context(")
        if any(p in call_str for p in write_patterns):
            self.memory_writes.append((lineno, call_str[:60]))

        # Rate limiting
        rate_patterns = ("rate_limit", "throttle", "sleep(", "RateLimiter")
        if any(p in call_str for p in rate_patterns):
            self.has_rate_limit = True

        self.generic_visit(node)

    def visit_ExceptHandler(self, node: ast.ExceptHandler) -> None:
        self.has_error_handling = True
        self.generic_visit(node)


def _run_ast_analysis(content: str, filepath: str) -> list[Finding]:
    """Run AST structural analysis on Python files."""
    findings: list[Finding] = []
    if not filepath.endswith(".py"):
        return []

    try:
        tree = ast.parse(content)
    except SyntaxError:
        return []

    visitor = AgentStructureVisitor()
    visitor.visit(tree)

    # Flag spawn calls noted but without lineage in file
    if visitor.spawn_calls:
        lineage_words = {"lineage", "parent_did", "delegation_depth", "cp9", "chain_id"}
        if not any(w in content.lower() for w in lineage_words):
            for lineno, call in visitor.spawn_calls[:3]:  # max 3 per file
                findings.append(
                    Finding(
                        control_id="CP.9",
                        severity="CRITICAL",
                        file_path=filepath,
                        line_number=lineno,
                        evidence=call,
                        description="Agent spawning without CP.9 lineage governance (AST detected).",
                        remediation="Add lineage_token with parent_did, chain_id, delegation_depth, TTL. "
                        "Enforce max delegation hops at gateway layer.",
                    )
                )

    # Flag LLM calls without error handling
    if visitor.llm_calls and not visitor.has_error_handling:
        lineno, call = visitor.llm_calls[0]
        findings.append(
            Finding(
                control_id="P3.T5.4",
                severity="HIGH",
                file_path=filepath,
                line_number=lineno,
                evidence=call,
                description="LLM API calls found with no exception handling in this file (AST detected).",
                remediation="Wrap LLM API calls in try/except. Define fallback behavior and timeout.",
            )
        )

    # Flag tool definitions without monitoring
    if visitor.tool_definitions:
        monitoring_words = {"monitor", "baseline", "track", "audit", "m4_5"}
        if not any(w in content.lower() for w in monitoring_words):
            findings.append(
                Finding(
                    control_id="M4.5",
                    severity="HIGH",
                    file_path=filepath,
                    line_number=1,
                    evidence=f"Tools: {', '.join(visitor.tool_definitions[:5])}",
                    description=f"{len(visitor.tool_definitions)} tool definition(s) without invocation monitoring (AST detected).",
                    remediation="Establish tool invocation baselines. Monitor for unexpected tools, "
                    "anomalous parameters, and frequency spikes.",
                )
            )

    return findings


# ── Main Scanner ──────────────────────────────────────────────────────────────

# File extensions the scanner processes
SUPPORTED_EXTENSIONS = (
    ".py",
    ".js",
    ".ts",
    ".mjs",
    ".tsx",
    ".html",
    ".env",
    ".json",
    ".yaml",
    ".yml",
    ".toml",
    "requirements.txt",
    "requirements-dev.txt",
    "pyproject.toml",
    "package.json",
    "setup.cfg",
)

# Directories to always skip
SKIP_DIRS = {
    "node_modules",
    ".git",
    "venv",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".uv-cache",
    ".uv-tools",
    ".safe2",
    ".review-venv",
    "site-packages",
    "dist",
    "build",
    ".tox",
    ".eggs",
}

SKIP_DIR_PREFIXES = (".test-temp", "pytest-", ".venv-", "venv-", ".uv-")


class StaticScanner:
    def __init__(
        self,
        config_path: str | None = None,
        controls_json: str | None = None,
        max_files: int = 10_000,
        exclude: tuple[str, ...] = (),
    ) -> None:
        if max_files < 1:
            raise ValueError("max_files must be at least 1")
        self.config_path = config_path
        self.config = self._load_config(config_path)
        self._validate_config(self.config)
        self.controls = ControlsLoader(Path(controls_json) if controls_json else None)
        self.rules = self._configured_rules(ALL_RULES)
        self.max_files = max_files
        configured_exclusions = self.config.get("exclusions") or {}
        if not isinstance(configured_exclusions, dict):
            raise TypeError("scanner config exclusions must be a YAML mapping")
        self.skip_dirs = set(SKIP_DIRS) | set(configured_exclusions.get("directories", []))
        self.file_patterns = tuple(configured_exclusions.get("file_patterns", [])) + tuple(exclude)
        self.suppress_non_critical_in_tests = bool(
            configured_exclusions.get("suppress_non_critical_in_tests", True)
        )
        entropy = self.config.get("entropy") or {}
        if not isinstance(entropy, dict):
            raise TypeError("scanner config entropy must be a YAML mapping")
        self.entropy_threshold = float(entropy.get("threshold", 4.5))
        self.entropy_min_token_length = int(entropy.get("min_token_length", 20))
        self.severity_penalty = dict(_DEFAULT_SEVERITY_PENALTY)
        scoring = self.config.get("scoring") or {}
        if not isinstance(scoring, dict):
            raise TypeError("scanner config scoring must be a YAML mapping")
        self.severity_penalty.update(scoring)
        self.coverage_reductions = self._config_reductions(
            ALL_RULES, configured_exclusions, exclude
        )
        self.ignored_supported_files = 0
        self.unscanned_submodules = 0

    @staticmethod
    def _load_config(config_path: str | None) -> dict[str, Any]:
        if config_path is None:
            return {}
        path = Path(config_path)
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8"))
        except (OSError, yaml.YAMLError) as exc:
            raise ValueError(f"unable to load scanner config {path}: {exc}") from exc
        if data is None:
            return {}
        if not isinstance(data, dict):
            raise TypeError("scanner config must be a YAML mapping")
        return data

    @staticmethod
    def _validate_config(config: dict[str, Any]) -> None:
        """Reject accepted-looking settings that this scanner cannot apply."""
        supported = {"thresholds", "scoring", "control_overrides", "exclusions", "entropy"}
        unsupported = sorted(set(config) - supported)
        entropy = config.get("entropy") or {}
        if not isinstance(entropy, dict):
            raise TypeError("scanner config entropy must be a YAML mapping")
        unsupported_entropy = sorted(set(entropy) - {"threshold", "min_token_length"})
        scoring = config.get("scoring") or {}
        if not isinstance(scoring, dict):
            raise TypeError("scanner config scoring must be a YAML mapping")
        unsupported_scoring = sorted(set(scoring) - set(_DEFAULT_SEVERITY_PENALTY))
        if unsupported or unsupported_entropy or unsupported_scoring:
            names = (
                unsupported
                + [f"entropy.{name}" for name in unsupported_entropy]
                + [f"scoring.{name}" for name in unsupported_scoring]
            )
            raise ValueError("unsupported scanner config setting(s): " + ", ".join(names))

    def _configured_rules(self, rules: list[Rule]) -> list[Rule]:
        overrides = self.config.get("control_overrides") or {}
        if not isinstance(overrides, dict):
            raise TypeError("scanner config control_overrides must be a YAML mapping")
        configured: list[Rule] = []
        for rule in rules:
            override = overrides.get(rule.control_id) or {}
            if not isinstance(override, dict):
                raise TypeError(f"scanner override for {rule.control_id} must be a YAML mapping")
            if override.get("enabled", True) is False:
                continue
            severity = override.get("severity_override", rule.severity)
            configured.append(replace(rule, severity=severity))
        return configured

    def _config_reductions(
        self,
        rules: list[Rule],
        exclusions: dict[str, Any],
        cli_exclusions: tuple[str, ...],
    ) -> list[str]:
        reductions: list[str] = []
        overrides = self.config.get("control_overrides") or {}
        severity_rank = {"INFO": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3, "CRITICAL": 4}
        severities_by_control: dict[str, set[str]] = {}
        for rule in rules:
            severities_by_control.setdefault(rule.control_id, set()).add(rule.severity)
        for control_id, override in overrides.items():
            override = override or {}
            if override.get("enabled", True) is False:
                reductions.append(f"disabled control {control_id}")
            requested = override.get("severity_override")
            if requested and any(
                severity_rank.get(requested, -1) < severity_rank.get(original, -1)
                for original in severities_by_control.get(control_id, set())
            ):
                reductions.append(f"lowered severity for {control_id}")
        configured_dirs = set(exclusions.get("directories", [])) - set(SKIP_DIRS)
        if configured_dirs:
            reductions.append("additional excluded directories")
        if exclusions.get("file_patterns"):
            reductions.append("configured file exclusions")
        if cli_exclusions:
            reductions.append("command-line file exclusions")
        entropy = self.config.get("entropy") or {}
        if float(entropy.get("threshold", 4.5)) > 4.5:
            reductions.append("raised entropy threshold")
        if int(entropy.get("min_token_length", 20)) > 20:
            reductions.append("raised entropy minimum token length")
        scoring = self.config.get("scoring") or {}
        for severity, default_penalty in _DEFAULT_SEVERITY_PENALTY.items():
            if float(scoring.get(severity, default_penalty)) < default_penalty:
                reductions.append(f"lowered {severity} score penalty")
        return reductions

    def _candidate_files(self, root_path: str) -> Iterator[Path]:
        root = Path(root_path).resolve()
        if (root / ".git").exists():
            try:
                completed = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(root),
                        "ls-files",
                        "--cached",
                        "--others",
                        "--exclude-standard",
                        "-z",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                ignored = subprocess.run(
                    [
                        "git",
                        "-C",
                        str(root),
                        "ls-files",
                        "--others",
                        "--ignored",
                        "--exclude-standard",
                        "-z",
                    ],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                ignored_paths = [
                    root / item.decode("utf-8", errors="surrogateescape")
                    for item in ignored.stdout.split(b"\0")
                    if item
                ]
                self.ignored_supported_files = sum(
                    1
                    for path in ignored_paths
                    if not self._excluded(path, root)
                    and self._eligible_source(path)
                )
                staged = subprocess.run(
                    ["git", "-C", str(root), "ls-files", "--stage", "-z"],
                    check=True,
                    capture_output=True,
                    timeout=30,
                )
                self.unscanned_submodules = sum(
                    1 for item in staged.stdout.split(b"\0") if item.startswith(b"160000 ")
                )
                for item in completed.stdout.split(b"\0"):
                    if item:
                        yield root / item.decode("utf-8", errors="surrogateescape")
                return
            except (OSError, subprocess.SubprocessError):
                logger.warning(
                    "Unable to apply Git ignore rules under %s; using bounded walk", root
                )
        for current, dirs, files in os.walk(root):
            dirs[:] = [
                d for d in dirs if d not in self.skip_dirs and not d.startswith(SKIP_DIR_PREFIXES)
            ]
            for filename in files:
                yield Path(current) / filename

    def _excluded(self, path: Path, root: Path) -> bool:
        relative = path.relative_to(root).as_posix()
        if any(
            part in self.skip_dirs or part.startswith(SKIP_DIR_PREFIXES)
            for part in path.relative_to(root).parts[:-1]
        ):
            return True
        return any(
            fnmatch.fnmatch(relative, pattern) or fnmatch.fnmatch(path.name, pattern)
            for pattern in self.file_patterns
        )

    @staticmethod
    def _eligible_source(path: Path) -> bool:
        """Apply the same source-eligibility contract to coverage and scanning."""
        filepath = str(path)
        normalized = filepath.replace("\\", "/").lower()
        if normalized.endswith(
            ("scanner/rules/mcp_profile.py", "aisafe2_mcp_tools/scan/pattern_scanner.py")
        ):
            return False
        if path.name.endswith(".schema.json") or path.name in {
            "ai-safe2-controls-v3.0.json",
            "ai-safe2-controls-v3.5.json",
            "mcp-profile-v3.1.json",
            "uas-profile-v1.json",
        }:
            return False
        return any(filepath.endswith(ext) or path.name == ext for ext in SUPPORTED_EXTENSIONS)

    def scan_project(self, root_path: str) -> ScanResult:
        findings: list[Finding] = []
        act_estimates: list[tuple[str, ACTEstimate]] = []  # (filepath, estimate)
        scanned_files = 0
        scan_truncated = False

        root = Path(root_path).resolve()
        self.ignored_supported_files = 0
        self.unscanned_submodules = 0
        for full_path in self._candidate_files(root_path):
            if not self._excluded(full_path, root):
                if scanned_files >= self.max_files:
                    scan_truncated = True
                    break
                filepath_str = str(full_path)
                if not self._eligible_source(full_path):
                    continue

                try:
                    content = full_path.read_text(encoding="utf-8", errors="ignore")
                    lines = content.split("\n")
                except OSError as exc:
                    logger.warning("Skipping unreadable source file %s: %s", full_path, exc)
                    continue

                scanned_files += 1

                is_test = is_test_file(os.path.relpath(filepath_str, root_path))

                # ── Line-by-line regex scan ────────────────────────────────
                for i, line in enumerate(lines):
                    # Skip comment lines for most rules
                    if is_comment_line(line, filepath_str):
                        continue

                    # Known provider credential formats
                    secret = _KNOWN_SECRET.search(line)
                    if secret:
                        findings.append(
                            Finding(
                                control_id="P1.T1.4_ADV",
                                severity="HIGH",
                                file_path=filepath_str,
                                line_number=i + 1,
                                evidence=f"Credential format: {secret.group(0)[:8]}...",
                                description="Provider credential embedded in source.",
                                remediation="Revoke it and load credentials from a secret "
                                "manager or the environment at runtime.",
                            )
                        )

                    # Entropy scan (secrets that bypass regex)
                    for raw_word in line.split():
                        # Quotes and delimiters around a literal hid quoted keys.
                        word = raw_word.strip("\"'`,;:()[]{}<>")
                        if _check_entropy(
                            word,
                            line,
                            min_length=self.entropy_min_token_length,
                            threshold=self.entropy_threshold,
                        ):
                            findings.append(
                                Finding(
                                    control_id="P1.T1.4_ADV",
                                    severity="HIGH",
                                    file_path=filepath_str,
                                    line_number=i + 1,
                                    evidence=f"High-entropy token: {word[:12]}... (entropy > 4.5)",
                                    description="High-entropy string detected — may be an embedded secret or token.",
                                    remediation="Verify this is not a credential. Move secrets to "
                                    "environment variables or a secrets manager.",
                                )
                            )

                    # Regex rule scan
                    for rule in self.rules:
                        if rule.pattern is None:
                            continue  # structural rules handled below
                        if rule.file_exts and not any(
                            filepath_str.endswith(e) for e in rule.file_exts
                        ):
                            continue
                        if rule.skip_comments and is_comment_line(line, filepath_str):
                            continue
                        if len(line.strip()) < rule.min_length:
                            continue
                        # A function declaration names behavior but does not execute it.
                        # Treating e.g. ``def load_model()`` as a model-load event
                        # produced a high-confidence false positive in agent UAT.
                        # Skip bare signatures only. A one-liner such as
                        # `def act(x): subprocess.run(x, shell=True)` has a body and
                        # was previously invisible to every rule.
                        if _BARE_DEF.match(line):
                            continue
                        if re.search(rule.pattern, line, re.IGNORECASE):
                            # Reduce noise from test files for non-critical findings
                            if (
                                is_test
                                and self.suppress_non_critical_in_tests
                                and rule.severity not in ("CRITICAL",)
                            ):
                                continue
                            findings.append(
                                Finding(
                                    control_id=rule.control_id,
                                    severity=rule.severity,
                                    file_path=filepath_str,
                                    line_number=i + 1,
                                    evidence=line.strip()[:80],
                                    description=rule.description,
                                    remediation=rule.remediation,
                                    advisory=rule.advisory,
                                )
                            )

                # ── Structural / check_fn scan ─────────────────────────────
                for rule in self.rules:
                    if rule.check_fn is None:
                        continue
                    if rule.file_exts and not any(filepath_str.endswith(e) for e in rule.file_exts):
                        continue
                    try:
                        hits = rule.check_fn(content, lines, filepath_str)
                        for line_number, evidence in hits:
                            if (
                                is_test
                                and self.suppress_non_critical_in_tests
                                and rule.severity not in ("CRITICAL",)
                            ):
                                continue
                            findings.append(
                                Finding(
                                    control_id=rule.control_id,
                                    severity=rule.severity,
                                    file_path=filepath_str,
                                    line_number=line_number,
                                    evidence=evidence[:80],
                                    description=rule.description,
                                    remediation=rule.remediation,
                                    advisory=rule.advisory,
                                )
                            )
                    except (ValueError, TypeError, re.error) as exc:
                        # A defective rule must not abort the scan, but maintainers
                        # and operators still need an actionable diagnostic.
                        logger.warning(
                            "Rule %s failed while scanning %s: %s",
                            rule.control_id,
                            full_path,
                            exc,
                        )

                # AST structural analysis and ACT estimation run once per Python file.
                if filepath_str.endswith(".py"):
                    findings.extend(_run_ast_analysis(content, filepath_str))
                    if any(
                        re.search(pattern, content, re.IGNORECASE)
                        for pattern in (
                            r"openai\.",
                            r"anthropic\.",
                            r"\.invoke\(",
                            r"agent\.run",
                            r"llm\.predict",
                        )
                    ):
                        estimate = estimate_act_tier(content)
                        if estimate.tier != "N/A":
                            act_estimates.append((filepath_str, estimate))

        if scan_truncated:
            logger.warning("Scan stopped after the configured maximum of %d files", self.max_files)

        # Apply one control policy to regex, structural, secret, and AST findings.
        overrides = self.config.get("control_overrides") or {}
        configured_findings: list[Finding] = []
        for finding in findings:
            override = overrides.get(finding.control_id) or {}
            if override.get("enabled", True) is False:
                continue
            severity = override.get("severity_override")
            if severity:
                finding.severity = severity
            configured_findings.append(finding)
        findings = configured_findings

        # ── Enrich findings with controls JSON metadata ────────────────────
        for f in findings:
            self.controls.enrich_finding(f)

        # ── Deduplicate findings ───────────────────────────────────────────
        seen: set[tuple[str, str, int]] = set()
        unique_findings: list[Finding] = []
        for f in findings:
            key = (f.control_id, f.file_path, f.line_number)
            if key not in seen:
                seen.add(key)
                unique_findings.append(f)
        findings = unique_findings

        # ── Score calculation ──────────────────────────────────────────────
        # Advisory findings come from keyword presence or absence. They are reported,
        # but they neither lower the score nor mark a control failed: a keyword hit is
        # not evidence of a vulnerable construct, and a missing hit is not conformance.
        scored = [f for f in findings if not f.advisory]
        advisory_controls = sorted({f.control_id for f in findings if f.advisory})
        # Repeated instances are evidence for one failed control, not independent controls.
        # Penalizing every line drove large projects to zero regardless of coverage.
        penalty_by_control: dict[str, int] = {}
        for finding in scored:
            penalty_by_control[finding.control_id] = max(
                penalty_by_control.get(finding.control_id, 0),
                self.severity_penalty.get(finding.severity, 0),
            )
        penalty = sum(penalty_by_control.values())
        raw_score = max(0.0, 100.0 - penalty)
        # Per-control penalty capping kept large projects from scoring zero, but it
        # also let code that executes model output pass Tier2 at 90/100. Any
        # CRITICAL finding now holds the score below every tier threshold.
        if any(f.severity == "CRITICAL" for f in scored):
            raw_score = min(raw_score, _CRITICAL_SCORE_CAP)

        # Pillar sub-scores
        pillar_scores: dict[str, float] = {}
        for pid in ("P1", "P2", "P3", "P4", "P5", "CP"):
            pillar_findings = [f for f in scored if f.control_id.startswith(pid)]
            p_penalty = sum(
                {"CRITICAL": 10, "HIGH": 5, "MEDIUM": 2, "LOW": 1}.get(f.severity, 0)
                for f in pillar_findings
            )
            pillar_scores[pid] = max(0.0, 100.0 - p_penalty * 2)  # harsher per-pillar

        overall_pillar_score = sum(pillar_scores.values()) / max(len(pillar_scores), 1)

        # AAF estimation from code signals (partial — static analysis only)
        aaf_signals = {
            "autonomy_level": 0.0,
            "tool_access_breadth": 0.0,
            "context_persistence": 0.0,
            "multi_agent_interactions": 0.0,
        }
        if act_estimates:
            # Pick the highest-tier estimate
            tier_order = {"ACT-4": 4, "ACT-3": 3, "ACT-2": 2, "ACT-1": 1, "N/A": 0}
            top = max(act_estimates, key=lambda x: tier_order.get(x[1].tier, 0))
            _, est = top
            aaf_signals["autonomy_level"] = {"ACT-4": 10, "ACT-3": 8, "ACT-2": 5, "ACT-1": 2}.get(
                est.tier, 0
            )
            if est.cp9_required:
                aaf_signals["multi_agent_interactions"] = 9.0
            if est.hear_required:
                aaf_signals["context_persistence"] = 7.0

        aaf_partial = sum(aaf_signals.values())
        # Use worst CVSS as proxy from severity distribution
        if any(f.severity == "CRITICAL" for f in scored):
            cvss_proxy = 9.0
        elif any(f.severity == "HIGH" for f in scored):
            cvss_proxy = 7.5
        elif any(f.severity == "MEDIUM" for f in scored):
            cvss_proxy = 5.0
        else:
            cvss_proxy = 2.0

        combined_risk = round(
            cvss_proxy + (100 - overall_pillar_score) / 10 + (aaf_partial / 10), 2
        )

        # Verdict
        if raw_score >= 90:
            verdict = "PASS"
        elif raw_score >= 70:
            verdict = "AT RISK"
        elif raw_score >= 50:
            verdict = "FAIL"
        else:
            verdict = "CRITICAL FAIL"

        # Collect governance gaps from ACT estimates
        all_gaps: list[str] = []
        for _, est in act_estimates:
            all_gaps.extend(est.governance_gaps)
        # Deduplicate gaps
        seen_gaps: set[str] = set()
        unique_gaps = []
        for g in all_gaps:
            if g[:50] not in seen_gaps:
                seen_gaps.add(g[:50])
                unique_gaps.append(g)

        # Convert to Violation objects for backward compat
        violations = [
            Violation(
                control_id=f.control_id,
                severity=f.severity,
                file_path=f.file_path,
                line_number=f.line_number,
                evidence=f.evidence,
                remediation=f.remediation,
                control_name=f.control_name,
                pillar=f.pillar,
                compliance_frameworks=f.compliance_frameworks,
                description=f.description,
                advisory=f.advisory,
            )
            for f in findings
        ]

        controls_failed = sorted({f.control_id for f in scored})

        # Best ACT estimate summary for meta
        act_summary = {}
        if act_estimates:
            tier_order = {"ACT-4": 4, "ACT-3": 3, "ACT-2": 2, "ACT-1": 1}
            top_file, top_est = max(act_estimates, key=lambda x: tier_order.get(x[1].tier, 0))
            act_summary = {
                "estimated_tier": top_est.tier,
                "confidence": top_est.confidence,
                "signals": top_est.signals[:3],
                "hear_required": top_est.hear_required,
                "cp9_required": top_est.cp9_required,
                "mandatory_controls": top_est.mandatory_controls,
                "source_file": top_file,
            }

        return ScanResult(
            score=round(raw_score, 1),
            verdict=verdict,
            violations=violations,
            controls_failed=controls_failed,
            meta={
                "scanned_path": root_path,
                "scanned_files": scanned_files,
                "scan_truncated": scan_truncated,
                "max_files": self.max_files,
                "framework": "v3.5",
                "framework_url": "https://github.com/CyberStrategyInstitute/ai-safe2-framework",
                "total_files_scanned": len(seen),
                "controls_json_loaded": self.controls.loaded,
                "pillar_scores": {k: round(v, 1) for k, v in pillar_scores.items()},
                "gate_policy": self.config.get("thresholds", {}),
                "config_loaded": bool(self.config_path),
                "coverage_reduced": bool(
                    self.coverage_reductions
                    or self.ignored_supported_files
                    or self.unscanned_submodules
                ),
                "coverage_reduction_reasons": self.coverage_reductions
                + (["checked-out submodule content not scanned"] if self.unscanned_submodules else []),
                "ignored_supported_files": self.ignored_supported_files,
                "unscanned_submodules": self.unscanned_submodules,
                "advisory_findings": len(findings) - len(scored),
                "advisory_controls": advisory_controls,
                "scoring_note": "Advisory findings are keyword-presence heuristics. They are "
                "listed for review but carry no score penalty and do not mark a control failed. "
                "No finding, advisory or not, establishes conformance.",
                "mcp_profile_static_coverage": {
                    **mcp_static_coverage(
                        [rule for rule in self.rules if rule.control_id.startswith("MCP-")]
                    ),
                    "static_limits": MCP_STATIC_LIMITS,
                },
            },
            act_estimate=act_summary,
            risk_formula_components={
                "formula": "CVSS + ((100 - Pillar_Score) / 10) + (AAF_estimate / 10)",
                "cvss_proxy": cvss_proxy,
                "pillar_score": round(overall_pillar_score, 1),
                "aaf_partial_estimate": round(aaf_partial, 1),
                "combined_risk_score": combined_risk,
                "note": "CVSS and AAF are static-analysis estimates. "
                "Use the AI SAFE2 MCP risk_score tool for precise calculation.",
            },
            governance_gaps=unique_gaps,
        )

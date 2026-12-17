"""Collect `aisafe2-project-manifest/1` facts for `safe2 assess --manifest`.

The manifest carries names, boolean flags, counts, and digests only. File contents,
prompts, secret values, command lines, environment values, and tool arguments are
read into memory when a flag requires it and are never written to the manifest or
to the collection notes. Files are read only through the bounded, symlink-rejecting
reader in `safe2.secure_io`, and discovered only through the bounded asset inventory.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import tomllib
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from itertools import pairwise
from pathlib import Path, PurePosixPath
from typing import Any, NoReturn
from urllib.parse import urlsplit

from safe2 import __version__
from safe2.contracts import validate_artifact
from safe2.discovery.assets import inventory_assets
from safe2.discovery.local import HARNESSES
from safe2.manifest._json import (
    DuplicateJSONKeyError,
    NonFiniteNumberError,
    finite_float,
    strict_json_loads,
)
from safe2.manifest.heuristics import Heuristics, HeuristicsError, load_heuristics
from safe2.manifest.integrity import IntegrityLockError, load_lock, verify_pin
from safe2.secure_io import read_regular_bounded
from scanner.scanner import _KNOWN_SECRET

MANIFEST_VERSION = "aisafe2-project-manifest/1"
MANIFEST_SCHEMA = "aisafe2-project-manifest-1"
GENERATOR_NAME = "safe2 assess --manifest"
NOTES_SCHEMA = "safe2.manifest-collection-notes.v1"

_MAX_NAME = 200
_MAX_TOOLS = 500
_MAX_LINE_CHARS = 10_000
_MAX_FRONTMATTER_LINES = 200
_MAX_HOOKS = 200
_MAX_USER_AGENT_FILES = 200
# Written to the local notes, never to the manifest.
_UNDECLARED_TOOLS_REASON = (
    "The agent has no `tools:` list, so it inherits the harness's own tools (for Claude Code, built-ins "
    "such as Task, Bash, Write and the web tools), which the CLI cannot enumerate. The flag is written "
    "true until a `tools:` list is declared."
)
# A digest is evidence of pinning only when the whole argument is an explicit
# package/image/executable reference.  In particular, do not treat a digest
# used by an unrelated option such as ``--expected-output sha256:...`` as a
# supply-chain pin.
_PINNED_REFERENCE = re.compile(
    r"(?:@?[A-Za-z0-9]|\.{1,2}/)[A-Za-z0-9._:/-]*@sha256:([0-9a-f]{64})"
)
_TOOL_NAME = re.compile(r"^[A-Za-z0-9_.:*\-]{1,200}$")
_EVENT_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")
_FRONTMATTER_KEYS = {"name", "tools", "disallowedTools", "permissionMode", "memory"}
_TOOL_LIST_KEYS = {"tools", "disallowedTools"}
_LITERAL_ESCAPES = frozenset('"\\/')
# Plain scalars YAML 1.2 (core) or 1.1 resolves to a type other than string. Both are matched
# because harnesses differ in which YAML version they load frontmatter with.
_YAML_NULL = re.compile(r"~|null|Null|NULL")
_YAML_BOOL = re.compile(r"(?:y|Y|yes|Yes|YES|n|N|no|No|NO|true|True|TRUE|false|False|FALSE|on|On|ON|off|Off|OFF)")
_YAML_NUMBER = re.compile(
    r"[-+]?(?:[0-9][0-9_]*(?:\.[0-9_]*)?|\.[0-9_]+)(?:[eE][-+]?[0-9]+)?"
    r"|[-+]?0(?:x[0-9a-fA-F_]+|o[0-7_]+|b[01_]+)"
    r"|[-+]?[0-9][0-9_]*(?::[0-5]?[0-9])+(?:\.[0-9_]*)?"
    r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN)"
)
_SECRET_TERMS = ("token", "secret", "password", "credential", "api_key", "apikey", "api-key")
# Folders a harness loads configuration, agents, or workflows from; a symlink to or inside one stops collection.
_HARNESS_DIRECTORIES = {".claude", ".codex", ".github"}
_READ_KINDS = {"agent_definition", "mcp_configuration", "harness_configuration", "environment_file"}
# The hosted v1 schema requires a 64-character hex field even when no digest is disclosed.
_OMITTED_ENVIRONMENT_FILE_DIGEST = "0" * 64
# Every asset kind the collector reads or counts; a symlink of one of these kinds stops collection.
_COLLECTED_KINDS = _READ_KINDS | {"persistent_agent_state", "scheduled_agent_operation", "ci_pipeline"}
# Doctor's known user-level locations: (home directory, file, kind). Directories are listed
# only for agent definitions. `~/.claude.json` is not a doctor-known location and is not read.
_USER_FILES = ((".claude", "settings.json", "harness_configuration"), (".codex", "config.toml", "harness_configuration"))
_USER_AGENT_DIRS = ((".claude", "agents"),)


class ManifestCollectionError(ValueError):
    """Raised when facts cannot be collected completely enough to describe the project."""


class ManifestValidationError(ValueError):
    """Raised when a manifest does not satisfy the vendored schema. Carries paths only."""

    def __init__(self, violations: list[dict[str, str]]) -> None:
        self.violations = violations
        paths = ", ".join(sorted({row["instance_path"] for row in violations})[:10])
        super().__init__(f"manifest does not match {MANIFEST_VERSION}: {paths}")


@dataclass
class Collection:
    """The manifest plus local-only notes explaining every default and omission."""

    manifest: dict[str, Any]
    notes: dict[str, Any]


@dataclass
class _Source:
    display: str
    path: Path
    kind: str
    scope: str


@dataclass
class _Settings:
    allow: set[str] = field(default_factory=set)
    deny: set[str] = field(default_factory=set)
    ask: set[str] = field(default_factory=set)
    modes: list[str] = field(default_factory=list)
    hooks: list[tuple[str, str | None]] = field(default_factory=list)


def _path_parts(display: str) -> tuple[str, ...]:
    """Split either separator for matching while preserving the spelling of scope keys."""
    return PurePosixPath(display.replace("\\", "/")).parts


def manifest_asset_classifier(path: Path, relative: str) -> str | None:
    """Classify the extra files `--manifest` needs; the default asset classes are unchanged."""
    parts = _path_parts(relative.lower())
    name = path.name.lower()
    if name.endswith(".md") and any(
        parts[index : index + 2] == (".claude", "agents") for index in range(len(parts) - 1)
    ):
        return "agent_definition"
    if name == "settings.local.json" and ".claude" in parts[:-1]:
        return "harness_configuration"
    if name.endswith(".env") or name.startswith(".env.") or name == ".envrc":
        return "environment_file"
    return None


def count_secret_findings(text: str, *, markdown: bool, heuristics: Heuristics) -> int:
    """Count lines holding a secret-pattern match. The matched text is never kept."""
    patterns = heuristics.data["secret_patterns"]
    prefixes = tuple(patterns["placeholder_prefixes"])
    words = tuple(patterns["placeholder_words"])
    findings = 0
    for line in text.splitlines():
        # No line-length cap: a minified single-line JSON config must not hide a secret past a
        # cutoff. Every pattern is linear or bounded, and the file size is already bounded.
        if _KNOWN_SECRET.search(line) or heuristics.secret_private_key.search(line):
            findings += 1
            continue
        if markdown:
            continue
        for match in heuristics.secret_assignment.finditer(line):
            value = match.group(1)
            if not value:
                raise HeuristicsError("secret_patterns.assignment matched without an assigned value")
            lowered = value.lower()
            if value.startswith(prefixes) or any(word in lowered for word in words):
                continue
            findings += 1
            break
    return findings


def _sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _text_bytes(value: str) -> bytes:
    """UTF-8 that tolerates a lone surrogate in config text instead of raising."""
    return value.encode("utf-8", "surrogatepass")


def _canonical(value: object) -> bytes:
    return _text_bytes(json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def _scan_flow(text: str, *, comments: bool, eager: bool) -> tuple[list[int], int | None, str, int]:
    """Scan one value for top-level commas and, if asked, a comment.

    A quote always opens a quoted string where a list item begins (the start of the value, or after
    a top-level comma or `[`). Inside a plain item such as `Bash(echo "*)` it is a literal character
    unless `eager`, which makes every quote open a string. Commas inside parentheses do not split.
    Returns the top-level comma positions, the index of a comment (a `#` at the start or after
    whitespace, outside quotes), the quote left open, and the parenthesis depth left open, which is
    `-1` once a `)` has appeared with no `(` to match it (depth never goes below zero, so the commas
    after it still split the same way under both readings).
    """
    commas: list[int] = []
    quote = ""
    depth = 0
    unmatched = False
    item_start = True
    index = 0
    while index < len(text):
        character = text[index]
        if quote:
            if character == "\\" and quote == '"':
                index += 1
            elif character == quote:
                if quote == "'" and text[index + 1 : index + 2] == "'":
                    index += 1
                else:
                    quote = ""
        elif character in "'\"" and (item_start or eager):
            quote, item_start = character, False
        elif comments and character == "#" and (index == 0 or text[index - 1] in " \t"):
            return commas, index, "", -1 if unmatched else depth
        elif character == "," and depth == 0:
            commas.append(index)
            item_start = True
        elif character == "(":
            depth += 1
            item_start = False
        elif character == ")":
            if depth:
                depth -= 1
            else:
                unmatched = True
            item_start = False
        elif not (character in " \t" or (character == "[" and item_start)):
            item_start = False
        index += 1
    return commas, None, quote, -1 if unmatched else depth


def _scan_unambiguous(
    text: str, *, comments: bool, fail: Callable[[str], NoReturn]
) -> tuple[list[int], int | None, str, int]:
    """Scan twice, with an interior quote read as a literal and as an opening quote.

    `Bash(echo "*), Task` read one way drops `Task`; `Bash(echo "), PRIVATE_MARKER, Read(")` read
    the other way turns argument text into tool names. Nothing in the text says which was meant, so
    a split is accepted only when both readings agree; otherwise collection fails.
    """
    literal = _scan_flow(text, comments=comments, eager=False)
    eager = _scan_flow(text, comments=comments, eager=True)
    # A `)` with no `(` counts only when both readings see it: in `Bash(echo ")")` the literal
    # reading finds a stray `)` that the quoted reading does not, yet both give the same entries.
    if (*literal[:3], max(literal[3], 0)) != (*eager[:3], max(eager[3], 0)):
        fail("has a quote inside an unquoted entry that can be read two ways; quote the whole entry")
    return (*literal[:3], -1 if literal[3] < 0 and eager[3] < 0 else max(literal[3], 0))


_NOT_A_STRING = "has a value or list item that is not a string (YAML reads it as null, a boolean or a number); quote it to keep it"
_UNBALANCED = "has an unbalanced parenthesis in a list of tools (a `(` never closed or a `)` with no `(`)"


def _split_top_level(value: str, fail: Callable[[str], NoReturn]) -> list[str]:
    """Split on commas outside parentheses and quoted items, so a specifier or quoted name never splits.

    Ambiguous quotes and quote or parenthesis state still open at the end fail instead of being
    guessed: the remaining items would be merged into one and silently dropped, or an argument
    would be split into tool names. `#` is not a comment here.
    """
    commas, _, quote, depth = _scan_unambiguous(value, comments=False, fail=fail)
    if quote:
        fail("has an unclosed quote")
    if depth:
        fail(_UNBALANCED)
    bounds = [-1, *commas, len(value)]
    parts = [value[start + 1 : end] for start, end in pairwise(bounds)]
    return [part.strip() for part in parts if part.strip()]


def _clean_name(value: object) -> str | None:
    if not isinstance(value, str):
        return None
    text = "".join(character for character in value if character.isprintable()).strip()
    return text[:_MAX_NAME] or None


def _tool_name(value: object) -> str | None:
    """Reduce a tool or rule to its bare name. Everything from the first `(` on is dropped."""
    if not isinstance(value, str):
        return None
    name = value.split("(", 1)[0].strip()
    return name if _TOOL_NAME.match(name) else None


def _bare_rule_name(value: object) -> str | None:
    """Return the tool name only for a rule that has no specifier."""
    if not isinstance(value, str) or "(" in value:
        return None
    return _tool_name(value)


def _strip_comment(text: str, fail: Callable[[str], NoReturn] | None = None) -> str:
    """Drop a YAML comment: a `#` at the start or after whitespace, outside quotes.

    A list of tools passes `fail` so an interior quote that hides or reveals the comment two ways is
    rejected, and so is a parenthesis left open or closed without an opener: this is the only check a
    block-list item gets, since its entries are never split. A scalar is never split, so its quotes
    are read only where a value begins.
    """
    if fail is None:
        _, comment, _, _ = _scan_flow(text, comments=True, eager=False)
    else:
        _, comment, _, depth = _scan_unambiguous(text, comments=True, fail=fail)
        if depth:
            fail(_UNBALANCED)
    return (text if comment is None else text[:comment]).rstrip()


def _plain_null(text: str) -> bool:
    """A plain (unquoted) scalar YAML reads as null. Quoted text is always a string."""
    return _YAML_NULL.fullmatch(text.strip()) is not None


def _plain_non_string(text: str) -> bool:
    """A plain scalar YAML 1.1 or 1.2 can read as null, a boolean, or a number, so not as a name."""
    text = text.strip()
    return not text or any(pattern.fullmatch(text) for pattern in (_YAML_NULL, _YAML_BOOL, _YAML_NUMBER))


def _unquote(text: str, fail: Callable[[str], NoReturn]) -> str:
    """Read one YAML scalar: quoted (whole text) or plain. Anything else is unsupported.

    In double quotes only the escapes YAML reads as the next character (`\\"`, `\\\\`, `\\/`) are
    supported. Any other escape (`\\x54`, `\\u0054`, `\\n`, ...) changes the value, so it is rejected
    rather than decoded by hand: a misread `Task` would report `can_spawn_subagents` as false.
    """
    text = text.strip()
    if not text:
        return ""
    if text[0] in "'\"":
        quote = text[0]
        out: list[str] = []
        index = 1
        while index < len(text):
            character = text[index]
            if quote == '"' and character == "\\" and index + 1 < len(text):
                if text[index + 1] not in _LITERAL_ESCAPES:
                    fail("uses a double-quoted escape other than \\\", \\\\ or \\/, which is not supported")
                out.append(text[index + 1])
                index += 2
                continue
            if character == quote:
                if quote == "'" and text[index + 1 : index + 2] == "'":
                    out.append("'")
                    index += 2
                    continue
                if index != len(text) - 1:
                    fail("has text after a quoted value")
                return "".join(out)
            out.append(character)
            index += 1
        fail("has an unclosed quote")
    if text[0] in "|>!&*[{":
        fail(f"uses `{text[0]}`, which is not supported for the fields read here")
    return text


def _parse_frontmatter(text: str, display: str) -> dict[str, Any]:
    """Read only the allowlisted frontmatter keys; the body and other keys are never kept.

    Frontmatter that does not close within the line limit is an error, not a partial result:
    a `tools:` or `permissionMode:` line past the cut-off would otherwise be silently dropped.

    There is no YAML dependency, so the five read keys are parsed by hand: inline comments are
    removed, and anything that cannot be read unambiguously (multi-line values, block scalars,
    flow maps, nested lists, tags, anchors, aliases, unclosed quotes or brackets, duplicate keys,
    an unreadable tool name) raises instead of yielding a partial value. A dropped tool or
    permission mode would report a favourable flag. Keys that are not read are skipped unparsed.
    """

    def fail(reason: str) -> NoReturn:
        raise ManifestCollectionError(
            f"{display}: frontmatter {reason}; the manifest would silently omit or misread an agent field"
        )

    def mapping_key(raw: str) -> str:
        """A key exactly as YAML reads it: plain, or wholly single- or double-quoted.

        A stray quote (`tools"`, `"tools`) makes a different key in YAML, so it is never trimmed into
        a read key; such a key that would trim to one fails instead of being silently skipped.
        """
        text = raw.strip()
        if len(text) >= 2 and text[0] in "'\"" and text[-1] == text[0]:
            return _unquote(text, fail)
        if text.strip("'\"") != text and text.strip("'\"") in _FRONTMATTER_KEYS:
            fail(f"has a malformed quoted key `{text.strip(chr(39) + chr(34))}`")
        return text

    def list_item(text: str) -> str:
        # A flow or block list item is its own YAML scalar: `[Read, null]` holds a null, not a tool.
        if not text.strip().startswith(("'", '"')) and _plain_non_string(text):
            fail(_NOT_A_STRING)
        return _unquote(text, fail)

    def item_list(value: str) -> list[str] | None:
        """The entries of a one-line list value, or None when YAML reads it as null or as ""."""
        if value.startswith("["):
            if not value.endswith("]"):
                fail("has a list that does not close on the same line")
            return [list_item(part) for part in _split_top_level(value[1:-1], fail)]
        if value[:1] in "'\"":
            value = _unquote(value, fail)
            return _split_top_level(value, fail) if value.strip() else None
        if _plain_null(value):
            return None
        if _plain_non_string(value):
            fail(_NOT_A_STRING)
        # One plain string the harness splits on commas; its parts are not separate YAML scalars.
        return [_unquote(part, fail) for part in _split_top_level(value, fail)]

    lines = text.removeprefix("\ufeff").splitlines()
    # Like the closing one, the opening `---` must start at column 0; an indented one is not frontmatter.
    if not lines or lines[0].rstrip() != "---":
        return {}
    values: dict[str, Any] = {}
    inline: set[str] = set()
    # Keys whose value YAML reads as null (or, for a tool list, as ""): treated as not written.
    nulled: set[str] = set()
    current: str | None = None
    closed = False
    for line in lines[1:_MAX_FRONTMATTER_LINES]:
        stripped = line.strip()
        # Only a `---` at column 0 closes the block; an indented one is content (for example a
        # markdown rule inside `description: |`) and ending there would drop every later field.
        if line.rstrip() == "---":
            closed = True
            break
        if not stripped or stripped.startswith("#"):
            continue
        if line[0] in " \t" or stripped.startswith("- ") or stripped == "-":
            if current not in _FRONTMATTER_KEYS:
                continue
            if current in inline or not (stripped.startswith("- ") or stripped == "-"):
                fail(f"`{current}` continues on another line")
            if current not in _TOOL_LIST_KEYS:
                fail(f"`{current}` is given a list")
            values[current].append(list_item(_strip_comment(stripped[1:], fail)))
            continue
        # A root flow collection, explicit `?` key, or `<<` merge key can carry a read key that this
        # line reader would never see (`{permissionMode: bypassPermissions}`), so none is accepted.
        if stripped[0] in "{[?" or stripped.startswith("<<"):
            fail("uses a root flow mapping or sequence, an explicit `?` key, or a `<<` merge key, which is not supported")
        key, separator, value = line.partition(":")
        if key.lstrip().startswith(("!", "&", "*")):
            words = key.split()
            if words[0].startswith("*"):
                fail("uses an alias as a key, which is not supported")
            remainder = " ".join(word for word in words if not word.startswith(("!", "&")))
            if remainder.strip("'\"") in _FRONTMATTER_KEYS:
                fail(f"puts a tag or anchor on `{remainder.strip(chr(39) + chr(34))}`, which is not supported")
        if not separator:
            # Not a mapping entry. A read key written bare (`tools` then `- Bash`) is not a reading of
            # that key, and carrying it as `current` would append to a list that was never started.
            if key.strip().strip("'\"") in _FRONTMATTER_KEYS:
                fail(f"has `{key.strip()}` without a `:`")
            current = None
            continue
        current = mapping_key(key)
        if current not in _FRONTMATTER_KEYS:
            continue
        if current in values:
            fail(f"repeats `{current}`")
        value = _strip_comment(value, fail if current in _TOOL_LIST_KEYS else None).strip()
        if current in _TOOL_LIST_KEYS:
            items = item_list(value) if value else []
            values[current] = [] if items is None else items
            if value:
                inline.add(current)
            if items is None:
                nulled.add(current)
        else:
            values[current] = _unquote(value, fail)
            if value:
                inline.add(current)
            if _plain_null(value):
                nulled.add(current)
    if not closed:
        raise ManifestCollectionError(
            f"{display}: frontmatter has no closing --- within the first {_MAX_FRONTMATTER_LINES} lines; "
            "the manifest would silently omit fields after the cut-off"
        )
    for key in nulled:
        del values[key]
    for key in ("tools", "disallowedTools"):
        # `tools:` with nothing after it is null, not an empty list: the agent inherits.
        if key in values and not values[key] and key not in inline:
            del values[key]
    if any(_tool_name(item) is None for item in values.get("tools", [])):
        fail("lists a tool name that cannot be read")
    return values


def parse_json_object(raw: bytes, path: str | Path) -> dict[str, Any]:
    """Read one strict JSON object and report its source without exposing its contents."""
    try:
        data = strict_json_loads(raw)
    except (DuplicateJSONKeyError, NonFiniteNumberError) as exc:
        raise ManifestCollectionError(f"{path}: not a valid JSON object ({exc})") from exc
    except (ValueError, RecursionError) as exc:
        raise ManifestCollectionError(f"{path}: not a valid JSON object") from exc
    if not isinstance(data, dict):
        raise ManifestCollectionError(f"{path}: not a valid JSON object")
    return data


def _parse_toml(raw: bytes) -> dict[str, Any] | None:
    try:
        return tomllib.loads(raw.decode("utf-8"), parse_float=finite_float)
    except (ValueError, RecursionError):
        return None


def _rule_list(value: object) -> list[str]:
    return [item for item in value if isinstance(item, str)] if isinstance(value, list) else []


class _MalformedConfig(Exception):
    """A config field that is present but has a shape that would otherwise read as absent."""


def _hook_commands(hooks: object) -> list[tuple[str, str | None]]:
    """Every hook as (event, command). Raises _MalformedConfig for a shape that would drop a hook unseen."""
    found: list[tuple[str, str | None]] = []
    if hooks is None:
        return found
    if not isinstance(hooks, dict):
        raise _MalformedConfig("`hooks` is not an object")
    for event, entries in hooks.items():
        # Event names are a small fixed vocabulary; anything else is reported as "other".
        event_name = str(event) if _EVENT_NAME.match(str(event)) else "other"
        if not isinstance(entries, list) or not all(isinstance(entry, dict) for entry in entries):
            raise _MalformedConfig("a `hooks` event is not a list of objects")
        for entry in entries:
            nested_hooks = entry.get("hooks", [entry])
            if not isinstance(nested_hooks, list) or not all(isinstance(hook, dict) for hook in nested_hooks):
                raise _MalformedConfig("a `hooks` entry's `hooks` is not a list of objects")
            for hook in nested_hooks:
                command = hook.get("command")
                found.append((event_name, command if isinstance(command, str) else None))
    return found


def _string_rules(permissions: dict[str, Any], key: str) -> list[str]:
    value = permissions.get(key)
    if value is None:
        return []
    if not isinstance(value, list) or not all(isinstance(rule, str) for rule in value):
        raise _MalformedConfig(f"`permissions.{key}` is not a list of strings")
    return value


def _claude_settings(data: dict[str, Any]) -> _Settings:
    """Permissions and hooks from one Claude settings file.

    A field that is present but malformed raises _MalformedConfig rather than reading as absent: a
    `permissions` written as a list could otherwise hide `bypassPermissions`.
    """
    settings = _Settings()
    permissions = data.get("permissions")
    if permissions is not None and not isinstance(permissions, dict):
        raise _MalformedConfig("`permissions` is not an object")
    if isinstance(permissions, dict):
        settings.allow.update(_string_rules(permissions, "allow"))
        settings.deny.update(_string_rules(permissions, "deny"))
        settings.ask.update(_string_rules(permissions, "ask"))
        if "defaultMode" in permissions:
            mode = permissions["defaultMode"]
            if not isinstance(mode, str) or not mode.strip():
                raise _MalformedConfig("`permissions.defaultMode` is not a non-empty string")
            settings.modes.append(mode[:64])
    settings.hooks = _hook_commands(data.get("hooks"))
    return settings


def _pinned_digest(command: object, args: object) -> str | None:
    """Return a digest only when the launched reference is unambiguous.

    A digest-shaped value elsewhere in an argument list may be an environment value,
    checksum, or child-command argument. Treating it as the launched package or image
    would turn an unpinned server into positive supply-chain evidence.
    """
    if not isinstance(args, list):
        return None
    arguments = [argument for argument in args if isinstance(argument, str)]
    if len(arguments) != len(args):
        return None

    command_name = PurePosixPath(str(command).replace("\\", "/")).name.lower()
    reference: str | None = None
    if command_name in {"npx", "pnpx", "bunx", "uvx"}:
        remaining = list(arguments)
        while remaining and remaining[0] in {"-y", "--yes", "--quiet"}:
            remaining.pop(0)
        if remaining and not remaining[0].startswith("-"):
            reference = remaining[0]
    elif command_name in {"docker", "podman"} and arguments[:1] == ["run"]:
        remaining = arguments[1:]
        while remaining and remaining[0] in {
            "-i",
            "--interactive",
            "--init",
            "--rm",
            "-t",
            "--tty",
        }:
            remaining.pop(0)
        if remaining and not remaining[0].startswith("-"):
            reference = remaining[0]

    if reference is not None:
        match = _PINNED_REFERENCE.fullmatch(reference[:_MAX_LINE_CHARS])
        if match:
            return match.group(1)
    return None


def _mapping(value: object) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


_DISABLED_WORDS = {"", "false", "0", "no", "off", "none", "null", "disabled", "true", "yes", "on", "enabled"}
_CLIENT_CERT_KEYS = ("cert", "certificate", "client_cert", "client_certificate", "cert_file", "certfile", "cert_path")
_CLIENT_KEY_KEYS = (
    "key",
    "client_key",
    "private_key",
    "key_file",
    "keyfile",
    "key_path",
    "client_key_file",
    "private_key_file",
)
_COMBINED_CLIENT_PEM_KEYS = ("client_pem", "client_pem_file")


def _text_value(value: object) -> bool:
    """A string that names something (a path, token reference, or header value), not a switch word.

    Booleans, numbers, objects, lists, empty strings, and on/off words are not evidence.
    """
    return isinstance(value, str) and value.strip().lower() not in _DISABLED_WORDS


def _switched_on(section: dict[str, Any]) -> bool:
    return section.get("enabled", True) is True


_OAUTH_CLIENT_KEYS = ("client_id", "clientId")
_OAUTH_ISSUER_KEYS = ("issuer", "authorization_server", "authorizationServer")


def _https_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parts = urlsplit(value.strip())
    return parts.scheme == "https" and bool(parts.hostname)


def _oauth_configured(raw: dict[str, Any]) -> bool:
    """OAuth needs `oauth: true`, `auth: "oauth"`, an https authorization server, or an `oauth`
    object that names a client id or an https issuer. Other keys (scopes, ports, secrets) and
    unknown keys are not evidence on their own."""
    oauth = raw.get("oauth")
    if oauth is True:
        return True
    if (
        isinstance(oauth, dict)
        and _switched_on(oauth)
        and (
            any(_text_value(oauth.get(key)) for key in _OAUTH_CLIENT_KEYS)
            or any(_https_url(oauth.get(key)) for key in _OAUTH_ISSUER_KEYS)
        )
    ):
        return True
    if isinstance(raw.get("auth"), str) and raw["auth"].strip().lower() == "oauth":
        return True
    return _https_url(raw.get("authorization_server"))


def _mtls_configured(raw: dict[str, Any]) -> bool:
    """mTLS needs a certificate plus key, or an explicitly named combined client PEM."""

    def has_credential(section: dict[str, Any], *, top_level: bool = False) -> bool:
        cert_keys = ("client_cert", "client_certificate") if top_level else _CLIENT_CERT_KEYS
        key_keys = (
            ("client_key", "client_key_file", "private_key", "private_key_file")
            if top_level
            else _CLIENT_KEY_KEYS
        )
        return (
            any(_text_value(section.get(key)) for key in _COMBINED_CLIENT_PEM_KEYS)
            or (
                any(_text_value(section.get(key)) for key in cert_keys)
                and any(_text_value(section.get(key)) for key in key_keys)
            )
        )

    if has_credential(raw, top_level=True):
        return True
    for key in ("tls", "mtls"):
        section = raw.get(key)
        if isinstance(section, dict) and _switched_on(section) and has_credential(section):
            return True
    return False


def _bearer_authorization(value: object) -> bool:
    if not isinstance(value, str):
        return False
    parts = value.strip().split(None, 1)
    return len(parts) == 2 and parts[0].lower() == "bearer" and bool(parts[1].strip())


def _auth_type(raw: dict[str, Any], transport: str) -> str:
    """The authentication a server entry evidences, or `none`.

    Each kind has its own contract; a key that is present, `false`, null, empty, or of an unknown
    shape is not evidence, so it never yields a positive `auth_type`.
    """
    env_names = {str(key).lower() for key, value in _mapping(raw.get("env")).items() if _text_value(value)}
    if transport in {"sse", "streamable-http"}:
        headers = _mapping(raw.get("headers") or raw.get("http_headers"))
        header_names = {str(key).lower() for key, value in headers.items() if _text_value(value)}
        if _oauth_configured(raw):
            return "oauth"
        if _mtls_configured(raw):
            return "mtls"
        if any(
            str(name).lower() == "authorization" and _bearer_authorization(value)
            for name, value in headers.items()
        ) or any(_text_value(raw.get(key)) for key in ("bearer_token", "bearer_token_env_var")):
            return "bearer"
        if any(term in name for name in header_names for term in ("api-key", "apikey", "api_key", "token")):
            return "api_key"
    if transport == "stdio" and any(term in name for name in env_names for term in _SECRET_TERMS):
        return "api_key"
    return "none"


def _server_entry(name: str, raw: object) -> tuple[dict[str, Any] | None, str | None]:
    """Return a manifest server entry from one config entry, or the reason it was skipped."""
    config = _mapping(raw)
    command, url = config.get("command"), config.get("url")
    if isinstance(command, str) and command:
        transport = "stdio"
    elif isinstance(url, str) and url:
        declared = str(config.get("type") or config.get("transport") or "").lower()
        path = urlsplit(url).path.rstrip("/")
        transport = "sse" if declared == "sse" or path.endswith("/sse") else "streamable-http"
    else:
        return None, "no_command_or_url"
    configured_arguments = config.get("args")
    arguments: list[Any] = configured_arguments if isinstance(configured_arguments, list) else []
    pinned = _pinned_digest(command, arguments) if transport == "stdio" else None
    auth = _auth_type(config, transport)
    structure = {
        "name": name,
        "transport": transport,
        "command": PurePosixPath(str(command).replace("\\", "/")).name if transport == "stdio" else None,
        "command_locator_digest": _sha256(_text_bytes(command)) if transport == "stdio" else None,
        "argument_count": len(arguments),
        "pinned_digest": pinned,
        "environment_keys": sorted(str(key) for key in _mapping(config.get("env"))),
        "header_names": sorted(
            str(key).lower() for key in _mapping(config.get("headers") or config.get("http_headers"))
        ),
        "auth_type": auth,
        "url_host": (urlsplit(url).hostname or "") if transport != "stdio" and isinstance(url, str) else None,
    }
    return (
        {
            "name": name,
            "transport": transport,
            "pinned_digest": pinned,
            "auth_type": auth,
            "config_digest": _sha256(_canonical(structure)),
        },
        None,
    )


_SERVER_TABLE_KEYS = ("mcpServers", "mcp_servers", "servers")


def _servers_in(data: dict[str, Any]) -> dict[str, Any]:
    """The one MCP server table in a config file. Raises ValueError or TypeError with the reason otherwise.

    Picking the first table would let an empty or unrelated alias (`[mcpServers]` beside Codex's
    `[mcp_servers.*]`) hide every configured server, so two aliases, or one that is not a table,
    stop collection.
    """
    present = [key for key in _SERVER_TABLE_KEYS if key in data]
    if len(present) > 1:
        raise ValueError(f"has more than one MCP server table ({', '.join(present)}); keep one")
    if not present:
        return {}
    table = data[present[0]]
    if not isinstance(table, dict):
        raise TypeError(f"has an MCP server table `{present[0]}` that is not an object")
    return table


def _disambiguate(rows: list[tuple[dict[str, Any], str]]) -> None:
    """Give colliding names a path suffix so the server never merges two distinct subjects.

    The suffix is never cut off: when the name plus path would pass the name limit, a 16-hex digest
    of the path is used and the name is shortened to make room. If any names still repeat (for
    example a name written as another one's suffixed form), collection fails.
    """
    counts = Counter(entry["name"] for entry, _ in rows)
    for entry, display in rows:
        if counts[entry["name"]] > 1:
            suffix = f" [{display}]"
            if len(entry["name"]) + len(suffix) > _MAX_NAME:
                suffix = f" [{_sha256(_text_bytes(display))[:16]}]"
            entry["name"] = entry["name"][: _MAX_NAME - len(suffix)] + suffix
    if len({entry["name"] for entry, _ in rows}) != len(rows):
        raise ManifestCollectionError(
            "two agents or MCP servers still share a name after adding their paths; rename one so the "
            "server never merges distinct subjects"
        )


def _mode_rank(mode: str, order: list[str]) -> int:
    if mode in order:
        return order.index(mode)
    return len(order) - 1 if len(order) > 1 else 0


def _user_kind(path: Path, display: str) -> str | None:
    """`None` when the location does not exist, else "file", "dir", or "link" (left to the reader).

    `Path.is_file()` and `is_dir()` return false when access is denied, which would make an
    unreadable `~/.claude` look absent. Only a missing path is absence; any other error, or an
    entry of another type, stops collection.
    """
    try:
        mode = os.lstat(path).st_mode
    except (FileNotFoundError, NotADirectoryError):
        return None
    except OSError as exc:
        raise ManifestCollectionError(f"{display}: cannot be checked ({type(exc).__name__})") from exc
    if stat.S_ISLNK(mode):
        return "link"
    if stat.S_ISREG(mode):
        return "file"
    if stat.S_ISDIR(mode):
        return "dir"
    raise ManifestCollectionError(f"{display}: not a regular file or directory")


def _user_sources(home: Path, notes: dict[str, Any]) -> list[_Source]:
    known = {name for spec in HARNESSES for name in spec["home"]}
    sources: list[_Source] = []
    for directory, filename, kind in _USER_FILES:
        candidate = home / directory / filename
        display = f"~/{directory}/{filename}"
        if directory not in known:
            continue
        found = _user_kind(candidate, display)
        if found == "dir":
            raise ManifestCollectionError(f"{display}: not a regular file or directory")
        if found is not None:
            # A symlink is passed on so the symlink-rejecting reader fails it by name.
            sources.append(_Source(display, candidate, kind, "user"))
    for directory, sub in _USER_AGENT_DIRS:
        folder = home / directory / sub
        if directory not in known:
            continue
        found = _user_kind(folder, f"~/{directory}/{sub}")
        if found is None:
            continue
        if found != "dir":
            raise ManifestCollectionError(f"~/{directory}/{sub}: not a directory that can be read safely")
        try:
            names = sorted(entry.name for entry in folder.iterdir() if entry.name.lower().endswith(".md"))
        except OSError as exc:
            raise ManifestCollectionError(f"~/{directory}/{sub}: unreadable (not_a_readable_regular_file)") from exc
        if len(names) > _MAX_USER_AGENT_FILES:
            raise ManifestCollectionError(
                f"~/{directory}/{sub}: more than {_MAX_USER_AGENT_FILES} agent files; "
                "the manifest would silently omit some"
            )
        sources.extend(
            _Source(f"~/{directory}/{sub}/{name}", folder / name, "agent_definition", "user")
            for name in names
        )
    return sources


def _deduplicate_sources(sources: list[_Source]) -> list[_Source]:
    """Keep one source per canonical path; the user scope wins when scopes overlap.

    Assessing a project rooted at the user's home directory discovers the same physical
    files through both project inventory and doctor-known user locations. The user display
    and scope are authoritative for those overlaps so one physical input cannot become two
    manifest subjects.
    """
    unique: dict[Path, _Source] = {}
    for source in sources:
        try:
            canonical = source.path.resolve(strict=False)
        except OSError as exc:
            raise ManifestCollectionError(f"{source.display}: path cannot be resolved safely") from exc
        previous = unique.get(canonical)
        if previous is None or (source.scope == "user" and previous.scope != "user"):
            unique[canonical] = source
    return list(unique.values())


def _harness_of(display: str) -> str:
    parts = _path_parts(display.lower())
    # GitHub agent discovery is rooted at the project's .github/agents directory.
    if len(parts) > 2 and parts[:2] == (".github", "agents"):
        return "github-copilot"
    return "claude-code"


def _project_dir(source: _Source, *, agent: bool) -> str | None:
    """The project directory whose `.claude/` folder holds this file: "" for the root, else its path.

    Matched on whole path parts, case-insensitively, like the asset classifier. An agent belongs to
    the directory that owns the `.claude/agents` folder it sits in; a settings file must sit directly
    in a `.claude` folder. A file that fits neither (for example `.claude/skills/x/settings.json`)
    returns None and is applied to no agent, which can only over-report. User-level agent files
    count as the root project's: a user agent is available there, and no nested project's settings
    are assumed to reach it.
    """
    if source.scope == "user":
        return ""
    parts = _path_parts(source.display)
    lower = [part.lower() for part in parts]
    if agent:
        owners = [index for index in range(len(parts) - 1) if lower[index : index + 2] == [".claude", "agents"]]
        return "/".join(parts[: owners[-1]]) if owners else None
    return "/".join(parts[:-2]) if len(parts) >= 2 and lower[-2] == ".claude" else None


def collect_manifest(
    root: Path,
    *,
    project_name: str,
    max_files: int,
    max_file_bytes: int,
    home: Path | None = None,
    now: datetime | None = None,
    heuristics: Heuristics | None = None,
) -> Collection:
    """Collect the manifest for one project root. Raises ManifestCollectionError if incomplete."""
    heur = heuristics or load_heuristics()
    root = root.resolve()
    user_home = (home if home is not None else Path.home()).resolve()
    notes: dict[str, Any] = {
        "schema_version": NOTES_SCHEMA,
        "files": [],
        "agent_signals": [],
        "mcp_integrity": [],
        "flag_reasons": [],
        "omitted_keys": [
            {
                "key": "ci_gate",
                "reason": "CI was not inspected: collection is local-only and opens no network connection.",
            },
            {
                "key": "project.project_id",
                "reason": "No stable project id is stored yet; the location is an open owner decision. The server falls back to project.name.",
            },
        ],
        "not_collected": [
            {"path": "~/.claude.json", "reason": "outside the user-level locations doctor already knows"},
        ],
        "heuristics": {"schema_version": heur.data["schema_version"], "sha256": heur.digest},
        "limitations": [
            "Flags are heuristics over names and structure; they are not proof of runtime behavior.",
            (
                "Claude settings deny and ask rules apply only from user-level settings and from the project "
                "directory that holds the agent's .claude/agents folder, so a nested project's restrictions "
                "never lower another project's agent. Allow rules, permission mode, hooks, and MCP servers are "
                "collected project-wide, which can only over-report capability. If the project root is the user "
                "home, one physical file discovered in both scopes is processed once and the user scope wins."
            ),
        ],
    }
    try:
        integrity_entries, integrity_path = load_lock(root)
    except IntegrityLockError as exc:
        raise ManifestCollectionError(str(exc)) from exc
    if integrity_path is not None:
        notes["files"].append(
            {"path": integrity_path.relative_to(root).as_posix(), "scope": "project", "kind": "mcp_integrity_lock", "status": "read"}
        )
    walk_errors: list[str] = []
    skipped_links: list[tuple[str, str | None, bool]] = []
    inventory = inventory_assets(
        root,
        max_files=max_files,
        hash_contents=False,
        max_hash_bytes=max_file_bytes,
        extra_classifier=manifest_asset_classifier,
        walk_errors=walk_errors,
        skipped_links=skipped_links,
    )
    # A directory that cannot be listed, or an asset whose metadata cannot be read, may hold an agent,
    # settings, or MCP file; treating it as absent would report a favourable manifest.
    if walk_errors:
        raise ManifestCollectionError(
            f"{min(walk_errors) or '.'}: directory could not be listed ({len(walk_errors)} in total); "
            "the manifest would silently omit what it holds"
        )
    # A symlink is never followed (nothing outside the project is read), but a harness does follow it,
    # so a symlinked input or harness folder is not absent: collection stops rather than omit it.
    for relative, link_type, is_directory in sorted(skipped_links):
        parts = set(_path_parts(relative.lower()))
        if (is_directory and parts & _HARNESS_DIRECTORIES) or link_type in _COLLECTED_KINDS:
            raise ManifestCollectionError(
                f"{relative}: symlink{' to a directory' if is_directory else ''} is not followed, and "
                "the harness would load what it points to; replace it with the real file or folder"
            )
        if is_directory:
            notes["not_collected"].append({"path": relative, "reason": "symlinked directory not followed"})
    if inventory["metadata_errors"]:
        raise ManifestCollectionError(
            f"{inventory['metadata_errors']} discovered file(s) had unreadable metadata; "
            "the manifest would silently omit or misread them"
        )
    if inventory["truncated"]:
        raise ManifestCollectionError(
            f"asset inventory stopped at limits.max_files={max_files}; raise the limit and rerun "
            "so the manifest does not omit agents or servers"
        )

    state_assets: set[str] = set()
    ci_markers: set[str] = set()
    unattended_markers = _mapping(heur.data["unattended"]["ci_markers"])
    sources: list[_Source] = []
    for asset in sorted(inventory["assets"], key=lambda row: row["path"]):
        kind, relative = asset["type"], asset["path"]
        if kind in {"persistent_agent_state", "scheduled_agent_operation"}:
            state_assets.add(kind)
            notes["files"].append({"path": relative, "scope": "project", "kind": kind, "status": "present"})
        elif kind == "ci_pipeline":
            try:
                text = read_regular_bounded(root / relative, limit=max_file_bytes).decode("utf-8", "replace").lower()
            except ValueError as exc:
                raise ManifestCollectionError(f"{relative}: unreadable ({_reason(exc)})") from exc
            for harness, markers in unattended_markers.items():
                if any(marker in text for marker in markers):
                    ci_markers.add(harness)
        elif kind in _READ_KINDS:
            sources.append(_Source(PurePosixPath(*Path(relative).parts).as_posix(), root / relative, kind, "project"))
    sources = _deduplicate_sources([*sources, *_user_sources(user_home, notes)])

    config_files: list[dict[str, Any]] = []
    settings_all = _Settings()
    user_settings = _Settings()
    project_settings: dict[str, _Settings] = {}
    servers: list[tuple[dict[str, Any], str]] = []
    server_tools: set[str] = set()
    definitions: list[tuple[_Source, bytes]] = []
    incomplete: list[str] = []
    for source in sorted(sources, key=lambda row: (row.scope, row.display)):
        try:
            raw = read_regular_bounded(source.path, limit=max_file_bytes)
        except ValueError as exc:
            # A user-level file that exists but cannot be read is not skipped: dropping it could
            # hide a permissive setting and make the project look safer than it is.
            incomplete.append(f"{source.display}: unreadable ({_reason(exc)})")
            continue
        text = raw.decode("utf-8", "replace")
        config_files.append(
            {
                "path": source.display,
                "sha256": _OMITTED_ENVIRONMENT_FILE_DIGEST if source.kind == "environment_file" else _sha256(raw),
                "secret_findings": count_secret_findings(
                    text, markdown=source.kind == "agent_definition", heuristics=heur
                ),
            }
        )
        notes["files"].append({"path": source.display, "scope": source.scope, "kind": source.kind, "status": "read"})
        if source.kind == "agent_definition":
            definitions.append((source, raw))
            continue
        if source.kind == "environment_file":
            continue
        suffix = source.path.suffix.lower()
        is_toml = suffix == ".toml"
        try:
            data = _parse_toml(raw) if is_toml else parse_json_object(raw, source.display)
        except ManifestCollectionError as exc:
            incomplete.append(str(exc))
            continue
        if data is None:
            incomplete.append(f"{source.display}: not a valid TOML object")
            continue
        try:
            server_table = _servers_in(data)
        except (ValueError, TypeError) as exc:
            incomplete.append(f"{source.display}: {exc}")
            continue
        for name, entry in sorted(server_table.items(), key=lambda item: str(item[0])):
            server_name = _clean_name(name)
            parsed, skipped = _server_entry(server_name or "", entry) if server_name else (None, "invalid_name")
            if parsed is None:
                notes["not_collected"].append({"path": f"{source.display}#{server_name or 'invalid'}", "reason": skipped})
            else:
                explicit_pin = parsed["pinned_digest"]
                status = "explicit_reference" if explicit_pin is not None else "not_locked"
                if explicit_pin is None and parsed["transport"] == "stdio":
                    verified, status = verify_pin(
                        integrity_entries.get(server_name or ""),
                        command=entry.get("command") if isinstance(entry, dict) else None,
                        config_digest=parsed["config_digest"],
                    )
                    if verified is not None:
                        parsed["pinned_digest"] = verified
                notes["mcp_integrity"].append(
                    {
                        "subject": f"mcp_server:{server_name}",
                        "status": status,
                        "command_name": (
                            PurePosixPath(str(entry.get("command")).replace("\\", "/")).name
                            if isinstance(entry, dict) and isinstance(entry.get("command"), str)
                            else None
                        ),
                        "command_locator_digest": (
                            _sha256(_text_bytes(entry.get("command")))
                            if isinstance(entry, dict) and isinstance(entry.get("command"), str)
                            else None
                        ),
                    }
                )
                servers.append((parsed, source.display))
                normalized_server_name = re.sub(r"[^A-Za-z0-9_.:*-]", "_", server_name or "")
                server_tools.add(_tool_name("mcp__" + normalized_server_name) or "")
        directories = _path_parts(source.display.lower())[:-1]
        if source.kind == "harness_configuration" and ".claude" in directories and suffix == ".json":
            try:
                parsed_settings = _claude_settings(data)
            except _MalformedConfig as exc:
                incomplete.append(f"{source.display}: {exc}")
                continue
            # Per-agent decisions use deny and ask only from the scope that wrote them; allow rules,
            # mode, and hooks can only widen what is reported, so they stay project-wide.
            owner = _project_dir(source, agent=False)
            if source.scope == "user":
                scoped: _Settings | None = user_settings
            else:
                scoped = project_settings.setdefault(owner, _Settings()) if owner is not None else None
            if scoped is not None:
                scoped.deny |= parsed_settings.deny
                scoped.ask |= parsed_settings.ask
            # The manifest's rule counts and digest describe the whole project, so they keep every rule.
            settings_all.deny |= parsed_settings.deny
            settings_all.ask |= parsed_settings.ask
            settings_all.allow |= parsed_settings.allow
            settings_all.modes += parsed_settings.modes
            settings_all.hooks += parsed_settings.hooks
        elif source.kind == "harness_configuration" and ".codex" in directories:
            notes["not_collected"].append(
                {
                    "path": source.display,
                    "reason": "only MCP servers are read; approval, sandbox, and other settings are not parsed",
                }
            )
        elif source.kind == "harness_configuration":
            notes["not_collected"].append({"path": source.display, "reason": "harness config not parsed (hash and secret count only)"})
    if incomplete:
        raise ManifestCollectionError("; ".join(incomplete))
    if len(config_files) > 500:
        raise ManifestCollectionError("more than 500 config files; narrow the project before using --manifest")

    order = list(heur.data["permission_mode_order"])
    # An unrecognized mode ranks as the most permissive known one; on that tie a known mode wins, so
    # a `bypassPermissions` in one file is never hidden by an unrecognized mode in an earlier file.
    mode = (
        max(settings_all.modes, key=lambda value: (_mode_rank(value, order), value in order))
        if settings_all.modes
        else None
    )

    def bare_names(rules: set[str]) -> set[str]:
        return {bare for rule in rules if (bare := _bare_rule_name(rule))}

    allowed_names = {tool for rule in settings_all.allow if (tool := _tool_name(rule))}
    # An agent with no `tools:` line inherits the allow-list and every configured MCP server,
    # so the server-level names stand in for tools the CLI cannot enumerate.
    inherited_all = allowed_names | (server_tools - {""})
    scope_rules: dict[str, tuple[set[str], set[str]]] = {}

    def rules_for(project_dir: str) -> tuple[set[str], set[str]]:
        """Bare deny and ask names from user-level settings plus this project directory."""
        if project_dir not in scope_rules:
            local = project_settings.get(project_dir, _Settings())
            denied = bare_names(user_settings.deny | local.deny)
            asked = bare_names(user_settings.ask | local.ask)
            scope_rules[project_dir] = (denied, asked)
        return scope_rules[project_dir]

    def approval_points_for(tool_names: set[str], asked: set[str], *, unknown_tools: bool) -> list[str]:
        """Report a point only when every available tool in its category is explicitly asked.

        A rule for one sending tool does not cover another sending tool in the same category.
        An undeclared tool set is unknown, so it cannot support a positive approval-coverage claim.
        """
        if unknown_tools:
            return []
        points: list[str] = []
        for point, category in heur.approval_categories.items():
            category_tools = {tool for tool in tool_names if category in heur.categorize(tool)}
            if category_tools and category_tools <= asked:
                points.append(point)
        return sorted(points)

    agents: list[tuple[dict[str, Any], str]] = []
    unattended_modes = set(heur.data["unattended"]["permission_modes"])
    memory_off = set(heur.data["memory"]["off_values"])
    known_modes = set(order)
    unknown_settings_mode = any(value not in known_modes for value in settings_all.modes)
    project_memory = bool(state_assets & set(heur.data["memory"]["state_asset_types"]))
    project_scheduled = bool(state_assets & set(heur.data["unattended"]["scheduled_asset_types"]))
    for source, raw in definitions:
        harness = _harness_of(source.display)
        frontmatter = _parse_frontmatter(raw.decode("utf-8", "replace"), source.display)
        bare_deny, asked = rules_for(_project_dir(source, agent=True) or "")
        stem = _path_parts(source.display)[-1]
        for suffix in (".md", ".agent"):
            if stem.lower().endswith(suffix):
                stem = stem[:-len(suffix)]
        name = _clean_name(frontmatter.get("name")) or stem
        applies = harness == "claude-code"
        declared = frontmatter.get("tools")
        inherited = not isinstance(declared, list)
        if isinstance(declared, list):
            candidate_tools: list[object] = declared
        elif applies:
            candidate_tools = [*sorted(inherited_all)]
        else:
            candidate_tools = []
        names = {
            n
            for item in candidate_tools
            if (n := _tool_name(item))
        }
        # Only a bare entry removes a tool. `Bash(git log:*)` denies some uses of Bash, not Bash,
        # so subtracting its name would under-report the capability; settings deny works the same way.
        names -= bare_names(set(_rule_list(frontmatter.get("disallowedTools"))))
        names -= bare_deny if applies else set()
        if len(names) > _MAX_TOOLS:
            raise ManifestCollectionError(f"{source.display}: more than {_MAX_TOOLS} tools; narrow the agent")
        categories = {category for tool in names for category in heur.categorize(tool)}
        # An undeclared tool set is unknown, not empty: assume every tool-derived capability rather
        # than report what the listed names happen to show. Denies cannot narrow a set nobody listed.
        undeclared_flags = ("can_spawn_subagents", "sends_externally", "moves_money", "persistent_memory")
        if inherited:
            categories |= {"spawn", "send", "money"}
        mode_signals: list[str] = []
        frontmatter_mode = frontmatter.get("permissionMode")
        if frontmatter_mode in unattended_modes:
            mode_signals.append("agent_permission_mode")
        elif frontmatter_mode is not None and frontmatter_mode not in known_modes:
            mode_signals.append("unknown_permission_mode")
        if applies:
            if unknown_settings_mode:
                mode_signals.append("unknown_permission_mode")
            elif mode in unattended_modes:
                mode_signals.append("settings_permission_mode")
        if project_scheduled:
            mode_signals.append("scheduled_asset")
        if harness in ci_markers:
            mode_signals.append("ci_headless_marker")
        memory_signals: list[str] = []
        if "memory" in categories:
            memory_signals.append("memory_tool")
        if inherited:
            memory_signals.append("tools_undeclared")
        memory_value = frontmatter.get("memory")
        if isinstance(memory_value, str) and memory_value.lower() not in memory_off:
            memory_signals.append("memory_frontmatter")
        if project_memory:
            memory_signals.append("memory_state_file")
        spawns, memory, money = "spawn" in categories, bool(memory_signals), "money" in categories
        agent_entry: dict[str, Any] = {
            "name": name,
            "harness": harness,
            "definition_digest": _sha256(raw),
            "tools": sorted(names)[:_MAX_TOOLS],
            "can_spawn_subagents": spawns,
            "persistent_memory": memory,
            "runs_unattended": bool(mode_signals),
            "sends_externally": "send" in categories,
            "moves_money": money,
            "approval_points": approval_points_for(names, asked, unknown_tools=inherited) if applies else [],
        }
        subject = f"agent:{source.display}"
        if inherited:
            for flag in undeclared_flags:
                notes["flag_reasons"].append(
                    {"subject": subject, "flag": flag, "value": True, "reason": _UNDECLARED_TOOLS_REASON}
                )
        for flag, active in (("mandate_configured", spawns), ("memory_provenance", memory), ("budget_ceiling_configured", money)):
            if active:
                agent_entry[flag] = False
                notes["flag_reasons"].append(
                    {"subject": subject, "flag": flag, "value": False, "reason": heur.data["cannot_detect"][flag]}
                )
        notes["agent_signals"].append(
            {
                "subject": subject,
                "tools_inherited": inherited,
                "tools_status": "undeclared" if inherited else "declared",
                "unattended_signals": mode_signals,
                "memory_signals": memory_signals,
            }
        )
        agents.append((agent_entry, source.display))
    _disambiguate(agents)
    _disambiguate(servers)

    hooks = sorted(
        {
            (event, _sha256(_text_bytes(command)) if command is not None else None)
            for event, command in settings_all.hooks
        },
        key=lambda row: (row[0], row[1] or ""),
    )
    if len(hooks) > _MAX_HOOKS:
        raise ManifestCollectionError(f"more than {_MAX_HOOKS} distinct hooks; the manifest would omit some")
    reported_mode = None if mode is None else (mode if mode in order else "other")
    manifest: dict[str, Any] = {
        "manifest_version": MANIFEST_VERSION,
        "generator": {"name": GENERATOR_NAME, "version": __version__},
        "generated_at": (now or datetime.now(UTC)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "project": {"name": (_clean_name(project_name) or root.name)[:_MAX_NAME]},
        "agents": sorted(
            (entry for entry, _ in agents),
            key=lambda row: (row["harness"], row["name"], row["definition_digest"]),
        ),
        "mcp_servers": sorted(
            (entry for entry, _ in servers),
            key=lambda row: (row["name"], row["transport"], row["config_digest"]),
        ),
        "hooks": [
            {"event": event, **({"command_digest": digest} if digest else {})} for event, digest in hooks
        ],
        "config_files": sorted(config_files, key=lambda row: row["path"]),
    }
    if mode is not None or settings_all.allow or settings_all.deny or settings_all.ask:
        manifest["permissions"] = {
            "allow_rules": len(settings_all.allow),
            "deny_rules": len(settings_all.deny),
            "digest": _sha256(
                _canonical(
                    {
                        "mode": reported_mode,
                        "allow": sorted(settings_all.allow),
                        "deny": sorted(settings_all.deny),
                        "ask": sorted(settings_all.ask),
                    }
                )
            ),
            **({"mode": reported_mode} if reported_mode is not None else {}),
        }
    for entry in (manifest["agents"], manifest["mcp_servers"]):
        if len(entry) > 200:
            raise ManifestCollectionError("more than 200 agents or MCP servers; narrow the project before using --manifest")
    return Collection(manifest=manifest, notes=notes)


def _reason(exc: Exception) -> str:
    """A short reason code that never repeats file contents or the OS error text."""
    message = str(exc)
    if "exceeds" in message:
        return "size_limit"
    if "symbolic-link" in message:
        return "symlink"
    return "not_a_readable_regular_file"


def validate_manifest(manifest: dict[str, Any]) -> None:
    """Validate against the vendored schema. Raises with field paths, never values."""
    violations = validate_artifact(MANIFEST_SCHEMA, manifest)
    if violations:
        raise ManifestValidationError(violations)


def render_manifest(manifest: dict[str, Any]) -> bytes:
    """Deterministic serialization: sorted keys, stable indentation, trailing newline."""
    return (json.dumps(manifest, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + "\n").encode()


def render_notes(notes: dict[str, Any], manifest_sha256: str) -> bytes:
    """Local-only notes explaining defaults and omissions. Never uploaded."""
    body = {**notes, "manifest_sha256": manifest_sha256}
    return (json.dumps(body, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()

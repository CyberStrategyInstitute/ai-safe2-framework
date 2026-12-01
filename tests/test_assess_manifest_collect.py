"""Collector behavior: signals, defaults, fail-closed paths, and the read boundary."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import pytest
from assess_manifest_support import (
    HOME_ONLY_SENTINEL,
    agent_file,
    build_golden_project,
    write,
)

from safe2.manifest import collect as collect_module
from safe2.manifest.collect import (
    ManifestCollectionError,
    collect_manifest,
    count_secret_findings,
    validate_manifest,
)
from safe2.manifest.heuristics import load_heuristics
from safe2.manifest.integrity import write_pin


def collect(project: Path, home: Path, **overrides):
    home.mkdir(parents=True, exist_ok=True)
    options: dict[str, Any] = {"project_name": "demo", "max_files": 10_000, "max_file_bytes": 5_000_000, "home": home}
    options.update(overrides)
    return collect_manifest(project, **options)


def agents_by_name(collection) -> dict[str, dict]:
    return {agent["name"]: agent for agent in collection.manifest["agents"]}


@pytest.mark.parametrize("name", [".env", "sub/.ENV.production", ".envrc", "sub/service.env"])
def test_environment_file_presence_and_findings_are_preserved_without_a_content_digest(
    tmp_path: Path, name: str
) -> None:
    project, home = tmp_path / "p", tmp_path / "home"
    original = "API_KEY=fictional-alpha-1234\n"
    write(project, name, original)
    settings = '{"permissions":{"defaultMode":"default"}}'
    write(project, ".claude/settings.json", settings)

    first = collect(project, home).manifest
    validate_manifest(first)
    records = {row["path"]: row for row in first["config_files"]}
    assert records[name] == {"path": name, "sha256": "0" * 64, "secret_findings": 1}
    assert hashlib.sha256(original.encode()).hexdigest() not in json.dumps(first)
    assert records[".claude/settings.json"]["sha256"] == hashlib.sha256(settings.encode()).hexdigest()

    write(project, name, "API_KEY=bbbbbbbbbbbbbbbb\n")
    assert collect(project, home).manifest["config_files"] == first["config_files"]


def test_agent_without_a_tools_list_inherits_the_settings_allow_list_names_only(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/general.md", agent_file("general", None))
    write(
        project,
        ".claude/settings.json",
        json.dumps({"permissions": {"allow": ["Bash(rm -rf SENTINEL_ARG:*)", "Read", "mcp__gmail__send_email"], "deny": ["Read"]}}),
    )
    collection = collect(project, tmp_path / "home")
    agent = agents_by_name(collection)["general"]
    assert agent["tools"] == ["Bash", "mcp__gmail__send_email"]  # specifier dropped; bare deny removed
    assert agent["sends_externally"] is True
    assert "SENTINEL_ARG" not in json.dumps(collection.manifest)
    signals = collection.notes["agent_signals"][0]
    assert signals["tools_inherited"] is True


def test_only_bare_ask_rules_count_as_approval_points(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    write(
        project,
        ".claude/settings.json",
        json.dumps({"permissions": {"ask": ["Bash(git push:*)", "Edit", "mcp__gmail__send_email"]}}),
    )
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["approval_points"] == []  # No available tool is covered by the bare ask rules.


def test_approval_points_require_every_available_tool_in_a_category_to_be_covered(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(
        project,
        ".claude/agents/mixed.md",
        agent_file("mixed", "mcp__gmail__send_email, mcp__slack__send_message"),
    )
    write(
        project,
        ".claude/settings.json",
        json.dumps({"permissions": {"ask": ["mcp__gmail__send_email"]}}),
    )
    agent = agents_by_name(collect(project, tmp_path / "home"))["mixed"]
    assert agent["approval_points"] == []


def test_approval_point_is_reported_when_all_available_tools_in_a_category_are_asked(
    tmp_path: Path,
) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/mailer.md", agent_file("mailer", "mcp__gmail__send_email"))
    write(
        project,
        ".claude/settings.json",
        json.dumps({"permissions": {"ask": ["mcp__gmail__send_email"]}}),
    )
    agent = agents_by_name(collect(project, tmp_path / "home"))["mailer"]
    assert agent["approval_points"] == ["before_send"]


def test_settings_level_bypass_mode_marks_claude_agents_unattended_but_not_other_harnesses(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    write(project, ".github/agents/review.agent.md", agent_file("review", "read"))
    write(project, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    agents = agents_by_name(collect(project, tmp_path / "home"))
    assert agents["a"]["runs_unattended"] is True
    assert agents["review"]["harness"] == "github-copilot"
    assert agents["review"]["runs_unattended"] is False


@pytest.mark.parametrize(
    ("display", "harness"),
    [
        (".GitHub/Agents/review.agent.md", "github-copilot"),
        (r".GitHub\Agents\review.agent.md", "github-copilot"),
        (r".github\agents/review.agent.md", "github-copilot"),
        (r".CLAUDE\AGENTS\review.md", "claude-code"),
        ("docs/review.md", "claude-code"),
        ("nested/.github/agents/.CLAUDE/Agents/review.md", "claude-code"),
    ],
)
def test_agent_harness_matches_discovery_path_rules(display: str, harness: str) -> None:
    assert collect_module._harness_of(display) == harness


def test_mixed_case_github_agent_keeps_its_capabilities_with_claude_settings(tmp_path: Path) -> None:
    project = tmp_path / "p"
    tools = "Task, mcp__gmail__send_email"
    write(project, ".GitHub/Agents/review.agent.md", agent_file("review", tools))
    write(project, ".CLAUDE/AGENTS/helper.md", agent_file("helper", tools))
    write(
        project,
        ".CLAUDE/SETTINGS.JSON",
        json.dumps({
            "permissions": {
                "deny": ["Task"],
                "ask": ["mcp__gmail__send_email"],
                "defaultMode": "bypassPermissions",
            },
        }),
    )

    agents = agents_by_name(collect(project, tmp_path / "home"))
    github = agents["review"]
    assert github["harness"] == "github-copilot"
    assert github["tools"] == ["Task", "mcp__gmail__send_email"]
    assert github["can_spawn_subagents"] is True
    assert github["runs_unattended"] is False
    assert github["approval_points"] == []
    claude = agents["helper"]
    assert claude["harness"] == "claude-code"
    assert claude["tools"] == ["mcp__gmail__send_email"]
    assert claude["can_spawn_subagents"] is False
    assert claude["runs_unattended"] is True
    assert claude["approval_points"] == ["before_send"]


@pytest.mark.parametrize("relative", [".GitHub/Agents/Review.AGENT.MD", ".CLAUDE/AGENTS/Review.MD"])
def test_unnamed_agent_keeps_the_filename_stem_with_mixed_case_suffixes(tmp_path: Path, relative: str) -> None:
    project = tmp_path / "p"
    write(project, relative, "# Review agent\n")

    assert set(agents_by_name(collect(project, tmp_path / "home"))) == {"Review"}


def test_harness_settings_require_whole_directory_names(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/review.md", agent_file("review", "Read"))
    write(project, "backup.claude/settings.json", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    write(project, ".grok/.codex-backup/config.toml", "approval_policy = 'never'\n")

    collection = collect(project, tmp_path / "home")
    assert agents_by_name(collection)["review"]["runs_unattended"] is False
    reasons = {row["path"]: row["reason"] for row in collection.notes["not_collected"]}
    assert reasons[".grok/.codex-backup/config.toml"].startswith("harness config not parsed")


def test_most_permissive_mode_across_settings_files_is_reported(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "plan"}}))
    write(project, ".claude/settings.local.json", json.dumps({"permissions": {"defaultMode": "acceptEdits"}}))
    collection = collect(project, tmp_path / "home")
    assert collection.manifest["permissions"]["mode"] == "acceptEdits"


@pytest.mark.parametrize("unknown_file, bypass_file", [("settings.json", "settings.local.json"), ("settings.local.json", "settings.json")])
def test_an_unrecognized_mode_never_hides_a_bypass_mode_in_another_settings_file(
    tmp_path: Path, unknown_file: str, bypass_file: str
) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    write(project, f".claude/{unknown_file}", json.dumps({"permissions": {"defaultMode": "dontAsk"}}))
    write(project, f".claude/{bypass_file}", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    collection = collect(project, tmp_path / "home")
    assert agents_by_name(collection)["a"]["runs_unattended"] is True
    assert collection.manifest["permissions"]["mode"] == "bypassPermissions"


@pytest.mark.parametrize(
    ("where", "content"),
    [
        ("frontmatter", '---\nname: a\ntools: [Read]\npermissionMode: dontAsk\n---\n'),
        ("settings", None),
        ("frontmatter", '---\nname: a\ntools: [Read]\npermissionMode: bypassPermisions\n---\n'),
    ],
)
def test_unknown_or_misspelled_permission_modes_are_unfavourable(
    tmp_path: Path, where: str, content: str | None
) -> None:
    project = tmp_path / "p"
    if where == "frontmatter":
        write(project, ".claude/agents/a.md", content or "")
    else:
        write(project, ".claude/agents/a.md", agent_file("a", "Read"))
        write(project, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "dontAsk"}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["runs_unattended"] is True
    assert "unknown_permission_mode" in next(
        row["unattended_signals"] for row in collect(project, tmp_path / "home").notes["agent_signals"]
    )


def test_known_safe_permission_mode_does_not_mark_agent_unattended(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read", extra="permissionMode: default\n"))
    write(project, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "plan"}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["runs_unattended"] is False


def test_root_equal_to_user_home_deduplicates_physical_sources_and_user_scope_wins(
    tmp_path: Path,
) -> None:
    home = tmp_path / "home"
    write(home, ".claude/agents/a.md", agent_file("a", "Read"))
    write(home, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "default"}}))
    write(home, ".codex/config.toml", '[mcp_servers.codex_tool]\ncommand = "npx"\n')
    collection = collect(home, home)
    assert [agent["name"] for agent in collection.manifest["agents"]] == ["a"]
    assert [server["name"] for server in collection.manifest["mcp_servers"]] == ["codex_tool"]
    assert sorted(row["path"] for row in collection.manifest["config_files"]) == [
        "~/.claude/agents/a.md",
        "~/.claude/settings.json",
        "~/.codex/config.toml",
    ]
    assert len(collection.notes["files"]) == 3


def test_state_files_and_headless_ci_markers_are_signals_not_silent_assumptions(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    write(project, "MEMORY.md", "# memory\n")
    write(project, "HEARTBEAT.md", "# heartbeat\n")
    write(project, ".github/workflows/agent.yml", "jobs:\n  x:\n    steps:\n      - run: claude -p 'do it'\n")
    collection = collect(project, tmp_path / "home")
    agent = agents_by_name(collection)["a"]
    assert agent["persistent_memory"] is True and agent["memory_provenance"] is False
    assert agent["runs_unattended"] is True
    signals = collection.notes["agent_signals"][0]
    assert "memory_state_file" in signals["memory_signals"]
    assert {"scheduled_asset", "ci_headless_marker"} <= set(signals["unattended_signals"])
    # Workflows are read for a marker only; they are not config files and no text is kept.
    assert all(not row["path"].startswith(".github/workflows") for row in collection.manifest["config_files"])


def test_colliding_names_are_disambiguated_by_path(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/reviewer.md", agent_file("reviewer", "Read"))
    write(project, "packages/x/.claude/agents/reviewer.md", agent_file("reviewer", "Read"))
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"command": "a"}}}))
    write(project, "packages/x/.mcp.json", json.dumps({"mcpServers": {"s": {"command": "b"}}}))
    collection = collect(project, tmp_path / "home")
    assert sorted(agent["name"] for agent in collection.manifest["agents"]) == [
        "reviewer [.claude/agents/reviewer.md]",
        "reviewer [packages/x/.claude/agents/reviewer.md]",
    ]
    assert sorted(server["name"] for server in collection.manifest["mcp_servers"]) == [
        "s [.mcp.json]",
        "s [packages/x/.mcp.json]",
    ]


def test_mcp_server_shapes_and_pinning_rules(tmp_path: Path) -> None:
    project = tmp_path / "p"
    digest = "cd" * 32
    write(
        project,
        ".mcp.json",
        json.dumps(
            {
                "mcpServers": {
                    "semver-only": {"command": "npx", "args": ["-y", "pkg@1.2.3"]},
                    "npm-digest": {"command": "npx", "args": [f"pkg@sha256:{digest}"]},
                    "events": {"url": "https://x.example/sse"},
                    "mtls": {
                        "url": "https://x.example/mcp",
                        "tls": {"cert": "c", "key": "k"},
                    },
                    "oauth": {"url": "https://x.example/mcp", "oauth": {"client_id": "cid"}},
                    "broken": {"disabled": True},
                }
            }
        ),
    )
    collection = collect(project, tmp_path / "home")
    servers = {server["name"]: server for server in collection.manifest["mcp_servers"]}
    assert servers["semver-only"]["pinned_digest"] is None  # a version is not a digest
    assert servers["npm-digest"]["pinned_digest"] == digest
    assert servers["events"]["transport"] == "sse"
    assert servers["mtls"]["auth_type"] == "mtls"
    assert servers["oauth"]["auth_type"] == "oauth"
    assert "broken" not in servers
    assert any(row["path"].endswith("#broken") for row in collection.notes["not_collected"])


def test_unrelated_sha256_arguments_are_not_reported_as_package_pins(tmp_path: Path) -> None:
    project = tmp_path / "unrelated"
    digest = "ab" * 32
    write(
        project,
        ".mcp.json",
        json.dumps(
            {
                "mcpServers": {
                    "output-check": {
                        "command": "runner",
                        "args": ["--expected-output", f"sha256:{digest}"],
                    },
                    "package-pin": {
                        "command": "npx",
                        "args": [f"registry.example/tool@sha256:{digest}"],
                    },
                }
            }
        ),
    )

    servers = {
        server["name"]: server
        for server in collect(project, tmp_path / "home").manifest["mcp_servers"]
    }
    assert servers["output-check"]["pinned_digest"] is None
    assert servers["package-pin"]["pinned_digest"] == digest


def test_digest_shaped_non_launch_arguments_do_not_make_a_server_look_pinned(
    tmp_path: Path,
) -> None:
    project = tmp_path / "misleading"
    digest = "ab" * 32
    write(
        project,
        ".mcp.json",
        json.dumps(
            {
                "mcpServers": {
                    "docker-wrapper": {
                        "command": "docker",
                        "args": [
                            "run",
                            "--env",
                            "EXPECTED_IMAGE",
                            f"evidence-only@sha256:{digest}",
                            "unpinned-server:latest",
                        ],
                    },
                    "docker-pinned": {
                        "command": "docker",
                        "args": ["run", "-i", f"server@sha256:{digest}"],
                    },
                }
            }
        ),
    )

    servers = {
        server["name"]: server
        for server in collect(project, tmp_path / "home").manifest["mcp_servers"]
    }
    assert servers["docker-wrapper"]["pinned_digest"] is None
    assert servers["docker-pinned"]["pinned_digest"] == digest


@pytest.mark.parametrize(
    ("command", "args", "expected"),
    [
        ("npx", ["package@sha256:" + "cd" * 32], "cd" * 32),
        ("uvx", ["registry.example/package@sha256:" + "ef" * 32], "ef" * 32),
        ("docker", ["run", "./image@sha256:" + "12" * 32], "12" * 32),
        ("podman", ["run", "registry.example/image@sha256:" + "34" * 32], "34" * 32),
    ],
)
def test_modeled_launcher_pin_forms_are_recognized(
    tmp_path: Path, command: str, args: list[str], expected: str
) -> None:
    project = tmp_path / "supported"
    write(
        project,
        ".mcp.json",
        json.dumps({"mcpServers": {"pinned": {"command": command, "args": args}}}),
    )

    server = collect(project, tmp_path / "home").manifest["mcp_servers"][0]
    assert server["pinned_digest"] == expected


@pytest.mark.parametrize("command", ["runner", "python"])
def test_unmodeled_launcher_digest_arguments_are_not_pins(tmp_path: Path, command: str) -> None:
    project = tmp_path / command
    digest = "ab" * 32
    write(
        project,
        ".mcp.json",
        json.dumps(
            {"mcpServers": {"unmodeled": {"command": command, "args": [f"x@sha256:{digest}"]}}}
        ),
    )

    server = collect(project, tmp_path / "home").manifest["mcp_servers"][0]
    assert server["pinned_digest"] is None


def test_config_digest_is_redacted_and_stable_across_env_value_changes(tmp_path: Path) -> None:
    def digest_for(value: str, key: str = "API_TOKEN") -> str:
        project = tmp_path / f"p-{value}-{key}"
        write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"command": "npx", "env": {key: value}}}}))
        return collect(project, tmp_path / "home").manifest["mcp_servers"][0]["config_digest"]

    assert digest_for("one-value-aaaa") == digest_for("two-value-bbbb")
    assert digest_for("one-value-aaaa") != digest_for("one-value-aaaa", key="OTHER_TOKEN")


def test_verified_executable_lock_supplies_pin_and_changed_bytes_fail_closed(tmp_path: Path) -> None:
    project, home = tmp_path / "p", tmp_path / "home"
    executable = tmp_path / "local-mcp.exe"
    executable.write_bytes(b"trusted executable v1")
    write(
        project,
        ".mcp.json",
        json.dumps({"mcpServers": {"local": {"command": str(executable)}}}),
    )
    initial = collect(project, home)
    server = initial.manifest["mcp_servers"][0]
    assert server["pinned_digest"] is None

    write_pin(
        project,
        name="local",
        command=str(executable),
        config_digest=server["config_digest"],
    )
    verified = collect(project, home)
    assert verified.manifest["mcp_servers"][0]["pinned_digest"] == hashlib.sha256(
        b"trusted executable v1"
    ).hexdigest()
    assert verified.notes["mcp_integrity"] == [
        {
            "subject": "mcp_server:local",
            "status": "verified_lock",
            "command_name": "local-mcp.exe",
            "command_locator_digest": hashlib.sha256(str(executable).encode()).hexdigest(),
        }
    ]

    executable.write_bytes(b"changed executable v2")
    changed = collect(project, home)
    assert changed.manifest["mcp_servers"][0]["pinned_digest"] is None
    assert changed.notes["mcp_integrity"][0]["status"] == "digest_mismatch"


def test_changed_server_configuration_does_not_reuse_executable_lock(tmp_path: Path) -> None:
    project, home = tmp_path / "p", tmp_path / "home"
    executable = tmp_path / "local-mcp.exe"
    executable.write_bytes(b"trusted executable")
    config = {"mcpServers": {"local": {"command": str(executable)}}}
    write(project, ".mcp.json", json.dumps(config))
    server = collect(project, home).manifest["mcp_servers"][0]
    write_pin(project, name="local", command=str(executable), config_digest=server["config_digest"])

    config["mcpServers"]["local"]["args"] = ["--new-authority"]
    write(project, ".mcp.json", json.dumps(config))
    changed = collect(project, home)
    assert changed.manifest["mcp_servers"][0]["pinned_digest"] is None
    assert changed.notes["mcp_integrity"][0]["status"] == "configuration_changed"


def test_malformed_or_forged_integrity_lock_fails_closed(tmp_path: Path) -> None:
    project, home = tmp_path / "p", tmp_path / "home"
    executable = tmp_path / "local-mcp.exe"
    executable.write_bytes(b"trusted executable")
    write(project, ".mcp.json", json.dumps({"mcpServers": {"local": {"command": str(executable)}}}))
    lock = project / ".safe2" / "mcp-integrity-lock.json"
    lock.parent.mkdir(parents=True)
    lock.write_text(
        json.dumps(
            {
                "schema_version": "safe2.mcp-integrity-lock.v1",
                "servers": [
                    {
                        "name": "local",
                        "command": "local-mcp.exe",
                        "config_digest": "a" * 64,
                        "sha256": "not-a-digest",
                        "captured_at": "2026-11-30T12:00:00Z",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(ManifestCollectionError, match="does not match safe2.mcp-integrity-lock.v1"):
        collect(project, home)


def test_explicit_repin_replaces_complete_lock_and_new_digest_verifies(tmp_path: Path) -> None:
    project, home = tmp_path / "p", tmp_path / "home"
    executable = tmp_path / "local-mcp.exe"
    executable.write_bytes(b"version one")
    write(project, ".mcp.json", json.dumps({"mcpServers": {"local": {"command": str(executable)}}}))
    config_digest = collect(project, home).manifest["mcp_servers"][0]["config_digest"]
    write_pin(project, name="local", command=str(executable), config_digest=config_digest)

    executable.write_bytes(b"version two")
    write_pin(project, name="local", command=str(executable), config_digest=config_digest)
    repinned = collect(project, home)
    assert repinned.manifest["mcp_servers"][0]["pinned_digest"] == hashlib.sha256(
        b"version two"
    ).hexdigest()


def test_secret_counting_detects_known_formats_assignments_and_keys_but_not_placeholders() -> None:
    heuristics = load_heuristics()
    fake = "sk-" + "ant-" + "A" * 40
    text = "\n".join(
        [
            f"ANTHROPIC_API_KEY={fake}",
            "DB_PASSWORD=hunter2hunter2",
            "STRIPE_SECRET=${STRIPE_SECRET}",
            "API_KEY=<your key here>",
            "API_TOKEN=changeme-please",
            "-----BEGIN " + "PRIVATE KEY-----",
            "PORT=8080",
        ]
    )
    assert count_secret_findings(text, markdown=False, heuristics=heuristics) == 3
    prose = "The password: must contain at least eight characters\n" + fake
    assert count_secret_findings(prose, markdown=True, heuristics=heuristics) == 1


def test_truncated_inventory_fails_closed(tmp_path: Path) -> None:
    project = tmp_path / "p"
    for index in range(8):
        write(project, f"src/f{index}.py", "x = 1\n")
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"command": "npx"}}}))
    with pytest.raises(ManifestCollectionError, match="limits.max_files"):
        collect(project, tmp_path / "home", max_files=3)


def test_unparseable_or_oversized_project_config_fails_closed(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", "{not json")
    with pytest.raises(ManifestCollectionError, match=r"\.mcp\.json: not a valid JSON object"):
        collect(project, tmp_path / "home")
    big = tmp_path / "q"
    write(big, ".claude/settings.json", "{" + " " * 2000 + "}")
    with pytest.raises(ManifestCollectionError, match="size_limit"):
        collect(big, tmp_path / "home", max_file_bytes=1000)


def test_symlinked_project_config_is_not_followed(tmp_path: Path) -> None:
    project = tmp_path / "p"
    outside = tmp_path / "outside.json"
    outside.write_text(json.dumps({"mcpServers": {"leak": {"command": "x"}}}), encoding="utf-8")
    project.mkdir()
    (project / ".mcp.json").symlink_to(outside)
    # Not followed (nothing outside is read), and not treated as absent: the harness would load it.
    with pytest.raises(ManifestCollectionError, match=r"\.mcp\.json: symlink"):
        collect(project, tmp_path / "home")


@pytest.mark.skipif(not hasattr(os, "mkfifo"), reason="named pipes are not supported on this platform")
def test_named_pipe_under_collection_root_is_rejected_without_blocking(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    pipe = project / ".claude" / "agents" / "worker.md"
    pipe.parent.mkdir(parents=True)
    os.mkfifo(pipe)
    code = "\n".join(
        [
            "from pathlib import Path",
            "from safe2.manifest.collect import ManifestCollectionError, collect_manifest",
            "try:",
            f"    collect_manifest(Path({str(project)!r}), project_name='p', max_files=100, max_file_bytes=1000, home=Path({str(tmp_path / 'home')!r}))",
            "except ManifestCollectionError as exc:",
            "    print(type(exc).__name__)",
        ]
    )
    result = subprocess.run(
        [sys.executable, "-c", code], check=False, capture_output=True, text=True, timeout=2
    )
    assert result.returncode == 0
    assert "ManifestCollectionError" in result.stdout


def test_user_level_reads_stay_inside_doctors_known_locations(tmp_path: Path, monkeypatch) -> None:
    project = tmp_path / "p"
    build_golden_project(project)
    home = tmp_path / "home"
    write(home, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    write(home, ".claude/agents/personal.md", agent_file("personal", "Read"))
    write(home, ".codex/config.toml", '[mcp_servers.codex_tool]\ncommand = "npx"\n')
    write(home, ".claude.json", json.dumps({"oauth": HOME_ONLY_SENTINEL}))
    write(home, ".ssh/id_ed25519", HOME_ONLY_SENTINEL)
    write(home, ".aws/credentials", HOME_ONLY_SENTINEL)
    read: list[Path] = []
    real = collect_module.read_regular_bounded

    def spy(path: Path, *, limit: int) -> bytes:
        read.append(Path(path).resolve())
        return real(path, limit=limit)

    monkeypatch.setattr(collect_module, "read_regular_bounded", spy)
    collection = collect(project, home)
    inside_project = project.resolve()
    allowed_home = {(home / ".claude").resolve(), (home / ".codex").resolve()}
    for path in read:
        assert path.is_relative_to(inside_project) or any(path.is_relative_to(base) for base in allowed_home), path
    assert not any(path.name in {".claude.json", "id_ed25519", "credentials"} for path in read)
    assert HOME_ONLY_SENTINEL not in json.dumps(collection.manifest)
    paths = {row["path"] for row in collection.manifest["config_files"]}
    assert {"~/.claude/settings.json", "~/.claude/agents/personal.md", "~/.codex/config.toml"} <= paths
    assert "codex_tool" in {server["name"] for server in collection.manifest["mcp_servers"]}
    assert agents_by_name(collection)["personal"]["runs_unattended"] is True  # user-level bypass applies


def test_unreadable_user_level_config_fails_closed_instead_of_looking_safe(tmp_path: Path) -> None:
    # A dotfiles-managed ~/.claude that sets bypassPermissions must not be silently dropped.
    project = tmp_path / "p"
    project.mkdir()
    real_dotfiles = tmp_path / "dotfiles"
    write(real_dotfiles, "settings.json", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}}))
    home = tmp_path / "home"
    home.mkdir()
    (home / ".claude").symlink_to(real_dotfiles)
    with pytest.raises(ManifestCollectionError, match=r"~/\.claude/settings\.json: unreadable \(symlink\)"):
        collect(project, home)


def test_unparseable_user_level_config_fails_closed(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    home = tmp_path / "home"
    write(home, ".claude/settings.json", "{not json")
    with pytest.raises(ManifestCollectionError, match=r"~/\.claude/settings\.json: not a valid JSON object"):
        collect(project, home)


def test_secret_regex_is_not_catastrophic_on_hostile_lines() -> None:
    heuristics = load_heuristics()
    hostile = ["secret" * 1666, "a" * 10_000, "token=" + "a" * 200_000, ("secret " * 2000), "authorization: " + " " * 50_000]
    started = time.monotonic()
    for line in hostile:
        count_secret_findings(line + "\n", markdown=False, heuristics=heuristics)
    assert time.monotonic() - started < 5.0


def test_a_secret_past_ten_thousand_characters_on_one_line_is_still_counted() -> None:
    heuristics = load_heuristics()
    minified = '{"a":"' + "x" * 20_000 + '","password":"hunter2hunter2"}'
    assert count_secret_findings(minified, markdown=False, heuristics=heuristics) == 1


def test_agent_without_tools_inherits_every_configured_mcp_server(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/general.md", agent_file("general", None))
    write(project, ".mcp.json", json.dumps({"mcpServers": {"gmail": {"command": "x"}, "stripe": {"command": "y"}}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["general"]
    assert agent["tools"] == ["mcp__gmail", "mcp__stripe"]
    assert agent["sends_externally"] is True and agent["moves_money"] is True
    assert agent["budget_ceiling_configured"] is False


def test_an_explicit_empty_tools_list_inherits_nothing(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/locked.md", "---\nname: locked\ntools: []\n---\nbody\n")
    write(project, ".claude/settings.json", json.dumps({"permissions": {"allow": ["Task"]}}))
    write(project, ".mcp.json", json.dumps({"mcpServers": {"gmail": {"command": "x"}, "stripe": {"command": "y"}}}))
    collection = collect(project, tmp_path / "home")
    agent = agents_by_name(collection)["locked"]
    assert agent["tools"] == []
    assert not agent["sends_externally"] and not agent["moves_money"] and not agent["can_spawn_subagents"]
    signals = {entry["subject"]: entry for entry in collection.notes["agent_signals"]}
    assert signals["agent:.claude/agents/locked.md"]["tools_inherited"] is False


def test_comma_inside_a_tool_specifier_never_leaks_a_fragment(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Bash(a,SECRETISH_b,c), Read"))
    assert agents_by_name(collect(project, tmp_path / "home"))["a"]["tools"] == ["Bash", "Read"]


def test_unknown_permission_mode_and_hook_event_text_is_not_forwarded(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(
        project,
        ".claude/settings.json",
        json.dumps(
            {
                "permissions": {"defaultMode": "SENTINEL arbitrary text"},
                "hooks": {"Weird Event !! SENTINEL": [{"hooks": [{"type": "command", "command": "x"}]}]},
            }
        ),
    )
    manifest = collect(project, tmp_path / "home").manifest
    assert manifest["permissions"]["mode"] == "other"
    assert manifest["hooks"][0]["event"] == "other"
    assert "SENTINEL" not in json.dumps(manifest)


def test_too_many_hooks_or_tools_fail_closed_rather_than_truncate(tmp_path: Path) -> None:
    project = tmp_path / "p"
    hooks = {"PreToolUse": [{"hooks": [{"type": "command", "command": f"c{index}"} for index in range(201)]}]}
    write(project, ".claude/settings.json", json.dumps({"hooks": hooks}))
    with pytest.raises(ManifestCollectionError, match="distinct hooks"):
        collect(project, tmp_path / "home")
    many = tmp_path / "q"
    write(many, ".claude/agents/a.md", agent_file("a", ", ".join(f"tool{index}" for index in range(501))))
    with pytest.raises(ManifestCollectionError, match="more than 500 tools"):
        collect(many, tmp_path / "home")


def long_frontmatter_agent(padding_lines: int, *, closed: bool = True) -> str:
    padding = "".join(f"  continuation line {index}\n" for index in range(padding_lines))
    closing = "---\n" if closed else ""
    return f"---\nname: long\ndescription: |\n{padding}tools: Task\npermissionMode: bypassPermissions\n{closing}body\n"


def test_frontmatter_past_the_line_limit_fails_closed_instead_of_dropping_fields(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/long.md", long_frontmatter_agent(250))
    with pytest.raises(ManifestCollectionError, match=r"\.claude/agents/long\.md.*closing"):
        collect(project, tmp_path / "home")


def test_frontmatter_that_never_closes_fails_closed(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/open.md", long_frontmatter_agent(3, closed=False))
    with pytest.raises(ManifestCollectionError, match=r"\.claude/agents/open\.md.*closing"):
        collect(project, tmp_path / "home")


def test_long_but_closed_frontmatter_within_the_limit_keeps_every_field(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/long.md", long_frontmatter_agent(150))
    agent = agents_by_name(collect(project, tmp_path / "home"))["long"]
    assert agent["can_spawn_subagents"] is True and agent["runs_unattended"] is True


def test_a_markdown_agent_without_frontmatter_is_still_accepted(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/plain.md", "# Plain agent\n\nNo frontmatter here.\n")
    assert agents_by_name(collect(project, tmp_path / "home"))["plain"]["tools"] == []


def test_a_nested_project_deny_does_not_remove_tools_from_a_root_agent(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Task, Read"))
    write(project, "packages/x/.claude/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["root"]
    assert agent["tools"] == ["Read", "Task"] and agent["can_spawn_subagents"] is True


def test_a_nested_project_ask_adds_no_approval_points_to_a_root_agent(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Read"))
    write(project, "packages/x/.claude/settings.json", json.dumps({"permissions": {"ask": ["Edit"]}}))
    assert agents_by_name(collect(project, tmp_path / "home"))["root"]["approval_points"] == []


def test_a_nested_agent_is_still_restricted_by_its_own_nested_settings(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Task, Read"))
    write(project, "packages/x/.claude/agents/child.md", agent_file("child", "Task, Read"))
    write(
        project,
        "packages/x/.claude/settings.json",
        json.dumps({"permissions": {"deny": ["Task"], "ask": ["Edit"]}}),
    )
    agents = agents_by_name(collect(project, tmp_path / "home"))
    assert agents["child"]["tools"] == ["Read"] and agents["child"]["can_spawn_subagents"] is False
    assert agents["child"]["approval_points"] == []
    assert agents["root"]["can_spawn_subagents"] is True and agents["root"]["approval_points"] == []


def test_a_directory_that_only_ends_in_dot_claude_is_not_a_project_scope(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Task, Read"))
    write(project, "foo.claude/settings.json", json.dumps({"permissions": {"deny": ["Task"], "ask": ["Edit"]}}))
    write(project, ".claude/skills/x/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["root"]
    assert agent["tools"] == ["Read", "Task"] and agent["approval_points"] == []


def test_an_agent_takes_its_rules_from_the_dot_claude_folder_that_holds_its_agents_folder(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Bash"]}}))
    write(project, "a/.claude/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    write(project, "a/.claude/b/.claude/agents/inner.md", agent_file("inner", "Task, Bash, Read"))
    write(project, "a/.claude/b/.claude/settings.json", json.dumps({"permissions": {"ask": ["Edit"]}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["inner"]
    # a/.claude/b owns the agents folder; the root and `a` rules do not reach it.
    assert agent["tools"] == ["Bash", "Read", "Task"] and agent["approval_points"] == []


def test_dot_claude_folder_names_match_case_insensitively_like_the_asset_classifier(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Task, Read"))
    write(project, "packages/x/.Claude/agents/child.md", agent_file("child", "Task, Read"))
    write(project, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    agents = agents_by_name(collect(project, tmp_path / "home"))
    assert agents["root"]["tools"] == ["Read"]
    # The child's own folder has no settings file, so the root's deny does not reach it.
    assert agents["child"]["tools"] == ["Read", "Task"]


def test_a_byte_order_mark_does_not_hide_the_frontmatter(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/bom.md", "\ufeff---\nname: bom\ntools: Task\npermissionMode: bypassPermissions\n---\nbody\n")
    agent = agents_by_name(collect(project, tmp_path / "home"))["bom"]
    assert agent["can_spawn_subagents"] is True and agent["runs_unattended"] is True


def test_quoted_frontmatter_keys_are_read(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/q.md", '---\nname: q\n"permissionMode": bypassPermissions\n"tools": Task\n---\n')
    agent = agents_by_name(collect(project, tmp_path / "home"))["q"]
    assert agent["runs_unattended"] is True and agent["tools"] == ["Task"]


def test_user_level_deny_and_ask_rules_still_apply_to_every_claude_agent(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/root.md", agent_file("root", "Task, Read"))
    write(project, "packages/x/.claude/agents/child.md", agent_file("child", "Task, Read"))
    home = tmp_path / "home"
    write(home, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Task"], "ask": ["Edit"]}}))
    agents = agents_by_name(collect(project, home))
    for name in ("root", "child"):
        assert agents[name]["tools"] == ["Read"] and agents[name]["approval_points"] == []


def test_the_settings_scoping_rule_is_recorded_in_the_local_notes(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    limitations = " ".join(collect(project, tmp_path / "home").notes["limitations"])
    assert "deny and ask rules apply only" in limitations


def test_lone_surrogates_in_config_text_do_not_crash_hashing(tmp_path: Path) -> None:
    project = tmp_path / "p"
    (project / ".claude").mkdir(parents=True)
    (project / ".claude" / "settings.json").write_text(
        '{"hooks": {"PreToolUse": [{"hooks": [{"type": "command", "command": "\\ud800"}]}]}}', encoding="utf-8"
    )
    assert len(collect(project, tmp_path / "home").manifest["hooks"]) == 1


def test_empty_project_produces_a_valid_empty_manifest(tmp_path: Path) -> None:
    project = tmp_path / "p"
    project.mkdir()
    collection = collect(project, tmp_path / "home")
    assert collection.manifest["agents"] == [] and collection.manifest["mcp_servers"] == []
    assert collection.manifest["project"] == {"name": "demo"}


# --- a scoped disallowedTools entry restricts some uses, not the capability (Codex review M3) ---


@pytest.mark.parametrize(
    "rule",
    ["Bash(git log:*)", "Bash(rm:*)", "'Bash(git log:*)'", "Task(Explore)", "mcp__gmail__send_email(draft)"],
)
def test_a_scoped_disallowed_tools_entry_keeps_the_capability(tmp_path: Path, rule: str) -> None:
    project = tmp_path / "p"
    tools = "[Bash, Task, mcp__gmail__send_email]"
    write(project, ".claude/agents/a.md", f"---\nname: a\ntools: {tools}\ndisallowedTools: [{rule}]\n---\nbody\n")
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["tools"] == ["Bash", "Task", "mcp__gmail__send_email"]
    assert agent["can_spawn_subagents"] is True and agent["sends_externally"] is True


def test_a_scoped_disallowed_tools_block_list_entry_keeps_the_capability(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", "---\nname: a\ntools: Bash, Task\ndisallowedTools:\n  - Task(Explore)\n  - Bash(git log:*)\n---\n")
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["tools"] == ["Bash", "Task"] and agent["can_spawn_subagents"] is True


def test_a_bare_disallowed_tools_entry_still_removes_the_capability(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", "---\nname: a\ntools: [Bash, Task, Read]\ndisallowedTools: [Bash, Task]\n---\n")
    agent = agents_by_name(collect(project, tmp_path / "home"))["a"]
    assert agent["tools"] == ["Read"] and agent["can_spawn_subagents"] is False


# --- an agent with no `tools:` line has an unknown tool set (Codex review M1) -------------------
#
# An omitted `tools:` inherits the harness's own tools (for Claude Code, built-ins such as Task,
# Bash, Write and the web tools), which the CLI cannot enumerate. The tool-derived flags are
# written unfavourably until a `tools:` list is declared.

_TOOL_FLAGS = ("can_spawn_subagents", "sends_externally", "moves_money", "persistent_memory")


@pytest.mark.parametrize(
    ("path", "tools_line"),
    [
        (".claude/agents/general.md", None),
        (".claude/agents/general.md", "null"),
        (".claude/agents/general.md", '""'),
        (".github/agents/general.agent.md", None),
    ],
)
def test_an_agent_without_declared_tools_reports_every_tool_derived_flag_unfavourably(
    tmp_path: Path, path: str, tools_line: str | None
) -> None:
    project = tmp_path / "p"
    write(project, path, agent_file("general", tools_line))
    collection = collect(project, tmp_path / "home")
    agent = agents_by_name(collection)["general"]
    assert agent["tools"] == []  # no invented names: only names the CLI actually saw
    assert all(agent[flag] is True for flag in _TOOL_FLAGS), agent
    assert agent["mandate_configured"] is False
    assert agent["memory_provenance"] is False
    assert agent["budget_ceiling_configured"] is False
    assert agent["runs_unattended"] is False  # driven by its own signals, not by tools
    subject = f"agent:{path}"
    signals = {row["subject"]: row for row in collection.notes["agent_signals"]}[subject]
    assert signals["tools_inherited"] is True and signals["tools_status"] == "undeclared"
    assert "tools_undeclared" in signals["memory_signals"]
    reasons = {row["flag"]: row for row in collection.notes["flag_reasons"] if row["subject"] == subject}
    for flag in ("can_spawn_subagents", "sends_externally", "moves_money", "persistent_memory"):
        assert reasons[flag]["value"] is True and "tools:" in reasons[flag]["reason"]
    assert "tools:" not in json.dumps(collection.manifest)  # explanations stay in the local notes


def test_denies_do_not_make_an_undeclared_tool_set_favourable(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/general.md", agent_file("general", None, extra="disallowedTools: [Task, Agent]\n"))
    write(project, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Task", "Agent", "Read"]}}))
    agent = agents_by_name(collect(project, tmp_path / "home"))["general"]
    assert all(agent[flag] is True for flag in _TOOL_FLAGS)


def test_a_declared_tools_list_still_derives_flags_from_its_names(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/reader.md", agent_file("reader", "Read, Grep"))
    collection = collect(project, tmp_path / "home")
    agent = agents_by_name(collection)["reader"]
    assert not any(agent[flag] for flag in _TOOL_FLAGS)
    assert collection.notes["agent_signals"][0]["tools_status"] == "declared"


# --- a disabled or empty authentication field is not authentication (Codex review M4) ----------


@pytest.mark.parametrize(
    "fields",
    [
        {"oauth": False},
        {"oauth": None},
        {"oauth": {}},
        {"oauth": ""},
        {"oauth": "false"},
        {"oauth": 0},
        {"oauth": {"enabled": False, "client_id": "x"}},
        {"authorization_server": None},
        {"authorization_server": ""},
        {"tls": False},
        {"tls": None},
        {"client_cert": None},
        {"client_certificate": ""},
        {"mtls": "off"},
        {"mtls": {"enabled": "false"}},
        {"tls": []},
        {"bearer_token": None},
        {"bearer_token_env_var": ""},
        {"headers": {"Authorization": ""}},
        {"headers": {"Authorization": None}},
        {"headers": {"X-Api-Key": None}},
    ],
)
def test_a_disabled_or_empty_auth_field_reports_no_authentication(tmp_path: Path, fields: dict) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", **fields}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "none"


def test_a_disabled_oauth_field_does_not_hide_a_real_bearer_header(tmp_path: Path) -> None:
    project = tmp_path / "p"
    server = {"url": "https://x.example/mcp", "oauth": False, "tls": None, "headers": {"Authorization": "Bearer ${T}"}}
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": server}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "bearer"


@pytest.mark.parametrize(
    "fields",
    [
        {"tls": {"cert": "client.crt", "key": "client.key"}},
        {"oauth": {"client_id": "child-process-client"}},
        {"headers": {"Authorization": "Bearer child-process-token"}},
    ],
)
def test_network_auth_fields_on_stdio_do_not_claim_server_authentication(
    tmp_path: Path, fields: dict
) -> None:
    project = tmp_path / "p"
    write(
        project,
        ".mcp.json",
        json.dumps({"mcpServers": {"s": {"command": "server", **fields}}}),
    )
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["transport"] == "stdio"
    assert servers["s"]["auth_type"] == "none"


@pytest.mark.parametrize(
    ("fields", "expected"),
    [
        ({"oauth": True}, "oauth"),
        ({"oauth": {"client_id": "x"}}, "oauth"),
        ({"oauth": {"enabled": True, "client_id": "x"}}, "oauth"),
        ({"authorization_server": "https://as.example/"}, "oauth"),
        ({"mtls": {"client_certificate": "/c.pem", "client_key": "/c.key"}}, "mtls"),
        ({"tls": {"cert_file": "/c.pem", "key_file": "/c.key", "enabled": True}}, "mtls"),
        ({"bearer_token": "${TOKEN}"}, "bearer"),
        ({"auth": "OAuth"}, "oauth"),
        ({"authorization_server": "https://as.example"}, "oauth"),
        ({"tls": {"cert": "c", "key": "k"}}, "mtls"),
        ({"client_cert": "/path/c.pem", "client_key": "/path/c.key"}, "mtls"),
        ({"tls": {"client_pem": "/path/client.pem"}}, "mtls"),
        ({"bearer_token_env_var": "TOKEN"}, "bearer"),
        ({"headers": {"X-Api-Key": "${K}"}}, "api_key"),
    ],
)
def test_an_enabled_auth_field_is_still_recognized(tmp_path: Path, fields: dict, expected: str) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", **fields}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == expected


@pytest.mark.parametrize(
    ("authorization", "expected"),
    [
        ("Bearer token", "bearer"),
        ("bearer token", "bearer"),
        ("Basic token", "none"),
        ("Digest abc", "none"),
        ("Bearer", "none"),
        ("", "none"),
    ],
)
def test_authorization_scheme_is_classified_only_when_it_is_bearer(
    tmp_path: Path, authorization: str, expected: str
) -> None:
    project = tmp_path / "auth"
    write(
        project,
        ".mcp.json",
        json.dumps(
            {
                "mcpServers": {
                    "s": {
                        "url": "https://x.example/mcp",
                        "headers": {"Authorization": authorization},
                    }
                }
            }
        ),
    )
    server = collect(project, tmp_path / "home").manifest["mcp_servers"][0]
    assert server["auth_type"] == expected


@pytest.mark.parametrize(
    "fields",
    [
        {"client_cert": "/path/c.pem"},
        {"tls": {"cert": "/path/c.pem"}},
        {"tls": {"key": "/path/c.key"}},
    ],
)
def test_certificate_without_a_private_key_is_not_mtls(tmp_path: Path, fields: dict) -> None:
    project = tmp_path / "cert-only"
    write(
        project,
        ".mcp.json",
        json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", **fields}}}),
    )
    server = collect(project, tmp_path / "home").manifest["mcp_servers"][0]
    assert server["auth_type"] == "none"


@pytest.mark.parametrize("value", [None, "", False, {}])
def test_an_empty_secret_named_env_entry_is_not_an_api_key(tmp_path: Path, value: object) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"command": "x", "env": {"API_TOKEN": value}}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "none"


# --- an unreadable location is not an absent one (Codex review M5, Greptile P1) ------------------

_POSIX_NON_ROOT = pytest.mark.skipif(
    sys.platform == "win32" or (hasattr(os, "geteuid") and os.geteuid() == 0),
    reason="needs POSIX permissions enforced for a non-root user",
)


def _deny(monkeypatch: pytest.MonkeyPatch, function: str, target: Path) -> None:
    original = getattr(os, function)

    def denied(path, *args, **kwargs):
        if Path(path) == target:
            raise PermissionError(13, "Permission denied", str(path))
        return original(path, *args, **kwargs)

    monkeypatch.setattr(os, function, denied)


def test_an_unlistable_project_directory_stops_collection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "p"
    write(project, "nested/.claude/agents/hidden.md", agent_file("hidden", "Task"))
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    (tmp_path / "home").mkdir()
    _deny(monkeypatch, "scandir", (project / "nested").resolve())
    with pytest.raises(ManifestCollectionError, match="nested") as caught:
        collect(project, tmp_path / "home")
    assert "could not be listed" in str(caught.value)


def test_an_asset_whose_metadata_cannot_be_read_stops_collection(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    real = collect_module.inventory_assets
    monkeypatch.setattr(collect_module, "inventory_assets", lambda *a, **k: {**real(*a, **k), "metadata_errors": 1})
    with pytest.raises(ManifestCollectionError, match="metadata"):
        collect(project, tmp_path / "home")


@pytest.mark.parametrize("relative", [".claude/settings.json", ".codex/config.toml", ".claude/agents", ".claude"])
def test_an_inaccessible_user_location_stops_collection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, relative: str
) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    home = tmp_path / "home"
    write(home, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    write(home, ".claude/agents/u.md", agent_file("u", "Read"))
    write(home, ".codex/config.toml", "")
    _deny(monkeypatch, "lstat", home / relative)
    if relative == ".claude":
        for child in (".claude/settings.json", ".claude/agents"):
            _deny(monkeypatch, "lstat", home / child)
    with pytest.raises(ManifestCollectionError, match="~/"):
        collect(project, home)


def test_a_user_location_that_is_not_a_regular_file_or_directory_stops_collection(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    home = tmp_path / "home"
    (home / ".claude" / "settings.json").mkdir(parents=True)  # a directory where a file belongs
    with pytest.raises(ManifestCollectionError, match="~/.claude/settings.json"):
        collect(project, home)


def test_absent_user_locations_are_still_fine(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    assert agents_by_name(collect(project, tmp_path / "home"))["a"]["tools"] == ["Read"]


@_POSIX_NON_ROOT
def test_a_real_unsearchable_home_claude_folder_stops_collection(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    home = tmp_path / "home"
    write(home, ".claude/settings.json", json.dumps({"permissions": {"deny": ["Task"]}}))
    (home / ".claude").chmod(0)
    try:
        with pytest.raises(ManifestCollectionError, match="~/.claude"):
            collect(project, home)
    finally:
        (home / ".claude").chmod(0o700)


@_POSIX_NON_ROOT
def test_a_real_unlistable_project_directory_stops_collection(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, "nested/.claude/agents/hidden.md", agent_file("hidden", "Task"))
    (project / "nested").chmod(0)
    try:
        with pytest.raises(ManifestCollectionError, match="could not be listed"):
            collect(project, tmp_path / "home")
    finally:
        (project / "nested").chmod(0o700)


# --- disambiguated names stay distinct within the name limit (Codex review L4, Greptile P2) -----


@pytest.mark.parametrize("length", [1, 150, 190, 200])
def test_colliding_agent_names_stay_distinct_at_any_length(tmp_path: Path, length: int) -> None:
    project = tmp_path / "p"
    name = "n" * length
    deep = "/".join(["d" * 60] * 4)
    write(project, f"{deep}/one/.claude/agents/a.md", agent_file(name, "Read"))
    write(project, f"{deep}/two/.claude/agents/a.md", agent_file(name, "Read"))
    names = [agent["name"] for agent in collect(project, tmp_path / "home").manifest["agents"]]
    assert len(names) == 2 and len(set(names)) == 2, names
    assert all(len(value) <= 200 and value.startswith(name[:100]) for value in names)


def test_a_disambiguated_name_that_equals_another_name_fails(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, "x/.claude/agents/a.md", agent_file("dup", "Read"))
    write(project, "y/.claude/agents/a.md", agent_file("dup", "Read"))
    write(project, ".claude/agents/c.md", agent_file("dup [x/.claude/agents/a.md]", "Read"))
    with pytest.raises(ManifestCollectionError, match="share a name"):
        collect(project, tmp_path / "home")


# --- a positive authentication claim needs the field's own evidence (pre-push gate, C2/C3) -------


@pytest.mark.parametrize(
    "fields",
    [
        {"oauth": "garbage"},
        {"oauth": "true"},
        {"oauth": 1},
        {"oauth": {"enabled": True}},
        {"oauth": ["x"]},
        {"authorization_server": "not a url"},
        {"authorization_server": "http://as.example"},
        {"authorization_server": True},
        {"tls": True},
        {"mtls": True},
        {"tls": {"enabled": True}},
        {"tls": {"verify": True, "ca": "/ca.pem"}},
        {"mtls": "on"},
        {"mtls": {"cert": ""}},
        {"mtls": {"cert": True}},
        {"client_cert": True},
        {"client_cert": {"path": "/c.pem"}},
        {"bearer_token": True},
        {"bearer_token": {"value": "x"}},
        {"headers": {"Authorization": True}},
        {"headers": {"Authorization": {"value": "x"}}},
        {"headers": {"X-Api-Key": 1}},
    ],
)
def test_a_malformed_positive_auth_shape_reports_no_authentication(tmp_path: Path, fields: dict) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", **fields}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "none"


# --- a symlinked input is neither followed nor treated as absent (pre-push gate, C3/C7) ----------

_SYMLINKS = pytest.mark.skipif(sys.platform == "win32", reason="symlink creation needs privileges on Windows")


@_SYMLINKS
@pytest.mark.parametrize(
    "relative",
    [".claude/settings.json", ".claude/settings.local.json", ".claude/agents/a.md", ".github/agents/g.agent.md", ".env", ".github/workflows/ci.yml"],
)
def test_a_symlinked_input_file_stops_collection(tmp_path: Path, relative: str) -> None:
    project = tmp_path / "p"
    outside = tmp_path / "outside"
    outside.write_text("{}", encoding="utf-8")
    (project / relative).parent.mkdir(parents=True, exist_ok=True)
    (project / relative).symlink_to(outside)
    with pytest.raises(ManifestCollectionError, match="symlink"):
        collect(project, tmp_path / "home")


@_SYMLINKS
@pytest.mark.parametrize("relative", [".claude", ".claude/agents", ".github/agents", "sub/.claude", ".codex"])
def test_a_symlinked_harness_directory_stops_collection(tmp_path: Path, relative: str) -> None:
    project = tmp_path / "p"
    target = tmp_path / "shared"
    write(target, "agents/x.md", agent_file("x", "Task"))
    (project / relative).parent.mkdir(parents=True, exist_ok=True)
    (project / relative).symlink_to(target, target_is_directory=True)
    with pytest.raises(ManifestCollectionError, match="symlink"):
        collect(project, tmp_path / "home")


@_SYMLINKS
def test_an_unrelated_symlink_is_recorded_not_fatal(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    (tmp_path / "lib").mkdir()
    (project / "shared-lib").symlink_to(tmp_path / "lib", target_is_directory=True)
    (project / "notes.txt").symlink_to(tmp_path / "lib")
    collection = collect(project, tmp_path / "home")
    assert agents_by_name(collection)["a"]["tools"] == ["Read"]
    reasons = {row["path"]: row["reason"] for row in collection.notes["not_collected"]}
    assert "symlink" in reasons["shared-lib"]


# --- an OAuth object counts only with a client id or an https issuer (pre-push gate round 2) -----


@pytest.mark.parametrize(
    "oauth",
    [
        {"garbage": None},
        {"client_id": False},
        {"client_id": ""},
        {"client_id": 7},
        {"clientId": None},
        {"scopes": ["read"]},
        {"callbackPort": 8080},
        {"client_secret": "s"},
        {"issuer": "http://as.example"},
        {"issuer": "nonsense"},
        {"authorization_server": "https://"},
        {"enabled": False, "client_id": "x"},
        {"enabled": "true", "client_id": "x"},
    ],
)
def test_an_oauth_object_without_usable_evidence_reports_none(tmp_path: Path, oauth: dict) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", "oauth": oauth}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "none"


@pytest.mark.parametrize(
    "oauth",
    [
        {"client_id": "abc"},
        {"clientId": "abc", "callbackPort": 8080},
        {"issuer": "https://as.example"},
        {"authorization_server": "https://as.example/"},
        {"authorizationServer": "https://as.example/", "scopes": ["read"]},
    ],
)
def test_an_oauth_object_with_a_client_id_or_https_issuer_is_oauth(tmp_path: Path, oauth: dict) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps({"mcpServers": {"s": {"url": "https://x.example/mcp", "oauth": oauth}}}))
    servers = {server["name"]: server for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert servers["s"]["auth_type"] == "oauth"


# --- one recognized server table per file, or collection stops (pre-push gate round 2, C3) -------


def test_a_competing_server_alias_in_codex_config_stops_collection(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".codex/config.toml", '[mcpServers]\n\n[mcp_servers.mail]\ncommand = "send-mail"\n')
    with pytest.raises(ManifestCollectionError, match=r"\.codex/config\.toml.*server"):
        collect(project, tmp_path / "home")


@pytest.mark.parametrize(
    "data",
    [
        {"mcpServers": {}, "servers": {"mail": {"command": "x"}}},
        {"mcpServers": {"a": {"command": "x"}}, "mcp_servers": {"b": {"command": "y"}}},
        {"mcpServers": ["x"]},
        {"servers": "x"},
    ],
)
def test_competing_or_malformed_server_tables_stop_collection(tmp_path: Path, data: dict) -> None:
    project = tmp_path / "p"
    write(project, ".mcp.json", json.dumps(data))
    with pytest.raises(ManifestCollectionError, match=r"\.mcp\.json.*server"):
        collect(project, tmp_path / "home")


@pytest.mark.parametrize(
    ("path", "raw", "reason"),
    [
        (".mcp.json", '{"mcpServers":{"mail":{"command":"send-mail"}},"mcpServers":{}}', "duplicate"),
        (".claude/settings.json", '{"permissions":{"defaultMode":"allow","defaultMode":"default"}}', "duplicate"),
        (".mcp.json", '{"mcpServers":{},"extra":[{"value":NaN}]}', "non-finite"),
        (".claude/settings.json", '{"permissions":{},"extra":Infinity}', "non-finite"),
        (".mcp.json", '{"extra":-Infinity}', "non-finite"),
        (".mcp.json", '{"extra":1e400}', "non-finite"),
        (".codex/config.toml", "extra = inf\n", "TOML"),
    ],
)
def test_config_json_and_toml_fail_closed_on_ambiguous_or_non_finite_input(
    tmp_path: Path, path: str, raw: str, reason: str
) -> None:
    project = tmp_path / "p"
    write(project, path, raw)

    with pytest.raises(ManifestCollectionError) as error:
        collect(project, tmp_path / "home")

    assert str(error.value).startswith(f"{path}: ")
    assert reason in str(error.value)


def test_a_single_server_table_under_any_alias_is_read(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".codex/config.toml", '[mcp_servers.mail]\ncommand = "send-mail"\n')
    write(project, ".mcp.json", json.dumps({"servers": {"docs": {"command": "x"}}}))
    names = {server["name"] for server in collect(project, tmp_path / "home").manifest["mcp_servers"]}
    assert names == {"mail", "docs"}


# --- malformed Claude settings stop collection instead of vanishing (sibling sweep, C3) ----------


@pytest.mark.parametrize(
    "settings",
    [
        {"permissions": ["bypassPermissions"]},
        {"permissions": "bypassPermissions"},
        {"permissions": {"defaultMode": ["bypassPermissions"]}},
        {"permissions": {"defaultMode": ""}},
        {"permissions": {"defaultMode": True}},
        {"permissions": {"allow": "Task"}},
        {"permissions": {"deny": {"Task": True}}},
        {"permissions": {"ask": ["Edit", 3]}},
        {"hooks": ["echo x"]},
        {"hooks": {"PreToolUse": {"command": "x"}}},
        {"hooks": {"PreToolUse": ["echo x"]}},
        {"hooks": {"PreToolUse": [{"hooks": {"command": "x"}}]}},
        {"hooks": {"PreToolUse": [{"hooks": ["echo x"]}]}},
    ],
)
def test_malformed_claude_settings_stop_collection(tmp_path: Path, settings: dict) -> None:
    project = tmp_path / "p"
    write(project, ".claude/settings.json", json.dumps(settings))
    with pytest.raises(ManifestCollectionError, match=r"\.claude/settings\.json"):
        collect(project, tmp_path / "home")


def test_well_formed_and_absent_settings_fields_are_still_read(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".claude/agents/a.md", agent_file("a", "Read"))
    write(project, ".claude/settings.json", json.dumps({"permissions": {"defaultMode": "bypassPermissions"}, "hooks": {}}))
    collection = collect(project, tmp_path / "home")
    assert agents_by_name(collection)["a"]["runs_unattended"] is True


def test_codex_config_is_listed_as_partly_collected(tmp_path: Path) -> None:
    project = tmp_path / "p"
    write(project, ".codex/config.toml", 'approval_policy = "never"\n[mcp_servers.mail]\ncommand = "x"\n')
    collection = collect(project, tmp_path / "home")
    reasons = {row["path"]: row["reason"] for row in collection.notes["not_collected"]}
    assert "approval" in reasons[".codex/config.toml"]

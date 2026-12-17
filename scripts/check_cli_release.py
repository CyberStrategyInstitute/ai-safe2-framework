"""Select and verify an AI SAFE2 CLI package release."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import time
import tomllib
from pathlib import Path, PurePosixPath
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RECORDS = "safe2/releases/"
PACKAGE = "ai-safe2"
VERSION = re.compile(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
SHA = re.compile(r"[0-9a-f]{40}")
INDEXES = {"pypi": "https://pypi.org", "testpypi": "https://test.pypi.org"}


def git(root: Path, *args: str) -> str:
    return subprocess.check_output(["git", *args], cwd=root, encoding="utf-8")


def version_tuple(version: str) -> tuple[int, ...]:
    if not VERSION.fullmatch(version):
        raise ValueError(f"Expected a stable three-part CLI version: {version!r}")
    return tuple(map(int, version.split(".")))


def unique_fields(pairs: list[tuple[str, object]]) -> dict[str, object]:
    fields: dict[str, object] = {}
    for key, value in pairs:
        if key in fields:
            raise ValueError(f"Duplicate release record field: {key}")
        fields[key] = value
    return fields


def select_release(root: Path, before: str, after: str) -> str | None:
    if not all(SHA.fullmatch(commit) for commit in (before, after)):
        raise ValueError("Expected two full Git commit IDs")
    if git(root, "rev-parse", "HEAD").strip() != after:
        raise ValueError("Checkout must match the commit being validated")
    git(root, "merge-base", "--is-ancestor", before, after)
    changes = git(root, "diff", "--name-status", "-z", "--no-renames", before, after, "--", RECORDS)
    parts = changes.rstrip("\0").split("\0") if changes else []
    records = [(status, path) for status, path in zip(parts[::2], parts[1::2]) if path.endswith(".json")]
    if not records:
        return None
    if len(records) != 1 or records[0][0] != "A":
        raise ValueError("A release must add exactly one new record. Existing records are immutable.")

    path = PurePosixPath(records[0][1])
    version = path.stem
    version_tuple(version)
    if path.as_posix() != f"{RECORDS}{version}.json":
        raise ValueError("Release record must be directly under safe2/releases")
    record = root / path
    notes = root / f"safe2/RELEASE-NOTES-v{version}.md"
    if any(file.is_symlink() or not file.is_file() for file in (record, notes)):
        raise ValueError("The release record and notes must be regular files")
    data = json.loads(record.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if data != {"schema_version": "safe2-cli-release/v1", "version": version}:
        raise ValueError("Release record must declare the expected schema and filename version")
    project = tomllib.loads((root / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    if project["name"] != PACKAGE or project["version"] != version:
        raise ValueError("Release record must match the CLI distribution name and version")
    if not notes.read_text(encoding="utf-8").strip():
        raise ValueError("The versioned release notes are empty")
    return version


def index_metadata(index: str, version: str | None = None) -> dict:
    version_path = f"{version}/" if version else ""
    request = Request(
        f"{INDEXES[index]}/pypi/{PACKAGE}/{version_path}json",
        headers={"Cache-Control": "no-cache"},
    )
    with urlopen(request, timeout=20) as response:  # noqa: S310 - fixed index URLs
        return json.load(response)


def check_new_version(index: str, version: str) -> None:
    desired = version_tuple(version)
    try:
        releases = index_metadata(index)["releases"]
    except HTTPError as error:
        if index == "testpypi" and error.code == 404:
            return
        raise
    if version in releases:
        raise ValueError(f"{index} already has AI SAFE2 CLI {version}")
    if index == "pypi" and any(
        version_tuple(previous) >= desired for previous in releases if VERSION.fullmatch(previous)
    ):
        raise ValueError(f"AI SAFE2 CLI {version} must advance the published stable version")


def verify_files(index: str, version: str, dist: Path, timeout: float = 900) -> None:
    version_tuple(version)
    paths = [path for path in dist.iterdir() if path.is_file()]
    if len(paths) != 2 or {path.suffix for path in paths} != {".whl", ".gz"}:
        raise ValueError("Expected one verified wheel and one source distribution")
    expected = {file.name: hashlib.sha256(file.read_bytes()).hexdigest() for file in paths}
    deadline = time.monotonic() + timeout
    while True:
        try:
            files = index_metadata(index, version)["urls"]
        except HTTPError as error:
            if error.code != 404:
                raise
            files = []
        actual = {file["filename"]: file["digests"]["sha256"] for file in files if not file["yanked"]}
        if any(expected.get(name) != digest for name, digest in actual.items()):
            raise ValueError(f"{index} reports unexpected files or digests for {version}")
        if actual == expected:
            return
        if time.monotonic() >= deadline:
            raise ValueError(f"{index} did not serve both verified files for {version} before timeout")
        time.sleep(10)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    select = commands.add_parser("select")
    select.add_argument("--before", required=True)
    select.add_argument("--after", required=True)
    for command in ("check-index", "verify-files"):
        index = commands.add_parser(command)
        index.add_argument("--index", choices=INDEXES, required=True)
        index.add_argument("--version", required=True)
        if command == "verify-files":
            index.add_argument("--dist", type=Path, required=True)
    args = parser.parse_args()
    try:
        if args.command == "select":
            version = select_release(Path.cwd(), args.before, args.after)
            if version is not None:
                print(version)
        elif args.command == "check-index":
            check_new_version(args.index, args.version)
        else:
            verify_files(args.index, args.version, args.dist)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"CLI release check failed: {error}\n")


if __name__ == "__main__":
    main()

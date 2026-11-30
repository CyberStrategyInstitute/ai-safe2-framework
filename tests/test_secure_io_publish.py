"""Secure I/O ancestry, atomic publication, and cleanup behavior."""

from __future__ import annotations

import errno
import os
from pathlib import Path

import pytest

from safe2 import secure_io
from safe2.secure_io import (
    PublishedCleanupError,
    read_regular_bounded,
    reject_symlink_ancestry,
    write_new_atomic,
)

_DIRECTORY_GUARD_MESSAGE = "path must use directories and exclude symbolic-link components"


@pytest.mark.parametrize(
    ("error_number", "diagnostic"),
    [
        (errno.EACCES, "EACCES"),
        (errno.EMFILE, "EMFILE"),
        (errno.ENOENT, "ENOENT"),
        (errno.ELOOP, _DIRECTORY_GUARD_MESSAGE),
        (errno.ENOTDIR, _DIRECTORY_GUARD_MESSAGE),
    ],
)
def test_directory_open_failure_reports_its_reason(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error_number: int, diagnostic: str
) -> None:
    parent = tmp_path.resolve() / "missing-parent"
    failure = OSError(error_number, os.strerror(error_number))
    real_open = os.open
    real_windows_open = secure_io._open_windows_path

    def fail_open(path, flags, mode=0o777, *, dir_fd=None):
        if path == parent.name:
            raise failure
        return real_open(path, flags, mode, dir_fd=dir_fd)

    def fail_windows_open(path: Path, *, directory: bool) -> int:
        if path == parent:
            raise failure
        return real_windows_open(path, directory=directory)

    monkeypatch.setattr(os, "open", fail_open)
    monkeypatch.setattr(secure_io, "_open_windows_path", fail_windows_open)

    with pytest.raises(ValueError, match=diagnostic) as caught:
        read_regular_bounded(parent / "input", limit=20)

    assert str(parent) in str(caught.value)
    assert "not inspectable" not in str(caught.value)
    assert caught.value.__cause__ is failure
    assert not parent.exists()


def test_directory_creation_failure_reports_its_reason(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    parent = tmp_path.resolve() / "missing-parent"
    failure = OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

    def fail_mkdir(path, mode=0o777, *, dir_fd=None):
        assert Path(path).name == parent.name
        raise failure

    monkeypatch.setattr(os, "mkdir", fail_mkdir)

    with pytest.raises(ValueError, match="ENOSPC") as caught:
        write_new_atomic(parent / "out.json", b"payload")

    assert "not inspectable" not in str(caught.value)
    assert caught.value.__cause__ is failure
    assert not parent.exists()


def test_missing_ancestors_are_created_for_publication(tmp_path: Path) -> None:
    target = tmp_path.resolve() / "missing-parent" / "missing-child" / "out.json"

    write_new_atomic(target, b"payload")

    assert target.read_bytes() == b"payload"


@pytest.mark.parametrize(
    ("error_number", "diagnostic"),
    [
        (errno.EACCES, "EACCES"),
        (errno.EIO, "EIO"),
        (errno.ELOOP, _DIRECTORY_GUARD_MESSAGE),
        (errno.ENOTDIR, _DIRECTORY_GUARD_MESSAGE),
    ],
)
def test_ancestry_preflight_reports_lstat_failure(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, error_number: int, diagnostic: str
) -> None:
    failure = OSError(error_number, os.strerror(error_number))
    real_lstat = Path.lstat

    def fail_lstat(path: Path) -> os.stat_result:
        if path == tmp_path:
            raise failure
        return real_lstat(path)

    monkeypatch.setattr(Path, "lstat", fail_lstat)

    with pytest.raises(ValueError, match=diagnostic) as caught:
        reject_symlink_ancestry(tmp_path / "missing-leaf")

    assert str(tmp_path) in str(caught.value)
    assert "not inspectable" not in str(caught.value)
    assert caught.value.__cause__ is failure


def test_ancestry_preflight_allows_a_missing_component(tmp_path: Path) -> None:
    reject_symlink_ancestry(tmp_path.resolve() / "missing-parent" / "missing-leaf")


def test_a_failed_staging_cleanup_after_publication_is_reported_as_published(tmp_path: Path, monkeypatch) -> None:
    real = os.unlink

    def unlink(path, *, dir_fd=None) -> None:
        if Path(path).name.endswith(".tmp"):
            raise PermissionError("locked")
        real(path, dir_fd=dir_fd)

    monkeypatch.setattr(os, "unlink", unlink)
    target = tmp_path / "out.json"
    with pytest.raises(PublishedCleanupError) as caught:
        write_new_atomic(target, b"payload")
    assert isinstance(caught.value, OSError)
    assert caught.value.path == target and caught.value.temporary.name.endswith(".tmp")
    assert target.read_bytes() == b"payload"


def test_an_existing_target_is_not_reported_as_published(tmp_path: Path) -> None:
    target = tmp_path / "out.json"
    target.write_bytes(b"old")
    with pytest.raises(FileExistsError):
        write_new_atomic(target, b"new")
    assert target.read_bytes() == b"old"
    assert [p.name for p in tmp_path.iterdir()] == ["out.json"]


def test_read_stays_in_the_opened_directory_when_an_intermediate_is_replaced(
    tmp_path: Path, monkeypatch
) -> None:
    root = tmp_path.resolve()
    intermediate, parked, other = (root / name for name in ("intermediate", "parked", "other"))
    (intermediate / "leaf").mkdir(parents=True)
    (other / "leaf").mkdir(parents=True)
    target = intermediate / "leaf" / "input"
    target.write_bytes(b"original")
    (other / "leaf" / "input").write_bytes(b"replacement")
    real_open = os.open

    def open_after_move(path, flags, mode=0o600, *, dir_fd=None):
        if Path(path).name == target.name:
            intermediate.rename(parked)
            intermediate.symlink_to(other, target_is_directory=True)
        return real_open(path, flags, mode, dir_fd=dir_fd)

    if os.name == "nt":
        real_windows_open = secure_io._open_windows_path

        def open_with_locked_ancestors(path: Path, *, directory: bool) -> int:
            if path == target:
                with pytest.raises(PermissionError):
                    intermediate.rename(parked)
            return real_windows_open(path, directory=directory)

        monkeypatch.setattr(secure_io, "_open_windows_path", open_with_locked_ancestors)
    else:
        monkeypatch.setattr(os, "open", open_after_move)
    assert read_regular_bounded(target, limit=20) == b"original"


def test_publish_and_cleanup_stay_in_the_opened_directory_when_an_intermediate_is_replaced(
    tmp_path: Path,
) -> None:
    root = tmp_path.resolve()
    intermediate, parked, other = (root / name for name in ("intermediate", "parked", "other"))
    (intermediate / "leaf").mkdir(parents=True)
    (other / "leaf").mkdir(parents=True)
    target = intermediate / "leaf" / "out.json"

    def move_before_publish(_: os.stat_result) -> None:
        if os.name == "nt":
            with pytest.raises(PermissionError):
                intermediate.rename(parked)
            return
        intermediate.rename(parked)
        intermediate.symlink_to(other, target_is_directory=True)

    write_new_atomic(target, b"payload", before_publish=move_before_publish)
    assert not list((other / "leaf").iterdir())
    destination = (intermediate if os.name == "nt" else parked) / "leaf"
    assert sorted(item.name for item in destination.iterdir()) == ["out.json"]
    assert (destination / "out.json").read_bytes() == b"payload"


def test_a_staging_name_collision_leaves_the_preexisting_file_in_place(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "out.json"
    collision = tmp_path / f".out.json.{'c' * 32}.tmp"
    collision.write_bytes(b"preexisting")
    monkeypatch.setattr(secure_io.secrets, "token_hex", lambda _: "c" * 32)
    with pytest.raises(FileExistsError):
        write_new_atomic(target, b"payload")
    assert collision.read_bytes() == b"preexisting"
    assert not target.exists()


def test_platform_without_dir_fd_uses_a_safe_fallback(tmp_path: Path, monkeypatch) -> None:
    target = tmp_path / "new" / "out.json"
    monkeypatch.setattr(secure_io, "_DIR_FD_IO", False)
    if os.name == "nt":
        real_link = os.link

        def windows_link_without_unsupported_keywords(source, destination, **kwargs) -> None:
            assert kwargs == {}
            real_link(source, destination)

        monkeypatch.setattr(os, "link", windows_link_without_unsupported_keywords)
        write_new_atomic(target, b"payload")
        assert read_regular_bounded(target, limit=7) == b"payload"
    else:
        with pytest.raises(ValueError, match="secure file operations are unavailable"):
            write_new_atomic(target, b"payload")
        with pytest.raises(ValueError, match="secure file operations are unavailable"):
            read_regular_bounded(target, limit=7)
        assert not target.parent.exists()

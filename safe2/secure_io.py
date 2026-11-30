"""Small fail-closed filesystem primitives shared by security-sensitive CLI paths."""

from __future__ import annotations

import errno
import os
import secrets
import stat
import sys
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from functools import partial
from pathlib import Path

_NOFOLLOW = getattr(os, "O_NOFOLLOW", 0)
_NONBLOCK = getattr(os, "O_NONBLOCK", 0)
_DIRECTORY_FLAGS = getattr(os, "O_PATH", os.O_RDONLY) | getattr(os, "O_DIRECTORY", 0) | _NOFOLLOW
_DIR_FD_IO = (
    hasattr(os, "O_DIRECTORY")
    and bool(_NOFOLLOW and _NONBLOCK)
    and {os.open, os.stat, os.mkdir, os.link, os.unlink} <= os.supports_dir_fd
    and {os.stat, os.link} <= os.supports_follow_symlinks
)


if sys.platform == "win32":
    import ctypes
    import msvcrt
    from ctypes import wintypes

    _kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _create_file = _kernel32.CreateFileW
    _create_file.argtypes = [
        wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
        wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
    ]
    _create_file.restype = wintypes.HANDLE
    _get_file_info = _kernel32.GetFileInformationByHandleEx
    _get_file_info.argtypes = [wintypes.HANDLE, ctypes.c_int, wintypes.LPVOID, wintypes.DWORD]
    _get_file_info.restype = wintypes.BOOL
    _close_handle = _kernel32.CloseHandle
    _close_handle.argtypes = [wintypes.HANDLE]
    _close_handle.restype = wintypes.BOOL

    _FILE_LIST_DIRECTORY = 0x0001
    _FILE_READ_ATTRIBUTES = 0x0080
    _GENERIC_READ = 0x80000000
    _FILE_SHARE_READ = 0x0001
    _FILE_SHARE_WRITE = 0x0002
    _OPEN_EXISTING = 3
    _FILE_FLAG_BACKUP_SEMANTICS = 0x02000000
    _FILE_FLAG_OPEN_REPARSE_POINT = 0x00200000
    _FILE_ATTRIBUTE_TAG_INFO = 9
    _INVALID_HANDLE_VALUE = ctypes.c_void_p(-1).value

    def _open_windows_path(path: Path, *, directory: bool) -> int:
        # Walk paths with one handle per component. Child publication needs write sharing
        # on Windows, while withholding delete sharing keeps each ancestor from being
        # renamed or replaced during the operation. Opening the reparse point itself lets
        # us validate the opened object instead of a later path lookup.
        access = (_FILE_LIST_DIRECTORY | _FILE_READ_ATTRIBUTES) if directory else _GENERIC_READ
        handle = _create_file(
            str(path), access, _FILE_SHARE_READ | _FILE_SHARE_WRITE, None, _OPEN_EXISTING,
            _FILE_FLAG_BACKUP_SEMANTICS | _FILE_FLAG_OPEN_REPARSE_POINT, None,
        )
        if handle == _INVALID_HANDLE_VALUE:
            raise ctypes.WinError(ctypes.get_last_error())
        try:
            info = (wintypes.DWORD * 2)()  # FILE_ATTRIBUTE_TAG_INFO
            if not _get_file_info(handle, _FILE_ATTRIBUTE_TAG_INFO, ctypes.byref(info), ctypes.sizeof(info)):
                raise ctypes.WinError(ctypes.get_last_error())
            if info[0] & stat.FILE_ATTRIBUTE_REPARSE_POINT:
                raise ValueError(f"symbolic-link and reparse-point path components are not allowed: {path}")
            if bool(info[0] & stat.FILE_ATTRIBUTE_DIRECTORY) != directory:
                raise ValueError(f"path component has the wrong file type: {path}")
            return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY)
        except BaseException:
            _close_handle(handle)
            raise

else:
    def _open_windows_path(path: Path, *, directory: bool) -> int:
        raise ValueError("secure file operations are unavailable without directory-relative I/O on this platform")


def _ancestry_error(path: Path, exc: OSError) -> ValueError:
    if exc.errno in {errno.ELOOP, errno.ENOTDIR}:
        return ValueError(f"path must use directories and exclude symbolic-link components: {path}")
    reason = errno.errorcode.get(exc.errno or 0, exc.strerror or "unknown OS error")
    return ValueError(f"could not access path ancestry: {path} ({reason})")


def reject_symlink_ancestry(path: Path, *, include_leaf: bool = True) -> None:
    """Preflight checks existing components. Secure I/O pins ancestors during the operation."""
    absolute = path.absolute()
    parts = absolute.parents if not include_leaf else (absolute, *absolute.parents)
    for candidate in parts:
        try:
            info = candidate.lstat()
        except FileNotFoundError:
            continue
        except OSError as exc:
            raise _ancestry_error(candidate, exc) from exc
        if stat.S_ISLNK(info.st_mode):
            raise ValueError(f"symbolic-link path components are not allowed: {candidate}")


@contextmanager
def _pinned_directory(path: Path, *, create: bool = False) -> Iterator[tuple[Path, int | None]]:
    """Walk one component at a time and keep every ancestor open through the operation."""
    root, *parts = path.absolute().parts
    anchor = Path(root)
    with ExitStack() as held:
        root_fd = _pin_directory(held, anchor, None, create=False)
        ancestors = [(anchor, root_fd if _DIR_FD_IO else None)]
        for part in parts:
            if part == "..":
                # Use the already opened parent even if the current directory was moved.
                if len(ancestors) > 1:
                    ancestors.pop()
                continue
            parent, parent_fd = ancestors[-1]
            candidate = parent / part
            fd = _pin_directory(held, candidate, parent_fd, create=create)
            ancestors.append((candidate, fd if _DIR_FD_IO else None))
        yield ancestors[-1]


def _pin_directory(held: ExitStack, path: Path, parent_fd: int | None, *, create: bool) -> int:
    name = path.name if parent_fd is not None else path
    open_directory = (
        partial(os.open, name, _DIRECTORY_FLAGS, dir_fd=parent_fd)
        if _DIR_FD_IO else partial(_open_windows_path, path, directory=True)
    )
    try:
        try:
            descriptor = open_directory()
        except FileNotFoundError:
            if not create:
                raise
            try:
                os.mkdir(name, dir_fd=parent_fd)
            except FileExistsError:
                pass  # A concurrent creator still has to pass the no-follow open.
            descriptor = open_directory()
    except OSError as exc:
        raise _ancestry_error(path, exc) from exc
    held.callback(os.close, descriptor)
    return descriptor


def read_regular_bounded(path: Path, *, limit: int) -> bytes:
    """Read at most limit bytes from a regular file reached without following symlinks."""
    with _pinned_directory(path.parent) as (parent, dir_fd):
        try:
            if dir_fd is None:
                descriptor = _open_windows_path(parent / path.name, directory=False)
            else:
                # Reject special files before opening. O_NONBLOCK and fstat cover replacement
                # of the leaf between this check and the open.
                leaf = os.stat(path.name, dir_fd=dir_fd, follow_symlinks=False)
                if not stat.S_ISREG(leaf.st_mode):
                    raise ValueError(f"input is not a regular file: {path}")
                flags = os.O_RDONLY | _NOFOLLOW | _NONBLOCK
                descriptor = os.open(path.name, flags, dir_fd=dir_fd)
        except OSError as exc:
            raise ValueError(f"input is not a readable regular file: {path}") from exc
        return _read_bounded(descriptor, path, limit)


def _read_bounded(descriptor: int, path: Path, limit: int) -> bytes:
    try:
        info = os.fstat(descriptor)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError(f"input is not a regular file: {path}")
        if info.st_size > limit:
            raise ValueError(f"input exceeds {limit} bytes")
        with os.fdopen(descriptor, "rb", closefd=False) as handle:
            body = handle.read(limit + 1)
        if len(body) > limit:
            raise ValueError(f"input exceeds {limit} bytes")
        return body
    finally:
        os.close(descriptor)


class PublishedCleanupError(OSError):
    """The file was published at `path`, but its staging hard link could not be removed.

    Callers must treat the output as written: the content is in place and complete. Only the
    leftover `temporary` name remains to be cleaned up.
    """

    def __init__(self, path: Path, temporary: Path, cause: OSError) -> None:
        super().__init__(f"{path} was written, but the staging file {temporary} could not be removed: {cause}")
        self.path = path
        self.temporary = temporary


def write_new_atomic(
    path: Path,
    body: bytes,
    *,
    mode: int = 0o600,
    before_publish: Callable[[os.stat_result], None] | None = None,
) -> None:
    """Durably stage bytes and publish them at a new path without overwriting.

    Raises PublishedCleanupError (an OSError) when publication succeeded and only removing the
    staging link failed, so a caller can tell that apart from a write that never happened.
    A rollback owner can record the staged file's identity before the link is attempted.
    """
    temporary = path.with_name(f".{path.name}.{secrets.token_hex(16)}.tmp")
    with _pinned_directory(path.parent, create=True) as (parent, dir_fd):
        staged = temporary.name if dir_fd is not None else parent / temporary.name
        destination = path.name if dir_fd is not None else parent / path.name
        flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_BINARY", 0)
        descriptor = os.open(staged, flags, mode, dir_fd=dir_fd)
        published = False
        try:
            try:
                with os.fdopen(descriptor, "wb", closefd=False) as handle:
                    handle.write(body)
                    handle.flush()
                    os.fsync(handle.fileno())
                if before_publish is not None:
                    before_publish(os.fstat(descriptor))
            finally:
                os.close(descriptor)
            try:
                if dir_fd is None:
                    # Windows has no directory-relative link operation. Python 3.14 also
                    # rejects the otherwise redundant follow_symlinks=True keyword here.
                    os.link(staged, destination)
                else:
                    os.link(
                        staged,
                        destination,
                        src_dir_fd=dir_fd,
                        dst_dir_fd=dir_fd,
                        follow_symlinks=False,
                    )
            except FileExistsError as exc:
                raise FileExistsError(f"output already exists: {path}") from exc
            published = True
        finally:
            try:
                os.unlink(staged, dir_fd=dir_fd)
            except FileNotFoundError:
                pass
            except OSError as exc:
                if published:
                    raise PublishedCleanupError(path, temporary, exc) from exc
                raise

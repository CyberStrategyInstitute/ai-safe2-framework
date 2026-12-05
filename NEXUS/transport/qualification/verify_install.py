"""Qualify a local NEXUS wheel and native transport from an isolated install."""

from __future__ import annotations

import argparse
import hashlib
import importlib.metadata
import importlib.util
import json
import os
import platform
import ssl
import sys
import tempfile
from pathlib import Path
from zipfile import BadZipFile, ZipFile

PROFILE = "nexus-a2a-pq/1"
RECORD_FORMAT = "nexus-pq-install-qualification/1"
NEXUS_ROOT = Path(__file__).resolve().parents[2]
PQ_TESTS = ("test_pq_channel.py", "test_pq_channel_loopback.py", "test_pq_evidence.py")
NATIVE_RUNTIME_TEST = "test_pq_channel_loopback.py::test_native_transport_with_installed_runtime"


class QualificationError(ValueError):
    """A prerequisite or integrity check prevented qualification."""


class Results:
    def __init__(self) -> None:
        self.selected = 0
        self.passed = 0
        self.skipped = 0

    def pytest_collection_finish(self, session) -> None:
        self.selected = len(session.items)

    def pytest_collectreport(self, report) -> None:
        self.skipped += int(report.skipped)

    def pytest_runtest_logreport(self, report) -> None:
        if report.skipped or hasattr(report, "wasxfail"):
            self.skipped += 1
        elif report.when == "call" and report.passed:
            self.passed += 1


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_wheel_install(wheel: Path) -> str:
    distribution = importlib.metadata.distribution("nexus-a2a-sdk")
    package = Path(distribution.locate_file("nexus_sdk")).resolve()
    spec = importlib.util.find_spec("nexus_sdk")
    if spec is None or spec.origin is None or Path(spec.origin).resolve() != package / "__init__.py":
        raise QualificationError("the installed wheel must own the SDK import")
    if package.is_relative_to(NEXUS_ROOT):
        raise QualificationError("install the wheel outside the source checkout")

    with ZipFile(wheel) as archive:
        entries = [
            entry for entry in archive.infolist()
            if entry.filename.startswith("nexus_sdk/") and not entry.is_dir()
        ]
        expected = {
            entry.filename.removeprefix("nexus_sdk/"): entry for entry in entries
        }
        installed = {
            path.relative_to(package).as_posix(): path
            for path in package.rglob("*")
            if path.is_file() and "__pycache__" not in path.parts
        }
        if (
            len(entries) != len(expected)
            or "__init__.py" not in expected
            or expected.keys() != installed.keys()
        ):
            raise QualificationError("installed SDK files differ from the supplied wheel")
        for name, entry in expected.items():
            path = installed[name]
            if not path.resolve().is_relative_to(package) or path.read_bytes() != archive.read(entry):
                raise QualificationError("installed SDK bytes differ from the supplied wheel")
    return distribution.version


def qualify(args: argparse.Namespace, record: dict) -> None:
    if not sys.flags.isolated:
        raise QualificationError("run the installed Python interpreter with -I")
    # This standalone command can run outside an SDK install.
    if sys.version_info < (3, 10):  # noqa: UP036
        raise QualificationError("use a Python version supported by the SDK")
    if args.mode == "independent-wire" and (
        sys.version_info < (3, 15) or not hasattr(ssl.SSLContext, "set_groups")
    ):
        raise QualificationError("independent wire testing requires Python 3.15 TLS group controls")

    wheel, transport, openssl = (
        value.resolve(strict=True) for value in (args.wheel, args.transport, args.openssl)
    )
    if wheel.suffix != ".whl" or not all(path.is_file() for path in (wheel, transport, openssl)):
        raise QualificationError("provide a local wheel, native transport, and OpenSSL executable")
    record.update(
        sdk_version=verify_wheel_install(wheel),
        wheel_sha256=sha256(wheel),
        transport_sha256=sha256(transport),
        openssl_sha256=sha256(openssl),
        python=platform.python_version(),
        python_tls=ssl.OPENSSL_VERSION,
        operating_system=platform.system(),
    )

    import pytest

    if args.mode == "independent-wire":
        from cryptography.hazmat.backends.openssl.backend import backend

        record["cryptography_version"] = importlib.metadata.version("cryptography")
        record["cryptography_backend"] = backend.openssl_version_text()

    # The native receiver launches handler children with this interpreter.
    os.environ.pop("PYTHONPATH", None)
    os.environ.pop("PYTEST_ADDOPTS", None)
    os.environ.pop("PYTEST_PLUGINS", None)
    os.environ["PYTEST_DISABLE_PLUGIN_AUTOLOAD"] = "1"
    os.environ["NEXUS_PQ_TEST_TRANSPORT"] = str(transport)
    os.environ["NEXUS_PQ_TEST_OPENSSL"] = str(openssl)
    results = Results()
    with tempfile.TemporaryDirectory(prefix="nexus-pq-install-") as directory:
        names = PQ_TESTS if args.mode == "independent-wire" else (NATIVE_RUNTIME_TEST,)
        paths = [str(NEXUS_ROOT / "sdk/python/tests" / name) for name in names]
        code = pytest.main(
            [
                *paths, "--import-mode=importlib", "-p", "no:cacheprovider",
                "--basetemp", str(Path(directory) / "tests"), "-q",
                "-k", "not test_measure_protected_transport",
            ],
            plugins=[results],
        )
    record["tests"] = {
        "selected": results.selected, "passed": results.passed, "skipped": results.skipped,
        "exit_code": int(code),
    }
    if code or not results.selected or results.passed != results.selected or results.skipped:
        raise QualificationError("the required installed-SDK tests did not all pass")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--wheel", type=Path, required=True)
    parser.add_argument("--transport", type=Path, required=True)
    parser.add_argument("--openssl", type=Path, required=True)
    parser.add_argument(
        "--mode",
        choices=("independent-wire", "native-runtime"),
        default="independent-wire",
        help="run the independent peer suite or the native SDK runtime compatibility check",
    )
    args = parser.parse_args()
    record = {
        "format": RECORD_FORMAT, "profile": PROFILE, "scope": args.mode, "status": "hold",
    }
    try:
        qualify(args, record)
    except QualificationError as error:
        record["reason"] = str(error)
    except (OSError, ValueError, ImportError, BadZipFile) as error:
        record["reason"] = f"qualification prerequisite unavailable: {type(error).__name__}"
    else:
        record["status"] = "passed"
    print("NEXUS_PQ_INSTALL_QUALIFICATION", json.dumps(record, sort_keys=True))
    return 0 if record["status"] == "passed" else 1


if __name__ == "__main__":
    raise SystemExit(main())

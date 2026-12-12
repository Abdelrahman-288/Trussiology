"""Verification manual, code-signing hook and support page: the parts that make a release
trustworthy and supportable. No certificate is used and nothing is signed."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from tests.core import test_benchmarks

ROOT = Path(__file__).resolve().parents[1]
SIGN = ROOT / "scripts" / "sign.ps1"


def test_every_benchmark_is_marked_for_the_manual() -> None:
    """The manual is written from the `verify` marks: each benchmark needs a title and source."""
    checked = 0
    for name, fn in vars(test_benchmarks).items():
        if not name.startswith("test_"):
            continue
        marks = [m for m in getattr(fn, "pytestmark", []) if m.name == "verify"]
        assert marks, f"{name} has no verify mark"
        assert marks[0].kwargs["title"] and marks[0].kwargs["source"], name
        checked += 1
    assert checked >= 15


needs_powershell = pytest.mark.skipif(shutil.which("powershell") is None,
                                      reason="needs Windows PowerShell")


def _sign(file: Path, env: dict[str, str]) -> subprocess.CompletedProcess[str]:
    base = {k: v for k, v in os.environ.items() if not k.startswith("TRUSSIOLOGY_SIGN")}
    return subprocess.run(["powershell", "-NoProfile", "-File", str(SIGN), "-File", str(file)],
                          env={**base, **env}, capture_output=True, text=True, check=False)


@needs_powershell
def test_signing_does_nothing_without_a_certificate(tmp_path: Path) -> None:
    exe = tmp_path / "Trussiology.exe"
    exe.write_bytes(b"not really an exe")
    done = _sign(exe, {})
    assert done.returncode == 0, done.stderr
    assert "Not signed" in done.stdout
    assert exe.read_bytes() == b"not really an exe"  # untouched


@needs_powershell
def test_signing_stops_with_an_error_when_signtool_is_missing(tmp_path: Path) -> None:
    exe = tmp_path / "Trussiology-setup.exe"
    exe.write_bytes(b"x")
    done = _sign(exe, {"TRUSSIOLOGY_SIGN_THUMBPRINT": "0" * 40,
                       "TRUSSIOLOGY_SIGNTOOL": str(tmp_path / "no-such-signtool.exe")})
    assert done.returncode != 0


@needs_powershell
def test_signing_a_missing_file_is_an_error(tmp_path: Path) -> None:
    done = _sign(tmp_path / "missing.exe", {"TRUSSIOLOGY_SIGN_THUMBPRINT": "0" * 40})
    assert done.returncode != 0


def test_support_page_gives_the_log_path_the_version_file_and_the_issues_link() -> None:
    text = (ROOT / "docs" / "support.md").read_text(encoding="utf-8")
    assert r"%APPDATA%\Trussiology\logs\trussiology.log" in text
    assert "VERSION.txt" in text
    assert "github.com/Abdelrahman-288/Trussiology/issues" in text
    assert "Open log folder" in text  # the menu item named on the page exists in the app
    assert "Open log folder" in (ROOT / "src" / "trussiology" / "gui" / "app.py").read_text(
        encoding="utf-8")

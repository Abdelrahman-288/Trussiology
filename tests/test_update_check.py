"""The opt-in update check and the log folder. The network is mocked: no real requests."""

import os
import urllib.error
from pathlib import Path

import pytest

from trussiology import config, updates


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self) -> "FakeResponse":
        return self

    def __exit__(self, *exc: object) -> None:
        return None

    def read(self, n: int = -1) -> bytes:
        return self.body[:n] if n >= 0 else self.body


@pytest.fixture
def opened(monkeypatch: pytest.MonkeyPatch) -> list[object]:
    """Replace urlopen and record every request; nothing reaches the network."""
    calls: list[object] = []

    def fake(req: object, timeout: float) -> FakeResponse:
        calls.append((req, timeout))
        return FakeResponse(b"1.3.0\r\n")

    monkeypatch.setattr(updates.urllib.request, "urlopen", fake)
    return calls


def test_fetch_is_one_plain_get_with_a_generic_user_agent(opened: list[object]) -> None:
    assert updates.fetch_latest() == "1.3.0\r\n"
    (req, timeout), = opened  # exactly one request
    assert req.get_method() == "GET" and req.data is None
    assert req.full_url == updates.VERSION_URL
    assert req.get_header("User-agent") == updates.USER_AGENT
    assert timeout == updates.TIMEOUT_S <= 5


@pytest.mark.parametrize("error", [urllib.error.URLError("offline"), TimeoutError("slow"),
                                   OSError("no route")])
def test_offline_or_slow_fails_silently(monkeypatch: pytest.MonkeyPatch,
                                        error: Exception) -> None:
    def fail(req: object, timeout: float) -> None:
        raise error

    monkeypatch.setattr(updates.urllib.request, "urlopen", fail)
    assert updates.fetch_latest() is None


def test_newer_version_is_reported_only_when_it_is_newer() -> None:
    assert updates.newer_version("1.3.0\n", "1.2.0") == "1.3.0"
    assert updates.newer_version("1.10.0", "1.9.9") == "1.10.0"  # numbers, not text
    assert updates.newer_version("1.2.0", "1.2.0") is None
    assert updates.newer_version("1.1.0", "1.2.0") is None
    assert updates.newer_version(None, "1.2.0") is None


@pytest.mark.parametrize("text", ["<html>404</html>", "1.3.0 beta", "", "9" * 100, "v1.3"])
def test_a_bad_version_file_is_ignored(text: str) -> None:
    assert updates.parse(text) is None
    assert updates.newer_version(text, "1.2.0") is None


def test_only_the_update_check_touches_the_network() -> None:
    """A guard: only the opt-in update check and the opt-in AI draft touch the network."""
    src = Path(config.__file__).parent
    for path in src.rglob("*.py"):
        if path.name in ("updates.py", "ai_draft.py"):  # opt-in, see README decisions
            continue
        text = path.read_text(encoding="utf-8")
        for word in ("urllib", "urlopen", "http.client", "import socket", "requests"):
            assert word not in text, f"{path.name} uses {word}"


def test_log_folder_is_created_and_opened(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("APPDATA", str(tmp_path))
    opened_folders: list[str] = []
    monkeypatch.setattr(os, "startfile", lambda p: opened_folders.append(str(p)), raising=False)
    folder = config.open_log_folder()
    assert folder == tmp_path / "Trussiology" / "logs"
    assert folder.is_dir() and opened_folders == [str(folder)]
    assert config.log_file() == folder / "trussiology.log"

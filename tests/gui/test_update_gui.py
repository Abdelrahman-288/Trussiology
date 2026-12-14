"""The update prompt in the window: mocked network, mocked dialog, no real browser."""

import time

import pytest

from trussiology import updates
from trussiology.gui import app as app_mod


def _wait_for_check(window, asked: list[object]) -> None:
    """The check runs in a thread and reports back through Tk's event loop; pump it for a
    while (the mocked check finishes at once, and the window polls every 200 ms)."""
    for _ in range(80):
        window.update()
        if asked:
            return
        time.sleep(0.02)


@pytest.fixture
def prompts(monkeypatch: pytest.MonkeyPatch) -> tuple[list[object], list[str]]:
    asked: list[object] = []
    opened: list[str] = []
    monkeypatch.setattr(app_mod.messagebox, "askyesno",
                        lambda *a, **k: asked.append(a) or True)
    monkeypatch.setattr(app_mod.webbrowser, "open", opened.append)
    return asked, opened


@pytest.mark.gui
def test_a_newer_release_asks_once_and_opens_the_page(window, monkeypatch, prompts) -> None:
    asked, opened = prompts
    monkeypatch.setattr(updates, "fetch_latest", lambda: "99.0.0\n")
    window.check_for_update()
    _wait_for_check(window, asked)
    window.update()
    assert len(asked) == 1
    assert opened == [updates.RELEASES_PAGE]


@pytest.mark.gui
def test_the_current_version_asks_nothing(window, monkeypatch, prompts) -> None:
    asked, opened = prompts
    monkeypatch.setattr(updates, "fetch_latest", lambda: "0.0.1\n")
    window.check_for_update()
    _wait_for_check(window, asked)
    window.update()
    assert asked == [] and opened == []


@pytest.mark.gui
def test_offline_asks_nothing(window, monkeypatch, prompts) -> None:
    asked, opened = prompts
    monkeypatch.setattr(updates, "fetch_latest", lambda: None)
    window.check_for_update()
    _wait_for_check(window, asked)
    window.update()
    assert asked == [] and opened == []

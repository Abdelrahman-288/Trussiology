import tkinter as tk

import pytest


@pytest.fixture(scope="session")
def window():
    # one Tk interpreter per process: a second Tk() can fail with "tcl_findLibrary"
    try:
        from trussiology.gui.app import MainWindow

        w = MainWindow()
    except tk.TclError as exc:
        pytest.skip(f"no display ({exc})")
    w.update()
    yield w
    w.dirty = False
    w.destroy()


@pytest.fixture
def app(window):
    from trussiology.core.model import Truss

    window.dirty = False
    window.load_truss(Truss(), None, "Untitled")
    window.set_tool("select")
    window.update()
    return window

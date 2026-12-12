"""The 3D model window: text input, solve, errors shown in the results box."""

from trussiology.gui.view3d import EXAMPLE, SpaceWindow


def test_3d_window_solves_the_tripod(window):
    w = SpaceWindow(window)
    try:
        text = w.results.get("1.0", "end")
        assert "Reactions" in text and "member 1" in text
        assert w.result is not None
        assert w.editor.get("1.0", "end").strip() == EXAMPLE.strip()
    finally:
        w.destroy()


def test_3d_window_shows_input_and_mechanism_errors(window):
    w = SpaceWindow(window)
    try:
        w.editor.delete("1.0", "end")
        w.editor.insert("1.0", "node 1 0 0 0\nmember 1 1 2 1 1\n")
        w.solve()
        assert "Input error" in w.results.get("1.0", "end")
        assert w.result is None
        w.editor.delete("1.0", "end")
        w.editor.insert("1.0", "node 1 0 0 0 fix=pin\nnode 2 1 0 0\nmember 1 1 2 1 1\n")
        w.solve()
        assert "mechanism" in w.results.get("1.0", "end")
    finally:
        w.destroy()

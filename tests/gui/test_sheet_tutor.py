"""The Problem sheet tutor: open a sheet, draw problem 1, solve and explain, move on."""

import pytest

pytestmark = pytest.mark.gui


def test_tutor_walks_through_a_sheet(app, tmp_path, monkeypatch):
    from tests.core.test_sheet import _sheet, _triangle
    from trussiology.gui import sheet_tutor

    path = tmp_path / "sheet.pdf"
    _sheet(path)
    monkeypatch.setattr(sheet_tutor, "ask_open", lambda *a, **k: str(path))
    tutor = sheet_tutor.SheetTutor(app)
    tutor.open_sheet()
    assert tutor.problems.size() == 3 and app.display_name == "Problem 1"
    app.truss = _triangle()  # as if drawn on the canvas
    tutor.explain()
    guide = tutor.guide.get("1.0", "end")
    assert "Global stiffness matrix K" in guide and "Answer" in guide and "Sheet answer" in guide
    assert tutor.problems.get(0).startswith("✓")
    tutor.go(1)
    assert app.display_name == "Problem 2" and not app.truss.nodes
    tutor.go(0)  # problem 1's drawing is kept
    assert len(app.truss.members) == 3
    tutor.given.insert(0, "3: 0.001, 0")
    tutor.explain()
    assert "F = K·U" in tutor.guide.get("1.0", "end")
    tutor.close()


def test_solve_and_explain_reads_the_figure(app, tmp_path, monkeypatch):
    from tests.core.figure_helpers import figure_png
    from tests.core.test_sheet import _sheet
    from trussiology.gui import sheet_tutor

    path = tmp_path / "sheet.pdf"
    _sheet(path)
    monkeypatch.setattr(sheet_tutor, "ask_open", lambda *a, **k: str(path))
    tutor = sheet_tutor.SheetTutor(app)
    tutor.open_sheet()
    tutor.sheet.problems[0].figures = [figure_png(
        {1: (0, 0), 2: (4, 0), 3: (4, 3)}, [(1, 2), (2, 3), (1, 3)], pins=[1], rollers=[2],
        loads=[(3, 1.3, 0)])]
    tutor.show(0)
    tutor.values_entry.delete(0, "end")
    tutor.values_entry.insert(0, "span = ?, P = 60, E = 30e6, d = 0.25, units = N·cm")
    tutor.explain()
    guide = tutor.guide.get("1.0", "end")
    assert "3 joints and 3 elements" in guide and "span or height" in guide
    assert not app.truss.members  # nothing drawn until the values are complete
    tutor.values_entry.delete(0, "end")
    tutor.values_entry.insert(0, "span = 12, height = 9, P = 60, E = 30e6, d = 0.25, "
                                 "units = N·cm")
    tutor.explain()
    guide = tutor.guide.get("1.0", "end")
    assert "Read from the figure" in guide and "Answer" in guide
    assert len(app.truss.members) == 3 and app.truss.node(3).Fx == 60
    tutor.close()

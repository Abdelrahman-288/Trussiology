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

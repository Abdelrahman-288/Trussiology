"""Frame elements in the window: element type, fixed support, loads along elements,
diagrams on the canvas, the 6 × 6 matrix cards, step-by-step K and the quiz."""

import pytest

pytestmark = pytest.mark.gui


def test_frame_in_the_window(app, tmp_path, monkeypatch):
    from tkinter import filedialog

    from trussiology.core.model import Support
    from trussiology.gui.dialogs import ACROSS, SpreadDialog
    from trussiology.gui.matrix_view import StiffnessPanel
    from trussiology.gui.quiz import QuizWindow

    for x in (0.0, 600.0):
        app.add_node(x, 0.0)
    app.set_support(1, Support.FIXED)
    app.set_support(2, Support.ROLLER_Y)
    app.set_step("Elements")
    app.panel.add()
    app.update()
    row = app.panel.rows.rows[1]  # the element row: switch it to Frame from its combobox
    row.kind.set("Frame")
    row.kind.event_generate("<<ComboboxSelected>>")
    app.update()
    assert app.truss.member(1).frame
    assert "6 (2 free)" in app.tree.dof.cget("text")  # u, v, θ at both ends; 4 held
    # a trapezoidal load along the element, across it, from the Loads step dialog
    app.selection = ("member", 1)
    d = SpreadDialog(app)
    d.w.var.set("2")
    d.w2.var.set("5")
    d.dir.set(ACROSS)
    d.apply()
    assert [(w.w1, w.w2, w.local) for w in app.truss.member_loads] == [(2.0, 5.0, True)]
    app.set_step("Loads")
    app.update()
    assert app.panel.wlist.winfo_children()  # listed with a delete button
    app.run_analysis()
    assert app.state_name() == "Solved" and 1 in app.result.diagrams
    assert 1 in app.result.Rm
    app.set_tab("Results")
    for kind in ("N", "V", "M"):
        app.diagram.set(kind)
        app.canvas.redraw()
    app.update()
    app.set_tab("Stiffness matrix")
    panel = next(w for w in app.wide.winfo_children() if isinstance(w, StiffnessPanel))
    assert len(app.result.matrices.elements[1].local) == 6
    panel._step(1)
    assert "6 × 6" in panel.cards[1].legend.cget("text")
    panel._toggle(True)
    app.set_tab("Model")
    q = QuizWindow(app)
    keys = list(q.answers)
    assert [w for _, w in keys] == ["N", "M_i", "M_j"]
    q.entries[keys[1]].set(str(q.answers[keys[1]]))
    q.check()
    assert q.score.cget("text").startswith("1 of 3")
    q.destroy()
    out = tmp_path / "frame.pdf"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **k: str(out))
    monkeypatch.setattr("os.startfile", lambda p: None, raising=False)
    app.export_pdf()
    assert out.stat().st_size > 10000
    app.diagram.set("M")
    png = tmp_path / "m.png"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **k: str(png))
    app.save_plot()
    assert png.stat().st_size > 1000

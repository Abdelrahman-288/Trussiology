"""GUI checks for features that had no test of their own (see docs/verification.md)."""

import subprocess
import sys

import pytest

pytestmark = pytest.mark.gui


@pytest.fixture
def bridge(app):
    from trussiology.resources import resource_path

    app.open_path(resource_path("examples", "example3.truss"), example=True)
    app.update()
    return app


def _texts(canvas):
    return [canvas.itemcget(i, "text") for i in canvas.find_all() if canvas.type(i) == "text"]


def test_grid_and_angle_snap(app):
    cv = app.canvas
    g = app.truss.units.grid_minor
    x, y = cv.snap(*cv.to_screen(1.3 * g, 2.6 * g), 0)
    assert (x, y) == pytest.approx((1 * g, 3 * g))
    app.add_node(0, 0)
    cv.chain = app.truss.nodes[0].id
    sx, sy = cv.to_screen(10 * g, 5.4 * g)  # about 28°: Shift snaps to 30°
    x, y = cv.snap(sx, sy, 0x0001)
    import math
    assert math.degrees(math.atan2(y, x)) == pytest.approx(30.0)
    cv.chain = None


def test_dimension_lines_and_tube_drawing(bridge):
    assert any(t == "3 m" for t in _texts(bridge.canvas))  # panel widths and height
    steel = {bridge.canvas.itemcget(i, "fill") for i in bridge.canvas.find_all()
             if bridge.canvas.type(i) == "line"}
    from trussiology.gui import theme
    from trussiology.gui.canvas_view import CanvasView
    for _w, shade, _o in CanvasView.TUBE:  # every tube layer is on the canvas
        assert theme.mix(CanvasView.STEEL, "#000000" if shade < 0 else "#ffffff",
                         abs(shade)) in steel


def test_auto_scale_labels_and_drawer(bridge):
    bridge.run_analysis()
    bridge.set_tab("Results")
    bridge.auto_scale()
    assert bridge.deform_scale > 1  # millimetre sags are scaled up to be visible
    # zoom so the first element is 150 px long at the canvas centre: on a small screen
    # (CI) the fitted bridge has every element under 60 px, and those labels are hidden
    cv = bridge.canvas
    m = bridge.truss.members[0]
    a, b = bridge.truss.node(m.i), bridge.truss.node(m.j)
    cv.scale_ = cv.px(150) / ((b.x - a.x) ** 2 + (b.y - a.y) ** 2) ** 0.5
    cv.ox = cv.winfo_width() / 2 - (a.x + b.x) / 2 * cv.scale_
    cv.oy = cv.winfo_height() / 2 + (a.y + b.y) / 2 * cv.scale_
    bridge.show_labels.set(True)
    bridge.canvas.redraw()
    with_labels = sum("Tension" in t or "Compression" in t for t in _texts(bridge.canvas))
    bridge.show_labels.set(False)
    bridge.canvas.redraw()
    assert with_labels > 0 == sum("Tension" in t for t in _texts(bridge.canvas))
    bridge.show_labels.set(True)
    node = next(n for n in bridge.truss.nodes if n.Fy)
    bridge.select(("node", node.id))
    bridge.update()
    assert bridge.drawer.cards["v"].cget("text") != "—"


def test_keyboard_shortcuts(app):
    from trussiology.gui.dialogs import SHORTCUTS, show_shortcuts

    assert len(SHORTCUTS) >= 8
    show_shortcuts(app)
    app.update()
    dialogs = [w for w in app.winfo_children() if w.winfo_class() == "Toplevel"]
    assert dialogs
    for d in dialogs:
        d.destroy()
    app.add_node(1, 1)
    app.focus_force()  # key events reach only a focused window (another app may hold focus)
    app.canvas.focus_set()
    app.update()
    app.event_generate("<Control-z>")
    app.update()
    assert not app.truss.nodes  # Ctrl+Z undid the node


def test_report_options_reach_the_pdf(bridge, monkeypatch, tmp_path):
    from tkinter import filedialog

    from trussiology.gui.dialogs import ReportOptions
    from trussiology.plotting import report_pdf

    d = ReportOptions(bridge)
    d.vars["method"].set(False)
    d.logo.set("logo.png")
    d._save()
    seen = {}
    monkeypatch.setattr(report_pdf, "write_pdf",
                        lambda *a, **k: seen.update(parts=a[5], logo=a[6]))
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **k: str(tmp_path / "r.pdf"))
    monkeypatch.setattr("os.startfile", lambda p: None, raising=False)
    bridge.export_pdf()
    assert seen == {"parts": {"input", "results", "members"}, "logo": "logo.png"}
    from trussiology import config
    config.set_setting("report_parts", "input,results,members,method")
    config.set_setting("report_logo", "")


def test_check_to_en1993_from_the_units_step(bridge):
    from trussiology.core.checks import EC3

    bridge.set_step("Units")
    bridge.panel.code.set(EC3)
    bridge.panel._set_code()
    assert bridge.truss.design_code == EC3
    bridge.run_analysis()
    assert bridge.result and bridge.result.utilisation


def test_start_up_screen_calls_back_once(app):
    from trussiology.gui.splash import Splash

    calls = []
    s = Splash(app, app.px, lambda: calls.append(1))
    s.start()
    s.finish()
    s.finish()  # a click and the timer can both end it
    assert calls == [1]


def test_self_test_mode(tmp_path):
    out = tmp_path / "self.txt"
    subprocess.run([sys.executable, "-m", "trussiology", "--self-test", str(out)],
                   timeout=120, check=False)
    lines = out.read_text(encoding="utf-8").splitlines()
    assert lines and all(line.startswith("PASS") for line in lines), lines


def test_export_names_have_the_date_and_the_last_folder_is_remembered(app, tmp_path,
                                                                    monkeypatch):
    import datetime
    from tkinter import filedialog

    from trussiology.gui.files import ask_save, export_name

    today = f"{datetime.date.today():%Y-%m-%d}"
    assert export_name("Pratt footbridge", ".pdf", "report") == (
        f"Pratt footbridge – report – {today}.pdf")
    assert export_name('a/b:c?', ".xlsx") == f"abc – {today}.xlsx"  # no Windows-illegal chars
    seen = {}

    def fake(**k):
        seen.update(k)
        return str(tmp_path / "sub" / k["initialfile"])
    monkeypatch.setattr(filedialog, "asksaveasfilename", fake)
    ask_save(app, ".pdf", [("PDF", "*.pdf")], "x.pdf")
    ask_save(app, ".pdf", [("PDF", "*.pdf")], "y.pdf")
    assert seen["initialdir"] == str(tmp_path / "sub")


def test_fill_from_code_writes_the_combination(bridge):
    from trussiology.core import load_codes

    before = bridge.truss.combo
    bridge.set_step("Loads")
    bridge.truss.cases = {"L": {}, "W": {}}
    bridge.panel.code.set(load_codes.ASCE_LRFD)
    bridge.panel.fill_from_code()
    assert bridge.truss.combo.startswith("1.4D; 1.2D + 1.6L")
    assert "0.9D + W" in bridge.truss.combo
    bridge.undo()
    assert bridge.truss.combo == before

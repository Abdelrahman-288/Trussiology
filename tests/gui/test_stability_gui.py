"""Buckling modes and the Phase 2 controls in the window."""

import math

import pytest

pytestmark = pytest.mark.gui


def test_buckling_window_shows_a_swinging_mode_and_the_member_selector(app):
    from trussiology.core.model import Member, Node, Support, Truss
    from trussiology.gui.buckling import BucklingWindow

    L = 300.0
    app.truss = Truss(
        nodes=[Node(k + 1, 0.0, L * k / 4, Support.FIXED if k == 0 else Support.FREE)
               for k in range(5)],
        members=[Member(k + 1, k + 1, k + 2, 2e7, 1e6, 100.0, frame=True) for k in range(4)])
    app.truss.nodes[-1].Fy = -1000.0  # compression in the column
    app.refresh()
    win = BucklingWindow(app)
    # cantilever: P_cr = π²EI/(4L²) with EI = 2e7 × 100, so λ = P_cr / 1000 N
    assert win.modes[0].load_factor == pytest.approx(
        math.pi**2 * 2e7 * 100.0 / (4 * L * L) / 1000.0, rel=1e-3)
    win._show(win.modes[0], 1)
    app.update()
    assert app.mode_u is not None and app.mode_label.startswith("Buckling mode 1")
    assert app.canvas.anim_job is not None and app.anim_button.cget("text") == "■ Stop"
    app.stop_animation()
    app.canvas.stop_animation()
    win.destroy()
    # the member selector writes the member's only-setting
    app.set_tab("Model")
    app.set_step("Elements")
    app.update()
    row = app.panel.rows.rows[1]
    row.only.set("Tension only")
    row.only.event_generate("<<ComboboxSelected>>")
    app.update()
    assert app.truss.member(1).only == "tension"
    app.panel.refresh()
    assert row.only.get() == "Tension only"

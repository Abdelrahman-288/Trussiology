import tkinter as tk

import pytest

pytestmark = pytest.mark.gui


def test_open_example_and_solve(app):
    from trussiology.resources import resource_path

    assert app.open_path(resource_path("examples", "example1.json"), example=True)
    app.run_analysis()
    app.update()
    assert app.state_name() == "Solved"
    assert app.drawer.cards["u"].cget("text") == "8.28 × 10⁻⁴ cm"


def test_draw_with_tools_and_undo(app):
    app.set_tool("member")
    c = app.canvas
    app.focus_force()  # Escape reaches only a focused window (another app may hold focus)
    c.focus_set()
    c.update()
    for x, y in ((200, 300), (400, 300), (300, 150)):
        c.event_generate("<Button-1>", x=x, y=y)
    c.event_generate("<Button-1>", x=200, y=300)  # back to node 1 closes the triangle
    c.event_generate("<Escape>")
    assert len(app.truss.nodes) == 3
    assert len(app.truss.members) == 3
    app.undo()
    assert len(app.truss.members) == 2
    app.redo()
    assert len(app.truss.members) == 3
    app.set_tool("support")
    x, y = c.to_screen(app.truss.node(1).x, app.truss.node(1).y)  # undo/redo may refit the view
    c.event_generate("<Button-1>", x=round(x), y=round(y))
    assert app.truss.node(1).support.value == "roller_x"
    app.set_tool("delete")
    x, y = c.to_screen(app.truss.node(3).x, app.truss.node(3).y)
    c.event_generate("<Button-1>", x=round(x), y=round(y))
    assert len(app.truss.nodes) == 2 and len(app.truss.members) == 1


def test_mechanism_state(app):
    from trussiology.core.model import Member, Node, Support, Truss

    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0), Node(3, 10, 10, Fy=-1)],
              members=[Member(1, 1, 2, 1e7, 1), Member(2, 2, 3, 1e7, 1)])
    app.load_truss(t, None, "m")
    app.run_analysis()
    assert app.state_name() == "Mechanism"
    assert app.mechanism is not None
    assert "Node 3" in app.banner_text.cget("text")


def test_build_with_step_lists(app):
    """Build a triangle only with the step panels' + Add buttons and row cells."""
    from trussiology.core.model import Support

    app.set_step("Nodes")
    for _ in range(3):
        app.panel.add()
    rows = app.panel.rows.rows
    rows[3].x.var.set("5")
    rows[3].x.commit()
    rows[3].y.var.set("5")
    rows[3].y.commit()
    assert (app.truss.node(3).x, app.truss.node(3).y) == (5.0, 5.0)

    app.set_step("Elements")
    for _ in range(3):
        app.panel.add()
    assert {frozenset((m.i, m.j)) for m in app.truss.members} == {
        frozenset((1, 2)), frozenset((2, 3)), frozenset((1, 3))}

    app.set_step("Supports")
    app.panel.add()  # pins node 1
    app.panel.add()  # pins node 2
    app.panel._set(2, Support.ROLLER_Y)
    assert [n.support for n in app.truss.nodes] == [Support.NORMAL, Support.ROLLER_Y,
                                                     Support.FREE]

    app.set_step("Loads")
    app.panel.add()  # 10 down on the first node free in y: node 3
    assert (app.truss.node(3).Fx, app.truss.node(3).Fy) == (0.0, -10.0)
    app.panel._direction(3, "Right")
    assert (app.truss.node(3).Fx, app.truss.node(3).Fy) == (10.0, 0.0)

    app.run_analysis()
    app.update()
    assert app.state_name() == "Solved"
    assert app.tab == "Results"


def test_dark_mode_switch(app):
    app.theme_mode.set("dark")
    app.apply_theme()
    app.update()
    app.theme_mode.set("light")
    app.apply_theme()
    app.update()
    assert app.tool_buttons["select"].on


def test_drag_element_and_tree_click_does_not_loop(app):
    app.add_node(0.0, 0.0)
    app.add_node(5.0, 0.0)
    app.set_tool("member")
    app.update()
    c = app.canvas
    (x1, y1), (x2, y2) = c.to_screen(0.0, 0.0), c.to_screen(5.0, 0.0)
    c.event_generate("<Button-1>", x=int(x1), y=int(y1))
    c.event_generate("<B1-Motion>", x=int((x1 + x2) / 2), y=int(y1))
    c.event_generate("<ButtonRelease-1>", x=int(x2), y=int(y2))
    app.update()
    assert [(m.i, m.j) for m in app.truss.members] == [(1, 2)]
    assert c.chain is None

    calls = []
    orig = app.set_step
    app.set_step = lambda s: (calls.append(s), orig(s))
    try:
        app.tree.tree.selection_set("node:1")
        for _ in range(5):
            app.update()
    finally:
        del app.set_step
    assert calls == ["Nodes"]


def test_stiffness_matrix_tab(app):
    from trussiology.resources import resource_path

    app.open_path(resource_path("examples", "example1.json"), example=True)
    app.run_analysis()
    app.set_tab("Stiffness matrix")
    app.update()
    assert len(app.panel.cards) == 4
    app.panel._toggle(True)  # [K_ff] reduced
    app.panel._pick(2)  # element 2
    app.update()
    assert app.panel.element == 2 and app.panel.reduced
    app.set_tab("Model")


def test_delete_supports(app):
    from trussiology.core.model import Support

    for x in (0.0, 5.0, 10.0):
        app.add_node(x, 0.0)
    for nid in (1, 2, 3):
        app.set_support(nid, Support.NORMAL)
    app.update()
    c = app.canvas
    # Delete tool on the symbol under node 1 removes the support, not the node
    app.set_tool("delete")
    x, y = c.to_screen(0.0, 0.0)
    c.event_generate("<Button-1>", x=int(x), y=int(y + 2.4 * c.support_size()))
    app.update()
    assert app.truss.has_node(1) and app.truss.node(1).support == Support.FREE
    # model tree: delete one support, then all
    app.tree.delete("support:2")
    assert app.truss.node(2).support == Support.FREE
    app.tree.delete("step:Supports")
    assert all(n.support == Support.FREE for n in app.truss.nodes)
    app.undo()
    assert app.truss.node(3).support == Support.NORMAL


def test_autosave_recovery_and_recent(app, tmp_path, monkeypatch):
    from tkinter import messagebox

    from trussiology import config

    app.add_node(0.0, 0.0)
    app.add_node(4.0, 0.0)
    app._autosave()
    assert config.recovery_file().is_file()
    app.load_truss(app.truss.__class__(), None, "Untitled")
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: True)
    app.offer_recovery()
    assert len(app.truss.nodes) == 2 and app.dirty
    assert not config.recovery_file().exists()

    app.path = tmp_path / "kept.truss"
    assert app.save()
    assert config.recent_files()[0].endswith("kept.truss")


def test_inclined_settlement_temperature_and_force_colours(app):
    from trussiology.core.model import Member, Node, Support, Truss

    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.INCLINED, support_angle=30),
               Node(3, 5, 4, Fy=-100.0)]
    t.members = [Member(1, 1, 2, 2e7, 1, alpha=1e-5, dT=20), Member(2, 2, 3, 2e7, 1),
                 Member(3, 1, 3, 2e7, 1)]
    app.load_truss(t, None, "ext")
    app.set_step("Supports")
    app.own_EA.set(True)
    app.set_step("Elements")
    app.update()
    app.run_analysis()
    app.update()
    assert app.result is not None and app.result.buckling
    rows = [i for i in app.canvas.find_all() if app.canvas.type(i) == "line"]
    assert rows  # force-coloured elements were drawn
    app.set_support(1, Support.ROLLER_Y)  # changing the type clears an old settlement
    app.edit(lambda tr: setattr(tr.node(1), "settle_v", -0.01), "settle")
    app.set_support(1, Support.NORMAL)
    assert app.truss.node(1).settle_v == 0.0


def test_box_select_move_copy_paste_delete(app):
    from trussiology.core.model import Member, Node, Truss

    t = Truss()
    t.nodes = [Node(1, 0, 0), Node(2, 4, 0), Node(3, 20, 0)]
    t.members = [Member(1, 1, 2, 2e7, 1), Member(2, 2, 3, 2e7, 1)]
    app.load_truss(t, None, "multi")
    app.set_tool("select")
    app.update()
    c = app.canvas
    (ax, ay), (bx, by) = c.to_screen(-1, 1), c.to_screen(5, -1)
    c.event_generate("<Button-1>", x=int(ax), y=int(ay))
    c.event_generate("<B1-Motion>", x=int(bx), y=int(by))
    c.event_generate("<ButtonRelease-1>", x=int(bx), y=int(by))
    assert c.picked == {1, 2}
    # drag node 2: node 1 moves with it, node 3 stays; one undo restores both
    x2, y2 = c.to_screen(4, 0)
    tx, ty = c.to_screen(4, 2)
    c.event_generate("<Button-1>", x=int(x2), y=int(y2))
    c.event_generate("<B1-Motion>", x=int(tx), y=int(ty))
    c.event_generate("<ButtonRelease-1>", x=int(tx), y=int(ty))
    assert app.truss.node(1).y == pytest.approx(2) and app.truss.node(3).y == 0
    app.undo()
    assert app.truss.node(1).y == 0 and app.truss.node(2).y == 0
    c.picked = {1, 2}
    app.copy_nodes()
    app.paste_nodes()
    assert len(app.truss.nodes) == 5 and len(app.truss.members) == 3
    assert c.picked == {4, 5}
    app.delete_picked()
    assert len(app.truss.nodes) == 3 and len(app.truss.members) == 2



def test_right_click_menu(app, monkeypatch):
    from trussiology.core.model import Member, Node, Support, Truss

    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL, Fx=0.0), Node(2, 6, 0, Support.ROLLER_Y),
               Node(3, 3, 3, Fy=-10.0)]
    t.members = [Member(1, 1, 2, 2e7, 1), Member(2, 2, 3, 2e7, 1), Member(3, 1, 3, 2e7, 1)]
    app.load_truss(t, None, "menu")
    app.update()
    shown = []
    monkeypatch.setattr(tk.Menu, "tk_popup", lambda self, x, y: shown.append(self))
    c = app.canvas

    def right_click(x, y):
        sx, sy = c.to_screen(x, y)
        c.event_generate("<Button-3>", x=int(sx), y=int(sy))
        c.event_generate("<ButtonRelease-3>", x=int(sx), y=int(sy))
        menu = shown.pop()
        return menu, {menu.entrycget(i, "label"): i for i in range(menu.index("end") + 1)
                      if menu.type(i) != "separator"}

    menu, items = right_click(0, 0)
    assert {"Pin support", "Delete support", "Delete load", "Delete node"} <= set(items)
    assert menu.entrycget(items["Delete load"], "state") == "disabled"  # node 1 has no load
    menu.invoke(items["Delete support"])
    assert app.truss.node(1).support == Support.FREE and app.truss.has_node(1)
    menu, items = right_click(3, 3)
    menu.invoke(items["Delete load"])
    assert app.truss.node(3).Fy == 0
    menu, items = right_click(3, 0)  # middle of element 1
    menu.invoke(items["Delete element"])
    assert not any(m.id == 1 for m in app.truss.members)


def test_welcome(app):
    app.canvas.greet("Wageed")
    assert app.canvas.find_withtag("greet")
    app.canvas.greeting = None  # the welcome ends by itself; skip the wait
    app.canvas.redraw()
    assert not app.canvas.find_withtag("greet")


def test_change_name(app, monkeypatch):
    from tkinter import simpledialog

    from trussiology import config

    monkeypatch.setattr(simpledialog, "askstring", lambda *a, **k: "  Sam ")
    app.change_name()
    assert config.get_setting("user_name", "") == "Sam"
    assert app.canvas.find_withtag("greet")
    app.canvas.greeting = None


def test_template_spread_load_and_cases(app, monkeypatch):
    from tkinter import simpledialog

    from trussiology.gui.dialogs import SpreadDialog, TemplateDialog

    d = TemplateDialog(app)
    d.kind.set("Warren")
    d.create()
    assert len(app.truss.members) == 4 * 6 - 1 and app.dirty
    bottom = [m.id for m in app.truss.members if app.truss.node(m.i).y == 0 ==
              app.truss.node(m.j).y]
    s = SpreadDialog(app)
    s.ids.set(", ".join(map(str, bottom)))
    s.w.set(2.0)
    s.apply()
    assert sum(n.Fy for n in app.truss.nodes) == pytest.approx(-2.0 * 1200)
    app.set_step("Loads")
    monkeypatch.setattr(simpledialog, "askstring", lambda *a, **k: "L")
    app.panel.new_case()
    assert app.truss.case == "L" and not any(n.Fy for n in app.truss.nodes)
    app.panel.combo.set("1.2D + 1.6L")
    app.panel.set_combo()
    app.truss.allowable = 1000.0
    app.run_analysis()
    app.update()
    assert app.result and app.result.load_title == "1.2D + 1.6L"
    assert app.result.utilisation


def test_section_picker_and_pdf_title_block(app, tmp_path):
    from trussiology.core.sections import section_in
    from trussiology.resources import resource_path

    assert app.open_path(resource_path("examples", "example1.json"), example=True)
    app.own_EA.set(True)
    app.set_step("Elements")
    app.panel.rebuild_rows()
    app.panel._section(1, "Tube 48.3×3.2")
    app.update()
    m = app.truss.member(1)
    assert (m.A, m.I) == pytest.approx(section_in("Tube 48.3×3.2", app.truss.units))
    assert app.panel.rows.rows[1].sec.get() == "Tube 48.3×3.2"
    app.truss.allowable, app.truss.project_no = 500.0, "P-1"
    app.run_analysis()
    from trussiology.plotting.report_pdf import write_pdf

    write_pdf(app.truss, app.result, tmp_path / "r.pdf", None, "Wageed")
    assert (tmp_path / "r.pdf").stat().st_size > 10_000


def test_material_autosize_envelope_and_summary(app):
    from trussiology.core.templates import make

    app.set_units("kN·m")
    app.edit(lambda t: make("Pratt", 12.0, 2.0, 6, 2.1e8, 1e-3, t), "template")
    for n in app.truss.nodes:
        if n.y > 0:
            n.Fy = -20.0
    app.set_material("Steel S235")
    assert app.truss.allowable == pytest.approx(2.35e5) and app.truss.material == "Steel S235"
    app.edit(lambda t: setattr(t, "defl_limit", 250.0), "limit")
    app.auto_size()
    app.update()
    res = app.result
    assert res and max(res.check_ratio(k) for k in res.P) <= 1.0 and res.deflection
    app.set_step("Loads")
    app.edit(lambda t: t.switch_case("W"), "case")
    app.edit(lambda t: setattr(t.node(8), "Fx", 5.0), "wind")
    app.edit(lambda t: t.switch_case("D"), "case")
    app.edit(lambda t: setattr(t, "combo", "1.4D; 1.2D + 1.6W"), "combos")
    app.run_analysis()
    app.update()
    assert app.result.envelope and app.result.governing


def test_mirror_repeat_and_dxf(app, tmp_path, monkeypatch):
    from tkinter import filedialog

    from trussiology.core.model import Member, Node

    app.edit(lambda t: (t.nodes.extend([Node(1, 0, 0), Node(2, 2, 0), Node(3, 0, 3),
                                        Node(4, 2, 3)]),
                        t.members.extend([Member(1, 1, 2, 1, 1), Member(2, 3, 4, 1, 1),
                                          Member(3, 1, 3, 1, 1), Member(4, 2, 4, 1, 1),
                                          Member(5, 1, 4, 1, 1)])), "panel")
    app.canvas.picked = {1, 2, 3, 4}
    app.pattern("mirror")
    assert len(app.truss.nodes) == 6
    app.undo()
    app.canvas.picked = {1, 2, 3, 4}
    app.pattern("repeat")  # one bay per press, no dialog; the pick moves to the new bay
    app.pattern("repeat")
    assert len(app.truss.nodes) == 8 and max(n.x for n in app.truss.nodes) == 6
    app.undo()
    assert len(app.truss.nodes) == 6
    app.undo()
    app.canvas.picked = {1, 2, 3, 4}
    app.pattern("mirror")
    out = tmp_path / "t.dxf"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **k: str(out))
    app.export_dxf()
    app.dirty = False
    monkeypatch.setattr(filedialog, "askopenfilename", lambda **k: str(out))
    app.import_dxf()
    assert (len(app.truss.nodes), len(app.truss.members)) == (6, 9)


@pytest.mark.parametrize("name", ["example3.truss", "example4.truss", "example5.truss",
                                  "example6.truss", "example7.truss"])
def test_feature_examples_open_and_solve(app, name):
    from trussiology.gui.app import EXAMPLES
    from trussiology.resources import resource_path

    assert name in dict(EXAMPLES)
    assert app.open_path(resource_path("examples", name), example=True)
    app.run_analysis()
    app.update()
    assert app.state_name() == "Solved"


def test_springs_animation_quiz_moving_and_teaching(app, tmp_path, monkeypatch):
    from tkinter import filedialog

    from trussiology.gui.matrix_view import StiffnessPanel
    from trussiology.gui.moving import MovingLoadWindow
    from trussiology.gui.quiz import QuizWindow, mark
    from trussiology.resources import resource_path

    app.open_path(resource_path("examples", "example3.truss"), example=True)
    free = next(n.id for n in app.truss.nodes if n.y > 0)
    app.set_support(free, app.truss.node(free).support, spring=True)
    assert app.truss.node(free).ky > 0
    app.set_step("Supports")
    app.update()
    app.undo()
    app.run_analysis()
    assert app.result
    app.toggle_animation()  # Bounce: loops until stopped
    import time
    end = time.perf_counter() + 0.3
    while time.perf_counter() < end:
        app.update()
    assert app.canvas.anim_job and app.canvas.find_withtag("anim")  # frames are drawn
    assert app.canvas.itemcget(app.canvas.find_withtag("bar")[0], "state") == "hidden"
    for kind in ("Moving load", "Load ramp"):
        app.anim_kind.set(kind)
        app._restart_animation()
        app.update()
        assert app.canvas.anim_job and app.canvas.anim_kind == kind
    app.set_tab("Model")  # leaving Results stops it
    assert app.canvas.anim_job is None
    app.set_tab("Results")
    app.toggle_animation()
    end = time.perf_counter() + 5
    while app.canvas.anim_job and time.perf_counter() < end:  # runs once, then holds
        app.update()
    assert app.canvas.anim_job is None and app.anim_button.cget("text") == "↻ Replay"
    app.set_tab("Stiffness matrix")
    panel = next(w for w in app.wide.winfo_children() if isinstance(w, StiffnessPanel))
    panel._step(2)
    panel._step(99)  # clamps to the last element
    assert panel.build == len(app.result.matrices.elements)
    panel._toggle(False)
    app.set_tab("Model")
    q = QuizWindow(app)
    mid = next(iter(q.answers))
    q.entries[mid].set(str(q.answers[mid]))
    q.check()
    assert q.score.cget("text").startswith("1 of")
    q.destroy()
    assert mark(10.0, 10.1, 100.0) and not mark(10.0, 11.0, 100.0)
    mv = MovingLoadWindow(app)
    assert mv.lines and mv.xs
    mv.destroy()
    out = tmp_path / "t.xlsx"
    monkeypatch.setattr(filedialog, "asksaveasfilename", lambda **k: str(out))
    monkeypatch.setattr("os.startfile", lambda p: None, raising=False)
    app.export_xlsx()
    assert out.stat().st_size > 1000


def test_pre_camber_lifts_nodes(app, monkeypatch):
    from tkinter import messagebox

    from trussiology.resources import resource_path

    app.open_path(resource_path("examples", "example3.truss"), example=True)
    before = {n.id: n.y for n in app.truss.nodes}
    monkeypatch.setattr(messagebox, "askyesno", lambda *a, **k: pytest.fail("no dialog"))
    app.pre_camber()
    assert any(n.y > before[n.id] for n in app.truss.nodes)
    app.undo()
    assert {n.id: n.y for n in app.truss.nodes} == before

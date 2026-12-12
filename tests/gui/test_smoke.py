import tkinter as tk

import pytest

pytestmark = pytest.mark.gui


@pytest.fixture(scope="module")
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
    c.event_generate("<Button-1>", x=200, y=300)
    assert app.truss.node(1).support.value == "roller_x"
    app.set_tool("delete")
    c.event_generate("<Button-1>", x=300, y=150)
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


def test_import_dialog(app):
    from trussiology.core.model import Truss
    from trussiology.gui.import_dialog import ImportDialog

    app.load_truss(Truss(), None, "import")
    d = ImportDialog(app, "nodes")
    d.text.delete("1.0", "end")
    d.text.insert("1.0", "x\ty\n0\t0\n4\t0\n2\t3\n")
    d.do_import()
    assert len(app.truss.nodes) == 3
    d = ImportDialog(app, "elements")
    d.text.delete("1.0", "end")
    d.text.insert("1.0", "1 2\n2 9\n")
    d.do_import()  # node 9 does not exist: nothing is added, the dialog stays open
    assert "no node 9" in d.problem.cget("text") and not app.truss.members
    d.text.delete("1.0", "end")
    d.text.insert("1.0", "1 2\n2 3\n3 1\n")
    d.do_import()
    assert len(app.truss.members) == 3
    app.undo()
    assert not app.truss.members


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

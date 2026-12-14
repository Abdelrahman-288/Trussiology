"""3D window drawing: a click lands on the grid where the view says, and the edits undo."""

import pytest

from trussiology.core.space_draw import set_field
from trussiology.gui.view3d import SpaceWindow


@pytest.fixture
def win(window):
    w = SpaceWindow(window)
    w.update()
    w.draw()
    w.editor.delete("1.0", "end")  # start from an empty model
    w.solve()
    w.mode.set("Node")
    w._mode_changed()
    w.plane_name.set("XY")
    w.plane_at.set("0")
    w.grid_var.set("100")
    w.update()
    w.draw()
    yield w
    w.destroy()


def _click_at(w, p):
    """Screen position of the world point p, as a click would give it."""
    M = w.view.get_proj()
    return w._to_px(p, M)


def test_click_snaps_a_node_to_the_work_plane_grid(win):
    x, y = _click_at(win, (100.0, 200.0, 0.0))
    win._click_node(x + 2.0, y - 2.0)  # a click a few pixels off the grid point
    assert [(n.x, n.y, n.z) for n in win.model.nodes] == [(100.0, 200.0, 0.0)]
    assert "node 1 100 200 0" in win.editor.get("1.0", "end")


def test_clicks_on_the_plane_keep_the_plane_offset(win):
    win.plane_name.set("XZ")
    win.plane_at.set("250")  # the XZ plane at y = 250
    win.update()
    x, y = _click_at(win, (300.0, 250.0, 400.0))
    win._click_node(x, y)
    n = win.model.nodes[0]
    assert (n.x, n.y, n.z) == (300.0, 250.0, 400.0)


def test_member_by_two_clicks_then_undo_and_redo(win):
    for p in ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0)):
        win._click_node(*_click_at(win, p))
    assert len(win.model.nodes) == 2
    win.mode.set("Member")
    win._mode_changed()
    win._click_member(*_click_at(win, (0.0, 0.0, 0.0)))
    win._click_member(*_click_at(win, (100.0, 0.0, 0.0)))
    assert [(m.i, m.j) for m in win.model.members] == [(1, 2)]
    win.undo()
    assert win.model.members == []
    win.redo()
    assert [(m.i, m.j) for m in win.model.members] == [(1, 2)]
    assert "member 1 1 2" in win.editor.get("1.0", "end")


def test_select_then_copy_to_a_level_and_delete(win):
    for p in ((0.0, 0.0, 0.0), (100.0, 0.0, 0.0)):
        win._click_node(*_click_at(win, p))
    win.mode.set("Member")
    win._mode_changed()
    win._click_member(*_click_at(win, (0.0, 0.0, 0.0)))
    win._click_member(*_click_at(win, (100.0, 0.0, 0.0)))
    win.sel_nodes = {1, 2}
    win.copy_by.set("300")
    win.plane_name.set("XY")
    win.copy_level()
    assert sorted(n.z for n in win.model.nodes) == [0.0, 0.0, 300.0, 300.0]
    assert len(win.model.members) == 2  # the bay is copied with its member
    win.sel_nodes = {3, 4}
    win.delete_selected()
    assert len(win.model.nodes) == 2 and len(win.model.members) == 1


def test_bad_plane_entries_are_reported_not_applied(win):
    win.grid_var.set("0")
    win._click_node(*_click_at(win, (100.0, 0.0, 0.0)))
    assert win.model.nodes == []
    assert "grid" in win.status.cget("text")


def test_drag_of_selected_nodes_moves_them_in_grid_steps(win):
    from types import SimpleNamespace

    win._click_node(*_click_at(win, (0.0, 0.0, 0.0)))
    win.mode.set("Select")
    win._mode_changed()
    x0, y0 = _click_at(win, (0.0, 0.0, 0.0))
    win.sel_nodes = {1}

    def ev(x, y, **kw):
        return SimpleNamespace(x=x, y=y, state=0, num=1, **kw)

    win._press(ev(x0, y0))
    x1, y1 = _click_at(win, (100.0, 100.0, 0.0))
    win._motion(ev(x1 + 1.0, y1))  # a little past the grid point: snaps to it
    win._release(ev(x1 + 1.0, y1))
    n = win.model.nodes[0]
    assert (n.x, n.y, n.z) == (100.0, 100.0, 0.0)
    win.undo()  # one undo step for the whole drag
    n = win.model.nodes[0]
    assert (n.x, n.y, n.z) == (0.0, 0.0, 0.0)


def test_tables_show_the_model_and_a_cell_edit_is_one_undo_step(win):
    win._click_node(*_click_at(win, (0.0, 0.0, 0.0)))
    win._click_node(*_click_at(win, (100.0, 0.0, 0.0)))
    assert win.node_table.get_children() == ("1", "2")
    assert win.node_table.set("2", "x") == "100"
    win._edit(lambda m: set_field(m, "node", 2, "y", "40"), "edit")
    assert win.node_table.set("2", "y") == "40"
    win.undo()
    assert win.node_table.set("2", "y") == "0"
    win.node_table.selection_set(["1"])
    win._table_selected("node")
    assert win.sel_nodes == {1}


def test_member_forces_tab_lists_both_ends_of_each_frame(win):
    win.editor.delete("1.0", "end")
    win.editor.insert(
        "1.0",
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 50 frame G=1 J=1 Iy=1 Iz=800\n"
        "mload member=1 uniform q=0,0,-2\n",
    )
    win.solve()
    assert win.force_table.get_children() == ("0", "1")
    assert win.force_table.set("0", "Mz") != "" and win.force_table.set("0", "end") == "i"
    assert "End forces" in win.results.get("1.0", "end")


def test_auto_size_button_sets_the_bars_and_undoes_in_one_step(win):
    win.editor.delete("1.0", "end")
    win.editor.insert(
        "1.0",
        "node 1 0 0 0 fix=pin\nnode 2 400 0 0 fix=-xx---\nnode 3 200 300 0 fix=--x---\n"
        "member 1 1 3 2e7 1\nmember 2 2 3 2e7 1\nmember 3 1 2 2e7 1\n"
        "nload node=3 load=0,-20000,0,0,0,0\n",
    )
    win.solve()
    win.allow.set("23500")
    win.auto_size()
    assert "section=" in win.editor.get("1.0", "end")
    assert "Utilisation" in win.results.get("1.0", "end")
    before = win.editor.get("1.0", "end")
    win.undo()
    assert "section=" not in win.editor.get("1.0", "end")
    assert "design allowable" in before


def test_summary_reports_slack_bars_and_buckling_and_the_tower_button_works(win, monkeypatch):
    from tkinter import simpledialog

    win.editor.delete("1.0", "end")
    win.editor.insert(
        "1.0",
        "node 1 0 0 0 fix=pin\nnode 2 400 0 0 fix=-xx---\nnode 3 0 300 0 fix=--x---\n"
        "node 4 400 300 0 fix=--x---\n"
        "member 1 1 2 2e7 1 Iy=1 Iz=1\nmember 2 3 4 2e7 1 Iy=1 Iz=1\n"
        "member 3 1 3 2e7 1 Iy=1 Iz=1\nmember 4 2 4 2e7 1 Iy=1 Iz=1\n"
        "member 5 1 4 2e7 1 Iy=1 Iz=1 only=tension\nmember 6 2 3 2e7 1 Iy=1 Iz=1 only=tension\n"
        "nload node=3 load=20000,0,0,0,0,0\n",
    )
    win.solve()
    text = win.results.get("1.0", "end")
    assert "Slack bars" in text and "6" in text.split("Slack bars")[1].split("\n")[0]
    win.pdelta.set(True)
    win.toggle_pdelta()
    assert "pdelta" in win.editor.get("1.0", "end")
    monkeypatch.setattr(simpledialog, "askstring", lambda *a, **k: "4 6 2")
    win.tower()
    assert "node 12" in win.editor.get("1.0", "end")


def test_the_3d_editor_is_a_tab_of_the_main_window_and_keeps_its_model(window):
    window.set_tab("3D")
    view = window.space_view
    assert view is not None and window.panel is view
    view.editor.delete("1.0", "end")
    view.editor.insert("1.0", "node 1 0 0 0\n")
    window.set_tab("Model")
    window.set_tab("3D")
    assert window.space_view is view  # the same editor comes back with its text
    assert "node 1" in view.editor.get("1.0", "end")


def test_support_mode_sets_the_chosen_support_on_the_node_clicked(win, monkeypatch):
    win.editor.delete("1.0", "end")
    win.editor.insert("1.0", "node 1 0 0 0\nnode 2 100 0 0\n")
    win._run()
    win.mode.set("Support")
    win.support_kind.set("fixed")
    monkeypatch.setattr(win, "_node_at", lambda x, y: 2)
    win._click_support(0.0, 0.0)
    assert "node 2 100 0 0 fix=xxxxxx" in win.editor.get("1.0", "end")


def test_hovering_a_node_shows_its_number_and_coordinates(win):
    win.editor.delete("1.0", "end")
    win.editor.insert("1.0", "node 7 100 200 0\n")
    win._run()
    x, y = _click_at(win, (100.0, 200.0, 0.0))
    win._hover(int(x), int(y))
    text = " ".join(
        win.view.itemcget(i, "text")
        for i in win.view.find_withtag("tip")
        if win.view.type(i) == "text"
    )
    assert "Node 7" in text and "100" in text
    win._hover(0, 0)  # away from the node: the tip goes
    assert not win.view.find_withtag("tip")


def _typed(win, text):
    win.cmd.delete(0, "end")
    win.cmd.insert(0, text)
    win._command()


def _model_text(win, text):
    win.editor.delete("1.0", "end")
    win.editor.insert("1.0", text)
    win._run()


def test_command_line_draws_a_member_from_typed_points(win):
    _typed(win, "L")
    assert win.mode.get() == "Member"
    _typed(win, "0,0,0")
    _typed(win, "@100,0,0")
    assert [(n.x, n.y, n.z) for n in win.model.nodes] == [(0.0, 0.0, 0.0), (100.0, 0.0, 0.0)]
    assert [(m.i, m.j) for m in win.model.members] == [(1, 2)]
    assert win.pending == 2
    _typed(win, "1,2")  # not a point: nothing is drawn, the reason is shown
    assert "x,y,z" in win.status.cget("text")
    assert len(win.model.nodes) == 2


def test_object_snap_takes_a_member_midpoint_over_the_grid(win):
    _model_text(win, "node 1 0 0 0\nnode 2 300 0 0\nmember 1 1 2 1e7 1\n")
    win.mode.set("Node")
    x, y = _click_at(win, (150.0, 0.0, 0.0))
    assert win._on_plane(x + 2.0, y) == (150.0, 0.0, 0.0)  # grid would say 200
    win.osnap.set(False)
    assert win._on_plane(x + 2.0, y) == (200.0, 0.0, 0.0)


def test_ortho_keeps_a_drawn_line_on_an_axis(win):
    _model_text(win, "node 1 0 0 0\n")
    win.mode.set("Member")
    win.pending = 1
    win.osnap.set(False)
    win.ortho.set(True)
    x, y = _click_at(win, (300.0, 100.0, 0.0))
    assert win._on_plane(x, y) == (300.0, 0.0, 0.0)
    win._toggle_ortho()
    assert not win.ortho.get()


def test_window_and_crossing_boxes_select_differently(win):
    _model_text(win, "node 1 0 0 0\nnode 2 300 0 0\nmember 1 1 2 1e7 1\n")
    x1, y1 = _click_at(win, (0.0, 0.0, 0.0))
    x2, y2 = _click_at(win, (300.0, 0.0, 0.0))
    xm, ym = _click_at(win, (150.0, 0.0, 0.0))
    win._select_box((x1 - 5, y1 - 5), x1 + 5, y1 + 5, add=False)  # window round node 1
    assert win.sel_nodes == {1} and win.sel_members == set()
    win._select_box((xm + 5, ym - 5), xm - 5, ym + 5, add=False)  # crossing the member only
    assert win.sel_nodes == set() and win.sel_members == {1}
    win._select_box((xm + 5, ym - 5), xm - 5, ym + 5, add=False)
    win._select_box((x1 - 5, y1 - 5), x2 + 5, y2 + 5, add=False)  # window round both ends
    assert win.sel_nodes == {1, 2} and win.sel_members == {1}


def test_properties_line_and_rubber_band_show_length_and_angle(win):
    _model_text(win, "node 1 0 0 0\nnode 2 300 0 0\nmember 1 1 2 1e7 1\n")
    win.sel_members = {1}
    win.draw()
    assert "Member 1" in win.props.cget("text") and "length 300" in win.props.cget("text")
    win.sel_nodes, win.sel_members = {2}, set()
    win.draw()
    assert "Node 2" in win.props.cget("text")
    win.mode.set("Member")
    win.pending = 1
    x, y = _click_at(win, (150.0, 150.0, 0.0))
    win._hover(int(x), int(y))
    texts = [win.view.itemcget(i, "text") for i in win.view.find_withtag("rubber")
             if win.view.type(i) == "text"]  # fmt: skip
    assert texts and "cm" in texts[0] and "°" in texts[0]
    win.pending = None
    win._hover(int(x), int(y))
    assert not win.view.find_withtag("rubber")


def test_f8_and_the_window_menu_are_wired(win):
    assert win.view.bind("<F8>")  # the key is bound to the ortho toggle
    before = win.ortho.get()
    win._toggle_ortho()
    assert win.ortho.get() != before
    win._toggle_ortho()
    assert win.ortho.get() == before
    win._select_all()
    assert win.sel_nodes == {n.id for n in win.model.nodes}


def test_grid_and_storey_commands_add_to_the_model(win):
    _typed(win, "GRID 1 x 0")
    _typed(win, "GRID A y 0")
    _typed(win, "STOREY L0 0")
    _typed(win, "STOREY L1 300")
    assert [g.name for g in win.model.grids] == ["1", "A"]
    assert [(s.name, s.z) for s in win.model.storeys] == [("L0", 0.0), ("L1", 300.0)]
    _typed(win, "GRID 1 x 5")  # the name is already used: nothing is added
    assert "already" in win.status.cget("text") and len(win.model.grids) == 2
    _typed(win, "STOREY L2")
    assert "STOREY name z" in win.status.cget("text")


def test_object_snap_takes_a_grid_crossing_and_the_storey_filter_hides_the_rest(win):
    _model_text(
        win,
        "node 1 0 0 0\nnode 2 300 0 0\nnode 3 0 200 0\nnode 4 0 0 300\n"
        "member 1 1 4 2e7 1\ngrid 1 x 150\ngrid A y 0\nstorey L0 0\nstorey L1 300\n",
    )
    win.mode.set("Node")
    x, y = _click_at(win, (150.0, 0.0, 0.0))
    assert win._on_plane(x + 2.0, y) == (150.0, 0.0, 0.0)  # the crossing, not the grid (200)
    win.storey_var.set("L0")
    assert win._shown_nodes() == {1, 2, 3}
    win.storey_var.set("L1")
    assert win._shown_nodes() == {4}
    win.storey_var.set("gone")
    assert win._shown_nodes() is None and win.storey_var.get() == "all storeys"
    win.sel_nodes, win.sel_members = set(), set()
    win.draw()
    assert "storeys L0 0, L1 300" in win.props.cget("text") and "grids 1 A" in win.props.cget(
        "text"
    )


def test_array_and_merge_commands_change_the_model(win):
    _model_text(win, "node 1 0 0 0\nnode 2 100 0 0\nmember 1 1 2 1e7 1\n")
    win.sel_nodes, win.sel_members = {1, 2}, set()
    _typed(win, "AR 0,0,300 2")
    assert len(win.model.nodes) == 6 and len(win.model.members) == 3
    _model_text(win, "node 1 0 0 0\nnode 2 0 0 0\nmember 1 1 2 1e7 1\n")
    _typed(win, "MG")
    assert len(win.model.nodes) == 1 and len(win.model.members) == 0
    assert "removed 1 member" in win.status.cget("text")
    _typed(win, "MG")
    assert "No duplicate" in win.status.cget("text")
    win.sel_nodes = set()
    _typed(win, "AR 1,0,0 2")
    assert "Select the nodes" in win.status.cget("text")


def test_labels_and_colour_by_utilisation_and_section(win):
    _model_text(
        win,
        "node 1 0 0 0 fix=pin\nnode 2 100 0 0 fix=pin\nnode 3 50 0 100 load=0,0,-1000,0,0,0\n"
        "node 4 50 80 0 fix=pin\n"
        "member 1 1 3 2e7 1 Iy=10 Iz=10 section=S1\nmember 2 2 3 2e7 1 Iy=10 Iz=10 section=S2\n"
        "member 3 4 3 2e7 1 Iy=10 Iz=10 section=S2\n"
        "design allowable=1000000\n",
    )
    win.labels_var.set("both")
    win.colour_var.set("utilisation")
    win.draw()
    texts = {win.view.itemcget(i, "text") for i in win.view.find_withtag("scene")
             if win.view.type(i) == "text"}  # fmt: skip
    assert {"N1", "N3", "M1", "M2"} <= texts
    fills = {win.view.itemcget(i, "fill") for i in win.view.find_withtag("scene")
             if win.view.type(i) == "line"}  # fmt: skip
    assert "#639922" in fills  # both bars are far under the allowable stress: green
    win.colour_var.set("section")
    win.labels_var.set("no labels")
    win.draw()
    fills = {win.view.itemcget(i, "fill") for i in win.view.find_withtag("scene")
             if win.view.type(i) == "line"}  # fmt: skip
    assert len(fills & {"#8e44ad", "#d35400"}) == 2  # one colour per section


TRIPOD = (
    "node 1 0 0 0 fix=pin\nnode 2 100 0 0 fix=pin\nnode 3 50 0 100 load=0,0,-1000,0,0,0\n"
    "node 4 50 80 0 fix=pin\n"
    "member 1 1 3 2e7 1 Iy=10 Iz=10 section=S1\nmember 2 2 3 2e7 1 Iy=10 Iz=10 section=S2\n"
    "member 3 4 3 2e7 1 Iy=10 Iz=10 section=S2\n"
    "design allowable=1000000\n"
)


def _items(win, kind):
    return [i for i in win.view.find_withtag("scene") if win.view.type(i) == kind]


def test_reactions_are_arrows_and_every_internal_action_draws(win):
    _model_text(win, TRIPOD)
    win.diagram.set("reactions")
    win.draw()
    arrows = [i for i in _items(win, "line") if win.view.itemcget(i, "arrow") == "last"]
    assert len(arrows) == 3  # one per restrained node
    for choice in ("N (axial)", "Vy (shear)", "Vz (shear)", "T (torsion)", "My (bending in x-z)"):
        win.diagram.set(choice)
        win.draw()  # no error for any internal action
    win.diagram.set("no diagram")
    win.draw()


def test_deflection_scale_and_animation_change_the_dashed_shape(win):
    _model_text(win, TRIPOD)
    dashed = lambda: [i for i in _items(win, "line") if win.view.itemcget(i, "dash")]  # noqa: E731
    win.defl_pct.set(100.0)
    win.draw()
    shown = len(dashed())
    assert shown > 0
    win.defl_pct.set(0.0)
    win.draw()
    assert len(dashed()) == 0  # scale zero: no deflected shape
    win.defl_pct.set(100.0)
    win._toggle_anim()
    assert win._anim and win.anim_button.cget("text") == "Stop"
    win._t0 -= win.BOUNCE_SECONDS / 2  # half a bounce: fully deflected
    assert abs(win._anim_fraction() - 1.0) < 0.01
    win._tick()
    flows = [i for i in _items(win, "line") if win.view.itemcget(i, "dash") == "2 9"]
    assert flows  # force-flow marks on the moving members
    win.anim_kind.set("Load ramp")
    win._t0 -= 10  # long past the ramp: the load stays on
    assert win._anim_fraction() == 1.0
    win._toggle_anim()
    assert not win._anim and win.anim_button.cget("text") == "Animate"


def test_the_selected_member_shows_its_results_and_utilisation(win):
    _model_text(win, TRIPOD)
    win.sel_members = {1}
    win.draw()
    text = win.props.cget("text")
    assert " N " in text and "utilisation" in text


def test_measure_gives_distance_steps_and_angle_and_issues_are_marked(win):
    _model_text(win, "node 1 0 0 0\nnode 2 300 0 0\nnode 3 0 0 0\nmember 1 1 2 1e7 1\n")
    win.mode.set("Measure")
    win._mode_changed()
    x1, y1 = _click_at(win, (0.0, 0.0, 0.0))
    x2, y2 = _click_at(win, (300.0, 0.0, 0.0))
    win._click_measure(x1, y1)
    assert win._measure_from is not None
    win._click_measure(x2, y2)
    status = win.status.cget("text")
    assert "Distance 300" in status and "dx 300" in status and "angle 0.0°" in status
    assert win._measure_from is None and win._measure_line is not None
    win.draw()
    assert "model issue" in win.props.cget("text")  # node 3 joins no member
    rings = [i for i in win.view.find_withtag("scene") if win.view.type(i) == "oval"
             and win.view.itemcget(i, "outline")]  # fmt: skip
    assert rings  # node 3 is ringed in red


def test_saved_view_comes_back_and_the_report_is_written(win, tmp_path, monkeypatch):
    from trussiology.gui import view3d

    _model_text(win, TRIPOD)
    win.view.set_view("Top")
    monkeypatch.setattr(view3d.simpledialog, "askstring", lambda *a, **k: "Plan")
    win.save_view()
    win.view.set_view("Iso")
    assert win.view.elev != 90.0
    win.view_name.set("Plan")
    win.go_view()
    assert win.view.elev == 90.0 and win.view.azim == -90.0
    out = tmp_path / "report.xlsx"
    monkeypatch.setattr(view3d.filedialog, "asksaveasfilename", lambda **k: str(out))
    win.export_report()
    assert out.exists() and "Report written" in win.status.cget("text")


def test_chips_member_card_and_plan_follow_the_model(win):
    _model_text(win, TRIPOD)
    win._chip_set("N")
    assert win.diagram.get() == "N (axial)" and win.chip.get() == "N"
    win._chip_set("Utilisation")
    assert win.colour_var.get() == "utilisation" and win.chip.get() == "Utilisation"
    win.sel_members = {1}
    win.draw()
    assert win.card_title.cget("text") == "Member 1"
    assert win.card_rows[0][1].cget("text") == "S1"  # the section of this member
    assert win.card_peak.cget("text").startswith("N ")  # the force of the chosen result
    assert win.card_rows[5][1].cget("text") == win.combo.get()  # the case it is for
    assert len(win.plan.find_withtag("scene")) > 0  # the plan is drawn too
    win.sel_members = set()
    win.draw()
    assert win.card_title.cget("text") == "Model"


def test_tool_rail_prompt_views_and_check_clicks_follow_the_model(win, monkeypatch):
    from trussiology.gui import view3d

    _model_text(win, TRIPOD)
    win._tool("mode", "Node", "Node (N)")
    win.draw()
    active = [b for b, kind, arg in win._tool_buttons if kind == "mode" and arg == "Node"]
    assert active and active[0].cget("bg") == view3d.theme.P["accent_wash"]
    assert win.cmd_prompt.cget("text") == "Command:"
    win.pending = 1
    win.draw()
    assert win.cmd_prompt.cget("text").startswith("LINE")
    win.pending = None
    monkeypatch.setattr(view3d.simpledialog, "askstring", lambda *a, **k: "Plan")
    win.save_view()
    assert list(win.view_list.get(0, "end")) == ["Plan"]
    monkeypatch.setattr(view3d.simpledialog, "askstring", lambda *a, **k: "Top view")
    win._rename_view()
    assert list(win.view_list.get(0, "end")) == ["Top view"]
    win._delete_view()
    assert win.view_list.size() == 0
    win.solve()  # the checks need a result; TRIPOD has no bar design, so none fail
    win._select_checks("fail")
    assert win.sel_members == set()

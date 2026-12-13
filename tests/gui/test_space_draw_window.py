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
    text = " ".join(win.view.itemcget(i, "text") for i in win.view.find_withtag("tip")
                    if win.view.type(i) == "text")
    assert "Node 7" in text and "100" in text
    win._hover(0, 0)  # away from the node: the tip goes
    assert not win.view.find_withtag("tip")

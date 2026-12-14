"""The animations: joint force polygon, mechanism wobble, assembly play and the pulse."""

import time

import pytest

pytestmark = pytest.mark.gui


def _wait(app, seconds):
    end = time.perf_counter() + seconds
    while time.perf_counter() < end:
        app.update()


def test_joint_polygon_assembly_play_mechanism_and_pulse(app):
    from trussiology.core.model import Member, Node, Support, Truss
    from trussiology.gui.matrix_view import StiffnessPanel
    from trussiology.resources import resource_path

    app.open_path(resource_path("examples", "example3.truss"), example=True)
    app.run_analysis()
    app.selection = ("node", 3)
    app.refresh()
    _wait(app, 0.1)
    c = app.canvas
    assert c.find_withtag("joint")  # the polygon starts drawing at once
    _wait(app, 3.0)  # every arrow in, then the verdict
    texts = [c.itemcget(i, "text") for i in c.find_withtag("joint") if c.type(i) == "text"]
    assert any(t.startswith("Closed") for t in texts)

    app.set_tab("Stiffness matrix")
    panel = app.panel
    assert isinstance(panel, StiffnessPanel)
    panel._play()
    assert panel.playing and panel.build == 1
    _wait(app, 1.6)
    assert panel.build == 2  # stepped on by itself
    panel._play()
    assert not panel.playing

    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0), Node(3, 10, 10, Fy=-1)],
              members=[Member(1, 1, 2, 1e7, 1), Member(2, 2, 3, 1e7, 1)])
    app.load_truss(t, None, "m")
    app.run_analysis()  # a mechanism: no result, the motion is drawn instead
    app.update()
    assert app.mechanism and c.find_withtag("mechplay")
    c._play_mechanism()
    _wait(app, 0.2)
    assert c.anim_job and c.anim_kind == "mechanism" and c.find_withtag("anim")
    c._play_mechanism()
    assert c.anim_job is None

    c.pulse(100, 100, big=True)
    assert c.find_withtag("pulse")
    _wait(app, 0.4)
    assert not c.find_withtag("pulse")  # it fades away

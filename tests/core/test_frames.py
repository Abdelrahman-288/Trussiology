"""Frame elements: model rules around the solver (benchmarks are in test_benchmarks.py)."""

import json

import pytest

from trussiology.core import frame
from trussiology.core.loads import prepared
from trussiology.core.model import Member, MemberLoad, Node, Support, Truss
from trussiology.core.results import InputError
from trussiology.core.solver import solve
from trussiology.core.validation import validate
from trussiology.persistence.project_file import from_dict, load, save, to_dict

E, A, I = 2.0e7, 50.0, 800.0  # noqa: E741


def portal() -> Truss:
    """Fixed-base portal: rigid knees, a pinned end of the beam at node 3, a truss brace."""
    return Truss(
        nodes=[Node(1, 0, 0, Support.FIXED), Node(2, 0, 400, Fx=500.0), Node(3, 600, 400),
               Node(4, 600, 0, Support.FIXED)],
        members=[Member(1, 1, 2, E, A, I, frame=True), Member(2, 2, 3, E, A, I, frame=True,
                                                                hinge_j=True),
                 Member(3, 4, 3, E, A, I, frame=True), Member(4, 1, 3, E, A)],
        member_loads=[MemberLoad(2, 5.0, 8.0, case="D"), MemberLoad(2, 3.0, 3.0, case="L")],
        combo="1.35D + 1.5L")


def test_dof_layout_adds_rotation_only_at_rigid_frame_ends():
    t = portal()
    assert frame.layout(t) == [(1, 0), (1, 1), (1, 2), (2, 0), (2, 1), (2, 2), (3, 0),
                               (3, 1), (3, 2), (4, 0), (4, 1), (4, 2)]
    t.members[2].hinge_j = True  # node 3 now has only pinned frame ends and a truss bar
    assert (3, 2) not in frame.layout(t)


def test_mixed_model_matrices_end_forces_and_equilibrium():
    t = portal()
    r = solve(t)
    mx = r.matrices
    assert mx is not None
    assert [len(mx.elements[k].dofs) for k in (1, 2, 3, 4)] == [6, 5, 6, 4]
    assert mx.dof_names[:3] == ["u1", "v1", "θ1"] and len(mx.elements[1].local) == 6
    assert r.residual < 1e-6 * 500
    # every frame diagram ends where the end forces say: N(L) = N_j, V(L) = −V_j, M(L) = M_j
    for d in r.diagrams.values():
        assert d.N[-1] == pytest.approx(d.end[3], abs=1e-6)
        assert d.V[-1] == pytest.approx(-d.end[4], abs=1e-6)
        assert d.M[-1] == pytest.approx(d.end[5], abs=1e-3)
    assert r.diagrams[2].M[-1] == pytest.approx(0.0, abs=1e-6)  # the hinge carries no moment
    # global equilibrium of moments about node 1 with the loads along the beam
    L = 600.0
    q = 1.35 * (5.0 + 8.0) / 2 + 1.5 * 3.0
    load_moment = -1.35 * (5.0 * L * L / 2 + (8.0 - 5.0) * L * L / 3) - 1.5 * 3.0 * L * L / 2
    m_react = sum(t.node(k).x * ry - t.node(k).y * rx for k, (rx, ry) in r.R.items())
    total = load_moment - 1.35 * 500.0 * 400 + m_react + sum(r.Rm.values())  # node load: D
    assert abs(total) < 1e-6 * q * L * L
    assert "FRAME ELEMENTS" in r.report and "# Frame diagrams" in r.csv
    from trussiology.core.xlsx import sheets
    assert sheets(t, r)[-1][0] == "Frame diagrams"
    assert "Local k'" in "".join(text for _, text in r.steps)


def test_combination_factors_member_loads_and_frame_self_weight():
    t = portal()
    t.unit_weight = 0.1
    p = prepared(t)
    by = [(w.member, w.w1, w.w2) for w in p.member_loads]
    assert (2, 1.35 * 5.0, 1.35 * 8.0) in by and (2, 4.5, 4.5) in by
    # frames carry their own weight along them (factor of D); the truss bar at its nodes
    assert (1, 1.35 * 0.1 * A, 1.35 * 0.1 * A) in by
    t.combo = ""
    assert [w.case for w in t.member_loads if w.member == 2] == ["D", "L"]
    alone = [(w.w1, w.w2) for w in prepared(t).member_loads if w.member == 2]
    assert alone == [(5.0, 8.0), (5.0, 5.0)]  # case D and the self-weight, not case L


def test_member_load_on_a_truss_bar_is_an_input_error():
    t = portal()
    t.member_loads.append(MemberLoad(4, 1.0, 1.0))
    assert any("truss bar" in i.message for i in validate(t))
    with pytest.raises(InputError):
        solve(t)
    t.remove_member(4)
    assert all(w.member != 4 for w in t.member_loads)


def test_frame_project_round_trips_and_old_files_still_open(tmp_path, example1):
    t = portal()
    p = tmp_path / "frame.truss"
    save(t, p)
    assert load(p) == t
    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["members"][1]["hinge_j"] is True and "frame" not in data["members"][3]
    assert "member_loads" not in to_dict(example1)  # truss-only files stay as they were
    assert from_dict(to_dict(example1)) == example1
    data["members"][0]["frame"] = "yes"
    with pytest.raises(Exception, match="true or false"):
        from_dict(data)


def test_unit_conversion_scales_member_loads():
    from trussiology.core.units import unit_system
    t = portal()
    before = solve(t).diagrams[2].peak("M")[1]
    t.convert_to(unit_system("N·m"))
    assert t.member_loads[0].w1 == pytest.approx(500.0)  # 5 N/cm = 500 N/m
    assert solve(t).diagrams[2].peak("M")[1] == pytest.approx(before / 100)


def test_frame_mechanism_names_the_rotation():
    """A frame cantilever on a pin (not a fixed support) can swing: the rotation is named.
    The same element on a fixed support is stable and determinate."""
    from trussiology.core.solver import find_mechanism
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 300, 0, Fy=-10.0)],
              members=[Member(1, 1, 2, E, A, I, frame=True)])
    dofs, mode = find_mechanism(t)
    assert "Node 1 θ (rotation)" in dofs and 2 in mode
    t.nodes[0].support = Support.FIXED
    assert find_mechanism(t) == ([], {})


def test_hand_check_balances_a_rigid_joint_with_shear():
    """The method-of-joints hand check adds each frame's shear to its axial force, so a
    rigid knee still sums to zero."""
    from trussiology.core.loads import prepared as prep
    from trussiology.core.reporting import joint_check
    t = portal()
    r = solve(t)
    _, sx, sy = joint_check(prep(t), r, 2)
    assert abs(sx) < 1e-6 and abs(sy) < 1e-6

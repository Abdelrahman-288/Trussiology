"""3D model (core.space): input, checks against the 2D solver, releases, roll, errors."""


import pytest

from trussiology.core import space as sp
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.results import InputError
from trussiology.core.solver import solve as solve2

E, A = 2.0e7, 10.0


def _cantilever(frame: bool = True, roll: float = 0.0, rel: bool = False) -> sp.Space:
    nodes = [sp.SNode(1, 0.0, 0.0, 0.0, fix=sp.PRESETS["fixed"]),
             sp.SNode(2, 100.0, 0.0, 0.0, F=(0.0, 0.0, -10.0, 0.0, 0.0, 0.0))]
    m = sp.SMember(1, 1, 2, E, A, 7.7e6, 40.0, 20.0, 30.0, roll, frame,
                   rel_j=(False, True, False) if rel else (False, False, False))
    return sp.Space(nodes=nodes, members=[m])


def test_roll_90_swaps_the_bending_inertia():
    """With roll 90° the vertical load bends about the other axis (Iy instead of Iz)."""
    a = sp.solve(_cantilever(roll=0.0)).u[2][2]
    b = sp.solve(_cantilever(roll=90.0)).u[2][2]
    assert a == pytest.approx(-10 * 100**3 / (3 * E * 30.0))
    assert b == pytest.approx(-10 * 100**3 / (3 * E * 20.0))


def test_hinge_mid_span_has_zero_moment():
    """Fixed-hinged-fixed beam: the hinge at mid-span (ry released in both segments) takes no
    moment, and the rotation the hinge frees is not a DOF, so the model is stable."""
    nodes = [sp.SNode(1, 0.0, 0.0, 0.0, fix=sp.PRESETS["fixed"]),
             sp.SNode(2, 50.0, 0.0, 0.0, F=(0.0, 0.0, -10.0, 0.0, 0.0, 0.0)),
             sp.SNode(3, 100.0, 0.0, 0.0, fix=sp.PRESETS["fixed"])]
    members = [sp.SMember(1, 1, 2, E, A, 7.7e6, 40.0, 20.0, 30.0, frame=True,
                          rel_j=(False, True, False)),
               sp.SMember(2, 2, 3, E, A, 7.7e6, 40.0, 20.0, 30.0, frame=True,
                          rel_i=(False, True, False))]
    r = sp.solve(sp.Space(nodes=nodes, members=members))
    assert r.ends[1][1][4] == pytest.approx(0.0, abs=1e-6)  # My at the hinge, member 1
    assert r.ends[2][0][4] == pytest.approx(0.0, abs=1e-6)  # My at the hinge, member 2
    assert r.u[2][2] < 0.0


def test_planar_portal_matches_the_2d_solver():
    """A 3D frame in the x-y plane is the 2D portal: same displacements at every node."""
    Ic, Ib = 100.0, 50.0
    nodes = [sp.SNode(1, 0.0, 0.0, 0.0, fix=sp.PRESETS["fixed"]),
             sp.SNode(2, 0.0, 300.0, 0.0, F=(10.0, 0.0, 0.0, 0.0, 0.0, 0.0)),
             sp.SNode(3, 400.0, 300.0, 0.0),
             sp.SNode(4, 400.0, 0.0, 0.0, fix=sp.PRESETS["fixed"])]
    members = [sp.SMember(1, 1, 2, E, A, 7.7e6, 40.0, Ic, Ic, frame=True),
               sp.SMember(2, 2, 3, E, A, 7.7e6, 40.0, Ib, Ib, frame=True),
               sp.SMember(3, 3, 4, E, A, 7.7e6, 40.0, Ic, Ic, frame=True)]
    r3 = sp.solve(sp.Space(nodes=nodes, members=members))
    t = Truss(nodes=[Node(1, 0, 0, Support.FIXED), Node(2, 0, 300, Support.FREE, Fx=10.0),
                     Node(3, 400, 300, Support.FREE), Node(4, 400, 0, Support.FIXED)],
              members=[Member(1, 1, 2, E, A, Ic, frame=True),
                       Member(2, 2, 3, E, A, Ib, frame=True),
                       Member(3, 3, 4, E, A, Ic, frame=True)])
    r2 = solve2(t)
    for n in (2, 3):
        assert r3.u[n][0] == pytest.approx(r2.u[n][0], rel=1e-9)
        assert r3.u[n][1] == pytest.approx(r2.u[n][1], rel=1e-9, abs=1e-12)


def test_equilibrium_of_reactions_and_loads():
    model = sp.parse("""
node 1 0 0 0 fix=pin
node 2 500 0 0 fix=pin
node 3 250 200 300 load=10,-20,-500,0,0,0
node 4 250 -150 0 fix=pin
member 1 1 3 2e7 2
member 2 2 3 2e7 2
member 3 3 4 2e7 2
""")
    r = sp.solve(model)
    total = [0.0, 0.0, 0.0]
    for n in model.nodes:
        for k in range(3):
            total[k] += r.reactions[n.id][k] + n.F[k]
    assert all(abs(t) < 1e-6 for t in total)


def test_mechanism_is_reported_not_solved():
    model = sp.Space(nodes=[sp.SNode(1, 0.0, 0.0, 0.0, fix=sp.PRESETS["pin"]),
                            sp.SNode(2, 100.0, 0.0, 0.0, F=(0.0, 0.0, -1.0, 0.0, 0.0, 0.0)),
                            sp.SNode(3, 50.0, 0.0, 50.0)],
                     members=[sp.SMember(1, 1, 2, E, A), sp.SMember(2, 2, 3, E, A)])
    with pytest.raises(sp.SpaceUnstable, match="mechanism"):
        sp.solve(model)


def test_bad_input_names_the_problem():
    with pytest.raises(InputError, match="same number"):
        sp.solve(sp.Space(nodes=[sp.SNode(1, 0, 0, 0), sp.SNode(1, 1, 0, 0)]))
    with pytest.raises(InputError, match="existing nodes"):
        sp.solve(sp.Space(nodes=[sp.SNode(1, 0, 0, 0)], members=[sp.SMember(1, 1, 2, E, A)]))
    with pytest.raises(InputError, match="moment needs"):
        sp.solve(sp.Space(nodes=[sp.SNode(1, 0, 0, 0, F=(0, 0, 0, 1.0, 0, 0)),
                                 sp.SNode(2, 1, 0, 0, fix=sp.PRESETS["fixed"])],
                          members=[sp.SMember(1, 1, 2, E, A)]))


def test_text_input_round_trip_and_line_errors():
    text = "node 1 0 0 3 fix=pin load=0,0,-5,0,0,0\nnode 2 1 0 0 fix=-x--x-\n" \
           "member 1 1 2 2e7 1 frame G=7.7e6 J=3 Iy=2 Iz=4 roll=30 relJ=--r\n"
    model = sp.parse(text)
    assert sp.parse(sp.to_text(model)) == model
    assert model.members[0].rel_j == (False, False, True)
    with pytest.raises(InputError, match="Line 2"):
        sp.parse("node 1 0 0 0\nnode 2 1 0 zero\n")
    with pytest.raises(InputError, match="unknown line"):
        sp.parse("beam 1 1 2")


def test_frame_member_needs_torsion_and_bending_constants():
    model = sp.Space(nodes=[sp.SNode(1, 0, 0, 0, fix=sp.PRESETS["fixed"]),
                            sp.SNode(2, 1, 0, 0)],
                     members=[sp.SMember(1, 1, 2, E, A, frame=True)])
    with pytest.raises(InputError, match="must be positive"):
        sp.solve(model)



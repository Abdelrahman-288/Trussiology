"""Inclined rollers, temperature, settlement and buckling, checked against independent results."""

import math

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.validation import Severity, validate

E, A = 2e7, 1.0


def triangle(sup2: Support, angle: float = 0.0, rot: float = 0.0, load=(0.0, -100.0)):
    """Pin at node 1, roller at node 2, load at node 3; the whole truss rotated by rot°."""
    c, s = math.cos(math.radians(rot)), math.sin(math.radians(rot))

    def r(x, y):
        return c * x - s * y, s * x + c * y

    fx, fy = r(*load)
    t = Truss()
    t.nodes = [Node(1, *r(0, 0), Support.NORMAL), Node(2, *r(10, 0), sup2,
                                                      support_angle=angle),
               Node(3, *r(5, 4), Fx=fx, Fy=fy)]
    t.members = [Member(1, 1, 2, E, A), Member(2, 2, 3, E, A), Member(3, 1, 3, E, A)]
    return t


def test_inclined_at_0_and_90_match_the_plain_rollers():
    a, b = solve(triangle(Support.INCLINED, 0.0)), solve(triangle(Support.ROLLER_Y))
    assert a.P == pytest.approx(b.P) and a.u[2] == pytest.approx(b.u[2], abs=1e-15)


def test_inclined_at_90_matches_roller_x():
    def tri(sup, angle=0.0):
        t = Truss()
        t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 0, 8, sup, support_angle=angle),
                   Node(3, 5, 4, Fx=30.0, Fy=-100.0)]
        t.members = [Member(1, 1, 2, E, A), Member(2, 2, 3, E, A), Member(3, 1, 3, E, A)]
        return t

    assert solve(tri(Support.INCLINED, 90.0)).P == pytest.approx(solve(tri(Support.ROLLER_X)).P)


def test_inclined_roller_equals_a_rotated_truss():
    plain = solve(triangle(Support.ROLLER_Y))
    rotated = solve(triangle(Support.INCLINED, 30.0, rot=30.0))
    assert rotated.P == pytest.approx(plain.P, rel=1e-9)
    c, s = math.cos(math.radians(30)), math.sin(math.radians(30))
    u, v = plain.u[3]
    assert rotated.u[3] == pytest.approx((c * u - s * v, s * u + c * v), rel=1e-9)
    # the reaction at the inclined roller is normal to its surface
    rx, ry = rotated.R[2]
    assert rx * c + ry * s == pytest.approx(0.0, abs=1e-9)


def test_load_into_an_inclined_surface_is_an_error():
    t = triangle(Support.INCLINED, 30.0)
    t.node(2).Fy = -10.0
    assert any(i.severity == Severity.ERROR and "inclined" in i.message for i in validate(t))


def bar(sup_j=Support.NORMAL):
    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, sup_j)]
    t.members = [Member(1, 1, 2, E, A, alpha=1.2e-5, dT=40.0)]
    return t


def test_heated_bar_between_pins():
    r = solve(bar())
    assert r.P[1] == pytest.approx(-E * A * 1.2e-5 * 40.0)
    assert r.u[2] == (0.0, 0.0)


def test_heated_bar_free_to_expand_has_no_force():
    plain = solve(triangle(Support.ROLLER_Y, load=(0.0, -1.0)))
    t = triangle(Support.ROLLER_Y, load=(0.0, -1.0))
    t.members[0].alpha, t.members[0].dT = 1e-5, 50.0  # determinate: no thermal force
    r = solve(t)
    assert r.P == pytest.approx(plain.P)
    assert r.u[2][0] - plain.u[2][0] == pytest.approx(1e-5 * 50.0 * 10, rel=1e-9)


def test_settlement():
    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.NORMAL, settle_u=0.01)]
    t.members = [Member(1, 1, 2, E, A)]
    assert solve(t).P[1] == pytest.approx(E * A / 10 * 0.01)
    det = triangle(Support.ROLLER_Y, load=(0.0, 0.0))
    det.node(2).settle_v = -0.05  # determinate: moves, no forces
    det.node(3).Fy = 0.0
    r = solve(det)
    assert all(abs(p) < 1e-6 for p in r.P.values())
    assert r.u[2][1] == pytest.approx(-0.05)


def test_settlement_in_a_free_direction_is_an_error():
    t = triangle(Support.ROLLER_Y)
    t.node(2).settle_u = 0.1
    assert any("free direction" in i.message for i in validate(t))


def test_buckling():
    r = solve(triangle(Support.ROLLER_Y))
    comp = [k for k, p in r.P.items() if p < 0]
    assert comp and set(r.buckling) == set(comp)
    k = comp[0]
    t = triangle(Support.ROLLER_Y)
    m = t.member(k)
    L = math.dist((t.node(m.i).x, t.node(m.i).y), (t.node(m.j).x, t.node(m.j).y))
    pcr = math.pi**2 * E * (A**2 / (4 * math.pi)) / L**2
    assert r.buckling[k][0] == pytest.approx(pcr)
    assert r.buckling[k][1] == pytest.approx(-r.P[k] / pcr)

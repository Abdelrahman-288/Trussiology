"""Benchmarks with closed-form answers from the mechanics of materials (listed in the README).

Each test builds the textbook structure and compares the solver with the hand formula.
"""

import math

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.templates import make

E, A, P = 2.0e7, 1.5, 1000.0


def test_two_bar_symmetric_truss():
    """Two equal bars at θ to the horizontal carry a load P: N = P/(2 sin θ),
    δ = P·L / (2·E·A·sin²θ)."""
    a, h = 4.0, 3.0
    L, s = math.hypot(a, h), h / math.hypot(a, h)
    t = Truss(nodes=[Node(1, -a, 0, Support.NORMAL), Node(2, a, 0, Support.NORMAL),
                     Node(3, 0, -h, Fy=-P)],
              members=[Member(1, 1, 3, E, A), Member(2, 2, 3, E, A)])
    r = solve(t)
    assert r.P[1] == pytest.approx(P / (2 * s)) and r.P[2] == pytest.approx(P / (2 * s))
    assert -r.u[3][1] == pytest.approx(P * L / (2 * E * A * s**2))


@pytest.mark.parametrize("theta", [20.0, 30.0, 45.0])
def test_three_bar_statically_indeterminate(theta):
    """Classic three-bar problem (Timoshenko, Strength of Materials): a vertical bar of
    length h and two bars at θ to it, same EA, load P at the joint.
    N_mid = P/(1 + 2cos³θ), N_side = P·cos²θ/(1 + 2cos³θ), δ = P·h/(EA·(1 + 2cos³θ))."""
    h, c = 5.0, math.cos(math.radians(theta))
    w = h * math.tan(math.radians(theta))
    t = Truss(nodes=[Node(1, -w, 0, Support.NORMAL), Node(2, 0, 0, Support.NORMAL),
                     Node(3, w, 0, Support.NORMAL), Node(4, 0, -h, Fy=-P)],
              members=[Member(1, 1, 4, E, A), Member(2, 2, 4, E, A), Member(3, 3, 4, E, A)])
    r = solve(t)
    d = 1 + 2 * c**3
    assert r.P[2] == pytest.approx(P / d)
    assert r.P[1] == pytest.approx(P * c**2 / d) and r.P[3] == pytest.approx(P * c**2 / d)
    assert -r.u[4][1] == pytest.approx(P * h / (E * A * d))
    assert r.determinacy == "Statically indeterminate (degree 1)"


def test_restrained_bar_heated():
    """A bar held between two walls and heated by ΔT: P = −E·A·α·ΔT, no movement."""
    alpha, dT = 1.2e-5, 40.0
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.NORMAL)],
              members=[Member(1, 1, 2, E, A, alpha=alpha, dT=dT)])
    r = solve(t)
    assert r.P[1] == pytest.approx(-E * A * alpha * dT)
    assert r.sigma[1] == pytest.approx(-E * alpha * dT)


def test_pratt_method_of_sections():
    """Pratt truss, 6 panels of 2, height h, P at each top node. Cutting panel 2–3 and taking
    moments about the top node at x = 4: N_bottom = M(4)/h = (2.5P·4 − P·2)/h = 8P/h."""
    h = 3.0
    t = Truss()
    make("Pratt", 12.0, h, 6, E, A, t)
    for n in t.nodes:
        if n.y > 0:
            n.Fy = -P
    r = solve(t)
    chord = next(m for m in t.members if {(t.node(m.i).x, t.node(m.i).y),
                                          (t.node(m.j).x, t.node(m.j).y)} == {(4, 0), (6, 0)})
    assert r.P[chord.id] == pytest.approx(8 * P / h)


def test_euler_buckling_load():
    """Pinned-pinned strut: P_cr = π²EI/(KL)²; K = 0.5 gives four times the load."""
    I = 0.2  # noqa: E741
    for K, factor in ((1.0, 1.0), (0.5, 4.0)):
        t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y,
                                                             Fx=-P)],
                  members=[Member(1, 1, 2, E, A, I, K=K)])
        r = solve(t)
        assert r.buckling[1][0] == pytest.approx(factor * math.pi**2 * E * I / 100)

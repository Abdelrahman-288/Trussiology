"""Checks by methods other than the app's own code paths.

- Determinate trusses: forces from the method of joints (an equilibrium matrix, no E or A);
  displacement by virtual work, δ = Σ N·n·L / (E·A).
- EN 1993-1-1: the published worked example 6.7 of the Designers' Guide to EN 1993-1-1
  (244.5 × 10 CHS, S355, 4 m, pinned), as reproduced by the SDC Verifier benchmark:
  N_cr = 6571 kN, λ̄ = 0.63, χ = 0.88, N_b,Rd = 2297 kN for N_Ed = 1630 kN.
- Moving loads: each vehicle position applied as real nodal loads (lever rule) and solved.
"""

import math

import numpy as np
import pytest

from trussiology.core.checks import EC3, chi, curve_for, strength_ratio
from trussiology.core.geometry import length
from trussiology.core.influence import deck_nodes, influence, moving_load
from trussiology.core.model import Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.templates import make


def joints(t: Truss) -> dict[int, float]:
    """Member forces from ΣFx = ΣFy = 0 at every node; unknowns: forces and reactions."""
    idx = {n.id: k for k, n in enumerate(t.nodes)}
    cols: list[np.ndarray] = []
    for m in t.members:
        a, b = t.node(m.i), t.node(m.j)
        L = math.hypot(b.x - a.x, b.y - a.y)
        c, s = (b.x - a.x) / L, (b.y - a.y) / L
        col = np.zeros(2 * len(t.nodes))
        col[2 * idx[a.id]], col[2 * idx[a.id] + 1] = c, s  # tension pulls a towards b
        col[2 * idx[b.id]], col[2 * idx[b.id] + 1] = -c, -s
        cols.append(col)
    for n in t.nodes:
        for d, held in enumerate(n.support.restrained):
            if held:
                col = np.zeros(2 * len(t.nodes))
                col[2 * idx[n.id] + d] = 1.0
                cols.append(col)
    A = np.column_stack(cols)
    F = np.array([v for n in t.nodes for v in (n.Fx, n.Fy)])
    assert A.shape[0] == A.shape[1], "determinate trusses only"
    x = np.linalg.solve(A, -F)
    return {m.id: float(x[k]) for k, m in enumerate(t.members)}


@pytest.mark.parametrize("kind,panels", [("Pratt", 6), ("Howe", 8), ("Warren", 5),
                                         ("Fink", 3)])
def test_matches_an_independent_solver(kind: str, panels: int) -> None:
    t = Truss()
    make(kind, 16, 3, panels, 2.1e7, 12.0, t)
    for n in t.nodes:
        if n.support == Support.FREE:
            n.Fy, n.Fx = -1000.0 - 37 * n.id, 120.0 if n.y > 0 else 0.0
    res = solve(t)
    N = joints(t)
    for k, p in N.items():
        assert res.P[k] == pytest.approx(p, abs=1e-9 * max(map(abs, N.values())))
    # virtual work: unit downward load at the most displaced node
    nid = max(res.u, key=lambda k: abs(res.u[k][1]))
    unit = Truss(nodes=[Node(n.id, n.x, n.y, n.support) for n in t.nodes], members=t.members)
    unit.node(nid).Fy = -1.0
    n_ = joints(unit)
    delta = sum(N[m.id] * n_[m.id] * length(t, m) / (m.E * m.A) for m in t.members)
    assert -res.u[nid][1] == pytest.approx(delta, rel=1e-9)


def test_spring_support_independent() -> None:
    # a determinate truss on a vertical spring: forces as if rigid, the node sinks R/k
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    right = next(n for n in t.nodes if n.support == Support.ROLLER_Y)
    for n in t.nodes:
        if n.y == 0 and n.support == Support.FREE:
            n.Fy = -10.0
    rigid = solve(t)
    right.support, right.ky = Support.FREE, 5e3
    right.Fy = 0.0
    sprung = solve(t)
    for k, p in rigid.P.items():
        assert sprung.P[k] == pytest.approx(p, abs=1e-9)
    R = rigid.R[right.id][1]
    assert sprung.u[right.id][1] == pytest.approx(-R / 5e3)


def test_ec3_against_a_worked_example() -> None:
    E, A, I, fy, L = 210000.0, 7370.0, 50.73e6, 355.0, 4000.0  # N, mm  # noqa: E741, N806
    assert curve_for("Tube 244.5×10") == "a"  # hot-finished CHS: curve a, α = 0.21
    ncr = math.pi**2 * E * I / L**2
    assert ncr / 1e3 == pytest.approx(6571, abs=1)
    lam = math.sqrt(A * fy / ncr)
    assert lam == pytest.approx(0.63, abs=0.005)
    assert chi(lam, "a") == pytest.approx(0.88, abs=0.005)
    nb_rd = chi(lam, "a") * A * fy
    assert nb_rd / 1e3 == pytest.approx(2297, rel=0.005)
    assert strength_ratio(E, A, I, L, -1630e3, fy, EC3, "a") == pytest.approx(1630 / 2297,
                                                                              rel=0.005)
    assert strength_ratio(E, A, I, L, 1630e3, fy, EC3, "a") == pytest.approx(1630 / 2616,
                                                                             rel=0.005)


def _bridge() -> tuple[Truss, list[int]]:
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    return t, deck_nodes(t, "bottom")


def _direct(t: Truss, deck: list[int], loads: list[tuple[float, float]]) -> dict[int, float]:
    """Put each load (P, x) on the two deck nodes either side by the lever rule; solve."""
    xs = [t.node(k).x for k in deck]
    for n in t.nodes:
        n.Fx = n.Fy = 0.0
    for p, x in loads:
        if not xs[0] <= x <= xs[-1]:
            continue
        k = max(i for i in range(len(xs) - 1) if xs[i] <= x) if x < xs[-1] else len(xs) - 2
        f = (x - xs[k]) / (xs[k + 1] - xs[k])
        for nid, share in ((deck[k], 1 - f), (deck[k + 1], f)):
            n = t.node(nid)
            if not n.support.restrained[1]:
                n.Fy -= p * share
    return solve(t).P if any(n.Fy for n in t.nodes) else {m.id: 0.0 for m in t.members}


def test_influence_line_against_direct_solves() -> None:
    t, deck = _bridge()
    lines = influence(t, deck)
    xs = [t.node(k).x for k in deck]
    for x in (0.7, 3.3, 5.0, 9.9):  # between nodes
        direct = _direct(t, deck, [(1.0, x)])
        for k, line in lines.items():
            expect = float(np.interp(x, xs, line))
            assert direct[k] == pytest.approx(expect, abs=1e-9)


def test_moving_load_against_direct_placement() -> None:
    t, deck = _bridge()
    axles = [(100.0, 0.0), (150.0, 4.3), (150.0, 8.6)]
    result = moving_load(t, deck, axles)
    best = {k: (0.0, 0.0) for k in result}
    xs = [t.node(k).x for k in deck]
    fronts = [x / 20 for x in range(0, 20 * 21 + 1)] + [x + d for x in xs for _, d in axles]
    for front in fronts:  # every 5 cm, and every axle exactly on every node
        forces = _direct(t, deck, [(p, front - d) for p, d in axles])
        for k, f in forces.items():
            best[k] = (max(best[k][0], f), min(best[k][1], f))
    for k, (hi, _xhi, lo, _xlo) in result.items():
        assert hi == pytest.approx(best[k][0], abs=1e-6)
        assert lo == pytest.approx(best[k][1], abs=1e-6)

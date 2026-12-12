"""Stability features: buckling modes, P-Δ, tension/compression-only members, persistence."""

import math

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.results import NotConverged, UnstableStructure
from trussiology.core.solver import solve
from trussiology.core.stability import buckling_modes
from trussiology.persistence.project_file import ProjectFileError, from_dict, to_dict

E, A, I, L = 2.0e7, 1.0e6, 100.0, 300.0


def column(n: int, base: Support, top: Support) -> Truss:
    """A vertical column of n frame elements from (0, 0) up to (0, L); hinges at the ends
    where a pin or a roller holds the column."""
    nodes = [Node(k + 1, 0.0, L * k / n) for k in range(n + 1)]
    nodes[0].support, nodes[-1].support = base, top
    members = [Member(k + 1, k + 1, k + 2, E, A, I, frame=True,
                      hinge_i=k == 0 and base == Support.NORMAL,
                      hinge_j=k == n - 1 and top in (Support.ROLLER_X, Support.NORMAL))
               for k in range(n)]
    return Truss(nodes=nodes, members=members)


def test_buckling_mode_shape_is_the_half_sine_of_a_pinned_column():
    """The first pinned-pinned mode is sin(πy/L); the drawn shape must follow it."""
    t = column(10, Support.NORMAL, Support.ROLLER_X)
    (mode,) = buckling_modes(t, 1, {m.id: -1.0 for m in t.members})
    assert mode.load_factor == pytest.approx(math.pi**2 * E * I / L**2, rel=1e-4)
    for n in t.nodes[1:-1]:
        assert abs(mode.u[n.id][0]) == pytest.approx(
            math.sin(math.pi * n.y / L), abs=2e-3)


def test_no_buckling_without_compression():
    """A tensioned column has no buckling load factor."""
    t = column(4, Support.FIXED, Support.FREE)
    t.nodes[-1].Fx = 5.0
    t.nodes[-1].Fy = 100.0  # pulls the column in tension
    assert buckling_modes(t) == []


def test_slender_truss_is_not_a_mechanism():
    """Known issue from Phase 1: a truss with span/depth 1000 was flagged as a mechanism
    in some geometries. This one is stable and must solve."""
    span, dep, bays = 1000.0, 1.0, 4
    bot = [Node(k + 1, span * k / bays, 0.0) for k in range(bays + 1)]
    top = [Node(bays + 2 + k, span * k / bays, dep) for k in range(bays + 1)]
    bot[0].support, bot[-1].support = Support.NORMAL, Support.ROLLER_Y
    mems: list[Member] = []
    for k in range(bays):
        mems.append(Member(len(mems) + 1, bot[k].id, bot[k + 1].id, 2e7, 10.0))
        mems.append(Member(len(mems) + 1, top[k].id, top[k + 1].id, 2e7, 10.0))
    for k in range(bays):
        a, b = (bot[k], top[k + 1]) if k % 2 == 0 else (top[k], bot[k + 1])
        mems.append(Member(len(mems) + 1, a.id, b.id, 2e7, 10.0))
    for k in range(bays + 1):
        mems.append(Member(len(mems) + 1, bot[k].id, top[k].id, 2e7, 10.0))
    top[bays // 2].Fy = -100.0
    r = solve(Truss(nodes=bot + top, members=mems))
    assert max(abs(p) for p in r.P.values()) > 0


def test_pdelta_reports_the_amplification():
    t = column(10, Support.FIXED, Support.FREE)
    t.nodes[-1].Fx, t.nodes[-1].Fy = 10.0, -2000.0
    t.second_order = True
    r = solve(t)
    text = next(text for title, text in r.steps if title == "P-Δ (second order)")
    assert "Converged after" in text and "amplification" in text
    assert r.u[11][0] > 0.045  # the first-order tip sway is 0.045 cm: P adds to it


def test_pdelta_above_the_critical_load_says_so():
    """A cantilever loaded past its Euler load P_cr = π²EI/(4L²) cannot converge."""
    t = column(10, Support.FIXED, Support.FREE)
    t.nodes[-1].Fx, t.nodes[-1].Fy = 10.0, -1.2 * math.pi**2 * E * I / (4 * L * L)
    t.second_order = True
    with pytest.raises(NotConverged, match="critical load"):
        solve(t)


def test_braced_panel_that_cannot_settle_says_so(monkeypatch):
    from trussiology.core import stability

    a = 300.0
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, a, 0, Support.ROLLER_Y),
                     Node(3, a, a), Node(4, 0, a, Fx=1000.0)],
              members=[Member(1, 1, 2, 2e7, 10.0), Member(2, 2, 3, 2e7, 10.0),
                       Member(3, 3, 4, 2e7, 10.0), Member(4, 4, 1, 2e7, 10.0),
                       Member(5, 1, 3, 2e7, 10.0, only="tension"),
                       Member(6, 2, 4, 2e7, 10.0, only="tension")])
    monkeypatch.setattr(stability, "MAX_CYCLES", 0)
    with pytest.raises(NotConverged, match="do not settle"):
        solve(t)


def test_slack_members_are_listed_and_carry_nothing():
    a = 300.0
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, a, 0, Support.ROLLER_Y),
                     Node(3, a, a), Node(4, 0, a, Fx=1000.0)],
              members=[Member(1, 1, 2, 2e7, 10.0), Member(2, 2, 3, 2e7, 10.0),
                       Member(3, 3, 4, 2e7, 10.0), Member(4, 4, 1, 2e7, 10.0),
                       Member(5, 1, 3, 2e7, 10.0, only="tension"),
                       Member(6, 2, 4, 2e7, 10.0, only="tension")])
    r = solve(t)
    assert r.slack == [6] and r.P[6] == 0.0
    assert r.matrices is not None and all(v == 0.0 for row in r.matrices.elements[6].ke
                                          for v in row)
    assert r.P[5] == pytest.approx(math.sqrt(2) * 1000.0)


def test_only_and_second_order_round_trip_and_old_files_open():
    t = column(2, Support.FIXED, Support.FREE)
    t.members[0].only = "compression"
    t.second_order = True
    back = from_dict(to_dict(t))
    assert back.members[0].only == "compression" and back.second_order
    old = to_dict(column(2, Support.FIXED, Support.FREE))
    assert "only" not in old["members"][0] and "second_order" not in old
    assert from_dict(old).second_order is False


def test_bad_only_value_is_a_file_error():
    data = to_dict(column(2, Support.FIXED, Support.FREE))
    data["members"][0]["only"] = "both"
    with pytest.raises(ProjectFileError, match="tension or compression"):
        from_dict(data)


def test_mechanism_still_reported_when_slack_members_leave_it_unstable():
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 300, 0, Support.ROLLER_Y),
                     Node(3, 300, 300, Fx=1.0), Node(4, 0, 300)],
              members=[Member(1, 1, 2, 2e7, 10.0), Member(2, 2, 3, 2e7, 10.0),
                       Member(3, 3, 4, 2e7, 10.0, only="tension"),
                       Member(4, 4, 1, 2e7, 10.0)])
    with pytest.raises(UnstableStructure):
        solve(t)

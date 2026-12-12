"""The large-model solver against the dense solver, and its pieces (band factor, ordering)."""

from __future__ import annotations

import numpy as np
import pytest

from trussiology.core import solver, sparse
from trussiology.core.model import Member, MemberLoad, Node, Support, Truss
from trussiology.core.results import InputError, UnstableStructure
from trussiology.core.units import N_CM


def grid(nodes: int, frames: bool) -> Truss:
    """A braced grid, pinned along the bottom and loaded along the top (as scripts/time_models
    builds it), with rigid horizontals and verticals when frames is True."""
    ny = max(2, round((nodes / 3) ** 0.5))
    nx = max(2, round(nodes / ny))
    t = Truss(units=N_CM)
    t.nodes = [Node(j * nx + i + 1, 100.0 * i, 100.0 * j,
                    Support.NORMAL if j == 0 else Support.FREE,
                    Fx=10.0 if j == ny - 1 else 0.0, Fy=-100.0 if j == ny - 1 else 0.0)
               for j in range(ny) for i in range(nx)]
    pairs = [(j * nx + i + 1, j * nx + i + 2) for j in range(ny) for i in range(nx - 1)]
    pairs += [(j * nx + i + 1, (j + 1) * nx + i + 1) for j in range(ny - 1) for i in range(nx)]
    straight = len(pairs)
    pairs += [(j * nx + i + 1, (j + 1) * nx + i + 2) for j in range(ny - 1)
              for i in range(nx - 1)]
    t.members = [Member(k + 1, a, b, 2.0e7, 20.0, 150.0, frame=frames and k < straight)
                 for k, (a, b) in enumerate(pairs)]
    return t


def assert_same(a: solver.Result, b: solver.Result) -> None:
    scale = max(abs(v) for uv in a.u.values() for v in uv) or 1.0
    for k in a.u:
        assert a.u[k][0] == pytest.approx(b.u[k][0], abs=1e-12 * scale)
        assert a.u[k][1] == pytest.approx(b.u[k][1], abs=1e-12 * scale)
    pmax = max((abs(p) for p in a.P.values()), default=1.0) or 1.0
    for k in a.P:
        assert a.P[k] == pytest.approx(b.P[k], abs=1e-10 * pmax)
    for k in a.R:
        assert a.R[k][0] == pytest.approx(b.R[k][0], abs=1e-9 * pmax)
        assert a.R[k][1] == pytest.approx(b.R[k][1], abs=1e-9 * pmax)
    assert a.determinacy == b.determinacy


def test_sparse_matches_dense_on_the_benchmark_examples(example1: Truss,
                                                        example2: Truss) -> None:
    for t in (example1, example2):
        assert_same(solver.solve(t), sparse.solve_large(t))


@pytest.mark.parametrize("frames", [False, True])
def test_sparse_matches_dense_on_braced_grids(frames: bool) -> None:
    t = grid(60, frames)
    assert_same(solver.solve(t), sparse.solve_large(t))


def test_sparse_matches_dense_on_a_portal_with_member_loads_hinge_and_settlement() -> None:
    t = Truss(units=N_CM, nodes=[
        Node(1, 0, 0, Support.FIXED, settle_u=0.02),
        Node(2, 0, 400, Support.FREE, Fx=5.0),
        Node(3, 600, 400, Support.FREE),
        Node(4, 600, 0, Support.FIXED),
        Node(5, 300, 400, Support.FREE, kx=50.0, ky=0.0),
    ], members=[
        Member(1, 1, 2, 2.0e7, 20.0, 1000.0, alpha=1.2e-5, dT=30.0, frame=True),
        Member(2, 2, 3, 2.0e7, 25.0, 1500.0, frame=True, hinge_j=True),
        Member(3, 3, 4, 2.0e7, 20.0, 1000.0, frame=True),
        Member(4, 2, 5, 2.0e7, 20.0, 1000.0, frame=True),
        Member(5, 5, 3, 2.0e7, 20.0, 1000.0),
    ], member_loads=[MemberLoad(2, 0.5, 1.5, angle=-90.0)])
    assert_same(solver.solve(t), sparse.solve_large(t))


def test_band_factor_matches_numpy_across_block_boundaries() -> None:
    rng = np.random.default_rng(7)
    n, b = 300, 9  # spans three blocks of 128 columns
    A = np.zeros((n, n))
    for i in range(n):
        for k in range(1, b + 1):
            if i - k >= 0:
                A[i, i - k] = A[i - k, i] = rng.uniform(-1, 1)
    A += np.diag(np.full(n, 2.0 * b))  # diagonally dominant, so positive definite
    band = np.zeros((n, b + 1))
    for i in range(n):
        for k in range(b + 1):
            if i - k >= 0:
                band[i, k] = A[i, i - k]
    assert sparse._factor(band) is None
    rhs = rng.uniform(-1, 1, n)
    assert sparse._solve_band(band, rhs) == pytest.approx(np.linalg.solve(A, rhs), rel=1e-10)


def test_rcm_is_a_permutation_and_keeps_grid_bandwidth_small() -> None:
    t = grid(120, False)
    pos = {nid: k for k, nid in enumerate(n.id for n in t.nodes)}
    rows = np.array([pos[m.i] for m in t.members] + [pos[m.j] for m in t.members], dtype=np.intp)
    cols = np.array([pos[m.j] for m in t.members] + [pos[m.i] for m in t.members], dtype=np.intp)
    perm = sparse._rcm(len(t.nodes), rows, cols)
    assert sorted(perm.tolist()) == list(range(len(t.nodes)))
    inv = np.empty_like(perm)
    inv[perm] = np.arange(len(perm))
    assert int(np.abs(inv[rows] - inv[cols]).max()) < len(t.nodes) // 4


def test_three_thousand_nodes_solve_with_small_residual() -> None:
    r = sparse.solve_large(grid(3000, False))
    assert r.residual < 1e-6
    assert "band width" in r.steps[0][1]


def test_a_mechanism_is_reported() -> None:
    t = Truss(units=N_CM, nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y),
                                 Node(3, 5, 5, Support.FREE, Fy=-1.0)],
              members=[Member(1, 1, 2, 2.0e7, 1.0), Member(2, 2, 3, 2.0e7, 1.0)])
    with pytest.raises(UnstableStructure):
        sparse.solve_large(t)


def test_node_lookup_stays_right_after_edits() -> None:
    t = grid(12, False)
    assert t.node(5).id == 5
    t.nodes.reverse()  # the cached position is now stale: must still find the right node
    assert t.node(5).id == 5 and t.node(5) is next(n for n in t.nodes if n.id == 5)
    t.remove_node(5)
    with pytest.raises(KeyError):
        t.node(5)


def test_unsupported_models_are_input_errors() -> None:
    t = grid(12, False)
    t.nodes[-1].support = Support.INCLINED
    t.nodes[-1].support_angle = 30.0
    with pytest.raises(InputError, match="inclined rollers"):
        sparse.solve_large(t)

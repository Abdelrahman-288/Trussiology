import pytest

from tests.conftest import A1
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import UnstableStructure, solve
from trussiology.core.units import N_M

rel = 0.01


def test_example1(example1):
    r = solve(example1)
    u2, v2 = r.u[2]
    assert u2 == pytest.approx(8.28e-4, rel=rel)
    assert v2 == pytest.approx(-1.81e-4, rel=rel)
    assert r.R[1] == pytest.approx((-50, -33.39), rel=rel)
    assert r.R[3][0] == pytest.approx(0, abs=1e-9)
    assert r.R[3][1] == pytest.approx(33.39, rel=rel)
    # Spec text says -60.2 (compression); its own step-9 formula, displacements and
    # reactions give tension, matching the lecture's +1228. See README "Decisions".
    assert r.P[1] == pytest.approx(60.2, rel=rel)
    assert r.sigma[1] == pytest.approx(1228, rel=rel)
    assert r.P[2] == pytest.approx(-33.4, rel=rel)
    assert r.sigma[2] == pytest.approx(-680, rel=rel)
    assert len(r.steps) == 2 + 5  # two members, then steps 6-10
    assert r.unstable_dofs == []
    assert "8.28 × 10⁻⁴" in r.report
    assert "8.28" in r.csv and "e-04" in r.csv


def test_example1_in_si():
    t = Truss(
        units=N_M,
        nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 0.12, 0.08, Fx=50),
               Node(3, 0.12, 0, Support.NORMAL)],
        members=[Member(1, 1, 2, 3e11, 4.91e-6), Member(2, 2, 3, 3e11, 4.91e-6)],
    )
    u2, v2 = solve(t).u[2]
    assert u2 == pytest.approx(8.28e-6, rel=rel)
    assert v2 == pytest.approx(-1.81e-6, rel=rel)


def test_unit_conversion_matches(example1):
    example1.convert_to(N_M)
    assert example1.members[0].A == pytest.approx(A1 * 1e-4)
    assert solve(example1).u[2][0] == pytest.approx(8.28e-6, rel=rel)


def test_example2(example2):
    r = solve(example2)
    assert r.u[2][1] == pytest.approx(-0.12, rel=rel)
    for k in (1, 2):
        assert r.P[k] == pytest.approx(5000, rel=rel)
        assert r.sigma[k] == pytest.approx(10000, rel=rel)


def test_mechanism_single_pin():
    t = Truss(
        nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0), Node(3, 10, 10, Fy=-5)],
        members=[Member(1, 1, 2, 1e7, 1), Member(2, 2, 3, 1e7, 1)],
    )
    with pytest.raises(UnstableStructure) as exc:
        solve(t)
    assert exc.value.unstable_dofs
    assert any("Node 3" in d for d in exc.value.unstable_dofs)


def test_result_keeps_the_method_matrices(example1):
    import numpy as np

    from trussiology.core.solver import assemble

    res = solve(example1)
    mx = res.matrices
    assert mx is not None
    K = np.array(mx.K)
    assert np.allclose(K, K.T)
    assert np.allclose(K, assemble(example1))
    assert mx.dof_names[:2] == ["u1", "v1"]
    assert sorted(mx.elements) == [m.id for m in example1.members]
    assert np.allclose(np.array(mx.K)[np.ix_(mx.free, mx.free)] @ np.array(mx.U)[mx.free],
                       np.array(mx.F)[mx.free])

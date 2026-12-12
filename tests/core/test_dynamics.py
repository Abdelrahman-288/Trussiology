"""Phase 3 feature checks: mass matrices, nodal masses, modal analysis, EN 1998-1 spectrum,
and the optional mass key in project files."""


import numpy as np
import pytest

from trussiology.core.dynamics import mass_matrix, modal
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.results import InputError, UnstableStructure
from trussiology.core.spectrum import Spectrum, combine
from trussiology.core.units import N_CM, N_M
from trussiology.persistence import project_file

RHO, G = 7850.0, 9.80665


def _bar(frame: bool, hinge_i: bool = False, hinge_j: bool = False) -> Truss:
    t = Truss(units=N_M, unit_weight=RHO * G)
    t.nodes = [Node(1, 0.0, 0.0), Node(2, 3.0, 4.0)]
    t.members = [
        Member(1, 1, 2, 2.0e11, 0.01, 1.0e-4, frame=frame, hinge_i=hinge_i, hinge_j=hinge_j)
    ]
    return t


def _total_x(M: np.ndarray, truss: Truss) -> float:
    from trussiology.core import frame as fr

    r = np.array([1.0 if d == 0 else 0.0 for _, d in fr.layout(truss)])
    return float(r @ M @ r)


@pytest.mark.parametrize("frame", [False, True])
def test_consistent_mass_total_is_rho_A_L(frame):
    """Consistent mass of one element (truss or frame): rigid translation carries ρAL."""
    t = _bar(frame)
    assert _total_x(mass_matrix(t, consistent=True), t) == pytest.approx(RHO * 0.01 * 5.0)


def test_lumped_mass_halves_at_each_end():
    t = _bar(False)
    M = mass_matrix(t, consistent=False)
    assert M[0, 0] == pytest.approx(RHO * 0.01 * 5.0 / 2)  # u at node 1
    assert M[2, 2] == pytest.approx(RHO * 0.01 * 5.0 / 2)  # u at node 2 (layout order)
    assert _total_x(M, t) == pytest.approx(RHO * 0.01 * 5.0)


def test_pinned_frame_keeps_the_total_mass():
    """A frame pinned at both ends has the same total mass: its rotations are condensed."""
    t = _bar(True, hinge_i=True, hinge_j=True)
    assert _total_x(mass_matrix(t), t) == pytest.approx(RHO * 0.01 * 5.0)


def test_nodal_mass_adds_in_x_and_y():
    t = Truss(units=N_CM)
    t.nodes = [Node(1, 0.0, 0.0, Support.NORMAL), Node(2, 100.0, 0.0, mass=7.0)]
    t.members = [Member(1, 1, 2, 2.0e7, 1.0)]
    M = mass_matrix(t)
    assert M[2, 2] == pytest.approx(7.0) and M[3, 3] == pytest.approx(7.0)


def test_nodal_mass_converts_with_the_units():
    """Mass is force·s²/length, so a value in N·cm becomes 100× in N·m (1 cm = 0.01 m)."""
    from trussiology.core.units import factors

    t = Truss(units=N_CM, nodes=[Node(1, 0.0, 0.0, mass=2.0)])
    ff, lf = factors(N_CM, N_M)
    t.convert_to(N_M)
    assert t.nodes[0].mass == pytest.approx(2.0 * ff / lf)


def test_modes_are_mass_normalised_and_sorted():
    t = _bar(True)
    t.nodes = [Node(1, 0.0, 0.0, Support.FIXED), Node(2, 3.0, 4.0, Support.FREE)]
    t.members = [Member(1, 1, 2, 2.0e11, 0.01, 1.0e-4, frame=True)]
    md = modal(t)
    M = mass_matrix(t)
    for mode in md.modes:
        assert mode.phi @ M @ mode.phi == pytest.approx(1.0, rel=1e-9)
    omegas = [m.omega for m in md.modes]
    assert omegas == sorted(omegas)


def test_participation_ratios_do_not_exceed_one():
    t = _bar(True)
    t.nodes = [Node(1, 0.0, 0.0, Support.FIXED), Node(2, 3.0, 4.0, Support.FREE)]
    t.members = [Member(1, 1, 2, 2.0e11, 0.01, 1.0e-4, frame=True)]
    md = modal(t)
    assert sum(m.ratio[0] for m in md.modes) <= 1 + 1e-9
    assert sum(m.ratio[1] for m in md.modes) <= 1 + 1e-9


def test_mechanism_is_an_error():
    t = Truss(units=N_M, unit_weight=RHO * G)
    t.nodes = [
        Node(1, 0.0, 0.0, Support.NORMAL),
        Node(2, 3.0, 0.0, Support.FREE),
        Node(3, 6.0, 0.0, Support.ROLLER_Y),
    ]
    t.members = [Member(1, 1, 2, 2.0e11, 0.01)]
    with pytest.raises(UnstableStructure):
        modal(t)


def test_no_mass_is_an_input_error():
    t = _bar(False)
    t.unit_weight = None
    with pytest.raises(InputError):
        modal(t)


def test_cqc_equals_srss_for_well_separated_modes():
    vals = np.array([[3.0, 1.0], [4.0, -2.0]])
    cqc = combine(vals, [1.0, 1000.0], "CQC")
    srss = combine(vals, [1.0, 1000.0], "SRSS")
    assert cqc == pytest.approx(srss, rel=1e-4)


def test_cqc_adds_correlated_modes():
    """Equal frequencies are fully correlated (ρ = 1): CQC gives |v₁| + |v₂|."""
    vals = np.array([[3.0], [4.0]])
    out = combine(vals, [2.0, 2.0], "CQC", xi=0.05)
    assert out[0] == pytest.approx(7.0, rel=1e-3)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"agR": 0.0}, "agR"),
        ({"agR": 0.25, "ground": "F"}, "ground"),
        ({"agR": 0.25, "importance": "V"}, "importance"),
        ({"agR": 0.25, "q": 0.5}, "q"),
    ],
)
def test_bad_spectrum_input_is_rejected(kwargs, message):
    with pytest.raises(ValueError, match=message):
        Spectrum(**kwargs)


def test_mass_key_is_optional_in_project_files(tmp_path):
    t = Truss(units=N_CM, nodes=[Node(1, 0.0, 0.0, Support.NORMAL), Node(2, 100.0, 0.0, mass=5.0)])
    keys = [n for n in project_file.to_dict(t)["nodes"] if "mass" in n]
    assert keys == [{"id": 2, **{k: v for k, v in keys[0].items() if k != "id"}}]
    plain = Truss(units=N_CM, nodes=[Node(1, 0.0, 0.0, Support.NORMAL)])
    assert all("mass" not in n for n in project_file.to_dict(plain)["nodes"])
    path = tmp_path / "m.truss"
    project_file.save(t, path)
    assert project_file.load(path).node(2).mass == pytest.approx(5.0)

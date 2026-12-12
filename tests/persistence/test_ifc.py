"""IFC4 export and import (plain-text STEP): a small model round-trips, and the file has the
IFC4 structural analysis entities."""

from __future__ import annotations

from pathlib import Path

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.units import N_CM, N_M, factors
from trussiology.persistence import ifc


def small_frame() -> Truss:
    return Truss(name="Portal (test)", units=N_M, nodes=[
        Node(1, 0.0, 0.0, Support.FIXED),
        Node(2, 0.0, 3.5),
        Node(3, 6.0, 3.5),
        Node(4, 6.0, 0.0, Support.NORMAL),
    ], members=[
        Member(1, 1, 2, 2.0e11, 4.0e-3, 8.0e-5, frame=True),
        Member(2, 2, 3, 2.0e11, 5.0e-3, 1.2e-4, frame=True, hinge_j=True),
        Member(3, 3, 4, 2.0e11, 4.0e-3, 8.0e-5, frame=True),
        Member(4, 1, 3, 2.0e11, 1.0e-3),  # a truss bar (no I given: solid bar)
    ])


def members_of(t: Truss) -> list[tuple[tuple[float, float], tuple[float, float], float, float,
                                       bool, bool, bool]]:
    pos = {n.id: (round(n.x, 9), round(n.y, 9)) for n in t.nodes}
    return [(pos[m.i], pos[m.j], m.E, m.A, m.frame, m.hinge_i, m.hinge_j) for m in t.members]


def test_round_trip_keeps_members_sections_and_frame_flags(tmp_path: Path) -> None:
    t = small_frame()
    path = tmp_path / "portal.ifc"
    ifc.export_ifc(t, path)
    back = ifc.import_ifc(path)
    assert back.name == "Portal (test)"
    assert back.units == N_M
    got = members_of(back)
    want = members_of(t)
    assert len(got) == len(want)
    for g, w in zip(got, want, strict=True):
        assert g[0] == pytest.approx(w[0]) and g[1] == pytest.approx(w[1])
        assert g[2] == pytest.approx(w[2], rel=1e-12) and g[3] == pytest.approx(w[3], rel=1e-12)
        assert g[4:] == w[4:]
    assert back.members[1].hinge_j is True and back.members[1].I == pytest.approx(1.2e-4)
    # the truss bar had no I, so the file holds the solid-bar value A²/(4π) the check uses
    assert back.members[3].I == pytest.approx(1.0e-3**2 / (4 * 3.141592653589793))


def test_file_is_plain_ifc4_step(tmp_path: Path) -> None:
    path = tmp_path / "portal.ifc"
    ifc.export_ifc(small_frame(), path)
    text = path.read_text(encoding="ascii")
    assert text.startswith("ISO-10303-21;")
    assert "FILE_SCHEMA(('IFC4'))" in text
    for entity in ("IFCPROJECT(", "IFCSTRUCTURALANALYSISMODEL(", "IFCSTRUCTURALCURVEMEMBER(",
                   "IFCPOLYLINE(", "IFCPROPERTYSET(", "IFCRELASSIGNSTOGROUP(",
                   "IFCMODULUSOFELASTICITYMEASURE("):
        assert entity in text
    assert "IN_PLANE_LOADING_2D" in text
    assert text.rstrip().endswith("END-ISO-10303-21;")


def test_sections_are_written_in_si_units(tmp_path: Path) -> None:
    # 1 cm² and I = 1 cm⁴ in N·cm become 1e-4 m² and 1e-8 m⁴ in the IFC file
    t = Truss(units=N_CM, nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 100, 0)],
              members=[Member(1, 1, 2, 2.0e7, 1.0, 1.0)])
    path = tmp_path / "cm.ifc"
    ifc.export_ifc(t, path)
    text = path.read_text(encoding="ascii")
    assert "IFCAREAMEASURE(1.000000000000000E-04)" in text
    assert "IFCMOMENTOFINERTIAMEASURE(1.000000000000000E-08)" in text
    back = ifc.import_ifc(path)
    ff, lf = factors(N_CM, N_M)
    assert back.members[0].A == pytest.approx(1.0 * lf**2)
    assert back.members[0].E == pytest.approx(2.0e7 * ff / lf**2)
    assert back.nodes[1].x == pytest.approx(100 * lf)


def test_a_file_without_data_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "bad.ifc"
    path.write_text("ISO-10303-21;\nHEADER;\nENDSEC;\nEND-ISO-10303-21;\n", encoding="ascii")
    with pytest.raises(ifc.IfcError, match="DATA"):
        ifc.import_ifc(path)

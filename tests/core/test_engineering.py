"""Springs, EN 1993-1-1 checks, influence lines, moving loads, camber, connection forces."""

import math

import pytest

from trussiology.core.camber import camber
from trussiology.core.checks import EC3, chi, strength_ratio
from trussiology.core.influence import deck_nodes, influence, moving_load, parse_vehicle
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.reporting import connections
from trussiology.core.solver import solve
from trussiology.core.templates import make
from trussiology.persistence.project_file import from_dict, to_dict


def test_spring_in_series_with_bar() -> None:
    # bar EA/L = 2e6 pulls on a spring k = 1e5: they share the load like springs in series
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL),
                     Node(2, 10, 0, Support.ROLLER_Y, Fx=100.0, kx=1e5)],
              members=[Member(1, 1, 2, 2e7, 1.0)])
    res = solve(t)
    ka = 2e6
    assert res.u[2][0] == pytest.approx(100 / (ka + 1e5))
    assert res.P[1] == pytest.approx(100 * ka / (ka + 1e5))
    assert res.R[2][0] == pytest.approx(-100 * 1e5 / (ka + 1e5))  # the spring's force
    assert sum(r[0] for r in res.R.values()) == pytest.approx(-100)


def test_spring_only_node_round_trips() -> None:
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, kx=0.0, ky=500.0)],
              members=[Member(1, 1, 2, 1e4, 1.0)])
    back = from_dict(to_dict(t))
    assert (back.node(2).kx, back.node(2).ky) == (0.0, 500.0)


@pytest.mark.parametrize("lam,curve,expected", [(1.0, "b", 0.5970), (1.0, "a", 0.6656),
                                                (1.5, "c", 0.3145), (0.2, "c", 1.0)])
def test_ec3_buckling_reduction(lam: float, curve: str, expected: float) -> None:
    assert chi(lam, curve) == pytest.approx(expected, abs=1e-4)  # EN 1993-1-1 table 6.1/fig 6.4


def test_ec3_compression_ratio_uses_chi() -> None:
    E, A, I, fy = 210e9, 1e-3, 1e-6, 235e6  # noqa: E741, N806
    KL = math.pi * math.sqrt(E * I / (A * fy))  # λ̄ = 1 exactly
    p = -100e3
    assert strength_ratio(E, A, I, KL, p, fy, EC3, "b") == pytest.approx(
        100e3 / (0.5970 * A * fy), rel=1e-3)
    assert strength_ratio(E, A, I, KL, 100e3, fy, EC3, "b") == pytest.approx(100e3 / (A * fy))


def _pratt() -> Truss:
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    return t


def test_influence_line_of_bottom_chord_matches_sections() -> None:
    t = _pratt()
    deck = deck_nodes(t, "bottom")
    assert len(deck) == 7
    chord = next(m for m in t.members if {t.node(m.i).x, t.node(m.j).x} == {4.0, 6.0}
                 and t.node(m.i).y == t.node(m.j).y == 0)
    line = influence(t, deck)[chord.id]
    # unit load at x: section at x = 4 cuts the chord; force = M(4)/h, h = 3
    for x, value in zip((0, 2, 4, 6, 8, 10, 12), line, strict=True):
        m4 = (1 - x / 12) * 4 if x >= 4 else x * (1 - 4 / 12)
        assert value == pytest.approx(m4 / 3, abs=1e-9)


def test_moving_load_two_axles() -> None:
    t = _pratt()
    deck = deck_nodes(t, "bottom")
    one = moving_load(t, deck, [(100, 0)])
    two = moving_load(t, deck, [(100, 0), (100, 2)])
    k = next(iter(one))
    assert two[k][0] >= one[k][0]  # a second axle never lowers the maximum
    assert parse_vehicle("100@0, 150@4.3") == [(100.0, 0.0), (150.0, 4.3)]
    with pytest.raises(ValueError):
        parse_vehicle("abc")


def test_camber_is_minus_dead_load_sag() -> None:
    t = _pratt()
    for n in t.nodes:
        if n.y == 0 and n.support == Support.FREE:
            n.Fy = -10.0
    offsets = camber(t)
    res = solve(t)
    for nid, dv in offsets.items():
        assert dv == pytest.approx(-res.u[nid][1])
    assert all(n.Fy in (0.0, -10.0) for n in t.nodes)  # the truss itself is unchanged


def test_connection_forces_list_every_element_at_a_joint() -> None:
    t = _pratt()
    t.nodes[3].Fy = -10.0
    res = solve(t)
    rows = connections(t, res)
    n1 = next(r for r in rows if r[0] == "1")
    assert n1[1].count("E") == sum(1 for m in t.members if 1 in (m.i, m.j))


def test_xlsx_has_one_sheet_per_table(tmp_path) -> None:
    import zipfile

    from trussiology.core.xlsx import sheets, write_xlsx

    t = _pratt()
    t.nodes[3].Fy = -10.0
    books = sheets(t, solve(t))
    write_xlsx(tmp_path / "t.xlsx", books)
    z = zipfile.ZipFile(tmp_path / "t.xlsx")
    assert sum(n.startswith("xl/worksheets/sheet") for n in z.namelist()) == len(books) == 6
    assert "<v>" in z.read("xl/worksheets/sheet3.xml").decode()  # numbers stored as numbers

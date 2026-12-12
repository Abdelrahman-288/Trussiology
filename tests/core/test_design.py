"""Load cases and combinations, self-weight, utilisation, sections and templates."""

import math

import pytest

from trussiology.core.loads import parse_combo, prepared
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.sections import SECTIONS, section_in
from trussiology.core.solver import solve
from trussiology.core.templates import KINDS, make
from trussiology.core.units import LB_IN, N_CM, N_M
from trussiology.core.validation import Severity, validate
from trussiology.persistence.project_file import from_dict, to_dict


def triangle() -> Truss:
    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 10, 0, Support.ROLLER_Y),
               Node(3, 5, 4, Fy=-100.0)]
    t.members = [Member(1, 1, 2, 2e7, 1.0), Member(2, 2, 3, 2e7, 1.0),
                 Member(3, 1, 3, 2e7, 1.0)]
    return t


def test_parse_combo():
    assert parse_combo("1.2D + 1.6L") == [(1.2, "D"), (1.6, "L")]
    assert parse_combo("D+L") == [(1.0, "D"), (1.0, "L")]
    assert parse_combo("0,9D - W") == [(0.9, "D"), (-1.0, "W")]
    for bad in ("1.2D 1.6L", "+", "1.2", "D +"):
        with pytest.raises(ValueError):
            parse_combo(bad)


def test_cases_switch_and_combine():
    t = triangle()
    t.switch_case("L")  # D keeps its -100 at node 3; L starts empty
    assert t.node(3).Fy == 0 and t.cases["D"] == {3: (0.0, -100.0)}
    t.node(3).Fx = 50.0
    t.combo = "1.2D + 1.6L"
    a = prepared(t).node(3)
    assert (a.Fx, a.Fy) == pytest.approx((80.0, -120.0))
    t.switch_case("D")
    assert t.node(3).Fy == -100 and t.cases["L"] == {3: (50.0, 0.0)}
    res = solve(t)
    assert res.load_title == "1.2D + 1.6L"
    assert sum(r[0] for r in res.R.values()) == pytest.approx(-80.0)
    assert sum(r[1] for r in res.R.values()) == pytest.approx(120.0)


def test_bad_combination_is_an_input_error():
    t = triangle()
    t.combo = "1.2D + 1.6L"  # there is no case L
    errors = [i for i in validate(t) if i.severity == Severity.ERROR]
    assert errors and "L" in errors[0].message and errors[0].step == "Loads"


def test_self_weight_is_carried_by_the_supports():
    t = triangle()
    t.node(3).Fy = 0.0
    t.unit_weight = 0.5
    weight = sum(0.5 * m.A * math.dist((t.node(m.i).x, t.node(m.i).y),
                                       (t.node(m.j).x, t.node(m.j).y)) for m in t.members)
    res = solve(t)
    assert sum(r[1] for r in res.R.values()) == pytest.approx(weight)
    assert "self-weight" in res.load_title
    t.cases, t.combo = {"L": {}}, "1.4D + L"  # self-weight takes the factor of D
    assert sum(r[1] for r in solve(t).R.values()) == pytest.approx(1.4 * weight)


def test_utilisation_is_stress_over_allowable_or_buckling():
    t = triangle()
    t.allowable = 100.0
    res = solve(t)
    for k, s in res.sigma.items():
        assert res.utilisation[k] == pytest.approx(abs(s) / 100.0)
        assert res.check_ratio(k) == pytest.approx(
            max(abs(s) / 100.0, res.buckling.get(k, (0, 0))[1]))
    assert solve(triangle()).check_ratio(1) is None
    what = [w for w, _, _ in res.key_results()]
    assert what == ["Largest tension", "Largest compression", "Largest displacement",
                    "Highest utilisation"]


def test_sections_match_hand_values_and_units():
    A, I = SECTIONS["Round bar Ø20"]  # noqa: E741
    assert A == pytest.approx(math.pi * 100) and I == pytest.approx(math.pi * 20**4 / 64)
    A, I = SECTIONS["Angle L50×50×5"]  # noqa: E741
    assert A == pytest.approx(475) and I == pytest.approx(4.59e4, rel=0.01)  # catalogue Iv
    assert section_in("Round bar Ø20", N_CM) == pytest.approx((math.pi, math.pi * 2**4 / 64))
    assert section_in("Round bar Ø20", N_M)[0] == pytest.approx(math.pi * 1e-4)
    assert section_in("Round bar Ø20", LB_IN)[0] == pytest.approx(math.pi * 100 / 25.4**2)


@pytest.mark.parametrize("kind", KINDS)
@pytest.mark.parametrize("panels", [4, 5, 6])
def test_templates_are_stable_and_determinate(kind, panels):
    t = Truss()
    make(kind, 12.0, 3.0, panels, 2e7, 1.0, t)
    for n in t.nodes:
        if n.y > 0:
            n.Fy = -10.0
    res = solve(t)
    assert res.determinacy == "Statically determinate"
    assert sum(r[1] for r in res.R.values()) == pytest.approx(
        10.0 * sum(n.y > 0 for n in t.nodes))


def test_pratt_and_howe_diagonals():
    """Under gravity, inner diagonals pull in a Pratt truss and push in a Howe truss."""
    for kind, sign in (("Pratt", 1), ("Howe", -1)):
        t = Truss()
        make(kind, 12.0, 3.0, 6, 2e7, 1.0, t)
        for n in t.nodes:
            if n.y > 0:
                n.Fy = -10.0
        res = solve(t)
        inner = [m.id for m in t.members if {t.node(m.i).y, t.node(m.j).y} == {0.0, 3.0}
                 and t.node(m.i).x != t.node(m.j).x and 0 not in (t.node(m.i).x,
                                                                    t.node(m.j).x)
                 and 12.0 not in (t.node(m.i).x, t.node(m.j).x)]
        assert inner and all(sign * res.P[k] > 0 for k in inner)


def test_new_settings_round_trip_and_convert():
    t = triangle()
    t.allowable, t.unit_weight, t.project_no = 1.6e4, 0.0785, "P-17"
    t.switch_case("L")
    t.node(3).Fx = 5.0
    t.combo = "D + L"
    back = from_dict(to_dict(t))
    assert (back.allowable, back.unit_weight, back.project_no, back.case, back.combo) == \
        (1.6e4, 0.0785, "P-17", "L", "D + L")
    assert back.cases == {"D": {3: (0.0, -100.0)}} and back.node(3).Fx == 5.0
    assert "cases" not in to_dict(triangle())  # simple projects stay simple
    t.convert_to(N_M)
    assert t.allowable == pytest.approx(1.6e8) and t.unit_weight == pytest.approx(78500)

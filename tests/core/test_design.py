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


def test_new_unit_systems_convert_consistently():
    from trussiology.core.units import KIP_FT, KN_M, KN_MM

    t = triangle()
    t.allowable, t.unit_weight = 23500.0, 0.0785  # N/cm² and N/cm³ (S235 steel)
    for units in (KN_M, KN_MM, KIP_FT, N_CM):
        t.convert_to(units)
    assert t.allowable == pytest.approx(23500.0) and t.unit_weight == pytest.approx(0.0785)
    t.convert_to(KN_MM)
    assert t.allowable == pytest.approx(0.235) and t.node(3).Fy == pytest.approx(-0.1)


def test_materials_in_units():
    from trussiology.core.materials import material_in
    from trussiology.core.units import KN_MM

    assert material_in("Steel S355", KN_MM) == pytest.approx((210.0, 0.355, 78.5e-9))
    assert material_in("Steel S235", N_CM) == pytest.approx((2.1e7, 23500.0, 0.0785))


def test_slenderness_and_deflection_checks():
    t = triangle()
    t.members[0].K = 2.0
    t.defl_limit = 250.0
    r = solve(t)
    lam, limit = r.slenderness[1]
    assert lam == pytest.approx(2.0 * 10 / math.sqrt(1 / (4 * math.pi)))  # round bar r
    assert limit == 300.0 and r.slenderness[2][1] == 200.0  # E2 is in compression
    vmax, allowed, nid = r.deflection
    assert allowed == pytest.approx(10 / 250) and vmax == pytest.approx(abs(r.u[nid][1]))


def test_envelope_takes_the_worst_of_each_combination():
    t = triangle()
    t.allowable = 100.0
    t.switch_case("W")
    t.node(3).Fx = 80.0
    t.switch_case("D")
    t.combo = "1.4D; 0.9D + 1.0W; 1.2D + W"
    r = solve(t)
    singles = {}
    for c in ("1.4D", "0.9D + 1.0W", "1.2D + W"):
        t.combo = c
        singles[c] = solve(t)
    for k, e in r.envelope.items():
        assert e.p_max == pytest.approx(max(s.P[k] for s in singles.values()))
        assert e.p_min == pytest.approx(min(s.P[k] for s in singles.values()))
        assert e.ratio == pytest.approx(max(s.check_ratio(k) for s in singles.values()))
    assert r.governing in singles and "Envelope of 3" in r.load_title
    assert "ENVELOPE OF COMBINATIONS" in r.report


def test_auto_size_picks_the_lightest_passing_section():
    from trussiology.core.design import auto_size
    from trussiology.core.units import KN_M

    t = Truss(units=KN_M)
    make("Pratt", 12.0, 2.0, 6, 2.1e8, 1e-3, t)
    t.allowable, t.unit_weight = 2.35e5, 78.5
    for n in t.nodes:
        if n.y > 0:
            n.Fy = -20.0
    choice, failing = auto_size(t)
    assert not failing
    for m in t.members:
        m.A, m.I = section_in(choice[m.id], t.units)
    r = solve(t)
    assert max(r.check_ratio(k) for k in r.P) <= 1.0
    lighter = sorted(SECTIONS, key=lambda n: SECTIONS[n][0])
    k = max(r.P, key=lambda k: r.check_ratio(k))  # the busiest bar: one size down fails
    smaller = lighter[lighter.index(choice[k]) - 1] if lighter.index(choice[k]) else None
    if smaller:
        t.member(k).A, t.member(k).I = section_in(smaller, t.units)
        assert solve(t).check_ratio(k) > 1.0


def test_member_list_and_joint_check():
    from trussiology.core.reporting import joint_check, joint_node, member_list

    t = triangle()
    t.unit_weight = 0.5
    rows, total_L, total_W = member_list(t)
    assert total_L == pytest.approx(10 + 2 * math.hypot(5, 4))
    assert total_W == pytest.approx(0.5 * total_L)
    r = solve(t)
    assert joint_node(t) == 3
    _rows, sx, sy = joint_check(prepared(t), r, 3)
    assert abs(sx) < 1e-9 and abs(sy) < 1e-9
    _rows, sx, sy = joint_check(prepared(t), r, 1)  # a support: the reaction closes it
    assert abs(sx) < 1e-9 and abs(sy) < 1e-9


def test_mirror_and_repeat():
    from trussiology.core.patterns import mirror, repeat

    full = Truss()
    make("Pratt", 12.0, 3.0, 6, 2e7, 1.0, full)
    half = Truss(nodes=[n for n in full.nodes if n.x <= 6],
                 members=[m for m in full.members
                          if full.node(m.i).x <= 6 and full.node(m.j).x <= 6])
    half.node(8).Fx = 5.0  # a load copies across, mirrored
    mirror(half, {n.id for n in half.nodes})
    assert (len(half.nodes), len(half.members)) == (len(full.nodes), len(full.members))
    assert sorted(n.Fx for n in half.nodes if n.Fx) == [-5.0, 5.0]
    panel = Truss(nodes=[Node(1, 0, 0), Node(2, 2, 0), Node(3, 0, 3), Node(4, 2, 3)],
                  members=[Member(k + 1, i, j, 1, 1) for k, (i, j) in
                           enumerate(((1, 2), (3, 4), (1, 3), (2, 4), (1, 4)))])
    repeat(panel, {1, 2, 3, 4}, 3)
    assert (len(panel.nodes), len(panel.members)) == (10, 17)


def test_dxf_round_trip_and_polylines():
    from trussiology.core.dxf import from_dxf, to_dxf

    t = Truss()
    make("Warren", 12.0, 3.0, 4, 2e7, 1.0, t)
    back = from_dxf(to_dxf(t), 2e7, 1.0)
    assert (len(back.nodes), len(back.members)) == (len(t.nodes), len(t.members))
    assert {(round(n.x, 9), round(n.y, 9)) for n in back.nodes} == \
        {(round(n.x, 9), round(n.y, 9)) for n in t.nodes}
    poly = ("0\nSECTION\n2\nENTITIES\n0\nLWPOLYLINE\n8\n0\n90\n3\n70\n1\n10\n0\n20\n0\n10\n4"
            "\n20\n0\n10\n2\n20\n3\n0\nENDSEC\n0\nEOF\n")
    tri = from_dxf(poly, 1.0, 1.0)
    assert (len(tri.nodes), len(tri.members)) == (3, 3)
    with pytest.raises(ValueError):
        from_dxf("0\nSECTION\n2\nENTITIES\n0\nENDSEC\n0\nEOF\n", 1.0, 1.0)


def test_k_and_design_fields_round_trip():
    t = triangle()
    t.members[0].K, t.defl_limit, t.material = 0.7, 360.0, "Steel S355"
    back = from_dict(to_dict(t))
    assert back.members[0].K == 0.7 and back.members[1].K == 1.0
    assert (back.defl_limit, back.material) == (360.0, "Steel S355")
    assert "K" not in to_dict(triangle())["members"][0]

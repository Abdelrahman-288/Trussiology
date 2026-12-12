"""Generated load combinations (EN 1990, ASCE 7), the national annex table and snow loads."""

import math

import pytest

from trussiology.core import load_codes as lc
from trussiology.core.loads import combinations, combo_problem, parse_combo
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.national_annex import Annex, from_dict
from trussiology.core.snow import add_snow_case, mu1, snow_loads
from trussiology.core.solver import solve
from trussiology.persistence.project_file import from_dict as project_from_dict
from trussiology.persistence.project_file import to_dict


def with_cases(*names: str) -> Truss:
    t = Truss()
    t.cases = {n: {} for n in names if n != "D"}
    t.case = "D"
    return t


def test_en_uls_set_b_matches_eqs_6_10a_and_6_10b():
    """6.10a: 1.35Gk + 1.5ψ0·Qk,lead + 1.5ψ0·others; 6.10b: 0.85·1.35·Gk + 1.5·Qk,lead + …"""
    texts = lc.generate(lc.EN_ULS, with_cases("L", "S", "W"))
    assert set(texts) == {"1.35D + 1.05L + 0.75S + 0.9W", "1.1475D + 1.5L + 0.75S + 0.9W",
                          "1.1475D + 1.05L + 1.5S + 0.9W", "1.1475D + 1.05L + 0.75S + 1.5W"}


def test_en_sls_characteristic_frequent_quasi_permanent():
    texts = set(lc.generate(lc.EN_SLS, with_cases("L", "S", "W")))
    # 6.14 characteristic: Gk + Qk,lead + Σψ0 Qk
    assert {"D + L + 0.5S + 0.6W", "D + 0.7L + S + 0.6W", "D + 0.7L + 0.5S + W"} <= texts
    # 6.15 frequent: Gk + ψ1 Qk,lead + Σψ2 Qk; 6.16 quasi-permanent: Gk + Σψ2 Qk
    assert {"D + 0.5L", "D + 0.3L + 0.2S", "D + 0.3L + 0.2W", "D + 0.3L"} <= texts


def test_en_category_comes_from_load_kinds():
    t = with_cases("Q1")
    with pytest.raises(ValueError, match="no load category"):
        lc.generate(lc.EN_ULS, t)
    t.load_kinds = {"Q1": "C"}  # category C: ψ0 0.7
    assert lc.generate(lc.EN_ULS, t) == ["1.35D + 1.05Q1", "1.1475D + 1.5Q1"]


def test_annex_override_changes_the_factors():
    t = with_cases("L")
    t.annex = {"gamma_G_sup": 1.2, "xi": 1.0}
    # ψ0 0.7 · 1.5 = 1.05 on L in 6.10a; with ξ = 1.0 the 6.10b permanent is 1.2 too
    assert set(lc.generate(lc.EN_ULS, t)) == {"1.2D + 1.05L", "1.2D + 1.5L"}
    t.annex = {"psi": {"B": [0.5, 0.2, 0.0]}}
    assert "1.35D + 0.75L" in lc.generate(lc.EN_ULS, t)


def test_annex_rejects_unknown_keys():
    with pytest.raises(ValueError, match="Unknown"):
        from_dict({"gamma_X": 1.0})
    assert from_dict({}) == Annex()


def test_asce_lrfd_all_seven_combinations():
    """ASCE 7-16 §2.3.2 with every role present."""
    texts = lc.generate(lc.ASCE_LRFD, with_cases("L", "Lr", "S", "R", "W", "E"))
    expected = [
        "1.4D",
        "1.2D + 1.6L + 0.5Lr", "1.2D + 1.6L + 0.5S", "1.2D + 1.6L + 0.5R",
        "1.2D + 1.6Lr + L", "1.2D + 1.6Lr + 0.5W", "1.2D + 1.6S + L", "1.2D + 1.6S + 0.5W",
        "1.2D + 1.6R + L", "1.2D + 1.6R + 0.5W",
        "1.2D + W + L + 0.5Lr", "1.2D + W + L + 0.5S", "1.2D + W + L + 0.5R",
        "1.2D + E + L + 0.2S", "0.9D + W", "0.9D + E",
    ]
    assert set(texts) == set(expected)


def test_asd_and_missing_cases_are_left_out():
    # no wind or earthquake case: every combination that needs one is left out
    assert lc.generate(lc.ASCE_ASD, with_cases("L", "S")) == [
        "D", "D + L", "D + S", "D + 0.75L + 0.75S"]


def test_generated_text_is_read_by_the_existing_parser_and_envelope():
    t = with_cases("L", "S")
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, Support.ROLLER_Y),
               Node(3, 2, 2)]
    t.members = [Member(1, 1, 3, 2e7, 1.0), Member(2, 2, 3, 2e7, 1.0),
                 Member(3, 1, 2, 2e7, 1.0)]
    t.cases["L"] = {3: (0.0, -10.0)}
    t.cases["S"] = {3: (0.0, -4.0)}
    texts = lc.generate(lc.ASCE_LRFD, t)
    t.combo = lc.combo_text(texts)
    assert combo_problem(t) is None
    assert len(combinations(t)) == len(texts)
    for text in texts:
        parse_combo(text)
    assert solve(t).governing  # the envelope runs and names a governing combination


def test_unknown_code_is_an_error():
    with pytest.raises(ValueError, match="Unknown code"):
        lc.generate("IBC 2021", Truss())


def test_load_kinds_and_annex_are_optional_keys():
    t = with_cases("L")
    plain = to_dict(t)
    assert "load_kinds" not in plain and "annex" not in plain  # old and default files unchanged
    t.load_kinds = {"L": "A"}
    t.annex = {"xi": 0.925}
    back = project_from_dict(to_dict(t))
    assert back.load_kinds == {"L": "A"} and back.annex == {"xi": 0.925}
    with pytest.raises(Exception, match="Unknown national annex"):
        project_from_dict({**to_dict(t), "annex": {"bogus": 1}})


def test_mu1_table_values():
    assert mu1(0) == mu1(30) == 0.8
    assert mu1(40) == pytest.approx(0.8 * 20 / 30)
    assert mu1(60) == 0.0 and mu1(75) == 0.0


def roof(span: float) -> tuple[Truss, list[int]]:
    """A 'roof' of three top-chord nodes on a horizontal chord of length span."""
    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, span / 2, 3.0),
               Node(3, span, 0, Support.ROLLER_Y)]
    t.members = [Member(1, 1, 2, 2e7, 1.0), Member(2, 2, 3, 2e7, 1.0), Member(3, 1, 3, 2e7, 1.0)]
    return t, [1, 2, 3]


def test_snow_total_equals_mu1_sk_span():
    """Hand check: span 12 m, sk 0.5 kN/m², slope 20° → total = 0.8 · 0.5 · 12 = 4.8 kN."""
    t, roof_ids = roof(12.0)
    loads = snow_loads(t, roof_ids, 0.5, 20.0)
    assert sum(-fy for _, fy in loads.values()) == pytest.approx(4.8)
    assert loads[2][1] == pytest.approx(-0.8 * 0.5 * 6.0)  # middle node: 6 m each side


def test_snow_reactions_balance_the_solved_truss():
    t, roof_ids = roof(12.0)
    add_snow_case(t, roof_ids, 0.5, 20.0, case="S")
    t.combo = "S"
    r = solve(t)
    total_reaction = sum(v[1] for v in r.R.values())
    assert total_reaction == pytest.approx(4.8)


def test_snow_on_the_active_case_replaces_its_loads():
    t, roof_ids = roof(12.0)
    t.nodes[1].Fy = -99.0
    add_snow_case(t, roof_ids, 0.5, 20.0, case="D")
    assert t.nodes[1].Fy == pytest.approx(-0.8 * 0.5 * 6)  # the old -99 is replaced


def test_steep_roof_has_no_snow():
    t, roof_ids = roof(12.0)
    assert all(fy == 0.0 for _, fy in snow_loads(t, roof_ids, 0.5, 65.0).values())
    assert math.isclose(mu1(45), 0.8 * 15 / 30)

"""Regression tests for the code-review findings of 12 December 2026."""

import copy
import math

import pytest

from trussiology.core import loads
from trussiology.core.camber import camber
from trussiology.core.checks import EC3
from trussiology.core.design import auto_size
from trussiology.core.dxf import from_dxf, to_dxf
from trussiology.core.influence import influence
from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.solver import solve
from trussiology.core.templates import make
from trussiology.core.validation import validate
from trussiology.persistence.project_file import from_dict, load, to_dict

EX = __import__("pathlib").Path(__file__).resolve().parents[2] / "examples"


def test_envelope_takes_the_worst_deflection_slenderness_and_buckling() -> None:
    t = load(EX / "example4.truss")
    t.defl_limit = 3000.0
    env = solve(t)
    runs = []
    for c in loads.combinations(t):
        one = copy.deepcopy(t)
        one.combo = c
        runs.append(solve(one))
    worst = max(r.deflection[0] for r in runs if r.deflection)
    assert env.deflection and env.deflection[0] == pytest.approx(worst)
    for k in env.P:
        assert env.slenderness[k][1] == min(r.slenderness[k][1] for r in runs)
        if any(k in r.buckling for r in runs):
            assert env.buckling[k][1] == pytest.approx(
                max(r.buckling[k][1] for r in runs if k in r.buckling))


def test_deflection_ignores_settlement_and_zero_span() -> None:
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    t.defl_limit = 300.0
    rigid = solve(t)  # no loads: no sag
    right = next(n for n in t.nodes if n.support == Support.ROLLER_Y)
    right.settle_v = -0.5  # the whole truss tilts, nothing bends
    tilted = solve(t)
    assert tilted.deflection and tilted.deflection[0] == pytest.approx(0.0, abs=1e-9)
    assert rigid.deflection is not None
    col = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 0, 3, Support.ROLLER_X,
                                                           Fy=-10.0)],
                members=[Member(1, 1, 2, 2e7, 1.0)], defl_limit=300.0)
    assert solve(col).deflection is None


def test_influence_at_an_inclined_roller_uses_the_part_along_the_surface() -> None:
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    right = next(n for n in t.nodes if n.support == Support.ROLLER_Y)
    right.support, right.support_angle = Support.INCLINED, 30.0
    lines = influence(t, [right.id])
    assert any(abs(v[0]) > 1e-6 for v in lines.values())  # the truss carries part of it
    right.support_angle = 0.0  # level surface: all of it goes into the support
    assert all(v[0] == 0.0 for v in influence(t, [right.id]).values())


def test_dxf_ignores_block_definitions() -> None:
    t = Truss(nodes=[Node(1, 0, 0), Node(2, 4, 0), Node(3, 2, 2)],
              members=[Member(1, 1, 2, 1, 1), Member(2, 2, 3, 1, 1), Member(3, 1, 3, 1, 1)])
    body = to_dxf(t)
    block = ("0\nSECTION\n2\nBLOCKS\n0\nBLOCK\n2\nTITLE\n0\nLINE\n8\n0\n10\n0\n20\n0\n11\n"
             "50\n21\n0\n0\nENDBLK\n0\nENDSEC\n")
    back = from_dxf(block + body, 1.0, 1.0)
    assert (len(back.nodes), len(back.members)) == (3, 3)
    bare = "0\nLINE\n10\n0\n20\n0\n11\n3\n21\n4\n0\nEOF\n"  # entities without sections
    assert len(from_dxf(bare, 1.0, 1.0).members) == 1


def test_en1993_with_timber_warns() -> None:
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, Support.ROLLER_Y),
                     Node(3, 2, 2, Fy=-1.0)],
              members=[Member(1, 1, 2, 1, 1), Member(2, 2, 3, 1, 1), Member(3, 1, 3, 1, 1)],
              material="Timber C24", design_code=EC3)
    assert any("steel code" in i.message for i in validate(t))


def test_auto_size_failures_match_the_returned_sections() -> None:
    t = Truss()
    make("Pratt", 12, 3, 6, 2.1e8, 1e-3, t)
    t.allowable = 2.35e5
    for n in t.nodes:
        if n.y == 0 and n.support == Support.FREE:
            n.Fy = -5000.0  # too much for the largest section
    choice, failing = auto_size(t)
    from trussiology.core.sections import section_in
    for m in t.members:
        m.A, m.I = section_in(choice[m.id], t.units)
    res = solve(t)
    over = {k for k in res.P if (res.check_ratio(k) or 0) > 1 + 1e-9}
    assert over == set(failing)


def test_unknown_design_code_is_dropped() -> None:
    d = to_dict(Truss())
    d["design_code"] = "AISC 360"
    assert from_dict(d).design_code == ""
    d["design_code"] = EC3
    assert from_dict(d).design_code == EC3


def test_camber_ignores_heat_and_settlement() -> None:
    t = load(EX / "example6.truss")
    offsets = camber(t)
    assert all(math.isclose(v, 0.0, abs_tol=1e-12) for v in offsets.values())  # no dead load


def test_dxf_draws_the_support_symbols_and_reads_back_only_the_elements() -> None:
    t = Truss()
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, Support.ROLLER_Y),
               Node(3, 2, 3, Support.FIXED)]
    t.members = [Member(1, 1, 2, 1.0, 1.0), Member(2, 2, 3, 1.0, 1.0), Member(3, 1, 3, 1.0, 1.0)]
    text = to_dxf(t)
    assert "SUPPORTS" in text and "CIRCLE" in text  # the roller's wheels
    back = from_dxf(text, 1.0, 1.0)
    assert len(back.members) == 3 and len(back.nodes) == 3  # the symbols are not elements

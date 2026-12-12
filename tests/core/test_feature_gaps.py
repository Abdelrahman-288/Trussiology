"""Checks for features that had no test of their own (see docs/verification.md)."""

import csv
import io

import pytest

from trussiology.core.model import Member, Node, Support, Truss
from trussiology.core.reporting import csv_text
from trussiology.core.solver import solve
from trussiology.core.templates import make
from trussiology.core.units import UNIT_SYSTEMS


def _pratt_loaded() -> Truss:
    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    for n in t.nodes:
        if n.y == 0 and n.support == Support.FREE:
            n.Fy = -10.0
    return t


def test_determinacy_degree() -> None:
    assert solve(_pratt_loaded()).determinacy == "Statically determinate"
    # two bars + a third one between the same pins: one redundant
    t = Truss(nodes=[Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, Support.NORMAL),
                     Node(3, 2, 3, Fy=-10.0), Node(4, 2, 0, Support.NORMAL)],
              members=[Member(1, 1, 3, 1e4, 1), Member(2, 2, 3, 1e4, 1),
                       Member(3, 4, 3, 1e4, 1)])
    assert solve(t).determinacy == "Statically indeterminate (degree 1)"


def test_six_unit_systems() -> None:
    assert sorted(UNIT_SYSTEMS) == sorted(["N·cm", "N·m", "kN·m", "kN·mm", "lb·in", "kip·ft"])


def test_text_report_has_every_section_and_the_method_steps() -> None:
    t = _pratt_loaded()
    t.allowable, t.unit_weight, t.defl_limit = 2.35e4, 7.85e-5, 300.0
    t.cases = {"L": {2: (0.0, -5.0)}}
    t.combo = "1.35D + 1.5L; 1.0D + 1.5L"
    text = solve(t).report
    for heading in ("ENVELOPE OF COMBINATIONS", "SLENDERNESS", "DEFLECTION", "MEMBER LIST",
                    "CONNECTION FORCES", "HAND CHECK"):
        assert heading in text, heading
    titles = [title for title, _ in solve(_pratt_loaded()).steps]  # the Report tab's steps
    for n in (6, 9, 10):
        assert any(t.startswith(f"{n}. ") for t in titles), n


def test_csv_holds_the_same_numbers_as_the_result() -> None:
    t = _pratt_loaded()
    res = solve(t)
    rows = list(csv.reader(io.StringIO(csv_text(t, res))))
    start = rows.index(["# Element forces"]) + 2
    for row in rows[start:start + len(res.P)]:
        assert float(row[1]) == pytest.approx(res.P[int(row[0])], rel=1e-6)
    # equilibrium: reactions carry the 5 × 10 load
    start = rows.index(["# Reactions"]) + 2
    assert sum(float(r[2]) for r in rows[start:] if r) == pytest.approx(50.0)

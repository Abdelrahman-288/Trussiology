"""The built-in figure reader: joints, bars, supports and loads from a sheet's picture."""

import math

import pytest

from tests.core.figure_helpers import figure_png
from trussiology.core.figure_reader import (
    draft_from_figure,
    guess_values,
    parse_values,
    read_figure,
)
from trussiology.core.model import Support
from trussiology.core.sheet_rules import compare, truss_from_draft
from trussiology.core.solver import solve

PRATT = ({1: (0, 0), 2: (3, 0), 3: (6, 0), 4: (1.5, 2), 5: (4.5, 2)},
         [(1, 2), (2, 3), (1, 4), (4, 2), (2, 5), (5, 3), (4, 5)])
SHEET = ({1: (0, 0), 2: (4, 0), 3: (4, 3)}, [(1, 2), (2, 3), (1, 3)])  # sheet 4, problem 1


def test_reads_joints_bars_supports_and_a_load_and_ignores_a_label_line() -> None:
    nodes, bars = PRATT
    read = read_figure(figure_png(nodes, bars, pins=[1], rollers=[3], loads=[(2, 0, -1.2)],
                                  leader=((5.5, 3.2), (4.65, 2.15))))
    assert len(read.joints) == 5
    assert read.members == [(0, 1), (0, 3), (1, 2), (1, 3), (1, 4), (2, 4), (3, 4)]
    assert read.supports == {0: Support.NORMAL, 2: Support.ROLLER_Y}
    assert read.loads == [(1, 270)]


@pytest.mark.parametrize("loads, expected", [
    ([(3, 1.3, 0), (3, 0, -1.3)], [(2, 0), (2, 270)]),  # two arrows at one joint
    ([(3, 0, -1.3, True)], [(2, 270)]),  # the head touches the joint
])
def test_load_directions(loads, expected) -> None:
    nodes = {1: (0, 0), 2: (4, 0), 3: (2, 3)}
    read = read_figure(figure_png(nodes, [(1, 2), (2, 3), (1, 3)], pins=[1], rollers=[2],
                                  loads=loads))
    assert sorted(read.loads) == expected


def test_the_values_scale_the_figure_and_the_solve_matches_the_sheet() -> None:
    nodes, bars = SHEET
    read = read_figure(figure_png(nodes, bars, pins=[1], rollers=[2], loads=[(3, 1.3, 0)]))
    line = "span = 12, height = 9, P = 60, E = 30e6, d = 0.25, units = N·cm"
    t = truss_from_draft(draft_from_figure(read, line))
    assert [(n.x, n.y) for n in t.nodes] == [(0, 0), (12, 0), (12, 9)]
    assert (t.node(3).Fx, t.node(3).Fy) == (60, 0)
    res = solve(t)
    area = math.pi * 0.25 ** 2 / 4
    assert sorted(round(p) for p in res.P.values()) == [-45, 0, 75]
    assert abs(max(res.sigma.values()) - 75 / area) < 1e-6
    found, total = compare("1500, 0, -900 N/cm²", list(res.sigma.values()))
    assert found == total  # the sheet's stresses, within its rounding


def test_missing_values_are_named_and_nothing_is_guessed() -> None:
    nodes, bars = SHEET
    read = read_figure(figure_png(nodes, bars, pins=[1], rollers=[2], loads=[(3, 1.3, 0)]))
    with pytest.raises(ValueError, match="span or height, P, E"):
        draft_from_figure(read, "span = ?, height = ?, P = ?, E = 30e?, d = 0.25, units = N·cm")


def test_values_from_the_problem_text() -> None:
    text = ("Use ₆=30×10! N/cm\" and the diameter of the circular cross-section is 0.25 cm.")
    vals = parse_values(guess_values(text))
    assert vals["E"] == "30e?"  # the exponent is a garbled glyph: the student types it
    assert vals["d"] == "0.25" and vals["units"] == "N·cm" and vals["span"] == "?"
    vals = parse_values(guess_values("E = 2 x 10^5 N/mm2 and A = 100 mm2, loads in kN"))
    assert vals["E"] == "2e5" and vals["A"] == "100" and vals["units"] == "kN·mm"


def test_a_figure_without_joint_dots_is_reported() -> None:
    import io

    from matplotlib.figure import Figure

    fig = Figure(figsize=(3, 2))
    fig.add_axes((0, 0, 1, 1)).plot([0, 1], [0, 1], color="k", lw=1)
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    with pytest.raises(ValueError, match="[Dd]ots"):
        read_figure(buf.getvalue())

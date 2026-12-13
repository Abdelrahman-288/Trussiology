"""3D stability rules: the only= and pdelta keys, buckling and P-Δ limits, the tower template.
The closed forms are in test_benchmarks.py; these check the input rules and file keys."""

import math

import pytest

from trussiology.core import space as sp
from trussiology.core.results import SolveError
from trussiology.core.space import buckling_factors
from trussiology.core.space_templates import tower
from trussiology.persistence import project_file


def test_only_and_pdelta_survive_text_and_file(tmp_path):
    m = sp.parse(
        "node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=-xx---\n"
        "member 1 1 2 2e7 4 Iy=10 Iz=10 only=tension\n"
        "nload node=2 load=100,0,0,0,0,0\npdelta\n"
    )
    assert m.member(1).only == "tension" and m.second_order
    again = sp.parse(sp.to_text(m))
    assert again.member(1).only == "tension" and again.second_order
    path = tmp_path / "bars.json"
    project_file.save_space(m, path)
    back = project_file.load_space(path)
    assert back.member(1).only == "tension" and back.second_order


def test_a_plain_file_keeps_the_defaults(tmp_path):
    m = sp.parse("node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=-xx---\nmember 1 1 2 2e7 4\n")
    path = tmp_path / "plain.json"
    project_file.save_space(m, path)
    back = project_file.load_space(path)
    assert back.member(1).only == "" and not back.second_order


def test_only_is_for_a_truss_bar_and_takes_two_values():
    frame = sp.parse(
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 4 frame G=1 J=1 Iy=1 Iz=1 only=tension\n"
    )
    assert any("truss bar" in msg for msg in sp.validate(frame))
    bad = sp.parse(
        "node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=-xx---\nmember 1 1 2 2e7 4 only=both\n"
    )
    assert any("tension or compression" in msg for msg in sp.validate(bad))


def test_pdelta_with_no_load_is_the_linear_answer():
    text = (
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 4 frame G=1 J=1 Iy=10 Iz=10\nnload node=2 load=0,1,0,0,0,0\n"
    )
    linear = sp.solve(sp.parse(text))
    second = sp.solve(sp.parse(text + "pdelta\n"))
    assert second.u[2][1] == pytest.approx(linear.u[2][1], rel=1e-12)


def test_no_buckling_factor_without_compression():
    m = sp.parse(
        "node 1 0 0 0 fix=fixed\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 4 frame G=1 J=1 Iy=1 Iz=1\nnload node=2 load=100,0,0,0,0,0\n"
    )
    assert buckling_factors(m) == []


def test_pdelta_past_the_buckling_load_says_so():
    E, I, L = 1000.0, 1.0, 4.0  # noqa: N806
    pcr = math.pi**2 * E * I / (4 * L * L)
    lines = ["node 1 0 0 0 fix=fixed"] + [f"node {k + 1} {L * k / 4:g} 0 0" for k in range(1, 5)]
    lines += [
        f"member {k} {k} {k + 1} {E:g} 1 frame G=1 J=1 Iy={I:g} Iz={I:g}" for k in range(1, 5)
    ]
    lines += [f"nload node=5 load={-1.05 * pcr:g},0.001,0,0,0,0", "pdelta"]
    with pytest.raises(SolveError, match="buckle"):
        sp.solve(sp.parse("\n".join(lines) + "\n"))


def test_the_tower_needs_positive_sizes_and_a_level():
    with pytest.raises(ValueError):
        tower(0.0, 6.0, 2, 2e7, 1e-3)
    with pytest.raises(ValueError):
        tower(4.0, 6.0, 0, 2e7, 1e-3)


def test_the_3d_tower_example_opens_and_is_in_equilibrium():
    from pathlib import Path

    path = Path(__file__).resolve().parents[2] / "examples" / "space_tower.json"
    model = project_file.load_space(path)
    r = sp.solve(model)
    assert sum(r.reactions[k][2] for k in (1, 2, 3, 4)) == pytest.approx(40000.0, rel=1e-9)

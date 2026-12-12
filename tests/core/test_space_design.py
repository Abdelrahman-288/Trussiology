"""3D design rules: a frame is not checked, a bar needs Iy and Iz, and the sections are
written in the file and the text (rule tests; the 2D cross-check is in test_benchmarks.py)."""

import pytest

from trussiology.core import space as sp
from trussiology.core.space_design import auto_size, member_ratio, utilisation
from trussiology.persistence import project_file


def test_frame_members_are_not_checked_and_bars_need_second_moments():
    text = """node 1 0 0 0 fix=fixed
node 2 300 0 0 fix=-xx---
node 3 0 300 0 fix=pin
member 1 1 2 2e7 4 frame G=1 J=1 Iy=10 Iz=10
member 2 1 3 2e7 4
nload node=2 load=100,0,0,0,0,0
design allowable=2500
"""
    m = sp.parse(text)
    res = sp.solve(m)
    assert member_ratio(m, res, 1) is None  # a frame keeps its section (decision 102)
    assert member_ratio(m, res, 2) is None  # no Iy or Iz on this bar: not checked
    assert utilisation(m, res) == {}


def test_text_and_file_keep_the_design_settings_and_sections(tmp_path):
    m = sp.parse(
        "node 1 0 0 0 fix=pin\nnode 2 300 0 0\n"
        "member 1 1 2 2e7 4 Iy=10 Iz=10 section=Box_50x50x3\n"
        "design allowable=23500 code=en\n"
    )
    assert m.member(1).section == "Box 50x50x3" and m.allowable == 23500.0
    assert m.code == "EN 1993-1-1"
    again = sp.parse(sp.to_text(m))
    assert again.member(1).section == m.member(1).section
    assert again.allowable == m.allowable and again.code == m.code
    path = tmp_path / "bars.json"
    project_file.save_space(m, path)
    back = project_file.load_space(path)
    assert back.member(1).section == "Box 50x50x3" and back.code == "EN 1993-1-1"


def test_auto_size_needs_an_allowable_stress_and_gives_bars_a_section():
    m = sp.parse(
        "node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=-xx---\n"
        "member 1 1 2 2e7 4\nnload node=2 load=8000,0,0,0,0,0\n"
    )
    with pytest.raises(ValueError, match="allowable"):
        auto_size(m)
    sized = sp.parse(sp.to_text(m) + "design allowable=23500\n")
    out, choice, failing = auto_size(sized)
    assert set(choice) == {1} and failing == []
    assert out.member(1).section == choice[1] and out.member(1).Iy > 0  # now checkable
    assert sized.member(1).section == ""  # the input model is not changed


def test_a_truss_bar_keeps_its_second_moments_in_the_text():
    m = sp.parse("node 1 0 0 0 fix=pin\nnode 2 300 0 0\nmember 1 1 2 2e7 4 Iy=10 Iz=12\n")
    again = sp.parse(sp.to_text(m))
    assert (again.member(1).Iy, again.member(1).Iz) == (10.0, 12.0)

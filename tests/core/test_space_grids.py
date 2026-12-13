"""Grids and storeys of a 3D model: the text lines, the JSON keys, the crossings of grid lines
and the nodes on a storey. An old file with neither still opens."""

import pytest

from trussiology.core import space
from trussiology.core.results import InputError
from trussiology.core.space_grids import intersections, storey_nodes
from trussiology.persistence import project_file

TEXT = """node 1 0 0 0
node 2 200 0 0
node 3 0 200 0
node 4 0 0 300
member 1 1 4 2e7 1
grid 1 x 0
grid 2 x 200
grid A y 0
grid B y 200
storey L0 0
storey L1 300
"""


def test_grid_and_storey_lines_round_trip_through_the_text():
    model = space.parse(TEXT)
    assert [(g.name, g.axis, g.at) for g in model.grids] == [
        ("1", "x", 0.0), ("2", "x", 200.0), ("A", "y", 0.0), ("B", "y", 200.0)
    ]  # fmt: skip
    assert [(s.name, s.z) for s in model.storeys] == [("L0", 0.0), ("L1", 300.0)]
    again = space.parse(space.to_text(model))
    assert again.grids == model.grids and again.storeys == model.storeys


def test_bad_grid_and_storey_lines_are_reported_with_the_line_number():
    with pytest.raises(InputError, match="grid name x|y at"):
        space.parse("grid A z 0\n")
    with pytest.raises(InputError, match="storey name z"):
        space.parse("storey L1\n")
    with pytest.raises(InputError, match="grid name 'A' is used more than once"):
        space.parse("grid A y 0\ngrid A x 5\n")
    with pytest.raises(InputError, match="storey name 'L1' is used more than once"):
        space.parse("storey L1 0\nstorey L1 3\n")


def test_grid_crossings_are_named_lettered_first_and_at_the_right_place():
    model = space.parse(TEXT)
    got = {name: (x, y) for x, y, name in intersections(model)}
    assert got == {
        "A-1": (0.0, 0.0),
        "A-2": (200.0, 0.0),
        "B-1": (0.0, 200.0),
        "B-2": (200.0, 200.0),
    }


def test_nodes_on_a_storey_are_the_ones_at_its_height():
    model = space.parse(TEXT)
    assert storey_nodes(model, "L0") == {1, 2, 3}
    assert storey_nodes(model, "L1") == {4}
    with pytest.raises(KeyError):
        storey_nodes(model, "L9")


def test_json_keeps_grids_and_storeys_and_an_old_file_still_opens():
    model = space.parse(TEXT)
    back = project_file.space_from_dict(project_file.space_to_dict(model))
    assert back.grids == model.grids and back.storeys == model.storeys
    plain = space.parse("node 1 0 0 0\n")
    data = project_file.space_to_dict(plain)
    assert "grids" not in data and "storeys" not in data
    old = project_file.space_from_dict(data)
    assert old.grids == [] and old.storeys == []


def test_adding_a_grid_or_storey_checks_the_name_and_the_axis():
    from trussiology.core.space_grids import add_grid, add_storey

    model = space.parse(TEXT)
    more = add_grid(model, "C", "y", 400.0)
    assert [g.name for g in more.grids][-1] == "C" and len(model.grids) == 4
    with pytest.raises(ValueError, match="already"):
        add_grid(model, "A", "y", 5.0)
    with pytest.raises(ValueError, match="x"):
        add_grid(model, "D", "z", 5.0)
    with pytest.raises(ValueError, match="one word"):
        add_grid(model, "two words", "x", 5.0)
    assert add_storey(model, "L2", 600.0).storeys[-1].z == 600.0
    with pytest.raises(ValueError, match="already"):
        add_storey(model, "L1", 9.0)


def test_trust_checks_find_unjoined_nodes_repeated_and_zero_length_members():
    from trussiology.core.space_checks import model_issues

    model = space.parse(
        "node 1 0 0 0\nnode 2 100 0 0\nnode 3 0 0 0\nnode 4 50 50 0\n"
        "member 1 1 2 2e7 1\nmember 2 2 1 2e7 1\nmember 3 1 3 2e7 1\n"
    )
    kinds = {(i.kind, i.nodes, i.members) for i in model_issues(model)}
    assert ("unconnected", (4,), ()) in kinds
    assert ("duplicate", (2, 1), (2,)) in kinds
    assert ("zero length", (1, 3), (3,)) in kinds
    clean = space.parse("node 1 0 0 0\nnode 2 100 0 0\nmember 1 1 2 2e7 1\n")
    assert model_issues(clean) == []

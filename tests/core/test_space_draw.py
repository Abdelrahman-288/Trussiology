"""Mouse drawing of the 3D model: the view-to-plane mapping and the model edits.

The mapping is checked against matplotlib's own 3D projection: a marker drawn at a known
point must land where the GUI's conversion (view → pixel → view → plane) says it is.
"""

import numpy as np
import pytest

from trussiology.core import space
from trussiology.core.space_draw import (
    WorkPlane,
    add_member,
    add_node,
    copy_to_level,
    delete,
    keep_comments,
    move,
    plane_point,
    project,
    set_field,
)


def _pixel_to_view(ax, px: float, py: float) -> tuple[float, float]:
    x, y = ax.transData.inverted().transform((px, py))
    return float(x), float(y)


def _view_to_pixel(ax, sx: float, sy: float) -> tuple[float, float]:
    x, y = ax.transData.transform((sx, sy))
    return float(x), float(y)


@pytest.mark.parametrize("normal, offset", [(2, 3.0), (1, -2.0), (0, 1.5)])
def test_plane_point_inverts_the_projection(normal, offset):
    rng = np.random.default_rng(3)
    M = rng.normal(size=(4, 4)) + 4 * np.eye(4)  # any invertible projective map
    plane = WorkPlane(normal, offset, 1.0)
    p = list(plane.point(0.7, -1.9))
    sx, sy = project(M, tuple(p))
    got = plane_point(M, sx, sy, plane)
    assert got is not None
    assert np.allclose(got, p, atol=1e-9)


def test_plane_point_is_none_when_the_ray_is_parallel():
    # the two view rows give a ray along x, which lies in the plane z = 0
    M = np.array([[0.0, 0, 1, 0], [0, 1, 0, 0], [0, 0, 0, 1], [0, 0, 0, 1]])
    assert plane_point(M, 0.2, 0.1, WorkPlane(2, 0.0, 1.0)) is None


def test_mapping_matches_matplotlib_drawing():
    """A black marker at a known point is drawn where the GUI's mapping says it is."""
    matplotlib = pytest.importorskip("matplotlib")
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fig = plt.figure(figsize=(6, 5), dpi=100)
    ax = fig.add_subplot(projection="3d")
    ax.set_xlim(-1, 3)
    ax.set_ylim(0, 4)
    ax.set_zlim(-2, 2)
    ax.view_init(elev=25, azim=-60)
    fig.canvas.draw()
    M = ax.get_proj()
    target = (1.0, 2.0, 0.0)
    ax.scatter(*target, s=60, color="red", depthshade=False)  # red: no axis or text is red
    fig.canvas.draw()
    img = np.asarray(fig.canvas.buffer_rgba())[:, :, :3].astype(int)
    rows, cols = np.where((img[:, :, 0] > 200) & (img[:, :, 1] < 60) & (img[:, :, 2] < 60))
    height = img.shape[0]
    marker = (float(cols.mean()), float(height - rows.mean()))  # origin bottom-left
    sx, sy = project(M, target)
    expected = _view_to_pixel(ax, sx, sy)
    assert abs(marker[0] - expected[0]) < 2.5 and abs(marker[1] - expected[1]) < 2.5
    # and the click on that pixel recovers the point on its own plane
    back = plane_point(M, *_pixel_to_view(ax, *expected), WorkPlane(2, 0.0, 1.0))
    assert back is not None and np.allclose(back, target, atol=1e-6)
    plt.close(fig)


def test_work_plane_snaps_and_names_its_axes():
    plane = WorkPlane(1, 250.0, 100.0)  # XZ plane at y = 250
    assert plane.name == "XZ" and plane.axes == (0, 2)
    assert plane.point(120.0, 330.0) == (120.0, 250.0, 330.0)
    assert plane.snap(149.0, 351.0) == (100.0, 400.0)
    with pytest.raises(ValueError):
        WorkPlane(0, 0.0, 0.0)
    with pytest.raises(ValueError):
        WorkPlane(3, 0.0, 1.0)


def test_add_node_refuses_a_coincident_node_and_numbers_from_the_last():
    m, a = add_node(space.Space(), 0.0, 0.0, 0.0)
    m, b = add_node(m, 100.0, 0.0, 0.0)
    assert (a, b) == (1, 2)
    with pytest.raises(ValueError, match="already there"):
        add_node(m, 100.0, 0.0, 0.0)


def test_first_member_takes_the_example_values_later_ones_copy_the_last():
    m, _ = add_node(space.Space(), 0, 0, 0)
    m, _ = add_node(m, 100, 0, 0)
    m, _ = add_node(m, 100, 100, 0)
    m, first = add_member(m, 1, 2)
    assert (m.member(first).E, m.member(first).A) == (2e7, 1.0)
    m.members[0].A = 3.5
    m, second = add_member(m, 2, 3)
    assert m.member(second).A == 3.5 and not m.member(second).frame
    with pytest.raises(ValueError):
        add_member(m, 2, 1)  # the same pair again
    with pytest.raises(ValueError):
        add_member(m, 1, 1)


def test_delete_removes_attached_members_and_move_keeps_connections():
    m = space.parse(
        "node 1 0 0 0\nnode 2 1 0 0\nnode 3 0 1 0\n"
        "member 1 1 2 1 1\nmember 2 2 3 1 1\nmember 3 1 3 1 1\n"
    )
    moved = move(m, {2}, (0.0, 5.0, 0.0))
    assert moved.node(2).y == 5.0 and len(moved.members) == 3
    assert m.node(2).y == 0.0  # the input model is not changed
    gone = delete(m, {2}, set())
    assert [mm.id for mm in gone.members] == [3]
    assert [n.id for n in delete(m, set(), {1}).nodes] == [1, 2, 3]


def test_copy_to_level_copies_nodes_and_the_bays_between_them():
    m = space.parse(
        "node 1 0 0 0\nnode 2 100 0 0\nnode 3 100 100 0\nmember 1 1 2 1 1\nmember 2 2 3 1 1\n"
    )
    out, nodes, members = copy_to_level(m, {1, 2, 3}, 2, 300.0)
    assert (nodes, members) == (3, 2)
    assert out.node(4).z == 300.0 and out.node(6).y == 100.0
    assert {(mm.i, mm.j) for mm in out.members[2:]} == {(4, 5), (5, 6)}
    # a copy that lands on an existing node is refused, and nothing changes
    with pytest.raises(ValueError):
        copy_to_level(m, {1}, 0, 0.0)
    with pytest.raises(ValueError):
        copy_to_level(m, {1, 2}, 0, 100.0)


def test_an_empty_3d_model_solves_to_nothing():
    # the window solves the text as the user types, so an empty editor must not crash
    res = space.solve(space.Space())
    assert res.u == {} and res.N == {}


def test_set_field_edits_one_cell_and_rejects_bad_text():
    m = space.parse("node 1 0 0 0 fix=pin\nnode 2 100 0 0\nmember 1 1 2 2e7 1\n")
    out = set_field(m, "node", 2, "z", "50")
    assert out.node(2).z == 50.0 and m.node(2).z == 0.0  # input not changed
    assert set_field(m, "node", 2, "fix", "xxx---").node(2).fix == (
        True,
        True,
        True,
        False,
        False,
        False,
    )
    assert set_field(m, "node", 2, "Fy", "-7").node(2).F[1] == -7.0
    assert set_field(m, "member", 1, "frame", "yes").member(1).frame
    assert set_field(m, "member", 1, "relJ", "--r").member(1).rel_j == (False, False, True)
    for kind, item, field, text in (
        ("node", 2, "x", "abc"),
        ("node", 2, "fix", "bogus"),
        ("member", 1, "frame", "maybe"),
        ("node", 9, "x", "1"),
    ):
        with pytest.raises(ValueError):
            set_field(m, kind, item, field, text)


def test_full_line_comments_survive_a_drawing_edit():
    old = "# my truss\nnode 1 0 0 0\n# note\nmember 1 1 2 1 1\n"
    new = space.to_text(space.parse("node 1 0 0 0\nnode 2 1 0 0\nmember 1 1 2 1 1\n"))
    kept = keep_comments(old, new)
    assert kept.startswith("# my truss\n# note\n")
    assert space.parse(kept).node(2).x == 1.0


def test_typed_points_are_absolute_or_relative_to_the_last_point():
    from trussiology.core.space_draw import midpoints, ortho_point, parse_point

    assert parse_point(" 100, 200 ,0 ", None) == (100.0, 200.0, 0.0)
    assert parse_point("@50,0,-20", (100.0, 200.0, 0.0)) == (150.0, 200.0, -20.0)
    with pytest.raises(ValueError, match="needs a point before"):
        parse_point("@1,2,3", None)
    with pytest.raises(ValueError, match="x,y,z"):
        parse_point("1,2", None)
    with pytest.raises(ValueError, match="not a point"):
        parse_point("a,b,c", None)
    with pytest.raises(ValueError, match="finite"):
        parse_point("nan,0,0", None)
    plane = WorkPlane(normal=2, offset=0.0, grid=10.0)
    assert ortho_point((0.0, 0.0, 0.0), (90.0, 30.0, 0.0), plane) == (90.0, 0.0, 0.0)
    assert ortho_point((0.0, 0.0, 0.0), (30.0, 90.0, 0.0), plane) == (0.0, 90.0, 0.0)
    model = space.Space(
        nodes=[space.SNode(1, 0.0, 0.0, 0.0), space.SNode(2, 200.0, 0.0, 100.0)],
        members=[space.SMember(1, 1, 2, 2e7, 1.0)],
    )
    assert midpoints(model) == [(100.0, 0.0, 50.0)]


def test_merge_joins_coincident_nodes_and_drops_the_members_that_repeat():
    from trussiology.core.space_draw import array_linear, merge_nodes

    model = space.Space(
        nodes=[
            space.SNode(1, 0.0, 0.0, 0.0),
            space.SNode(2, 0.0, 0.0, 0.0, fix=(True, True, True, False, False, False)),
            space.SNode(3, 200.0, 0.0, 0.0, F=(0.0, 0.0, -5.0, 0.0, 0.0, 0.0)),
            space.SNode(4, 200.0, 0.0, 0.0, F=(0.0, 0.0, -7.0, 0.0, 0.0, 0.0)),
        ],
        members=[space.SMember(1, 1, 3, 2e7, 1.0), space.SMember(2, 2, 4, 2e7, 1.0)],
        loads=[space.SLoad("node", "base", 4, (0.0, 0.0, -1.0, 0.0, 0.0, 0.0))],
    )
    out, nodes, members = merge_nodes(model)
    assert (nodes, members) == (2, 1)
    assert [n.id for n in out.nodes] == [1, 3]
    assert out.nodes[0].fix[:3] == (True, True, True)  # the restraint of the joined node is kept
    assert out.nodes[1].F[2] == -12.0  # loads are added
    assert [(m.i, m.j) for m in out.members] == [(1, 3)]
    assert out.loads[0].target == 3  # a node load follows its node
    _, n2, m2 = merge_nodes(out)
    assert (n2, m2) == (0, 0)  # nothing left to merge

    base = space.Space(
        nodes=[space.SNode(1, 0.0, 0.0, 0.0), space.SNode(2, 100.0, 0.0, 0.0)],
        members=[space.SMember(1, 1, 2, 2e7, 1.0)],
    )
    arr, new_nodes, new_members = array_linear(base, {1, 2}, (200.0, 0.0, 0.0), 2)
    assert (new_nodes, new_members) == (4, 2)
    assert sorted((n.x, n.y) for n in arr.nodes) == [
        (0.0, 0.0), (100.0, 0.0), (200.0, 0.0), (300.0, 0.0), (400.0, 0.0), (500.0, 0.0)
    ]  # fmt: skip
    with pytest.raises(ValueError, match="at least one copy"):
        array_linear(base, {1, 2}, (200.0, 0.0, 0.0), 0)
    with pytest.raises(ValueError, match="must not be zero"):
        array_linear(base, {1, 2}, (0.0, 0.0, 0.0), 1)
    with pytest.raises(ValueError, match="sit on a node"):
        array_linear(base, {1, 2}, (100.0, 0.0, 0.0), 1)  # copy of node 1 lands on node 2

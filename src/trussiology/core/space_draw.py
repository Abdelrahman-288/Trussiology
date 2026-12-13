"""Drawing the 3D model with the mouse: a work plane, snapping, and pure model edits.

The GUI turns a click into a point on the work plane (`plane_point`, from the 4 × 4 matrix of
the 3D view) and then calls one of the edit functions below. Each returns a new `Space`; the
input is not changed, so the window can keep an undo history of whole models.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, replace

import numpy as np
import numpy.typing as npt

from . import space
from .results import InputError
from .space import SMember, SNode, Space

PLANE_NAMES = {2: "XY", 1: "XZ", 0: "YZ"}  # normal axis index → name
DEFAULT_E, DEFAULT_A = 2e7, 1.0  # the example's values, in N and cm: used for a first member


@dataclass(frozen=True)
class WorkPlane:
    """A plane perpendicular to global axis `normal` (0 = x, 1 = y, 2 = z) at `offset`."""

    normal: int
    offset: float
    grid: float

    def __post_init__(self) -> None:
        if self.normal not in PLANE_NAMES:
            raise ValueError("The work plane normal must be x, y or z.")
        if not self.grid > 0:
            raise ValueError("The grid spacing must be positive.")

    @property
    def name(self) -> str:
        return PLANE_NAMES[self.normal]

    @property
    def axes(self) -> tuple[int, int]:
        """The two in-plane global axes (u, v), in x-y-z order."""
        return tuple(k for k in range(3) if k != self.normal)  # type: ignore[return-value]

    def point(self, u: float, v: float) -> tuple[float, float, float]:
        p = [0.0, 0.0, 0.0]
        a, b = self.axes
        p[a], p[b], p[self.normal] = u, v, self.offset
        return (p[0], p[1], p[2])

    def snap(self, u: float, v: float) -> tuple[float, float]:
        g = self.grid
        return round(u / g) * g, round(v / g) * g


def project(M: npt.NDArray[np.float64], p: tuple[float, float, float]) -> tuple[float, float]:
    """Projected coordinates of a world point, as matplotlib's proj_transform gives them.

    M is ax.get_proj(); the axes' transData maps the result to pixels (and back)."""
    clip = M @ np.array([p[0], p[1], p[2], 1.0])
    return float(clip[0] / clip[3]), float(clip[1] / clip[3])


def plane_point(
    M: npt.NDArray[np.float64], sx: float, sy: float, plane: WorkPlane
) -> tuple[float, float, float] | None:
    """Where the view ray through projected coordinates (sx, sy) meets the work plane.

    A point P on the ray projects to (sx, sy), so (row₀ − sx·row₃)·P̃ = 0 and
    (row₁ − sy·row₃)·P̃ = 0 (P̃ = P with a 1 appended). Those two rows are the ray; the plane
    is one more equation, so the three linear equations give the intersection. None when the
    ray is parallel to the plane."""
    rows = np.array([M[0, :3] - sx * M[3, :3], M[1, :3] - sy * M[3, :3], np.eye(3)[plane.normal]])
    rhs = np.array([-(M[0, 3] - sx * M[3, 3]), -(M[1, 3] - sy * M[3, 3]), plane.offset])
    if abs(np.linalg.det(rows)) < 1e-12:
        return None
    x = np.linalg.solve(rows, rhs)
    return (float(x[0]), float(x[1]), float(x[2]))


def _at(model: Space, x: float, y: float, z: float) -> int | None:
    for n in model.nodes:
        if (n.x, n.y, n.z) == (x, y, z):
            return n.id
    return None


def add_node(model: Space, x: float, y: float, z: float) -> tuple[Space, int]:
    """A new node at (x, y, z). ValueError if a node is already there."""
    old = _at(model, x, y, z)
    if old is not None:
        raise ValueError(f"Node {old} is already there.")
    out = copy.deepcopy(model)
    nid = out.next_node_id()
    out.nodes.append(SNode(nid, x, y, z))
    return out, nid


def add_member(model: Space, i: int, j: int) -> tuple[Space, int]:
    """A member from node i to node j. It takes the section and material of the last member
    (or the example's values for the first one), so a truss stays a truss and a frame a frame."""
    if i == j:
        raise ValueError("A member needs two different nodes.")
    for m in model.members:
        if {m.i, m.j} == {i, j}:
            raise ValueError(f"Member {m.id} already joins those nodes.")
    out = copy.deepcopy(model)
    mid = out.next_member_id()
    last = out.members[-1] if out.members else None
    if last is None:
        out.members.append(SMember(mid, i, j, DEFAULT_E, DEFAULT_A))
    else:
        out.members.append(
            replace(
                last, id=mid, i=i, j=j, rel_i=(False, False, False), rel_j=(False, False, False)
            )
        )
    return out, mid


def delete(model: Space, node_ids: set[int], member_ids: set[int]) -> Space:
    """Remove the nodes, every member that touches a removed node, and the chosen members."""
    out = copy.deepcopy(model)
    out.nodes = [n for n in out.nodes if n.id not in node_ids]
    out.members = [
        m
        for m in out.members
        if m.id not in member_ids and m.i not in node_ids and m.j not in node_ids
    ]
    return out


def move(model: Space, node_ids: set[int], delta: tuple[float, float, float]) -> Space:
    """Shift the chosen nodes by delta; members follow because they refer to nodes by id."""
    out = copy.deepcopy(model)
    for n in out.nodes:
        if n.id in node_ids:
            n.x, n.y, n.z = n.x + delta[0], n.y + delta[1], n.z + delta[2]
    return out


def copy_to_level(
    model: Space, node_ids: set[int], normal: int, distance: float
) -> tuple[Space, int, int]:
    """Copy the chosen nodes `distance` along global axis `normal` (a storey up, say). A member
    is copied when both its ends are copied, so a copied bay keeps its bracing. Returns
    (model, new node count, new member count); ValueError when a copy would sit on a node."""
    if distance == 0.0:
        raise ValueError("The copy distance must not be zero.")
    chosen = [n for n in model.nodes if n.id in node_ids]
    if not chosen:
        raise ValueError("Select at least one node to copy.")
    out = copy.deepcopy(model)
    taken = {(n.x, n.y, n.z) for n in out.nodes}
    shift = [0.0, 0.0, 0.0]
    shift[normal] = distance
    ids: dict[int, int] = {}
    for n in chosen:
        pos = (n.x + shift[0], n.y + shift[1], n.z + shift[2])
        if pos in taken:
            raise ValueError(f"The copy of node {n.id} would sit on a node that is there.")
        taken.add(pos)
        ids[n.id] = out.next_node_id()
        out.nodes.append(SNode(ids[n.id], *pos))
    count = 0
    for m in list(model.members):
        if m.i in ids and m.j in ids:
            out.members.append(replace(m, id=out.next_member_id(), i=ids[m.i], j=ids[m.j]))
            count += 1
    return out, len(ids), count


def keep_comments(old_text: str, new_text: str) -> str:
    """The new input text with the full-line comments of the old one put back at the top.
    Comments written after an item are not kept (the item is rewritten)."""
    comments = [ln for ln in old_text.splitlines() if ln.strip().startswith("#")]
    if not comments:
        return new_text
    return "\n".join(comments) + "\n" + new_text


NODE_FIELDS = ("x", "y", "z", "fix", "Fx", "Fy", "Fz", "Mx", "My", "Mz")
MEMBER_FIELDS = ("i", "j", "E", "A", "frame", "G", "J", "Iy", "Iz", "roll", "relI", "relJ")
_LOAD_INDEX = {"Fx": 0, "Fy": 1, "Fz": 2, "Mx": 3, "My": 4, "Mz": 5}


def set_field(model: Space, kind: str, item_id: int, field: str, text: str) -> Space:
    """Set one table cell. `text` is what the user typed; ValueError names the problem."""
    out = copy.deepcopy(model)
    try:
        if kind == "node":
            node = next(n for n in out.nodes if n.id == item_id)
            if field in ("x", "y", "z"):
                setattr(node, field, _number(text))
            elif field == "fix":
                node.fix = space._fix_from_text(text.strip(), 0)
            elif field in _LOAD_INDEX:
                load = list(node.F)
                load[_LOAD_INDEX[field]] = _number(text)
                node.F = (load[0], load[1], load[2], load[3], load[4], load[5])
            else:
                raise ValueError(f"No node field {field}.")
        else:
            mem = next(m for m in out.members if m.id == item_id)
            if field in ("i", "j"):
                setattr(mem, field, int(_number(text)))
            elif field in ("E", "A", "G", "J", "Iy", "Iz", "roll"):
                setattr(mem, field, _number(text))
            elif field == "frame":
                mem.frame = _yes(text)
            elif field == "relI":
                mem.rel_i = space._rel_from_text(text.strip(), 0)
            elif field == "relJ":
                mem.rel_j = space._rel_from_text(text.strip(), 0)
            else:
                raise ValueError(f"No member field {field}.")
    except InputError as exc:
        raise ValueError("; ".join(exc.messages)) from exc
    except StopIteration:
        raise ValueError(f"No {kind} {item_id}.") from None
    return out


def _number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{text!r} is not a number.") from None


def _yes(text: str) -> bool:
    if text.strip().lower() in ("yes", "y", "1", "true", "frame"):
        return True
    if text.strip().lower() in ("no", "n", "0", "false", "truss", ""):
        return False
    raise ValueError("Write yes (frame) or no (truss bar).")


def set_design(model: Space, allowable: float, code: str) -> Space:
    """The design settings: an allowable stress (0 = none) and the code ("" or EN 1993-1-1)."""
    if allowable < 0:
        raise ValueError("The allowable stress must not be negative.")
    out = copy.deepcopy(model)
    out.allowable, out.code = allowable, code
    return out


def set_second_order(model: Space, on: bool) -> Space:
    """The P-Δ (second-order) switch of the model."""
    out = copy.deepcopy(model)
    out.second_order = on
    return out


def parse_point(text: str, last: tuple[float, float, float] | None) -> tuple[float, float, float]:
    """A point typed on the command line: "x,y,z" is absolute, "@dx,dy,dz" is from `last`."""
    s = text.strip()
    relative = s.startswith("@")
    if relative:
        if last is None:
            raise ValueError("A relative point (@dx,dy,dz) needs a point before it.")
        s = s[1:]
    parts = [q.strip() for q in s.split(",")]
    if len(parts) != 3:
        raise ValueError("Type a point as x,y,z or @dx,dy,dz.")
    try:
        xyz = [float(q) for q in parts]
    except ValueError:
        raise ValueError(f"{text.strip()!r} is not a point: use numbers as x,y,z.") from None
    if not all(math.isfinite(c) for c in xyz):
        raise ValueError("The point's coordinates must be finite numbers.")
    if relative:
        assert last is not None
        xyz = [xyz[k] + last[k] for k in range(3)]
    return (xyz[0], xyz[1], xyz[2])


def ortho_point(
    start: tuple[float, float, float], p: tuple[float, float, float], plane: WorkPlane
) -> tuple[float, float, float]:
    """p moved onto the horizontal or vertical line through start in the work plane (ortho)."""
    a, b = plane.axes
    out = list(p)
    if abs(p[a] - start[a]) >= abs(p[b] - start[b]):
        out[b] = start[b]
    else:
        out[a] = start[a]
    return (out[0], out[1], out[2])


def midpoints(model: Space) -> list[tuple[float, float, float]]:
    """The midpoint of every member whose two ends are nodes (for object snap)."""
    pos = {n.id: (n.x, n.y, n.z) for n in model.nodes}
    return [
        tuple((pos[m.i][k] + pos[m.j][k]) / 2 for k in range(3))  # type: ignore[misc]
        for m in model.members
        if m.i in pos and m.j in pos
    ]


def merge_nodes(model: Space, tol: float = 1e-6) -> tuple[Space, int, int]:
    """Join nodes that sit at the same place (within tol). The first keeps its id and takes the
    restraints (any) and the loads (summed) of the others; members and node loads are re-pointed
    to it. A member that then joins a node to itself, or repeats another member, is dropped, and
    so are the member loads on it. Returns (model, nodes removed, members removed)."""
    out = copy.deepcopy(model)
    kept: list[SNode] = []
    keep: dict[int, int] = {}
    for n in out.nodes:
        match = next((k for k in kept if math.dist((k.x, k.y, k.z), (n.x, n.y, n.z)) <= tol), None)
        if match is None:
            kept.append(n)
            keep[n.id] = n.id
            continue
        keep[n.id] = match.id
        match.fix = tuple(a or b for a, b in zip(match.fix, n.fix, strict=True))  # type: ignore[assignment]
        match.F = tuple(a + b for a, b in zip(match.F, n.F, strict=True))  # type: ignore[assignment]
    nodes_removed = len(out.nodes) - len(kept)
    members, seen, dropped = [], set(), set()
    for m in out.members:
        i, j = keep[m.i], keep[m.j]
        pair = frozenset((i, j))
        if i == j or pair in seen:
            dropped.add(m.id)
            continue
        seen.add(pair)
        members.append(replace(m, i=i, j=j))
    loads = []
    for ld in out.loads:
        if ld.kind == "node":
            loads.append(replace(ld, target=keep.get(ld.target, ld.target)))
        elif ld.target not in dropped:
            loads.append(ld)
    out.nodes, out.members, out.loads = kept, members, loads
    return out, nodes_removed, len(dropped)


def array_linear(
    model: Space,
    node_ids: set[int],
    delta: tuple[float, float, float],
    count: int,
) -> tuple[Space, int, int]:
    """`count` copies of the chosen nodes and the members between them, copy k shifted by k·delta.
    Returns (model, new nodes, new members); ValueError when a copy would sit on a node."""
    if count < 1:
        raise ValueError("The array needs at least one copy.")
    if not any(delta):
        raise ValueError("The array step must not be zero.")
    chosen = [n for n in model.nodes if n.id in node_ids]
    if not chosen:
        raise ValueError("Select at least one node to array.")
    out = copy.deepcopy(model)
    taken = {(n.x, n.y, n.z) for n in out.nodes}
    ids: dict[tuple[int, int], int] = {}
    for k in range(1, count + 1):
        for n in chosen:
            pos = (n.x + k * delta[0], n.y + k * delta[1], n.z + k * delta[2])
            if pos in taken:
                raise ValueError(f"Copy {k} of node {n.id} would sit on a node that is there.")
            taken.add(pos)
            ids[(k, n.id)] = out.next_node_id()
            out.nodes.append(SNode(ids[(k, n.id)], *pos))
    members = 0
    for k in range(1, count + 1):
        for m in model.members:
            if m.i in node_ids and m.j in node_ids:
                out.members.append(
                    replace(m, id=out.next_member_id(), i=ids[(k, m.i)], j=ids[(k, m.j)])
                )
                members += 1
    return out, len(ids), members

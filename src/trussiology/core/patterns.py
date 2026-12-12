"""Mirror and repeat a part of the truss. Copies that land on a node join it."""

from __future__ import annotations

import copy
import math

from .model import Node, Truss


def _add(truss: Truss, ids: set[int], place: dict[int, tuple[float, float]],
         flip_fx: bool) -> int:
    """Copy the nodes `ids` to `place` and the elements between them. Returns nodes added."""
    tol = 1e-6 * max((math.hypot(n.x, n.y) for n in truss.nodes), default=1.0) or 1e-9
    new_id: dict[int, int] = {}
    added = 0
    for nid in sorted(ids):
        x, y = place[nid]
        same = next((n for n in truss.nodes if math.hypot(n.x - x, n.y - y) <= tol), None)
        if same is not None:  # lands on an existing node (the mirror line, a shared edge)
            new_id[nid] = same.id
            continue
        src = truss.node(nid)
        n = Node(truss.next_node_id(), x, y, Fx=-src.Fx if flip_fx else src.Fx, Fy=src.Fy)
        truss.nodes.append(n)
        new_id[nid] = n.id
        added += 1
    joined = {frozenset((m.i, m.j)) for m in truss.members}
    for m in [m for m in truss.members if m.i in ids and m.j in ids]:
        i, j = new_id[m.i], new_id[m.j]
        if i != j and frozenset((i, j)) not in joined:
            c = copy.copy(m)
            c.id, c.i, c.j = truss.next_member_id(), i, j
            truss.members.append(c)
            joined.add(frozenset((i, j)))
    return added


def mirror(truss: Truss, ids: set[int]) -> int:
    """Mirror the nodes `ids` (and their elements and loads) about the vertical line through
    the right-most of them. Supports are not copied."""
    if not ids:
        raise ValueError("Pick the nodes to mirror first (drag a box with Select).")
    axis = max(truss.node(k).x for k in ids)
    return _add(truss, ids, {k: (2 * axis - truss.node(k).x, truss.node(k).y) for k in ids},
                flip_fx=True)


def repeat(truss: Truss, ids: set[int], copies: int) -> int:
    """Repeat the nodes `ids` to the right `copies` times, each shifted by their width."""
    if not ids:
        raise ValueError("Pick the nodes to repeat first (drag a box with Select).")
    xs = [truss.node(k).x for k in ids]
    width = max(xs) - min(xs)
    if width <= 0:
        raise ValueError("The picked nodes need some width to repeat.")
    added = 0
    for c in range(1, copies + 1):
        added += _add(truss, ids, {k: (truss.node(k).x + c * width, truss.node(k).y)
                                   for k in ids}, flip_fx=False)
    return added


__all__ = ["mirror", "repeat"]

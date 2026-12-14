"""3D templates: a square tower of pin-jointed bars (legs, a ring at each level, and an X
brace in every face of each storey). Pinned at the four base corners; no loads."""

from __future__ import annotations

from .space import SMember, SNode, Space
from .units import DEFAULT_UNITS


def tower(width: float, height: float, levels: int, E: float, A: float) -> Space:  # noqa: N803
    """A tower `width` square and `height` tall, cut into `levels` storeys (at least 1)."""
    if width <= 0 or height <= 0 or levels < 1:
        raise ValueError("The width and height must be positive, with at least one level.")
    h = width / 2
    nodes: list[SNode] = []
    for k in range(levels + 1):
        z = height * k / levels
        for c, (x, y) in enumerate(((-h, -h), (h, -h), (h, h), (-h, h))):
            fix = (True, True, True, False, False, False) if k == 0 else (False,) * 6
            nodes.append(SNode(k * 4 + c + 1, x, y, z, fix))

    def nid(k: int, c: int) -> int:
        return k * 4 + c % 4 + 1

    bars: list[tuple[int, int]] = []
    for k in range(levels + 1):  # a ring at every level
        for c in range(4):
            bars.append((nid(k, c), nid(k, c + 1)))
    for k in range(levels):  # legs and the X brace in each face of the storey
        for c in range(4):
            bars.append((nid(k, c), nid(k + 1, c)))
            bars.append((nid(k, c), nid(k + 1, c + 1)))
            bars.append((nid(k, c + 1), nid(k + 1, c)))
    seen: set[tuple[int, int]] = set()
    members: list[SMember] = []
    for i, j in bars:
        if (i, j) in seen or (j, i) in seen or i == j:
            continue
        seen.add((i, j))
        members.append(SMember(len(members) + 1, i, j, E, A))
    return Space(name="Tower", units=DEFAULT_UNITS, nodes=nodes, members=members)

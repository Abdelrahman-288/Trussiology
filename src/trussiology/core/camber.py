"""Pre-camber: build the truss with the opposite of its dead-load sag, so it ends up level."""

from __future__ import annotations

import copy

from .model import Truss
from .solver import solve


def camber(truss: Truss) -> dict[int, float]:
    """Upward offsets (−v) of every node under dead load: case D with self-weight, unfactored.

    The truss passed in is not changed.
    """
    t = copy.deepcopy(truss)
    if "D" in t.case_names():
        t.switch_case("D")
    t.combo = ""
    for m in t.members:  # dead-load sag only: not heat or support movement
        m.dT = 0.0
    for n in t.nodes:
        n.settle_u = n.settle_v = 0.0
    res = solve(t)
    return {nid: -v for nid, (_u, v) in res.u.items() if v}

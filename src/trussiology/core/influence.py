"""Influence lines and moving loads along a deck (the top or bottom chord).

A load between two deck nodes reaches the truss through them by the lever rule (simply
supported stringers), so each influence line is straight between deck nodes.
"""

from __future__ import annotations

import copy
import math
import re

from .model import Support, Truss
from .results import Result
from .solver import solve


def deck_nodes(truss: Truss, chord: str) -> list[int]:
    """Nodes on the lowest ("bottom") or highest ("top") level, left to right."""
    if not truss.nodes:
        return []
    y = (min if chord == "bottom" else max)(n.y for n in truss.nodes)
    tol = 1e-9 * (max(abs(n.y) for n in truss.nodes) or 1.0)
    return [n.id for n in sorted(truss.nodes, key=lambda n: n.x) if abs(n.y - y) <= tol]


def unit_results(truss: Truss, deck: list[int]) -> list[Result | None]:
    """The solve for a unit downward load at each deck node, alone (no other loads); None
    where the load goes straight into a support and nothing moves."""
    base = copy.deepcopy(truss)
    for n in base.nodes:
        n.Fx = n.Fy = 0.0
    base.cases, base.combo, base.unit_weight, base.case = {}, "", None, "D"
    base.member_loads = []
    for m in base.members:  # influence lines are for live load alone
        m.dT = 0.0
    for n in base.nodes:
        n.settle_u = n.settle_v = 0.0
    out: list[Result | None] = []
    for nid in deck:
        n = base.node(nid)
        fx, fy = 0.0, -1.0
        if n.support == Support.INCLINED:  # the part normal to the surface goes straight down
            a = math.radians(n.support_angle)  # into the support; the part along it does not
            fx, fy = -math.sin(a) * math.cos(a), -math.sin(a) ** 2
        if (n.support != Support.INCLINED and n.support.restrained[1]) or (
                abs(fx) < 1e-12 and abs(fy) < 1e-12):
            out.append(None)  # straight into the support: no element force
            continue
        n.Fx, n.Fy = fx, fy
        out.append(solve(base))
        n.Fx = n.Fy = 0.0
    return out


def influence(truss: Truss, deck: list[int]) -> dict[int, list[float]]:
    """Element id -> force for a unit downward load at each deck node (+ = tension)."""
    results = unit_results(truss, deck)
    return {m.id: [r.P[m.id] if r else 0.0 for r in results] for m in truss.members}


def parse_vehicle(text: str) -> list[tuple[float, float]]:
    """'100' or '100@0, 150@4.3' -> [(load, distance behind the front axle)]."""
    axles = []
    for part in re.split(r"[;,]", text):
        part = part.strip()
        if not part:
            continue
        load, _, at = part.partition("@")
        try:
            axles.append((float(load), float(at) if at.strip() else 0.0))
        except ValueError:
            raise ValueError(f"Cannot read {part!r}: write loads like 100@0, 150@4.3."
                             ) from None
    if not axles or any(p <= 0 or d < 0 for p, d in axles):
        raise ValueError("Give at least one positive load, at distances of 0 or more.")
    return axles


def _at(xs: list[float], ys: list[float], x: float) -> float:
    if x < xs[0] or x > xs[-1]:
        return 0.0
    for k in range(len(xs) - 1):
        if xs[k] <= x <= xs[k + 1]:
            span = xs[k + 1] - xs[k]
            return ys[k] + (ys[k + 1] - ys[k]) * ((x - xs[k]) / span if span else 0.0)
    return ys[-1]


def moving_load(truss: Truss, deck: list[int], axles: list[tuple[float, float]],
                steps: int = 400) -> dict[int, tuple[float, float, float, float]]:
    """Element id -> (max force, front-axle x at max, min force, x at min) as the vehicle
    crosses the deck from left to right."""
    lines = influence(truss, deck)
    xs = [truss.node(k).x for k in deck]
    length = max(d for _, d in axles)
    x0, x1 = xs[0], xs[-1] + length
    out: dict[int, tuple[float, float, float, float]] = {}
    positions = [x0 + (x1 - x0) * s / steps for s in range(steps + 1)]
    positions += [x + d for x in xs for _, d in axles]  # every axle exactly on every node
    for k, ys in lines.items():
        best = (0.0, x0, 0.0, x0)
        for front in positions:
            f = sum(p * _at(xs, ys, front - d) for p, d in axles)
            if f > best[0]:
                best = (f, front, best[2], best[3])
            if f < best[2]:
                best = (best[0], best[1], f, front)
        out[k] = best
    return out

"""Member geometry (computed, never typed)."""

from __future__ import annotations

import math

from .model import Member, Truss


def ends(truss: Truss, member: Member) -> tuple[float, float, float, float]:
    a, b = truss.node(member.i), truss.node(member.j)
    return a.x, a.y, b.x, b.y


def length(truss: Truss, member: Member) -> float:
    xi, yi, xj, yj = ends(truss, member)
    return math.hypot(xj - xi, yj - yi)


def angle_deg(truss: Truss, member: Member) -> float:
    xi, yi, xj, yj = ends(truss, member)
    return math.degrees(math.atan2(yj - yi, xj - xi))


def cosines(truss: Truss, member: Member) -> tuple[float, float]:
    xi, yi, xj, yj = ends(truss, member)
    L = math.hypot(xj - xi, yj - yi)
    return (xj - xi) / L, (yj - yi) / L


def span(truss: Truss) -> float:
    if not truss.nodes:
        return 0.0
    xs = [n.x for n in truss.nodes]
    ys = [n.y for n in truss.nodes]
    return max(max(xs) - min(xs), max(ys) - min(ys))


def deformation_scale(truss: Truss, displacements: dict[int, tuple[float, float]]) -> float:
    """Scale so the largest displacement is about 10% of the truss span."""
    biggest = max((math.hypot(u, v) for u, v in displacements.values()), default=0.0)
    s = span(truss)
    if biggest == 0 or s == 0:
        return 1.0
    raw = 0.1 * s / biggest
    # round to 1, 2 or 5 × 10ⁿ so the chip reads cleanly
    exp = math.floor(math.log10(raw))
    base = raw / 10**exp
    nice = 1 if base < 2 else 2 if base < 5 else 5
    return float(nice * 10**exp)

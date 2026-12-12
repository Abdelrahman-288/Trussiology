"""Support symbols drawn on the canvas: a grey bracket under the node on a plate, wheels for
rollers, and a hatched ground block. Pin plates are blue, roller plates orange. An inclined
roller is the roller symbol tilted to its surface angle."""

from __future__ import annotations

import math
import tkinter as tk

from ...core.model import Support
from .. import theme


def _frame(x: float, y: float, angle: float):  # type: ignore[no-untyped-def]
    """Maps (along, down) in symbol units to screen points; angle in degrees from +x."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return lambda a, d: (x + a * c + d * s, y - a * s + d * c)


def support_box(x: float, y: float, s: float,
                angle: float = 0.0) -> tuple[float, float, float, float]:
    """Screen rectangle the symbol covers (for clicks): left, top, right, bottom."""
    if not angle:
        return x - 1.7 * s, y + 0.3 * s, x + 1.7 * s, y + 3.4 * s
    cx, cy = _frame(x, y, angle)(0, 2.2 * s)
    return cx - 1.5 * s, cy - 1.5 * s, cx + 1.5 * s, cy + 1.5 * s


def draw_support(c: tk.Canvas, x: float, y: float, support: Support, r: float, s: float,
                 fg: str, bg: str, tag: str = "support", angle: float = 0.0) -> None:
    """Draw the symbol for a node at (x, y); s is the symbol size. r and bg are unused now
    but kept so every caller stays the same. angle tilts an inclined roller."""
    if support == Support.FREE:
        return
    P = theme.P
    roller = support not in (Support.NORMAL, Support.FIXED)
    T = _frame(x, y, angle if support == Support.INCLINED else 0.0)

    def poly(pts: list[tuple[float, float]], **kw: object) -> None:
        c.create_polygon(*[v for a, d in pts for v in T(a * s, d * s)], tags=tag, **kw)

    def box(a0: float, d0: float, a1: float, d1: float, **kw: object) -> None:
        poly([(a0, d0), (a1, d0), (a1, d1), (a0, d1)], **kw)

    if support == Support.FIXED:  # a square clamp: the node cannot turn either
        box(-1.0, -1.0, 1.0, 1.5, fill=P["metal_edge"], outline=P["metal_edge"], width=1.2)
    else:  # bracket: rounded top hugging the node, widening to the plate
        poly([(-0.75, -0.75), (0.75, -0.75), (0.85, 0), (1.15, 1.5), (-1.15, 1.5),
              (-0.85, 0)], smooth=True, fill=P["metal"], outline=P["metal_edge"], width=1.2)
        box(-1.15, 0.6, 1.15, 1.5, fill=P["metal"], outline=P["metal_edge"], width=1.2)
    # plate
    p0, p1 = 1.5, 1.82
    box(-1.4, p0, 1.4, p1, outline="", fill=P["deformed"] if roller else P["tension"])
    g = p1
    if roller:  # three wheels between plate and ground
        wr = 0.3
        for k in (-1, 0, 1):
            wx, wy = T(k * 0.85 * s, (p1 + wr) * s)
            c.create_oval(wx - wr * s, wy - wr * s, wx + wr * s, wy + wr * s, fill=fg,
                          outline=fg, tags=tag)
        g = p1 + 2 * wr
    # hatched ground block
    gy1 = g + 0.75
    box(-1.7, g, 1.7, gy1, fill=P["ground"], outline=P["metal_edge"])
    k = -1.7 - 0.75
    while k < 1.7:
        a0, a1 = max(k, -1.7), min(k + 0.75, 1.7)
        c.create_line(*T(a0 * s, (gy1 - (a0 - k)) * s), *T(a1 * s, (gy1 - (a1 - k)) * s),
                      fill=P["metal_edge"], tags=tag)
        k += 0.45
    if support == Support.ROLLER_X:  # side walls: the wheels may not move sideways
        for side in (-1, 1):
            box(side * 1.6 - 0.12, p0 - 0.2, side * 1.6 + 0.12, g, fill=fg, outline=fg)

"""Support symbols drawn on the canvas: a grey bracket under the node on a plate, wheels for
rollers, and a hatched ground block. Pin plates are blue, roller plates orange."""

from __future__ import annotations

import tkinter as tk

from ...core.model import Support
from .. import theme


def support_box(x: float, y: float, s: float) -> tuple[float, float, float, float]:
    """Screen rectangle the symbol covers (for clicks): left, top, right, bottom."""
    return x - 1.7 * s, y + 0.3 * s, x + 1.7 * s, y + 3.4 * s


def draw_support(c: tk.Canvas, x: float, y: float, support: Support, r: float, s: float,
                 fg: str, bg: str, tag: str = "support") -> None:
    """Draw the symbol for a node at (x, y); s is the symbol size. r and bg are unused now
    but kept so every caller stays the same."""
    if support == Support.FREE:
        return
    P = theme.P
    roller = support != Support.NORMAL
    # bracket: rounded top hugging the node, widening to the plate
    top, foot = y - 0.75 * s, y + 1.5 * s
    c.create_polygon(x - 0.75 * s, top, x + 0.75 * s, top, x + 0.85 * s, y,
                     x + 1.15 * s, foot, x - 1.15 * s, foot, x - 0.85 * s, y,
                     smooth=True, fill=P["metal"], outline=P["metal_edge"], width=1.2, tags=tag)
    c.create_rectangle(x - 1.15 * s, y + 0.6 * s, x + 1.15 * s, foot, fill=P["metal"],
                       outline=P["metal_edge"], width=1.2, tags=tag)
    # plate
    p0, p1 = foot, foot + 0.32 * s
    c.create_rectangle(x - 1.4 * s, p0, x + 1.4 * s, p1, outline="",
                       fill=P["deformed"] if roller else P["tension"], tags=tag)
    g = p1
    if roller:  # three wheels between plate and ground
        wr = 0.3 * s
        for k in (-1, 0, 1):
            wx = x + k * 0.85 * s
            c.create_oval(wx - wr, p1, wx + wr, p1 + 2 * wr, fill=fg, outline=fg, tags=tag)
        g = p1 + 2 * wr
    # hatched ground block
    gx0, gx1, gy1 = x - 1.7 * s, x + 1.7 * s, g + 0.75 * s
    c.create_rectangle(gx0, g, gx1, gy1, fill=P["ground"], outline=P["metal_edge"], tags=tag)
    k = gx0 - 0.75 * s
    while k < gx1:
        a0, a1 = max(k, gx0), min(k + 0.75 * s, gx1)
        c.create_line(a0, gy1 - (a0 - k), a1, gy1 - (a1 - k), fill=P["metal_edge"], tags=tag)
        k += 0.45 * s
    if support == Support.ROLLER_X:  # side walls: the wheels may not move sideways
        for side in (-1, 1):
            wx = x + side * 1.6 * s
            c.create_rectangle(wx - 0.12 * s, p0 - 0.2 * s, wx + 0.12 * s, g, fill=fg,
                               outline=fg, tags=tag)

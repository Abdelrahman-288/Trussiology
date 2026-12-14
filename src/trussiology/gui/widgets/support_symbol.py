"""Support symbols drawn on the canvas, in the textbook style: an outlined triangle for a pin,
a triangle on two wheels for a roller, a block for a fixed support, each on a ground line with
hatching. A roller that holds u stands beside the node against a wall; an inclined roller is
the roller tilted to its surface angle."""

from __future__ import annotations

import math
import tkinter as tk

from ...core.model import Support
from ...core.support_shapes import SPECKS, support_shapes, tones
from .. import theme


def _frame(x: float, y: float, angle: float):  # type: ignore[no-untyped-def]
    """Maps (along, down) in symbol units to screen points; angle in degrees from +x."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return lambda a, d: (x + a * c + d * s, y - a * s + d * c)


def support_box(x: float, y: float, s: float,
                angle: float = 0.0) -> tuple[float, float, float, float]:
    """Screen rectangle the symbol covers (for clicks): left, top, right, bottom."""
    if not angle:
        return x - 1.9 * s, y + 0.3 * s, x + 1.9 * s, y + 3.3 * s
    cx, cy = _frame(x, y, angle)(0, 1.8 * s)
    return cx - 1.8 * s, cy - 1.8 * s, cx + 1.8 * s, cy + 1.8 * s


def draw_support(c: tk.Canvas, x: float, y: float, support: Support, r: float, s: float,
                 fg: str, bg: str, tag: str | tuple[str, ...] = "support",
                 angle: float = 0.0) -> None:
    """Draw the symbol (a steel bearing on a concrete pad, core.support_shapes) for a node at
    (x, y); s is the symbol size. r, fg and bg are unused now but kept so every caller stays
    the same. angle comes from symbol_angle."""
    tone = tones(theme.P["canvas"], theme.P["metal_edge"])
    w = max(1.0, s / 16)
    T = _frame(x, y, angle)
    for kind, pts in support_shapes(support):
        fill, edge = tone[kind]
        xy = [v for a, d in pts for v in T(a * s, d * s)]
        if kind in ("roller", "bolt"):
            cx, cy, rad = xy[0], xy[1], pts[1][0] * s
            c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, fill=fill, outline=edge,
                          width=w, tags=tag)
            if kind == "roller":  # a glint, so it reads as a round bar
                c.create_arc(cx - 0.7 * rad, cy - 0.7 * rad, cx + 0.7 * rad, cy + 0.7 * rad,
                             start=60, extent=70, style="arc", outline=tone["shine"][0],
                             width=w, tags=tag)
        elif kind == "hatch":
            c.create_line(*xy, fill=edge, width=1, tags=tag)
        else:
            c.create_polygon(*xy, fill=fill, outline=edge, width=w, tags=tag)
            (a0, d0), (a1, _), (_, d2) = pts[0], pts[1], pts[2]
            if kind == "plate":  # lit along the top edge
                c.create_line(*T((a0 + 0.12) * s, (d0 + 0.1) * s),
                              *T((a1 - 0.12) * s, (d0 + 0.1) * s),
                              fill=tone["shine"][0], width=w, tags=tag)
            elif kind == "concrete":
                for fa, fd in SPECKS:
                    px, py = T((a0 + fa * (a1 - a0)) * s, (d0 + fd * (d2 - d0)) * s)
                    k = max(0.8, s / 14)
                    c.create_oval(px - k, py - k, px + k, py + k, fill=tone["speck"][0],
                                  outline="", tags=tag)

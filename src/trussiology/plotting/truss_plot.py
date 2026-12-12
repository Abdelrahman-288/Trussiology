"""Matplotlib figure of the truss: initial and deformed layers, chips, supports, loads."""

from __future__ import annotations

import math

from matplotlib.axes import Axes
from matplotlib.figure import Figure, SubFigure
from matplotlib.patches import Circle, FancyArrowPatch, Polygon, Rectangle

from ..core.formatting import num, signed
from ..core.geometry import deformation_scale, span
from ..core.model import Support, Truss
from ..core.reporting import state
from ..core.results import Result


def figure(truss: Truss, result: Result | None, scale: float | None = None,
           show_chips: bool = True, palette: dict[str, str] | None = None,
           ax: Axes | None = None) -> Figure | SubFigure:
    """Draw the truss on a new figure, or on `ax` (the PDF report passes its own)."""
    P = palette or {}
    c = {k: P.get(k, d) for k, d in (
        ("canvas", "#ffffff"), ("text", "#1f1f1f"), ("initial", "#5E5E5E"),
        ("deformed", "#BA7517"), ("tension", "#185FA5"), ("compression", "#A32D2D"),
        ("load", "#534AB7"), ("tension_wash", "#e3eefa"), ("danger_wash", "#fbe6e6"),
        ("zero_wash", "#ececec"), ("text2", "#5c5c5c"))}
    own_figure = ax is None  # the PDF report draws into its own axes and has its own title
    if ax is None:
        fig: Figure | SubFigure = Figure(figsize=(9, 6), facecolor=c["canvas"])
        ax = fig.add_subplot(1, 1, 1)
    else:
        fig = ax.figure
    ax.set_facecolor(c["canvas"])
    ax.set_aspect("equal")
    ax.axis("off")
    s = span(truss) or 1.0
    k = scale if scale is not None else (deformation_scale(truss, result.u) if result else 1.0)
    ids = {n.id for n in truss.nodes}
    members = [m for m in truss.members if m.i in ids and m.j in ids]

    for m in members:
        a, b = truss.node(m.i), truss.node(m.j)
        ax.plot([a.x, b.x], [a.y, b.y], color=c["initial"], lw=4, solid_capstyle="round",
                zorder=1, label="Initial" if m is members[0] else None)
    if result:
        for m in members:
            a, b = truss.node(m.i), truss.node(m.j)
            ua, ub = result.u.get(a.id, (0, 0)), result.u.get(b.id, (0, 0))
            ax.plot([a.x + k * ua[0], b.x + k * ub[0]], [a.y + k * ua[1], b.y + k * ub[1]],
                    color=c["deformed"], lw=2, ls="--", zorder=2,
                    label=f"Deformed ×{num(k)}" if m is members[0] else None)
            p = result.P.get(m.id, 0.0)
            L = math.hypot(b.x - a.x, b.y - a.y)
            ux, uy = (b.x - a.x) / L, (b.y - a.y) / L
            if p != 0:
                color = c["tension"] if p > 0 else c["compression"]
                near, far = 0.06 * L, 0.18 * L
                for (sx, sy), sg in (((a.x, a.y), 1), ((b.x, b.y), -1)):
                    p1 = (sx + sg * ux * near, sy + sg * uy * near)
                    p2 = (sx + sg * ux * far, sy + sg * uy * far)
                    tail, head = (p2, p1) if p > 0 else (p1, p2)
                    ax.add_patch(FancyArrowPatch(tail, head, arrowstyle="-|>", color=color,
                                                 mutation_scale=12, zorder=3))
            if show_chips:
                st = state(p)
                color, wash = {"Tension": (c["tension"], c["tension_wash"]),
                               "Compression": (c["compression"], c["danger_wash"])}.get(
                    st, (c["text2"], c["zero_wash"]))
                nx, ny = -uy, ux
                if ny < 0 or (ny == 0 and nx < 0):
                    nx, ny = -nx, -ny
                ax.text((a.x + b.x) / 2 + nx * 0.06 * s, (a.y + b.y) / 2 + ny * 0.06 * s,
                        f"E{m.id} · {st} · {signed(p)} {truss.units.force}", color=color,
                        ha="center", va="center", fontsize=8, zorder=5,
                        bbox={"boxstyle": "round,pad=0.3", "fc": wash, "ec": color})

    r = 0.04 * s
    for n in truss.nodes:
        if n.support != Support.FREE:
            _support(ax, n.x, n.y, n.support, 0.6 * r, c)
        ax.text(n.x, n.y, str(n.id), ha="center", va="center", fontsize=8, color=c["text"],
                zorder=6, bbox={"boxstyle": "circle,pad=0.3", "fc": c["canvas"], "ec": c["text"]})
    loaded = [n for n in truss.nodes if n.Fx or n.Fy]
    fmax = max((math.hypot(n.Fx, n.Fy) for n in loaded), default=1.0)
    for n in loaded:
        mag = math.hypot(n.Fx, n.Fy)
        length = (0.12 + 0.13 * mag / fmax) * s
        dx, dy = n.Fx / mag, n.Fy / mag
        # from the node, pointing the way the force acts, with a value pill at the head
        ax.add_patch(FancyArrowPatch((n.x, n.y), (n.x + dx * length, n.y + dy * length),
                                     arrowstyle="-|>", color=c["load"], lw=2.5,
                                     mutation_scale=16, shrinkA=8, zorder=4))
        ax.text(n.x + dx * length * 1.25, n.y + dy * length * 1.25,
                f"{num(mag)} {truss.units.force}", color="#ffffff", fontsize=8,
                fontweight="bold", ha="center", va="center", zorder=5,
                bbox={"boxstyle": "round,pad=0.35", "fc": c["load"], "ec": c["load"]})
    if own_figure:
        ax.set_title(truss.name, color=c["text"])
    if members:
        ax.legend(loc="upper right", fontsize=8, frameon=False, labelcolor=c["text"])
    ax.margins(0.15)
    return fig


def _support(ax: Axes, x: float, y: float, sup: Support, u: float, c: dict[str, str]) -> None:
    """Same symbol as the app: grey bracket, blue (pin) or orange (roller) plate, wheels,
    hatched ground. u is the symbol unit in data coordinates (y up)."""
    metal, edge = "#c5cad1", "#7b838d"
    roller = sup != Support.NORMAL
    foot = y - 1.5 * u
    ax.add_patch(Polygon([(x - 0.75 * u, y + 0.75 * u), (x + 0.75 * u, y + 0.75 * u),
                          (x + 1.15 * u, foot), (x - 1.15 * u, foot)], closed=True,
                         fc=metal, ec=edge, lw=0.8, zorder=0.5))
    p1 = foot - 0.32 * u
    ax.add_patch(Rectangle((x - 1.4 * u, p1), 2.8 * u, 0.32 * u, lw=0, zorder=0.6,
                           fc=c["deformed"] if roller else c["tension"]))
    g = p1
    if roller:
        for k in (-1, 0, 1):
            ax.add_patch(Circle((x + k * 0.85 * u, p1 - 0.3 * u), 0.3 * u, fc=c["text"],
                                lw=0, zorder=0.6))
        g = p1 - 0.6 * u
    ax.add_patch(Rectangle((x - 1.7 * u, g - 0.75 * u), 3.4 * u, 0.75 * u, fc="#e8eaed",
                           ec=edge, lw=0.8, hatch="////", zorder=0.5))
    if sup == Support.ROLLER_X:
        for side in (-1, 1):
            ax.add_patch(Rectangle((x + side * 1.6 * u - 0.12 * u, g), 0.24 * u, 0.85 * u,
                                   fc=c["text"], lw=0, zorder=0.6))

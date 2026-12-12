"""Matplotlib figure of the truss: initial and deformed layers, chips, supports, loads."""

from __future__ import annotations

import math

from matplotlib.axes import Axes
from matplotlib.figure import Figure, SubFigure
from matplotlib.patches import Circle, FancyArrowPatch, Patch, Polygon, Rectangle
from matplotlib.transforms import Affine2D

from ..core.formatting import num, signed
from ..core.geometry import deformation_scale, span
from ..core.model import Support, Truss
from ..core.reporting import state
from ..core.results import Result


def figure(truss: Truss, result: Result | None, scale: float | None = None,
           show_chips: bool = True, palette: dict[str, str] | None = None,
           ax: Axes | None = None, diagram: str = "") -> Figure | SubFigure:
    """Draw the truss on a new figure, or on `ax` (the PDF report passes its own).

    diagram "N", "V" or "M" draws that internal-force diagram along the frame elements in
    place of the deformed shape and labels."""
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

    pmax = max((abs(p) for p in result.P.values()), default=0.0) if result else 0.0
    buckle_label = "Buckles"
    for m in members:
        a, b = truss.node(m.i), truss.node(m.j)
        p = result.P.get(m.id, 0.0) if result else 0.0
        color = c["initial"]
        if pmax and p:  # colour by force, as in the app
            full = c["tension"] if p > 0 else c["compression"]
            color = _mix(c["initial"], full, 0.25 + 0.75 * abs(p) / pmax)
        if result and result.buckling.get(m.id, (0.0, 0.0))[1] >= 1:
            ax.plot([a.x, b.x], [a.y, b.y], color=c["compression"], lw=9, ls="--",
                    alpha=0.5, zorder=0.9, label=buckle_label)
            buckle_label = None
        ax.plot([a.x, b.x], [a.y, b.y], color=color, lw=4, solid_capstyle="round",
                zorder=1, label="Initial" if m is members[0] else None)
    if result and diagram in ("N", "V", "M") and result.diagrams:
        _diagram(ax, truss, result, diagram, c)
    elif result:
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
            _support(ax, n.x, n.y, n.support, 0.6 * r, c,
                     n.support_angle if n.support == Support.INCLINED else 0.0)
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


def _diagram(ax: Axes, truss: Truss, result: Result, kind: str, c: dict[str, str]) -> None:
    """N, V or M along each frame element, offset across it (M on the tension side)."""
    big = max((abs(v) for d in result.diagrams.values() for v in getattr(d, kind)),
              default=0.0)
    if not big:
        return
    scale = 0.12 * (span(truss) or 1.0) / big
    color = {"N": c["tension"], "V": c["deformed"], "M": "#13855F"}[kind]
    unit = truss.units.force + (f"·{truss.units.length}" if kind == "M" else "")
    sgn = -1 if kind == "M" else 1
    for k, d in result.diagrams.items():
        m = truss.member(k)
        a, b = truss.node(m.i), truss.node(m.j)
        L = d.x[-1] or 1.0
        lx, ly = (b.x - a.x) / L, (b.y - a.y) / L
        nx, ny = -ly, lx  # local +y
        vals = getattr(d, kind)
        pts = [(a.x + lx * x + sgn * nx * v * scale, a.y + ly * x + sgn * ny * v * scale)
               for x, v in zip(d.x, vals, strict=True)]
        ax.add_patch(Polygon([(a.x, a.y), *pts, (b.x, b.y)], closed=True, fc=color,
                             alpha=0.22, lw=0, zorder=2))
        ax.plot([p[0] for p in pts], [p[1] for p in pts], color=color, lw=1.5, zorder=2.5)
        xp, vp = d.peak(kind)
        if vp:
            off = 1.25 * sgn * vp * scale
            ax.text(a.x + lx * xp + nx * off, a.y + ly * xp + ny * off,
                    f"{signed(vp)}", color=color, fontsize=7, ha="center", va="center",
                    zorder=5)
    ax.plot([], [], color=color, lw=1.5, label=f"{kind} [{unit}]")


def _support(ax: Axes, x: float, y: float, sup: Support, u: float, c: dict[str, str],
             angle: float = 0.0) -> None:
    """Same symbol as the app: grey bracket, blue (pin) or orange (roller) plate, wheels,
    hatched ground. u is the symbol unit in data coordinates (y up). angle tilts it."""
    tr = Affine2D().rotate_deg_around(x, y, angle) + ax.transData

    def add(patch: Patch) -> None:
        patch.set_transform(tr)
        ax.add_patch(patch)

    metal, edge = "#c5cad1", "#7b838d"
    roller = sup not in (Support.NORMAL, Support.FIXED)
    foot = y - 1.5 * u
    if sup == Support.FIXED:  # square clamp: no rotation either
        add(Rectangle((x - u, foot), 2 * u, 2.5 * u, fc=edge, ec=edge, lw=0.8, zorder=0.5))
    else:
        add(Polygon([(x - 0.75 * u, y + 0.75 * u), (x + 0.75 * u, y + 0.75 * u),
                     (x + 1.15 * u, foot), (x - 1.15 * u, foot)], closed=True,
                    fc=metal, ec=edge, lw=0.8, zorder=0.5))
    p1 = foot - 0.32 * u
    add(Rectangle((x - 1.4 * u, p1), 2.8 * u, 0.32 * u, lw=0, zorder=0.6,
                           fc=c["deformed"] if roller else c["tension"]))
    g = p1
    if roller:
        for k in (-1, 0, 1):
            add(Circle((x + k * 0.85 * u, p1 - 0.3 * u), 0.3 * u, fc=c["text"],
                                lw=0, zorder=0.6))
        g = p1 - 0.6 * u
    add(Rectangle((x - 1.7 * u, g - 0.75 * u), 3.4 * u, 0.75 * u, fc="#e8eaed",
                           ec=edge, lw=0.8, hatch="////", zorder=0.5))
    if sup == Support.ROLLER_X:
        for side in (-1, 1):
            add(Rectangle((x + side * 1.6 * u - 0.12 * u, g), 0.24 * u, 0.85 * u,
                                   fc=c["text"], lw=0, zorder=0.6))


def _mix(c1: str, c2: str, t: float) -> str:
    a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]
    b = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))

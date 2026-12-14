"""Textbook-style truss figures drawn with matplotlib, for the figure reader's tests."""

import io

import matplotlib

matplotlib.use("Agg")
from matplotlib.figure import Figure  # noqa: E402
from matplotlib.patches import Circle, FancyArrow, Polygon  # noqa: E402


def figure_png(nodes, bars, pins=(), rollers=(), loads=(), leader=None, size=(5, 3)):
    """nodes {id: (x, y)}; bars [(i, j)]; pins/rollers [id]; loads [(id, dx, dy[, True])]
    in units of the drawing; leader ((x0, y0), (x1, y1)) a thin label line that must be ignored."""
    fig = Figure(figsize=size, dpi=120)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_aspect("equal")
    ax.axis("off")
    for i, j in bars:
        (xa, ya), (xb, yb) = nodes[i], nodes[j]
        ax.plot([xa, xb], [ya, yb], color="k", lw=2.2)
    for x, y in nodes.values():
        ax.add_patch(Circle((x, y), 0.12, color="k", zorder=3))
    for n in pins:
        x, y = nodes[n]
        ax.add_patch(Polygon([(x, y - 0.12), (x - 0.35, y - 0.6), (x + 0.35, y - 0.6)],
                             fill=False, lw=1.5))
        ax.plot([x - 0.5, x + 0.5], [y - 0.6, y - 0.6], color="k", lw=1.5)
    for n in rollers:
        x, y = nodes[n]
        ax.add_patch(Circle((x, y - 0.32), 0.18, fill=False, lw=1.5))
        ax.plot([x - 0.5, x + 0.5], [y - 0.52, y - 0.52], color="k", lw=1.5)
    for n, dx, dy, *into in loads:  # into: the head touches the joint, the tail is away
        x, y = nodes[n]
        x0, y0 = (x - 1.2 * dx, y - 1.2 * dy) if into else (x + 0.25 * dx, y + 0.25 * dy)
        ax.add_patch(FancyArrow(x0, y0, dx, dy, width=0.04,
                                head_width=0.22, head_length=0.3, color="k",
                                length_includes_head=True))
    if leader:
        (x0, y0), (x1, y1) = leader
        ax.plot([x0, x1], [y0, y1], color="k", lw=0.6)
    xs = [p[0] for p in nodes.values()]
    ys = [p[1] for p in nodes.values()]
    ax.set_xlim(min(xs) - 1.5, max(xs) + 1.5)
    ax.set_ylim(min(ys) - 2.0, max(ys) + 2.0)
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor="white")
    return buf.getvalue()

"""Ready-made trusses: Pratt, Howe and Warren (parallel chords) and Fink (roof)."""

from __future__ import annotations

from .model import Member, Node, Support, Truss

KINDS = ("Pratt", "Howe", "Warren", "Fink")


def make(kind: str, span: float, height: float, panels: int, E: float, A: float,
         truss: Truss) -> None:
    """Replace the nodes and elements of `truss` with a template; pin left, roller right.

    Pratt/Howe use an even number of panels; Warren any; Fink always has 3 bottom panels.
    """
    if span <= 0 or height <= 0:
        raise ValueError("Span and height must be positive.")
    pts: list[tuple[float, float]] = []
    bars: list[tuple[int, int]] = []

    def node(x: float, y: float) -> int:
        pts.append((x, y))
        return len(pts)

    if kind == "Fink":
        b = [node(span * k / 3, 0.0) for k in range(4)]
        q1, apex, q3 = (node(span / 4, height / 2), node(span / 2, height),
                        node(3 * span / 4, height / 2))
        bars = [(b[0], b[1]), (b[1], b[2]), (b[2], b[3]),
                (b[0], q1), (q1, apex), (apex, q3), (q3, b[3]),
                (b[1], q1), (b[1], apex), (b[2], apex), (b[2], q3)]
    elif kind == "Warren":
        n = max(panels, 1)
        b = [node(span * k / n, 0.0) for k in range(n + 1)]
        top = [node(span * (k + 0.5) / n, height) for k in range(n)]
        bars = [(b[k], b[k + 1]) for k in range(n)] + [(top[k], top[k + 1])
                                                         for k in range(n - 1)]
        bars += [p for k in range(n) for p in ((b[k], top[k]), (top[k], b[k + 1]))]
    elif kind in ("Pratt", "Howe"):
        n = max(2, panels + panels % 2)  # even, so the diagonals mirror at mid-span
        b = [node(span * k / n, 0.0) for k in range(n + 1)]
        tops = {k: node(span * k / n, height) for k in range(1, n)}
        bars = [(b[k], b[k + 1]) for k in range(n)]
        bars += [(tops[k], tops[k + 1]) for k in range(1, n - 1)]
        bars += [(b[k], tops[k]) for k in range(1, n)]  # verticals
        bars += [(b[0], tops[1]), (tops[n - 1], b[n])]  # end diagonals
        for k in range(1, n - 1):  # panel k .. k+1
            left = k + 1 <= n // 2
            if (kind == "Pratt") == left:  # Pratt: diagonals fall towards mid-span
                bars.append((tops[k], b[k + 1]))
            else:
                bars.append((b[k], tops[k + 1]))
    else:
        raise ValueError(f"Unknown truss type {kind!r}.")
    truss.nodes = [Node(k + 1, x, y) for k, (x, y) in enumerate(pts)]
    truss.nodes[0].support = Support.NORMAL
    right = max(truss.nodes, key=lambda nd: (nd.y == 0, nd.x))
    right.support = Support.ROLLER_Y
    truss.members = [Member(k + 1, i, j, E, A) for k, (i, j) in enumerate(bars)]
    truss.cases, truss.case, truss.combo = {}, "D", ""

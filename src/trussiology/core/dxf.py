"""DXF in and out (plain-text DXF, no library): elements are LINEs, one drawing unit is one
length unit of the truss."""

from __future__ import annotations

import math

from .model import Member, Node, Truss
from .support_shapes import support_shapes, symbol_angle


def to_dxf(truss: Truss) -> str:
    """LINEs on layer MEMBERS, node numbers as TEXT on layer NODES, support symbols (the
    app's own, from core.support_shapes) as LINEs and CIRCLEs on layer SUPPORTS."""
    out = ["0", "SECTION", "2", "ENTITIES"]
    ids = {n.id for n in truss.nodes}
    for m in truss.members:
        if m.i in ids and m.j in ids:
            a, b = truss.node(m.i), truss.node(m.j)
            out += ["0", "LINE", "8", "MEMBERS", "10", repr(a.x), "20", repr(a.y), "30", "0.0",
                    "11", repr(b.x), "21", repr(b.y), "31", "0.0"]
    xs = [n.x for n in truss.nodes] or [0.0]
    size = (max(xs) - min(xs)) / 80 or 1.0
    out += _support_entities(truss, 2.5 * size)
    for n in truss.nodes:
        out += ["0", "TEXT", "8", "NODES", "10", repr(n.x + size / 2), "20", repr(n.y + size / 2),
                "30", "0.0", "40", repr(size), "1", str(n.id)]
    out += ["0", "ENDSEC", "0", "EOF"]
    return "\n".join(out) + "\n"


SUPPORTS = "SUPPORTS"  # a layer the importer skips: symbols, not elements


def _support_entities(truss: Truss, u: float) -> list[str]:
    out: list[str] = []
    for n in truss.nodes:
        a = math.radians(symbol_angle(truss, n))
        ca, sa = math.cos(a), math.sin(a)

        def at(p: tuple[float, float], n: Node = n, ca: float = ca,
               sa: float = sa) -> tuple[float, float]:
            return n.x + (p[0] * ca + p[1] * sa) * u, n.y + (p[0] * sa - p[1] * ca) * u

        for kind, pts in support_shapes(n.support):
            if kind in ("roller", "bolt"):
                (cx, cy), r = at(pts[0]), pts[1][0] * u
                out += ["0", "CIRCLE", "8", SUPPORTS, "10", repr(cx), "20", repr(cy), "30",
                        "0.0", "40", repr(r)]
                continue
            xy = [at(p) for p in pts] + ([at(pts[0])] if kind != "hatch" else [])
            for (x0, y0), (x1, y1) in zip(xy, xy[1:], strict=False):
                out += ["0", "LINE", "8", SUPPORTS, "10", repr(x0), "20", repr(y0), "30", "0.0",
                        "11", repr(x1), "21", repr(y1), "31", "0.0"]
    return out


def _pairs(text: str) -> list[tuple[int, str]]:
    lines = [s.strip() for s in text.splitlines()]
    if len(lines) % 2:
        lines.append("")
    try:
        return [(int(lines[k]), lines[k + 1]) for k in range(0, len(lines) - 1, 2)]
    except ValueError:
        raise ValueError("This is not a plain-text DXF file.") from None


def segments(text: str) -> list[tuple[float, float, float, float]]:
    """Line segments of every LINE and LWPOLYLINE in the file."""
    segs: list[tuple[float, float, float, float]] = []
    ent: str | None = None
    vals: list[tuple[int, str]] = []

    def flush() -> None:
        if any(c == 8 and v.upper() == SUPPORTS for c, v in vals):
            return  # our own support symbols: not elements
        if ent == "LINE":
            d = {c: float(v) for c, v in vals if c in (10, 20, 11, 21)}
            if len(d) == 4:
                segs.append((d[10], d[20], d[11], d[21]))
        elif ent == "LWPOLYLINE":
            xs = [float(v) for c, v in vals if c == 10]
            ys = [float(v) for c, v in vals if c == 20]
            pts = list(zip(xs, ys, strict=False))
            closed = any(c == 70 and int(v) & 1 for c, v in vals)
            if closed and len(pts) > 2:
                pts.append(pts[0])
            segs.extend((*p, *q) for p, q in zip(pts, pts[1:], strict=False))

    pairs = _pairs(text)
    sectioned = any(c == 0 and v == "SECTION" for c, v in pairs)
    section, in_entities = "", not sectioned  # a bare list of entities has no sections
    for k, (code, value) in enumerate(pairs):
        if code == 0:
            if in_entities:
                flush()
            ent, vals = value, []
            if value == "SECTION":
                nxt = pairs[k + 1] if k + 1 < len(pairs) else (0, "")
                section = nxt[1] if nxt[0] == 2 else ""
                in_entities = False
            elif value == "ENDSEC":
                in_entities = False
            elif section == "ENTITIES":
                in_entities = True  # block definitions (BLOCKS) and the rest are skipped
        else:
            vals.append((code, value))
    if in_entities:
        flush()
    return segs


def from_dxf(text: str, E: float, A: float) -> Truss:  # noqa: N803
    """A truss from the lines of a drawing: line ends that meet become one node."""
    segs = [s for s in segments(text) if math.hypot(s[2] - s[0], s[3] - s[1]) > 0]
    if not segs:
        raise ValueError("The drawing has no lines (LINE or LWPOLYLINE) to turn into elements.")
    span = max(max(abs(v) for v in s) for s in segs) or 1.0
    tol = 1e-6 * span
    t = Truss()

    def node(x: float, y: float) -> int:
        for n in t.nodes:
            if math.hypot(n.x - x, n.y - y) <= tol:
                return n.id
        t.nodes.append(Node(t.next_node_id(), x, y))
        return t.nodes[-1].id

    joined: set[frozenset[int]] = set()
    for x1, y1, x2, y2 in segs:
        i, j = node(x1, y1), node(x2, y2)
        if i != j and frozenset((i, j)) not in joined:
            joined.add(frozenset((i, j)))
            t.members.append(Member(t.next_member_id(), i, j, E, A))
    return t

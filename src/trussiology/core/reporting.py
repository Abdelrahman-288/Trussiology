"""Text report and CSV export (pure, no GUI)."""

from __future__ import annotations

import csv
import io
import math

from .formatting import num
from .geometry import angle_deg, length
from .model import Truss
from .results import Result
from .sections import section_name


def state(p: float) -> str:
    return "Tension" if p > 0 else "Compression" if p < 0 else "Zero"


def _table(header: list[str], rows: list[list[str]]) -> str:
    widths = [max(len(r[c]) for r in [header, *rows]) for c in range(len(header))]
    out = ["  ".join(h.rjust(w) for h, w in zip(header, widths, strict=True))]
    out += ["  ".join(v.rjust(w) for v, w in zip(r, widths, strict=True)) for r in rows]
    return "\n".join(out)


def member_list(truss: Truss) -> tuple[list[list[str]], float, float | None]:
    """Rows (element, section, L, A, weight), total length, total weight (None without γ)."""
    g = truss.unit_weight
    rows, total_L, total_W = [], 0.0, 0.0
    for m in truss.members:
        L = length(truss, m)
        total_L += L
        total_W += g * m.A * L if g else 0.0
        rows.append([f"E{m.id}", section_name(m.A, m.I, truss.units) or "Custom", num(L),
                     num(m.A), num(g * m.A * L) if g else "—"])
    return rows, total_L, total_W if g else None


def connections(truss: Truss, result: Result) -> list[list[str]]:
    """Per joint: every element's force (what its bolts or welds carry), the largest, and the
    support reaction."""
    rows = []
    for n in truss.nodes:
        forces = [(m.id, result.P[m.id]) for m in truss.members
                  if n.id in (m.i, m.j) and m.id in result.P]
        if not forces:
            continue
        rx, ry = result.R.get(n.id, (0.0, 0.0))
        rows.append([str(n.id), ", ".join(f"E{k} {num(p)}" for k, p in forces),
                     num(max(abs(p) for _, p in forces)),
                     num(math.hypot(rx, ry)) if n.id in result.R else "—"])
    return rows


def joint_node(truss: Truss) -> int:
    """The node for the hand check: the one with the largest load (else the first)."""
    loaded = [n for n in truss.nodes if n.Fx or n.Fy]
    if not loaded:
        return truss.nodes[0].id
    return max(loaded, key=lambda n: math.hypot(n.Fx, n.Fy)).id


def joint_check(truss: Truss, result: Result, nid: int) -> tuple[list[list[str]], float, float]:
    """Method of joints at one node: each force's x and y parts; they must sum to zero.

    A member in tension pulls the node towards its other end.
    """
    n = truss.node(nid)
    rows: list[list[str]] = []
    sx = sy = 0.0
    for m in truss.members:
        if nid not in (m.i, m.j):
            continue
        o = truss.node(m.j if m.i == nid else m.i)
        L = math.hypot(o.x - n.x, o.y - n.y)
        cx, cy = (o.x - n.x) / L, (o.y - n.y) / L
        p = result.P[m.id]
        sx, sy = sx + p * cx, sy + p * cy
        rows.append([f"E{m.id} (to node {o.id})", num(p), num(cx), num(cy), num(p * cx),
                     num(p * cy)])
    for what, (fx, fy) in (("Load", (n.Fx, n.Fy)), ("Reaction", result.R.get(nid, (0, 0)))):
        if fx or fy:
            sx, sy = sx + fx, sy + fy
            rows.append([what, "", "", "", num(fx), num(fy)])
    return rows, sx, sy


def report_text(truss: Truss, result: Result) -> str:
    u = truss.units
    parts = [
        f"Trussiology analysis report: {truss.name}",
        f"Units: {u.key} (force {u.force}, length {u.length}, stress {u.stress}, area {u.area})",
        f"Nodes {len(truss.nodes)}, elements {len(truss.members)}; {result.determinacy}",
        f"Loads analysed: {result.load_title}",
        *([f"Project no.: {truss.project_no}"] if truss.project_no else []),
        "",
        "NODES",
        _table(
            ["node", f"x [{u.length}]", f"y [{u.length}]"],
            [[str(n.id), num(n.x), num(n.y)] for n in truss.nodes],
        ),
        "",
        "MEMBERS",
        _table(
            ["element", "i", "j", f"E [{u.stress}]", f"A [{u.area}]", f"L [{u.length}]", "φ [°]"],
            [
                [str(m.id), str(m.i), str(m.j), num(m.E), num(m.A),
                 num(length(truss, m)), num(angle_deg(truss, m))]
                for m in truss.members
            ],
        ),
        "",
        "SUPPORTS",
        _table(
            ["node", "support", f"settlement u, v [{u.length}]"],
            [[str(n.id), n.support.label + (f" at {num(n.support_angle)}°"
                                            if n.support.value == "inclined" else ""),
              f"{num(n.settle_u)}, {num(n.settle_v)}"]
             for n in truss.nodes if n.support.value != "free"],
        ),
        "",
        "LOADS",
        _table(
            ["node", f"Fx [{u.force}]", f"Fy [{u.force}]"],
            [[str(n.id), num(n.Fx), num(n.Fy)] for n in truss.nodes if n.Fx or n.Fy],
        ),
        "",
        "NODAL DISPLACEMENTS",
        _table(
            ["node", f"u [{u.length}]", f"v [{u.length}]"],
            [[str(k), num(a), num(b)] for k, (a, b) in result.u.items()],
        ),
        "",
        "MEMBER FORCES",
        _table(
            ["element", f"P [{u.force}]", f"σ [{u.stress}]", "state"]
            + (["utilisation"] if result.utilisation else []),
            [[str(k), num(p), num(result.sigma[k]), state(p)]
             + ([f"{result.check_ratio(k) or 0.0:.0%}"] if result.utilisation else [])
             for k, p in result.P.items()],
        ),
        "",
        *(["BUCKLING (Euler, pinned ends)", *result.buckling_notes, ""]
          if result.buckling_notes else []),
        *(["ENVELOPE OF COMBINATIONS", _table(
            ["element", f"max P [{u.force}]", "by", f"min P [{u.force}]", "by",
             "worst check", "by"],
            [[str(k), num(e.p_max), e.by_max, num(e.p_min), e.by_min,
              f"{e.ratio:.0%}" if result.utilisation else "—", e.by_ratio]
             for k, e in result.envelope.items()]), ""] if result.envelope else []),
        "SLENDERNESS KL/r (limit 200 in compression, 300 otherwise)",
        _table(["element", "KL/r", "limit", "check"],
               [[str(k), num(lam), num(lim), "OK" if lam <= lim else "TOO SLENDER"]
                for k, (lam, lim) in result.slenderness.items()]),
        "",
        *([f"DEFLECTION: largest |v| = {num(d[0])} {u.length} at node {d[2]}, allowed "
           f"span/{num(truss.defl_limit or 0)} = {num(d[1])} {u.length} → "
           f"{'OK' if d[0] <= d[1] else 'TOO LARGE'}", ""]
          if (d := result.deflection) else []),
        "REACTIONS",
        _table(
            ["node", f"Rx [{u.force}]", f"Ry [{u.force}]"],
            [[str(k), num(a), num(b)] for k, (a, b) in result.R.items()],
        ),
        "",
        "MEMBER LIST" + (f" ({truss.material})" if truss.material else ""),
        _table(["element", "section", f"L [{u.length}]", f"A [{u.area}]",
                f"weight [{u.force}]"], (ml := member_list(truss))[0]),
        f"Total length {num(ml[1])} {u.length}"
        + (f", total weight {num(ml[2])} {u.force}" if ml[2] is not None else
           " (set the unit weight γ for the weight)"),
        "",
        "CONNECTION FORCES (each element's force is what its connection carries)",
        _table(["node", f"element forces [{u.force}]", f"largest [{u.force}]",
                f"reaction [{u.force}]"], connections(truss, result)),
        "",
        f"HAND CHECK: method of joints at node {(jn := joint_node(truss))}",
        _table(["force", f"P [{u.force}]", "cos", "sin", f"x part [{u.force}]",
                f"y part [{u.force}]"], (jc := joint_check(truss, result, jn))[0]),
        f"ΣFx = {num(jc[1])}, ΣFy = {num(jc[2])} {u.force} (zero up to round-off)",
        "",
        "CHECKS",
        f"Equilibrium residual: {num(result.residual)} {u.force}",
        f"Structure: {result.determinacy}",
        f"Condition number of K_ff: {num(result.cond)}",
        "",
    ]
    return "\n".join(parts)


def _e(x: float) -> str:
    return f"{x:.6e}"


def csv_text(truss: Truss, result: Result) -> str:
    u = truss.units
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["# Nodes"])
    w.writerow(["node", f"x [{u.length}]", f"y [{u.length}]", "support",
                f"Fx [{u.force}]", f"Fy [{u.force}]"])
    for n in truss.nodes:
        w.writerow([n.id, _e(n.x), _e(n.y), n.support.value, _e(n.Fx), _e(n.Fy)])
    w.writerow([])
    w.writerow(["# Elements"])
    w.writerow(["element", "i", "j", f"E [{u.stress}]", f"A [{u.area}]",
                f"L [{u.length}]", "angle [deg]"])
    for m in truss.members:
        w.writerow([m.id, m.i, m.j, _e(m.E), _e(m.A),
                    _e(length(truss, m)), _e(angle_deg(truss, m))])
    w.writerow([])
    w.writerow(["# Displacements"])
    w.writerow(["node", f"u [{u.length}]", f"v [{u.length}]"])
    for k, (a, b) in result.u.items():
        w.writerow([k, _e(a), _e(b)])
    w.writerow([])
    w.writerow(["# Element forces"])
    w.writerow(["element", f"P [{u.force}]", f"sigma [{u.stress}]", "state"])
    for k, p in result.P.items():
        w.writerow([k, _e(p), _e(result.sigma[k]), state(p).lower()])
    w.writerow([])
    w.writerow(["# Reactions"])
    w.writerow(["node", f"Rx [{u.force}]", f"Ry [{u.force}]"])
    for k, (a, b) in result.R.items():
        w.writerow([k, _e(a), _e(b)])
    return buf.getvalue()

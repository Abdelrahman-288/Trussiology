"""Text report and CSV export (pure, no GUI)."""

from __future__ import annotations

import csv
import io

from .formatting import num
from .geometry import angle_deg, length
from .model import Truss
from .results import Result


def state(p: float) -> str:
    return "Tension" if p > 0 else "Compression" if p < 0 else "Zero"


def _table(header: list[str], rows: list[list[str]]) -> str:
    widths = [max(len(r[c]) for r in [header, *rows]) for c in range(len(header))]
    out = ["  ".join(h.rjust(w) for h, w in zip(header, widths, strict=True))]
    out += ["  ".join(v.rjust(w) for v, w in zip(r, widths, strict=True)) for r in rows]
    return "\n".join(out)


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
        "REACTIONS",
        _table(
            ["node", f"Rx [{u.force}]", f"Ry [{u.force}]"],
            [[str(k), num(a), num(b)] for k, (a, b) in result.R.items()],
        ),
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

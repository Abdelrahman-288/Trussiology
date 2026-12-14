"""Text report and CSV export (pure, no GUI)."""

from __future__ import annotations

import csv
import io
import math

from .formatting import num
from .geometry import angle_deg, cosines, length
from .model import Member, Truss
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


def group_list(truss: Truss) -> list[list[str]]:
    """Rows per design group: name, elements, section ("mixed" if they differ), length, weight.
    Groups named on the truss come first, then any group an element uses."""
    named = [*truss.groups, *(g for g in dict.fromkeys(m.group for m in truss.members)
                              if g and g not in truss.groups)]
    rows = []
    for g in named:
        ms = [m for m in truss.members if m.group == g]
        secs = {section_name(m.A, m.I, truss.units) or "Custom" for m in ms}
        sec = "—" if not ms else secs.pop() if len(secs) == 1 else "mixed"
        W = truss.unit_weight * sum(m.A * length(truss, m) for m in ms) if truss.unit_weight \
            else None
        rows.append([g, str(len(ms)), sec, num(sum(length(truss, m) for m in ms)),
                     num(W) if W is not None else "—"])
    return rows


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


def end_force(truss: Truss, result: Result, m_id: int, nid: int) -> tuple[float, float]:
    """The force element m_id puts on node nid (global x, y). A truss bar in tension pulls
    the node towards its other end; a frame also pushes with its shear."""
    m = truss.member(m_id)
    l, c = cosines(truss, m)
    dia = result.diagrams.get(m_id)
    if dia is None:
        p = result.P[m_id]
        return (p * l, p * c) if nid == m.i else (-p * l, -p * c)
    fx, fy = (dia.end[0], dia.end[1]) if nid == m.i else (dia.end[3], dia.end[4])
    return -(l * fx - c * fy), -(c * fx + l * fy)


def frame_rows(result: Result) -> list[list[str]]:
    """Per frame element: N, V, M at each end and the largest |M| with where it is."""
    rows = []
    for k, d in result.diagrams.items():
        xm, mm = d.peak("M")
        rows.append([str(k), num(d.N[0]), num(d.V[0]), num(d.M[0]), num(d.N[-1]),
                     num(d.V[-1]), num(d.M[-1]), num(mm), num(xm)])
    return rows


def joint_node(truss: Truss) -> int:
    """The node for the hand check: the one with the largest load (else the first)."""
    loaded = [n for n in truss.nodes if n.Fx or n.Fy]
    if not loaded:
        return truss.nodes[0].id
    return max(loaded, key=lambda n: math.hypot(n.Fx, n.Fy)).id


def joint_forces(truss: Truss, result: Result, nid: int) -> list[tuple[str, float, float]]:
    """The forces on one joint as (label, Fx, Fy): each element's end force (a bar in tension
    pulls the joint towards its other end), the reaction, and the load. The load is the one
    the solve applied (combination factors, self-weight and all), which is what the others
    balance; so the forces join head to tail into a closed polygon."""
    out = [(f"E{m.id}", *end_force(truss, result, m.id, nid)) for m in truss.members
           if nid in (m.i, m.j)]
    rx, ry = result.R.get(nid, (0.0, 0.0))
    if rx or ry:
        out.append(("R", rx, ry))
    lx, ly = -sum(f[1] for f in out), -sum(f[2] for f in out)
    big = max((math.hypot(f[1], f[2]) for f in out), default=0.0)
    if math.hypot(lx, ly) > 1e-9 * big:
        out.append(("Load", lx, ly))
    return out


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
        fx, fy = end_force(truss, result, m.id, nid)
        sx, sy = sx + fx, sy + fy
        frame = m.id in result.diagrams  # N and V together: no single direction
        rows.append([f"E{m.id} (to node {o.id})" + (", N + V" if frame else ""), num(p),
                     "—" if frame else num(cx), "—" if frame else num(cy), num(fx),
                     num(fy)])
    for what, (fx, fy) in (("Load", (n.Fx, n.Fy)), ("Reaction", result.R.get(nid, (0, 0)))):
        if fx or fy:
            sx, sy = sx + fx, sy + fy
            rows.append([what, "", "", "", num(fx), num(fy)])
    return rows, sx, sy


def element_type(m: Member) -> str:
    if not m.frame:
        return "truss"
    pins = [e for e, h in (("i", m.hinge_i), ("j", m.hinge_j)) if h]
    return "frame" + (f", pinned at {' and '.join(pins)}" if pins else "")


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
            ["element", "i", "j", f"E [{u.stress}]", f"A [{u.area}]", f"L [{u.length}]", "φ [°]",
             "type"],
            [
                [str(m.id), str(m.i), str(m.j), num(m.E), num(m.A),
                 num(length(truss, m)), num(angle_deg(truss, m)), element_type(m)]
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
        *(["LOADS ALONG ELEMENTS (per unit length, w1 at node i to w2 at node j)", _table(
            ["element", f"w1 [{u.force}/{u.length}]", f"w2 [{u.force}/{u.length}]",
             "direction [°]"],
            [[str(w.member), num(w.w1), num(w.w2),
              num(w.angle) + (" from the element axis" if w.local else "")]
             for w in truss.member_loads]), ""] if truss.member_loads else []),
        "NODAL DISPLACEMENTS",
        _table(
            ["node", f"u [{u.length}]", f"v [{u.length}]"],
            [[str(k), num(a), num(b)] for k, (a, b) in result.u.items()],
        ),
        *(["Rotations θ [rad]: " + ", ".join(f"node {k} {num(v)}"
                                             for k, v in result.rot.items())]
          if result.rot else []),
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
        *(["FRAME ELEMENTS: internal forces at the ends (N > 0 tension, M > 0 sagging = "
           "tension on the element's right-hand side looking from i to j)", _table(
               ["element", f"N_i [{u.force}]", f"V_i [{u.force}]",
                f"M_i [{u.force}·{u.length}]", f"N_j [{u.force}]", f"V_j [{u.force}]",
                f"M_j [{u.force}·{u.length}]", f"max |M| [{u.force}·{u.length}]",
                f"at x [{u.length}]"], frame_rows(result)), ""]
          if result.diagrams else []),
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
            ["node", f"Rx [{u.force}]", f"Ry [{u.force}]"]
            + ([f"M [{u.force}·{u.length}]"] if result.Rm else []),
            [[str(k), num(a), num(b)]
             + ([num(result.Rm[k]) if k in result.Rm else "—"] if result.Rm else [])
             for k, (a, b) in result.R.items()],
        ),
        "",
        "MEMBER LIST" + (f" ({truss.material})" if truss.material else ""),
        _table(["element", "section", f"L [{u.length}]", f"A [{u.area}]",
                f"weight [{u.force}]"], (ml := member_list(truss))[0]),
        f"Total length {num(ml[1])} {u.length}"
        + (f", total weight {num(ml[2])} {u.force}" if ml[2] is not None else
           " (set the unit weight γ for the weight)"),
        "",
        *(["DESIGN GROUPS", _table(["group", "elements", "section",
                                   f"L [{u.length}]", f"weight [{u.force}]"],
                                  group_list(truss)), ""] if truss.groups or any(
                                      m.group for m in truss.members) else []),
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
        w.writerow([k, _e(a), _e(b)] + ([_e(result.Rm[k])] if k in result.Rm else []))
    if result.diagrams:
        w.writerow([])
        w.writerow(["# Frame diagrams"])
        w.writerow(["element", f"x [{u.length}]", f"N [{u.force}]", f"V [{u.force}]",
                    f"M [{u.force}*{u.length}]"])
        for k, d in result.diagrams.items():
            for row in zip(d.x, d.N, d.V, d.M, strict=True):
                w.writerow([k, *(_e(v) for v in row)])
    if result.rot:
        w.writerow([])
        w.writerow(["# Rotations"])
        w.writerow(["node", "theta [rad]"])
        for k, v in result.rot.items():
            w.writerow([k, _e(v)])
    return buf.getvalue()

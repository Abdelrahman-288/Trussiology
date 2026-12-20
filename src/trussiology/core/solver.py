"""Direct stiffness method for 2D trusses (the 10 lecture steps)."""

from __future__ import annotations

import copy
import math

import numpy as np
import numpy.typing as npt

from . import frame, loads, reporting
from .checks import curve_for, strength_ratio
from .formatting import matrix_entry, num
from .geometry import angle_deg, cosines, length
from .geometry import span as geometry_span
from .model import Member, Node, Support, Truss
from .results import (
    ElementMatrix,
    EnvelopeRow,
    InputError,
    Matrices,
    Result,
    SolveError,
    UnstableStructure,
)
from .sections import section_name
from .validation import Severity, validate

__all__ = ["solve", "find_mechanism", "SolveError", "UnstableStructure", "InputError", "Result"]

Matrix = npt.NDArray[np.float64]


def element_stiffness(E: float, A: float, L: float, l: float, m: float) -> Matrix:
    """Member stiffness in global coordinates, DOF order (ui, vi, uj, vj)."""
    c = np.array(
        [
            [l * l, l * m, -l * l, -l * m],
            [l * m, m * m, -l * m, -m * m],
            [-l * l, -l * m, l * l, l * m],
            [-l * m, -m * m, l * m, m * m],
        ]
    )
    return np.asarray((E * A / L) * c, dtype=float)


def _positions(truss: Truss) -> dict[tuple[int, int], int]:
    return {key: k for k, key in enumerate(frame.layout(truss))}


NAMES = ("u", "v", "θ")


def _dof_names(truss: Truss) -> list[str]:
    return [f"{NAMES[d]}{nid}" for nid, d in frame.layout(truss)]


def _member_dofs(pos: dict[tuple[int, int], int], mem: Member) -> list[int]:
    """Global DOFs of an element: (ui, vi, [θi], uj, vj, [θj]); θ only at rigid frame ends."""
    rel = frame.released(mem.frame, mem.hinge_i, mem.hinge_j)
    return [pos[(nid, d)] for k, (nid, d) in enumerate(
        [(mem.i, 0), (mem.i, 1), (mem.i, 2), (mem.j, 0), (mem.j, 1), (mem.j, 2)])
        if k not in rel]


def bar_geometric(P: float, L: float, l: float, m: float) -> Matrix:  # noqa: E741
    """Geometric stiffness of a truss bar, DOF order (ui, vi, uj, vj): (P/L) times the
    transverse projector. Tension stiffens the bar, compression softens it."""
    s = np.array([[m * m, -l * m], [-l * m, l * l]])
    return np.asarray((P / L) * np.block([[s, -s], [-s, s]]), dtype=float)


def member_matrix(truss: Truss, mem: Member,
                  load: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0),
                  axial: float = 0.0,
                  ) -> tuple[Matrix, Matrix, Matrix, Matrix, list[int]]:
    """(k_e global on the element's own DOFs, condensed local 6 × 6, T, condensed local
    equivalent loads, kept local DOFs). A truss bar gives the familiar 4 × 4 (EA/L)·[…].
    axial: the element's force P for the P-Δ geometric stiffness (0 = linear)."""
    L = length(truss, mem)
    l, m = cosines(truss, mem)
    rel = frame.released(mem.frame, mem.hinge_i, mem.hinge_j)
    keep = [k for k in range(6) if k not in rel]
    T = frame.rotation(l, m)
    f = frame.equivalent_loads(load[:2], load[2:], L)
    f[0] -= mem.E * mem.A * mem.alpha * mem.dT  # free thermal stretch, held back
    f[3] += mem.E * mem.A * mem.alpha * mem.dT
    if not mem.frame:
        ke = element_stiffness(mem.E, mem.A, L, l, m) + bar_geometric(axial, L, l, m)
        return ke, np.zeros((6, 6)), T, f, keep
    k_full = frame.local_stiffness(mem.E, mem.A, mem.I_used, L) + frame.geometric_local(axial, L)
    kl, fl = frame.condense(k_full, f, rel)
    kg = T.T @ kl @ T
    return kg[np.ix_(keep, keep)], kl, T, fl, keep


def assemble(truss: Truss, off: frozenset[int] = frozenset(),
             axial: dict[int, float] | None = None) -> Matrix:
    """Global K of the elements (springs not included). off: slack members, left out;
    axial: element forces that add the P-Δ geometric stiffness."""
    pos = _positions(truss)
    K = np.zeros((len(pos), len(pos)))
    for mem in truss.members:
        if mem.id in off:
            continue
        d = _member_dofs(pos, mem)
        P = axial.get(mem.id, 0.0) if axial else 0.0
        K[np.ix_(d, d)] += member_matrix(truss, mem, axial=P)[0]
    return K


def _restrained(n: Node, d: int) -> bool:
    return n.support == Support.FIXED if d == 2 else n.support.restrained[d]


def _partition(truss: Truss) -> tuple[list[int], list[int]]:
    """Free and restrained DOFs, in each node's own axes (rotated at inclined rollers)."""
    free: list[int] = []
    fixed: list[int] = []
    for k, (nid, d) in enumerate(frame.layout(truss)):
        (fixed if _restrained(truss.node(nid), d) else free).append(k)
    return free, fixed


def _rotation(truss: Truss) -> Matrix:
    """T with d' = T d: identity, except a 2×2 rotation at each inclined roller so its axes
    run along (t) and normal to (n) the rolling surface."""
    pos = _positions(truss)
    T = np.eye(len(pos))
    for n in truss.nodes:
        if n.support == Support.INCLINED:
            a = math.radians(n.support_angle)
            c, s = math.cos(a), math.sin(a)
            uv = [pos[(n.id, 0)], pos[(n.id, 1)]]
            T[np.ix_(uv, uv)] = [[c, s], [-s, c]]
    return T


def _local_names(truss: Truss) -> list[str]:
    out = []
    for nid, d in frame.layout(truss):
        inclined = truss.node(nid).support == Support.INCLINED
        out.append(f"{(('t', 'n', 'θ') if inclined else NAMES)[d]}{nid}")
    return out


def _describe_dof(truss: Truss, dof: int) -> str:
    nid, d = frame.layout(truss)[dof]
    if d == 2:
        return f"Node {nid} θ (rotation)"
    if truss.node(nid).support == Support.INCLINED:
        return f"Node {nid} {'t (along the incline)' if d == 0 else 'n (normal)'}"
    return f"Node {nid} {'u (horizontal)' if d == 0 else 'v (vertical)'}"


def _springs(truss: Truss) -> Matrix:
    """Spring stiffness of every DOF (global u, v), for the diagonal of K."""
    return np.array([(n.kx, n.ky, 0.0)[d] for nid, d in frame.layout(truss)
                     for n in [truss.node(nid)]], dtype=float)


def find_mechanism(truss: Truss, off: frozenset[int] = frozenset()
                   ) -> tuple[list[str], dict[int, tuple[float, float]]]:
    """Free DOFs that can move without stretching a member, and one motion mode."""
    T = _rotation(truss)
    K = T @ (assemble(truss, off) + np.diag(_springs(truss))) @ T.T
    free, _ = _partition(truss)
    if not free:
        return [], {}
    Kff = K[np.ix_(free, free)]
    # scale by the diagonal, so forces and moments (u, v against θ rows) weigh the same
    diag = np.abs(np.diag(Kff))
    d = 1 / np.sqrt(np.where(diag > 0, diag, float(diag.max()) or 1.0))
    Ks = Kff * np.outer(d, d)
    rank = int(np.linalg.matrix_rank(Ks, tol=1e-10))
    if rank == len(free):
        return [], {}
    _, _, vt = np.linalg.svd(Ks)
    null = vt[rank:]  # rows span the null space
    weight = np.sqrt((null**2).sum(axis=0))
    moving = [free[k] for k in range(len(free)) if weight[k] > 1e-6]
    local = np.zeros(K.shape[0])
    shape_f = vt[-1] * d  # back from the scaled DOFs
    local[free] = shape_f / np.abs(shape_f).max()
    shape = T.T @ local  # back to global u, v for drawing
    pos = _positions(truss)
    mode: dict[int, tuple[float, float]] = {}
    for n in truss.nodes:
        du, dv = float(shape[pos[(n.id, 0)]]), float(shape[pos[(n.id, 1)]])
        if abs(du) > 1e-6 or abs(dv) > 1e-6:
            mode[n.id] = (du if abs(du) > 1e-6 else 0.0, dv if abs(dv) > 1e-6 else 0.0)
    return [_describe_dof(truss, d) for d in moving], mode


MAX_TEXT_DOFS = 40  # larger matrices are not written out in the text report


def _too_big(n: int) -> str:
    return (f"({n} × {n}: too large to print here. The Stiffness matrix tab and the PDF "
            "report show it.)")


def matrix_text(M: Matrix, rows: list[str], cols: list[str]) -> str:
    if not rows:
        return "(empty: every DOF is restrained)"
    cells = [[matrix_entry(float(v)) for v in row] for row in M]
    w = max([len(c) for r in cells for c in r] + [len(c) for c in cols] + [1]) + 2
    rw = max(len(r) for r in rows) + 1
    lines = [" " * rw + "".join(c.rjust(w) for c in cols)]
    for name, row in zip(rows, cells, strict=True):
        lines.append(name.ljust(rw) + "".join(c.rjust(w) for c in row))
    return "\n".join(lines)


def _clean(x: float, ref: float) -> float:
    """Round-off noise (relative to ref) becomes an exact zero."""
    return 0.0 if abs(x) <= 1e-9 * ref else float(x)


def _deflection(truss: Truss, u: dict[int, tuple[float, float]]
                ) -> tuple[float, float, int] | None:
    """Largest vertical deflection against span / limit (span = width of the truss).

    Deflection is measured from the straight line between the outermost supports, so
    support settlement (a rigid movement) is not counted as sag. None for a zero span.
    """
    xs = [n.x for n in truss.nodes]
    if not truss.defl_limit or not u or max(xs) - min(xs) <= 0:
        return None
    held = sorted((n for n in truss.nodes if n.support != Support.FREE or n.kx or n.ky),
                  key=lambda n: n.x)
    a, b = (held[0], held[-1]) if len(held) > 1 and held[-1].x > held[0].x else (None, None)

    def sag(n_id: int) -> float:
        v = u[n_id][1]
        if a is None or b is None:
            return abs(v)
        x = truss.node(n_id).x
        base = u[a.id][1] + (u[b.id][1] - u[a.id][1]) * (x - a.x) / (b.x - a.x)
        return abs(v - base)
    nid = max(u, key=sag)
    return sag(nid), (max(xs) - min(xs)) / truss.defl_limit, nid


def _envelope(truss: Truss) -> Result:
    """Solve every combination; return the governing one with the envelope of all."""
    runs: list[tuple[str, Truss, Result]] = []
    for c in loads.combinations(truss):
        t = copy.deepcopy(truss)
        t.combo = c
        runs.append((c, t, solve(t)))

    def worst(r: Result) -> float:
        if r.utilisation:
            return max((r.check_ratio(k) or 0.0) for k in r.P)
        return max((abs(p) for p in r.P.values()), default=0.0)

    name, t_gov, gov = max(runs, key=lambda run: worst(run[2]))
    for k in gov.P:
        hi = max(runs, key=lambda run: run[2].P[k])
        lo = min(runs, key=lambda run: run[2].P[k])
        bad = max(runs, key=lambda run: run[2].check_ratio(k) or 0.0)
        gov.envelope[k] = EnvelopeRow(hi[2].P[k], hi[0], lo[2].P[k], lo[0],
                                      bad[2].check_ratio(k) or 0.0, bad[0])
    # serviceability and slenderness are not governed by the strength check: take the worst
    deflected = [r for _, _, r in runs if r.deflection]
    if deflected:
        gov.deflection = max((r.deflection for r in deflected if r.deflection),
                             key=lambda d: d[0] / d[1])
    for k in gov.P:
        gov.slenderness[k] = min((r.slenderness[k] for _, _, r in runs),
                                 key=lambda s: s[1])  # 200 if compressed in any combination
        worst_b = max((r.buckling[k] for _, _, r in runs if k in r.buckling),
                      key=lambda b: b[1], default=None)
        if worst_b:
            gov.buckling[k] = worst_b
    gov.governing = name
    gov.load_title = (f"Envelope of {len(runs)} combinations, governing {name}"
                      + (", with self-weight" if truss.unit_weight else ""))
    gov.report = reporting.report_text(loads.prepared(t_gov), gov)
    return gov


def solve(truss: Truss) -> Result:
    """Analyse the truss: an envelope for several combinations; tension/compression-only
    members or P-Δ go through core.stability; otherwise one linear solve."""
    if len(loads.combinations(truss)) > 1:
        return _envelope(truss)
    if truss.second_order or any(m.only for m in truss.members):
        from . import stability  # it calls back into this module, so import it late

        return stability.analyse(truss)
    return _solve_linear(truss)


def _solve_linear(truss: Truss, off: frozenset[int] = frozenset(),
                  axial: dict[int, float] | None = None) -> Result:
    """One linear solve. off: slack members (no stiffness, no force); axial: the element
    forces for the P-Δ geometric stiffness (None = linear)."""
    errors = [i.message for i in validate(truss, check_mechanism=False)
              if i.severity == Severity.ERROR]
    if errors:
        raise InputError(errors)
    dofs, mode = find_mechanism(truss, off)
    if dofs:
        raise UnstableStructure(dofs, mode)
    load_title = (truss.combo.strip() or f"Load case {truss.case}") + (
        ", with self-weight" if truss.unit_weight else "")
    truss = loads.prepared(truss)  # combination and self-weight become node loads

    U_ = truss.units
    names = _dof_names(truss)
    lay = frame.layout(truss)
    pos = {key: k for k, key in enumerate(lay)}
    n_dof = len(lay)
    steps: list[tuple[str, str]] = []
    member_q: dict[int, tuple[float, float, float, float]] = {}
    for w in truss.member_loads:  # loads along an element add up (they are linear)
        mem_w = truss.member(w.member)
        parts = frame.load_parts(w, *cosines(truss, mem_w))
        old = member_q.get(w.member, (0.0, 0.0, 0.0, 0.0))
        member_q[w.member] = (old[0] + parts[0], old[1] + parts[1], old[2] + parts[2],
                              old[3] + parts[3])

    K = np.zeros((n_dof, n_dof))
    F = np.zeros(n_dof)
    for n in truss.nodes:
        F[pos[(n.id, 0)]], F[pos[(n.id, 1)]] = n.Fx, n.Fy
    elements: dict[int, ElementMatrix] = {}
    parts_of: dict[int, tuple[Matrix, Matrix, Matrix, list[int]]] = {}
    for mem in truss.members:
        a, b = truss.node(mem.i), truss.node(mem.j)
        L = length(truss, mem)
        phi = angle_deg(truss, mem)
        l, m = cosines(truss, mem)
        k = mem.E * mem.A / L
        q = member_q.get(mem.id, (0.0, 0.0, 0.0, 0.0))
        gone = mem.id in off  # slack: no stiffness, no load
        ke, kl, T, fl, keep = member_matrix(truss, mem, q, axial.get(mem.id, 0.0)
                                            if axial else 0.0)
        if gone:
            ke, kl, fl = ke * 0, kl * 0, fl * 0
        parts_of[mem.id] = (kl, T, fl, keep)
        d = _member_dofs(pos, mem)
        K[np.ix_(d, d)] += ke
        F[d] += (T.T @ fl)[keep]  # equivalent nodal loads, in global axes
        EI = mem.E * mem.I_used
        elements[mem.id] = ElementMatrix(d, k, L, phi, l, m, ke.tolist(),
                                         kl.tolist() if mem.frame else [],
                                         T.tolist() if mem.frame else [],
                                         EI if mem.frame else 0.0)
        labels = [names[x] for x in d]
        lines = [
            f"1. L = √((xj − xi)² + (yj − yi)²) = √(({num(b.x)} − {num(a.x)})² + "
            f"({num(b.y)} − {num(a.y)})²) = {num(L)} {U_.length}",
            f"2. φ = atan2(yj − yi, xj − xi) = {num(phi)}°",
            f"3. l = cos φ = {num(l)},  m = sin φ = {num(m)}",
            f"4. k = EA/L = {num(mem.E)} × {num(mem.A)} / {num(L)} = {num(k)} "
            f"{U_.force}/{U_.length}",
        ]
        if mem.frame:
            hinges = [s_ for s_, h in (("i", mem.hinge_i), ("j", mem.hinge_j)) if h]
            lines += [
                f"   Frame element: EI = {num(EI)} {U_.force}·{U_.length}², 12EI/L³ = "
                f"{num(12 * EI / L**3)}, 6EI/L² = {num(6 * EI / L**2)}, 4EI/L = "
                f"{num(4 * EI / L)}, 2EI/L = {num(2 * EI / L)}",
                "   Local k' (u'i, v'i, θi, u'j, v'j, θj)"
                + (f", pinned at end {' and '.join(hinges)} (released by static "
                   "condensation)" if hinges else "") + ":",
                matrix_text(kl, LOCAL, LOCAL),
                "5. k_e = Tᵀ k' T in global coordinates (" + ", ".join(labels) + "):",
            ]
        else:
            lines.append("5. k_e in global coordinates (" + ", ".join(labels) + "):")
        lines.append(matrix_text(ke, labels, labels))
        if gone:
            lines.append("Slack in this state (tension-only or compression-only): the "
                         "member is left out, so its matrix is zero.")
        if mem.alpha and mem.dT:  # a free thermal stretch, held back by the truss
            ft = mem.E * mem.A * mem.alpha * mem.dT
            lines.append(f"Temperature: EA·α·ΔT = {num(ft)} {U_.force}, added to the nodal "
                         "loads as (−l, −m, l, m) × EA·α·ΔT")
        if any(q):
            lines.append(
                f"Load along the element (local, per {U_.length}): axial {num(q[0])} → "
                f"{num(q[1])}, transverse {num(q[2])} → {num(q[3])} {U_.force}/{U_.length}; "
                "fixed-end equivalent loads (local) = ["
                + ", ".join(num(float(v)) for v in fl) + "], added to F as Tᵀ·f")
        steps.append((f"Element {mem.id} (node {mem.i} → {mem.j})"
                      + (", frame" if mem.frame else ""), "\n".join(lines)))
    K_struct = K.copy()  # the elements only: reactions come from it
    S = _springs(truss)
    K = K + np.diag(S)
    springs_text = ("Spring supports add their stiffness to the diagonal: " + ", ".join(
        f"{names[d]} + {num(S[d])}" for d in range(n_dof) if S[d]) + "\n") if S.any() else ""
    steps.append(("6. Global stiffness matrix K", springs_text + (
        matrix_text(K, names, names) if n_dof <= MAX_TEXT_DOFS else _too_big(n_dof))))

    # rotate inclined-roller nodes into (along, normal) axes, then partition
    T = _rotation(truss)
    Kt, Ft = T @ K @ T.T, T @ F
    lnames = _local_names(truss)
    free, fixed = _partition(truss)
    Ut = np.zeros(n_dof)
    for n in truss.nodes:  # settlements: prescribed restrained DOFs
        if n.support != Support.INCLINED:
            Ut[pos[(n.id, 0)]], Ut[pos[(n.id, 1)]] = n.settle_u, n.settle_v
    Ut[free] = 0.0
    Kff = Kt[np.ix_(free, free)]
    Feff = Ft[free] - Kt[np.ix_(free, fixed)] @ Ut[fixed]
    Ut[free] = np.linalg.solve(Kff, Feff)
    U = T.T @ Ut
    u_ref = float(np.abs(U).max()) or 1.0
    U = np.array([_clean(x, u_ref) for x in U])
    rotated = any(n.support == Support.INCLINED for n in truss.nodes)
    settled = bool(np.any(Ut[fixed]))
    steps.append((
        "7. Partition and solve K_ff · U_f = F_f",
        ("Inclined rollers: their nodes use axes t (along the surface) and n (normal), "
         "K' = T K Tᵀ.\n" if rotated else "")
        + "Restrained DOFs: " + (", ".join(lnames[k_] for k_ in fixed) or "none") + "\n"
        "Free DOFs: " + ", ".join(lnames[k_] for k_ in free) + "\n"
        + ("Settlements: " + ", ".join(f"{lnames[k_]} = {num(Ut[k_])}" for k_ in fixed
                                       if Ut[k_]) + f" {U_.length}; F_f becomes "
           "F_f − K_fs · U_s\n" if settled else "")
        + "\nK_ff =\n"
        + (matrix_text(Kff, [lnames[k_] for k_ in free], [lnames[k_] for k_ in free])
           if len(free) <= MAX_TEXT_DOFS else _too_big(len(free)))
        + "\n\nF_f = [" + ", ".join(num(x) for x in Feff) + f"] {U_.force}"
        + "\nU_f = [" + ", ".join(num(Ut[k_]) for k_ in free) + f"] {U_.length}"
        + (" (θ in radians)" if any(d == 2 for _, d in lay) else ""),
    ))

    Rfull = K_struct @ U - F  # global: support and spring reactions at every node
    f_ref = max(float(np.abs(F).max()), float(np.abs(Rfull).max()), 1e-300)
    R: dict[int, tuple[float, float]] = {}
    Rm: dict[int, float] = {}
    for n in truss.nodes:
        if n.support != Support.FREE or n.kx or n.ky:
            ru, rv = (True, True) if n.support == Support.INCLINED else n.held
            R[n.id] = (
                _clean(Rfull[pos[(n.id, 0)]], f_ref) if ru else 0.0,
                _clean(Rfull[pos[(n.id, 1)]], f_ref) if rv else 0.0,
            )
        if n.support == Support.FIXED and (n.id, 2) in pos:
            m_ref = f_ref * max(geometry_span(truss), 1e-300)
            Rm[n.id] = _clean(Rfull[pos[(n.id, 2)]], m_ref)
    steps.append((
        "8. Reactions R = K · U − F (restrained DOFs)",
        "\n".join(f"Node {nid}: Rx = {num(r[0])}, Ry = {num(r[1])} {U_.force}"
                  + (f", M = {num(Rm[nid])} {U_.force}·{U_.length}" if nid in Rm else "")
                  for nid, r in R.items()),
    ))

    P: dict[int, float] = {}
    sigma: dict[int, float] = {}
    buckling: dict[int, tuple[float, float]] = {}
    slender: dict[int, tuple[float, float]] = {}
    diagrams: dict[int, frame.Diagram] = {}
    lines9: list[str] = []
    lines10: list[str] = []
    lines11: list[str] = []
    for mem in truss.members:
        l, m = cosines(truss, mem)
        L = length(truss, mem)
        ui, vi = U[pos[(mem.i, 0)]], U[pos[(mem.i, 1)]]
        uj, vj = U[pos[(mem.j, 0)]], U[pos[(mem.j, 1)]]
        if mem.frame:
            kl, Tm, fl, keep = parts_of[mem.id]
            dg = np.zeros(6)
            dg[keep] = U[_member_dofs(pos, mem)]
            end = kl @ (Tm @ dg) - fl
            q = member_q.get(mem.id, (0.0, 0.0, 0.0, 0.0))
            dia = frame.diagram(end, q[:2], q[2:], L)
            m_ref = f_ref * L
            dia.N = [_clean(v, f_ref) for v in dia.N]
            dia.V = [_clean(v, f_ref) for v in dia.V]
            dia.M = [_clean(v, m_ref) for v in dia.M]
            dia.end = [_clean(v, m_ref if k_ in (2, 5) else f_ref) for k_, v in
                       enumerate(dia.end)]
            diagrams[mem.id] = dia
            p = dia.N[0] if abs(dia.N[0]) >= abs(dia.N[-1]) else dia.N[-1]
            xm, mmax = dia.peak("M")
            lines9.append(
                f"Element {mem.id} (frame): local end forces f' = k'·T·d − f = ["
                + ", ".join(num(v) for v in dia.end) + "]; "
                f"N = {num(p)} {U_.force} ({state_word(p)}), largest |M| = {num(mmax)} "
                f"{U_.force}·{U_.length} at x = {num(xm)} {U_.length}")
        else:
            p = 0.0 if mem.id in off else mem.E * mem.A / L * (
                l * (uj - ui) + m * (vj - vi)) - mem.E * mem.A * mem.alpha * mem.dT
            p = _clean(p, f_ref)
            thermal = " − EA·α·ΔT" if mem.alpha and mem.dT else ""
            lines9.append(
                f"Element {mem.id}: P = (EA/L)·[l(uj − ui) + m(vj − vi)]{thermal} = {num(p)} "
                f"{U_.force} ({state_word(p)})"
            )
        P[mem.id] = p
        sigma[mem.id] = p / mem.A
        lines10.append(f"Element {mem.id}: σ = P/A = {num(p / mem.A)} {U_.stress}"
                       + (f", |σ|/σ_allow = {abs(p / mem.A) / truss.allowable:.0%}"
                          if truss.allowable and not mem.frame else "")
                       + ("  (frame: not checked, bending stress is not included)"
                          if mem.frame else ""))
        r_gyr = math.sqrt(mem.I_used / mem.A)
        slender[mem.id] = (mem.K * L / r_gyr, 200.0 if p < 0 else 300.0)
        if p < 0:
            pcr = math.pi**2 * mem.E * mem.I_used / (mem.K * L) ** 2
            ratio = -p / pcr
            buckling[mem.id] = (pcr, ratio)
            lines11.append(
                f"Element {mem.id}: P_cr = π²EI/(KL)² = {num(pcr)} {U_.force}"
                + (f" (K = {num(mem.K)})" if mem.K != 1 else "") + ", |P|/P_cr = "
                f"{num(ratio)} → {'BUCKLES' if ratio >= 1 else 'OK'}"
                + ("" if mem.I is not None else "  (I from a solid round bar)"))
    steps.append(("9. Element forces (positive = tension)", "\n".join(lines9)))
    steps.append(("10. Stresses σ = P / A", "\n".join(lines10)))

    u = {n.id: (float(U[pos[(n.id, 0)]]), float(U[pos[(n.id, 1)]])) for n in truss.nodes}
    rot = {nid: float(U[k_]) for k_, (nid, d) in enumerate(lay) if d == 2}
    resid_free = float(np.abs(Kff @ Ut[free] - Feff).max()) if free else 0.0
    sum_x = sum(F[k_] for k_, (_, d) in enumerate(lay) if d == 0) + sum(
        r[0] for r in R.values())
    sum_y = sum(F[k_] for k_, (_, d) in enumerate(lay) if d == 1) + sum(
        r[1] for r in R.values())
    residual = max(resid_free, abs(sum_x), abs(sum_y))
    extra = sum(len(e.dofs) - 3 for e in elements.values()) + len(fixed) + int(
        np.count_nonzero([S[d] for d in free])) - n_dof
    determinacy = (
        "Statically determinate" if extra == 0
        else f"Statically indeterminate (degree {extra})"
    )
    result = Result(
        u=u, P=P, sigma=sigma, R=R, steps=steps,
        residual=residual,
        cond=float(np.linalg.cond(Kff)) if free else 1.0,
        determinacy=determinacy,
        buckling=buckling,
        buckling_notes=lines11,
        utilisation={m.id: strength_ratio(
            m.E, m.A, m.I_used, m.K * length(truss, m), P[m.id], truss.allowable,
            truss.design_code, curve_for(section_name(m.A, m.I, truss.units)))
            for m in truss.members if not m.frame} if truss.allowable else {},
        load_title=load_title,
        slenderness=slender,
        deflection=_deflection(truss, u),
        matrices=Matrices(dof_names=names, K=K.tolist(), free=list(free), F=F.tolist(),
                          U=U.tolist(), elements=elements, local_names=lnames,
                          K_local=Kt.tolist(), F_free=Feff.tolist(),
                          U_local=Ut.tolist(), dof_of=list(lay)),
        rot=rot, Rm=Rm, diagrams=diagrams, slack=sorted(off),
    )
    result.report = reporting.report_text(truss, result)
    result.csv = reporting.csv_text(truss, result)
    return result


LOCAL = ["u'i", "v'i", "θi", "u'j", "v'j", "θj"]


def state_word(p: float) -> str:
    return "tension" if p > 0 else "compression" if p < 0 else "zero"

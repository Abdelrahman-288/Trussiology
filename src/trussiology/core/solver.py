"""Direct stiffness method for 2D trusses (the 10 lecture steps)."""

from __future__ import annotations

import copy
import math

import numpy as np
import numpy.typing as npt

from . import loads, reporting
from .checks import curve_for, strength_ratio
from .formatting import matrix_entry, num
from .geometry import angle_deg, cosines, length
from .model import Support, Truss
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
    return (E * A / L) * c


def _index(truss: Truss) -> dict[int, int]:
    return {n.id: k for k, n in enumerate(truss.nodes)}


def _dof_names(truss: Truss) -> list[str]:
    return [f"{d}{n.id}" for n in truss.nodes for d in ("u", "v")]


def _member_dofs(idx: dict[int, int], i: int, j: int) -> list[int]:
    return [2 * idx[i], 2 * idx[i] + 1, 2 * idx[j], 2 * idx[j] + 1]


def assemble(truss: Truss) -> Matrix:
    idx = _index(truss)
    K = np.zeros((2 * len(truss.nodes), 2 * len(truss.nodes)))
    for mem in truss.members:
        l, m = cosines(truss, mem)
        ke = element_stiffness(mem.E, mem.A, length(truss, mem), l, m)
        d = _member_dofs(idx, mem.i, mem.j)
        K[np.ix_(d, d)] += ke
    return K


def _partition(truss: Truss) -> tuple[list[int], list[int]]:
    """Free and restrained DOFs, in each node's own axes (rotated at inclined rollers)."""
    free: list[int] = []
    fixed: list[int] = []
    for k, n in enumerate(truss.nodes):
        for d, restrained in enumerate(n.support.restrained):
            (fixed if restrained else free).append(2 * k + d)
    return free, fixed


def _rotation(truss: Truss) -> Matrix:
    """T with d' = T d: identity, except a 2×2 rotation at each inclined roller so its axes
    run along (t) and normal to (n) the rolling surface."""
    T = np.eye(2 * len(truss.nodes))
    for k, n in enumerate(truss.nodes):
        if n.support == Support.INCLINED:
            a = math.radians(n.support_angle)
            c, s = math.cos(a), math.sin(a)
            T[2 * k:2 * k + 2, 2 * k:2 * k + 2] = [[c, s], [-s, c]]
    return T


def _local_names(truss: Truss) -> list[str]:
    return [f"{d}{n.id}" for n in truss.nodes
            for d in (("t", "n") if n.support == Support.INCLINED else ("u", "v"))]


def _describe_dof(truss: Truss, dof: int) -> str:
    node = truss.nodes[dof // 2]
    if node.support == Support.INCLINED:
        return f"Node {node.id} {'t (along the incline)' if dof % 2 == 0 else 'n (normal)'}"
    return f"Node {node.id} {'u (horizontal)' if dof % 2 == 0 else 'v (vertical)'}"


def _springs(truss: Truss) -> Matrix:
    """Spring stiffness of every DOF (global u, v), for the diagonal of K."""
    return np.array([k for n in truss.nodes for k in (n.kx, n.ky)], dtype=float)


def find_mechanism(truss: Truss) -> tuple[list[str], dict[int, tuple[float, float]]]:
    """Free DOFs that can move without stretching a member, and one motion mode."""
    T = _rotation(truss)
    K = T @ (assemble(truss) + np.diag(_springs(truss))) @ T.T
    free, _ = _partition(truss)
    if not free:
        return [], {}
    Kff = K[np.ix_(free, free)]
    scale = float(np.abs(Kff).max()) or 1.0
    rank = int(np.linalg.matrix_rank(Kff / scale, tol=1e-10))
    if rank == len(free):
        return [], {}
    _, _, vt = np.linalg.svd(Kff / scale)
    null = vt[rank:]  # rows span the null space
    weight = np.sqrt((null**2).sum(axis=0))
    moving = [free[k] for k in range(len(free)) if weight[k] > 1e-6]
    local = np.zeros(K.shape[0])
    local[free] = vt[-1] / np.abs(vt[-1]).max()
    shape = T.T @ local  # back to global u, v for drawing
    mode: dict[int, tuple[float, float]] = {}
    for k, n in enumerate(truss.nodes):
        du, dv = float(shape[2 * k]), float(shape[2 * k + 1])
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
    errors = [i.message for i in validate(truss, check_mechanism=False)
              if i.severity == Severity.ERROR]
    if errors:
        raise InputError(errors)
    dofs, mode = find_mechanism(truss)
    if dofs:
        raise UnstableStructure(dofs, mode)
    if len(loads.combinations(truss)) > 1:
        return _envelope(truss)
    load_title = (truss.combo.strip() or f"Load case {truss.case}") + (
        ", with self-weight" if truss.unit_weight else "")
    truss = loads.prepared(truss)  # combination and self-weight become node loads

    U_ = truss.units
    names = _dof_names(truss)
    idx = _index(truss)
    n_dof = 2 * len(truss.nodes)
    steps: list[tuple[str, str]] = []

    K = np.zeros((n_dof, n_dof))
    F = np.array([f for n in truss.nodes for f in (n.Fx, n.Fy)], dtype=float)
    elements: dict[int, ElementMatrix] = {}
    for mem in truss.members:
        a, b = truss.node(mem.i), truss.node(mem.j)
        L = length(truss, mem)
        phi = angle_deg(truss, mem)
        l, m = cosines(truss, mem)
        k = mem.E * mem.A / L
        ke = element_stiffness(mem.E, mem.A, L, l, m)
        d = _member_dofs(idx, mem.i, mem.j)
        K[np.ix_(d, d)] += ke
        elements[mem.id] = ElementMatrix(d, k, L, phi, l, m, ke.tolist())
        labels = [names[x] for x in d]
        lines = [
            f"1. L = √((xj − xi)² + (yj − yi)²) = √(({num(b.x)} − {num(a.x)})² + "
            f"({num(b.y)} − {num(a.y)})²) = {num(L)} {U_.length}",
            f"2. φ = atan2(yj − yi, xj − xi) = {num(phi)}°",
            f"3. l = cos φ = {num(l)},  m = sin φ = {num(m)}",
            f"4. k = EA/L = {num(mem.E)} × {num(mem.A)} / {num(L)} = {num(k)} "
            f"{U_.force}/{U_.length}",
            "5. k_e in global coordinates (" + ", ".join(labels) + "):",
            matrix_text(ke, labels, labels),
        ]
        if mem.alpha and mem.dT:  # a free thermal stretch, held back by the truss
            ft = mem.E * mem.A * mem.alpha * mem.dT
            F[d] += ft * np.array([-l, -m, l, m])
            lines.append(f"Temperature: EA·α·ΔT = {num(ft)} {U_.force}, added to the nodal "
                         "loads as (−l, −m, l, m) × EA·α·ΔT")
        steps.append((f"Element {mem.id} (node {mem.i} → {mem.j})", "\n".join(lines)))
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
    for k_, n in enumerate(truss.nodes):  # settlements: prescribed restrained DOFs
        if n.support != Support.INCLINED:
            Ut[2 * k_], Ut[2 * k_ + 1] = n.settle_u, n.settle_v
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
        + "\nU_f = [" + ", ".join(num(Ut[k_]) for k_ in free) + f"] {U_.length}",
    ))

    Rfull = K_struct @ U - F  # global: support and spring reactions at every node
    f_ref = max(float(np.abs(F).max()), float(np.abs(Rfull).max()), 1e-300)
    R: dict[int, tuple[float, float]] = {}
    for k_, n in enumerate(truss.nodes):
        if n.support != Support.FREE or n.kx or n.ky:
            ru, rv = (True, True) if n.support == Support.INCLINED else n.held
            R[n.id] = (
                _clean(Rfull[2 * k_], f_ref) if ru else 0.0,
                _clean(Rfull[2 * k_ + 1], f_ref) if rv else 0.0,
            )
    steps.append((
        "8. Reactions R = K · U − F (restrained DOFs)",
        "\n".join(f"Node {nid}: Rx = {num(r[0])}, Ry = {num(r[1])} {U_.force}"
                  for nid, r in R.items()),
    ))

    P: dict[int, float] = {}
    sigma: dict[int, float] = {}
    buckling: dict[int, tuple[float, float]] = {}
    slender: dict[int, tuple[float, float]] = {}
    lines9: list[str] = []
    lines10: list[str] = []
    lines11: list[str] = []
    for mem in truss.members:
        l, m = cosines(truss, mem)
        L = length(truss, mem)
        ui, vi = U[2 * idx[mem.i]], U[2 * idx[mem.i] + 1]
        uj, vj = U[2 * idx[mem.j]], U[2 * idx[mem.j] + 1]
        p = mem.E * mem.A / L * (l * (uj - ui) + m * (vj - vi)) - mem.E * mem.A * mem.alpha \
            * mem.dT
        p = _clean(p, f_ref)
        P[mem.id] = p
        sigma[mem.id] = p / mem.A
        state = "tension" if p > 0 else "compression" if p < 0 else "zero"
        thermal = " − EA·α·ΔT" if mem.alpha and mem.dT else ""
        lines9.append(
            f"Element {mem.id}: P = (EA/L)·[l(uj − ui) + m(vj − vi)]{thermal} = {num(p)} "
            f"{U_.force} ({state})"
        )
        lines10.append(f"Element {mem.id}: σ = P/A = {num(p / mem.A)} {U_.stress}"
                       + (f", |σ|/σ_allow = {abs(p / mem.A) / truss.allowable:.0%}"
                          if truss.allowable else ""))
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

    u = {n.id: (float(U[2 * k_]), float(U[2 * k_ + 1])) for k_, n in enumerate(truss.nodes)}
    resid_free = float(np.abs(Kff @ Ut[free] - Feff).max()) if free else 0.0
    sum_x = sum(n.Fx for n in truss.nodes) + sum(r[0] for r in R.values())
    sum_y = sum(n.Fy for n in truss.nodes) + sum(r[1] for r in R.values())
    residual = max(resid_free, abs(sum_x), abs(sum_y))
    extra = len(truss.members) + len(fixed) + int(np.count_nonzero(
        [S[d] for d in free])) - n_dof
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
            for m in truss.members} if truss.allowable else {},
        load_title=load_title,
        slenderness=slender,
        deflection=_deflection(truss, u),
        matrices=Matrices(dof_names=names, K=K.tolist(), free=list(free), F=F.tolist(),
                          U=U.tolist(), elements=elements, local_names=lnames,
                          K_local=Kt.tolist(), F_free=Feff.tolist(),
                          U_local=Ut.tolist()),
    )
    result.report = reporting.report_text(truss, result)
    result.csv = reporting.csv_text(truss, result)
    return result

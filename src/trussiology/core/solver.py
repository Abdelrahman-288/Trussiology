"""Direct stiffness method for 2D trusses (the 10 lecture steps)."""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from . import reporting
from .formatting import matrix_entry, num
from .geometry import angle_deg, cosines, length
from .model import Truss
from .results import ElementMatrix, InputError, Matrices, Result, SolveError, UnstableStructure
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
    free: list[int] = []
    fixed: list[int] = []
    for k, n in enumerate(truss.nodes):
        for d, restrained in enumerate(n.support.restrained):
            (fixed if restrained else free).append(2 * k + d)
    return free, fixed


def _describe_dof(truss: Truss, dof: int) -> str:
    node = truss.nodes[dof // 2]
    return f"Node {node.id} {'u (horizontal)' if dof % 2 == 0 else 'v (vertical)'}"


def find_mechanism(truss: Truss) -> tuple[list[str], dict[int, tuple[float, float]]]:
    """Free DOFs that can move without stretching a member, and one motion mode."""
    K = assemble(truss)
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
    shape = vt[-1] / np.abs(vt[-1]).max()
    mode: dict[int, tuple[float, float]] = {}
    for k, dof in enumerate(free):
        if abs(shape[k]) > 1e-6:
            nid = truss.nodes[dof // 2].id
            du, dv = mode.get(nid, (0.0, 0.0))
            mode[nid] = (float(shape[k]), dv) if dof % 2 == 0 else (du, float(shape[k]))
    return [_describe_dof(truss, d) for d in moving], mode


def matrix_text(M: Matrix, rows: list[str], cols: list[str]) -> str:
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


def solve(truss: Truss) -> Result:
    errors = [i.message for i in validate(truss, check_mechanism=False)
              if i.severity == Severity.ERROR]
    if errors:
        raise InputError(errors)
    dofs, mode = find_mechanism(truss)
    if dofs:
        raise UnstableStructure(dofs, mode)

    U_ = truss.units
    names = _dof_names(truss)
    idx = _index(truss)
    n_dof = 2 * len(truss.nodes)
    steps: list[tuple[str, str]] = []

    K = np.zeros((n_dof, n_dof))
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
        steps.append((
            f"Element {mem.id} (node {mem.i} → {mem.j})",
            "\n".join([
                f"1. L = √((xj − xi)² + (yj − yi)²) = √(({num(b.x)} − {num(a.x)})² + "
                f"({num(b.y)} − {num(a.y)})²) = {num(L)} {U_.length}",
                f"2. φ = atan2(yj − yi, xj − xi) = {num(phi)}°",
                f"3. l = cos φ = {num(l)},  m = sin φ = {num(m)}",
                f"4. k = EA/L = {num(mem.E)} × {num(mem.A)} / {num(L)} = {num(k)} "
                f"{U_.force}/{U_.length}",
                "5. k_e in global coordinates (" + ", ".join(labels) + "):",
                matrix_text(ke, labels, labels),
            ]),
        ))
    steps.append(("6. Global stiffness matrix K", matrix_text(K, names, names)))

    free, fixed = _partition(truss)
    F = np.array([f for n in truss.nodes for f in (n.Fx, n.Fy)], dtype=float)
    Kff = K[np.ix_(free, free)]
    Uf = np.linalg.solve(Kff, F[free])
    U = np.zeros(n_dof)
    U[free] = Uf
    u_ref = float(np.abs(U).max()) or 1.0
    U = np.array([_clean(x, u_ref) for x in U])
    steps.append((
        "7. Partition and solve K_ff · U_f = F_f",
        "Restrained DOFs: " + (", ".join(names[k] for k in fixed) or "none") + "\n"
        "Free DOFs: " + ", ".join(names[k] for k in free) + "\n\nK_ff =\n"
        + matrix_text(Kff, [names[k] for k in free], [names[k] for k in free])
        + "\n\nF_f = [" + ", ".join(num(F[k]) for k in free) + f"] {U_.force}"
        + "\nU_f = [" + ", ".join(num(U[k]) for k in free) + f"] {U_.length}",
    ))

    Rfull = K @ U - F
    f_ref = max(float(np.abs(F).max()), float(np.abs(Rfull).max()), 1e-300)
    R: dict[int, tuple[float, float]] = {}
    for k, n in enumerate(truss.nodes):
        if n.support.restrained != (False, False):
            ru, rv = n.support.restrained
            R[n.id] = (
                _clean(Rfull[2 * k], f_ref) if ru else 0.0,
                _clean(Rfull[2 * k + 1], f_ref) if rv else 0.0,
            )
    steps.append((
        "8. Reactions R = K · U − F (restrained DOFs)",
        "\n".join(
            f"{names[d]}: R = {num(_clean(Rfull[d], f_ref))} {U_.force}" for d in fixed
        ),
    ))

    P: dict[int, float] = {}
    sigma: dict[int, float] = {}
    lines9: list[str] = []
    lines10: list[str] = []
    for mem in truss.members:
        l, m = cosines(truss, mem)
        L = length(truss, mem)
        ui, vi = U[2 * idx[mem.i]], U[2 * idx[mem.i] + 1]
        uj, vj = U[2 * idx[mem.j]], U[2 * idx[mem.j] + 1]
        p = _clean(mem.E * mem.A / L * (l * (uj - ui) + m * (vj - vi)), f_ref)
        P[mem.id] = p
        sigma[mem.id] = p / mem.A
        state = "tension" if p > 0 else "compression" if p < 0 else "zero"
        lines9.append(
            f"Element {mem.id}: P = (EA/L)·[l(uj − ui) + m(vj − vi)] = {num(p)} {U_.force} "
            f"({state})"
        )
        lines10.append(f"Element {mem.id}: σ = P/A = {num(p / mem.A)} {U_.stress}")
    steps.append(("9. Element forces (positive = tension)", "\n".join(lines9)))
    steps.append(("10. Stresses σ = P / A", "\n".join(lines10)))

    u = {n.id: (float(U[2 * k]), float(U[2 * k + 1])) for k, n in enumerate(truss.nodes)}
    resid_free = float(np.abs(Kff @ U[free] - F[free]).max()) if free else 0.0
    sum_x = sum(n.Fx for n in truss.nodes) + sum(r[0] for r in R.values())
    sum_y = sum(n.Fy for n in truss.nodes) + sum(r[1] for r in R.values())
    residual = max(resid_free, abs(sum_x), abs(sum_y))
    extra = len(truss.members) + len(fixed) - n_dof
    determinacy = (
        "Statically determinate" if extra == 0
        else f"Statically indeterminate (degree {extra})"
    )
    result = Result(
        u=u, P=P, sigma=sigma, R=R, steps=steps,
        residual=residual,
        cond=float(np.linalg.cond(Kff)) if free else 1.0,
        determinacy=determinacy,
        matrices=Matrices(dof_names=names, K=K.tolist(), free=list(free), F=F.tolist(),
                          U=U.tolist(), elements=elements),
    )
    result.report = reporting.report_text(truss, result)
    result.csv = reporting.csv_text(truss, result)
    return result

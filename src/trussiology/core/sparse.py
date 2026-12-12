"""Large linear static solve: sparse assembly and a banded Cholesky factorisation, for models
of 10⁴ to 10⁵ DOF where the dense solver in core.solver is too slow and too big.

Same model, element matrices and loads as core.solver's linear solve. K is never dense: the
free DOFs are numbered by reverse Cuthill–McKee, scaled to a unit diagonal, and stored as a
band that is factored in blocks with numpy (no scipy). The dense path keeps the step-by-step
text and matrices, so this path does not: no teaching text, no matrices, and no code checks
(utilisation, EN 1993, buckling and slenderness). Inclined rollers, envelopes, P-Δ and
tension/compression-only members are left to the dense path (see unsupported()).
"""

from __future__ import annotations

import time
from collections import deque

import numpy as np
import numpy.typing as npt

from . import frame, loads, solver
from .geometry import cosines, length
from .model import Member, Support, Truss
from .results import InputError, Result, UnstableStructure
from .validation import Severity, validate

BLOCK = 128  # columns factored at once: the dense numpy work per block
DENSE_DOFS = 3000  # up to this many DOFs the api keeps the dense solver (full teaching output)

Vec = npt.NDArray[np.float64]
Idx = npt.NDArray[np.intp]


def unsupported(truss: Truss) -> str:
    """Why the large solver cannot analyse this truss ("" = it can)."""
    if any(n.support == Support.INCLINED for n in truss.nodes):
        return "inclined rollers"
    if truss.second_order or any(m.only for m in truss.members):
        return "P-Δ or tension/compression-only members"
    if len(loads.combinations(truss)) > 1:
        return "envelopes of several combinations"
    return ""


def _rcm(n: int, rows: Idx, cols: Idx) -> Idx:
    """Reverse Cuthill–McKee order of an n-node graph: new position → old index. Each
    component starts at a low-degree node and visits neighbours by degree, which keeps the
    band narrow on grids."""
    order = np.lexsort((cols, rows))
    r, c = rows[order], cols[order]
    start = np.searchsorted(r, np.arange(n + 1))
    deg = np.diff(start)
    seen = np.zeros(n, dtype=bool)
    out: list[int] = []
    for s in np.argsort(deg, kind="stable"):
        if seen[s]:
            continue
        seen[s] = True
        queue: deque[int] = deque([int(s)])
        while queue:
            v = queue.popleft()
            out.append(v)
            nb = np.unique(c[start[v]:start[v + 1]])
            nb = nb[~seen[nb]]
            nb = nb[np.argsort(deg[nb], kind="stable")]
            seen[nb] = True
            queue.extend(nb.tolist())
    return np.array(out[::-1], dtype=np.intp)


def _factor(band: Vec) -> int | None:
    """In-place banded Cholesky. band[i, k] holds A[i, i−k] (k = 0 … b) and is overwritten by
    L's band. Returns None, or the first index where the matrix is not positive definite.

    Right-looking by blocks of BLOCK columns: factor the block's diagonal, get the panel
    below it, then subtract the panel's outer product from the window of rows it reaches.
    """
    m, w = band.shape
    b = w - 1
    for j0 in range(0, m, BLOCK):
        j1 = min(m, j0 + BLOCK)
        p = j1 - j0
        r1 = min(m, j1 + b)  # rows this block of columns reaches
        ii = np.arange(j0, r1)[:, None]
        k = ii - np.arange(j0, j1)[None, :]
        ok = (k >= 0) & (k <= b)
        ri = np.broadcast_to(ii, k.shape)[ok]
        kk = k[ok]
        W = np.zeros(k.shape)
        W[ok] = band[ri, kk]
        try:
            L11 = np.linalg.cholesky(W[:p, :])
        except np.linalg.LinAlgError:
            for t in range(p):
                try:
                    np.linalg.cholesky(W[: t + 1, : t + 1])
                except np.linalg.LinAlgError:
                    return j0 + t
            return j0
        Lw = np.zeros(k.shape)
        Lw[:p, :] = L11
        Lw[p:, :] = W[p:, :] @ np.linalg.inv(L11).T
        band[ri, kk] = Lw[ok]
        if r1 > j1:  # Schur complement on the trailing window, inside the band
            L21 = Lw[p:, :]
            U = L21 @ L21.T
            win = np.arange(j1, r1)
            tk = win[:, None] - win[None, :]
            tok = tk >= 0
            trow = np.broadcast_to(win[:, None], tk.shape)[tok]
            band[trow, tk[tok]] -= U[tok]
    return None


def _solve_band(band: Vec, rhs: Vec) -> Vec:
    """Solve L Lᵀ x = rhs with the factor from _factor (row by row, through the band)."""
    m, w = band.shape
    b = w - 1
    ks = np.arange(b + 1)
    y = np.empty(m)
    for i in range(m):
        kmax = min(b, i)
        s = rhs[i]
        if kmax:
            s -= band[i, 1 : kmax + 1] @ y[i - ks[1 : kmax + 1]]
        y[i] = s / band[i, 0]
    x = np.empty(m)
    for i in range(m - 1, -1, -1):
        kmax = min(b, m - 1 - i)
        s = y[i]
        if kmax:
            s -= band[i + ks[1 : kmax + 1], ks[1 : kmax + 1]] @ x[i + ks[1 : kmax + 1]]
        x[i] = s / band[i, 0]
    return x


def solve_large(truss: Truss) -> Result:
    """Linear static analysis of a large truss or frame. Same answers as core.solver.solve
    for the models that both take (checked by tests/core/test_sparse.py)."""
    why = unsupported(truss)
    if why:
        raise InputError([f"The large-model solver does not do {why}. Use solve() for this model."])
    errors = [i.message for i in validate(truss, check_mechanism=False)
              if i.severity == Severity.ERROR]
    if errors:
        raise InputError(errors)
    t0 = time.perf_counter()
    load_title = (truss.combo.strip() or f"Load case {truss.case}") + (
        ", with self-weight" if truss.unit_weight else "")
    truss = loads.prepared(truss)
    lay = frame.layout(truss)
    pos = {key: k for k, key in enumerate(lay)}
    n = len(lay)
    F = np.zeros(n)
    for nd in truss.nodes:
        F[pos[(nd.id, 0)]], F[pos[(nd.id, 1)]] = nd.Fx, nd.Fy
    member_q: dict[int, tuple[float, float, float, float]] = {}
    for w in truss.member_loads:
        mem_w = truss.member(w.member)
        parts = frame.load_parts(w, *cosines(truss, mem_w))
        old = member_q.get(w.member, (0.0, 0.0, 0.0, 0.0))
        member_q[w.member] = (old[0] + parts[0], old[1] + parts[1], old[2] + parts[2],
                              old[3] + parts[3])

    rows: list[Idx] = []
    cols: list[Idx] = []
    vals: list[Vec] = []
    elements: list[tuple[Member, list[int], Vec, Vec, Vec, list[int]]] = []
    for mem in truss.members:
        q = member_q.get(mem.id, (0.0, 0.0, 0.0, 0.0))
        ke, kl, T, fl, keep = solver.member_matrix(truss, mem, q)
        d = solver._member_dofs(pos, mem)
        idx = np.array(d, dtype=np.intp)
        rows.append(np.repeat(idx, len(d)))
        cols.append(np.tile(idx, len(d)))
        vals.append(ke.ravel())
        F[idx] += (T.T @ fl)[keep]
        elements.append((mem, d, kl, T, fl, keep))
    R_ = np.concatenate(rows) if rows else np.zeros(0, dtype=np.intp)
    C_ = np.concatenate(cols) if cols else np.zeros(0, dtype=np.intp)
    V_ = np.concatenate(vals) if vals else np.zeros(0)
    S = solver._springs(truss)
    Kr = np.concatenate([R_, np.arange(n, dtype=np.intp)])
    Kc = np.concatenate([C_, np.arange(n, dtype=np.intp)])
    Kv = np.concatenate([V_, S])

    Ut = np.zeros(n)  # prescribed settlements
    for nd in truss.nodes:
        if nd.support != Support.INCLINED:
            Ut[pos[(nd.id, 0)]], Ut[pos[(nd.id, 1)]] = nd.settle_u, nd.settle_v
    free, fixed = solver._partition(truss)
    nf = len(free)
    free_a = np.array(free, dtype=np.intp)
    is_free = np.zeros(n, dtype=bool)
    is_free[free_a] = True
    newidx = np.full(n, -1, dtype=np.intp)
    newidx[free_a] = np.arange(nf, dtype=np.intp)
    fc = is_free[Kr] & ~is_free[Kc]
    fr = is_free[Kr] & is_free[Kc]
    rhs = F[free_a] - np.bincount(newidx[Kr[fc]], weights=Kv[fc] * Ut[Kc[fc]], minlength=nf)
    fr_r, fr_c, fr_v = newidx[Kr[fr]], newidx[Kc[fr]], Kv[fr]
    diag = np.bincount(fr_r[fr_r == fr_c], weights=fr_v[fr_r == fr_c], minlength=nf)

    U = Ut.copy()
    if nf:
        bad = np.flatnonzero(diag <= 0)
        if bad.size:  # no stiffness in that direction: a mechanism
            raise UnstableStructure([solver._describe_dof(truss, int(free_a[bad[0]]))], {})
        s = 1 / np.sqrt(diag)
        off = fr_r != fr_c
        perm = _rcm(nf, fr_r[off], fr_c[off])
        inv = np.empty(nf, dtype=np.intp)
        inv[perm] = np.arange(nf, dtype=np.intp)
        pr, pc = inv[fr_r], inv[fr_c]
        low = pr >= pc
        dist = (pr - pc)[low]
        bw = int(dist.max())
        scaled = fr_v * s[fr_r] * s[fr_c]
        band = np.bincount(pr[low] * (bw + 1) + dist, weights=scaled[low],
                           minlength=nf * (bw + 1)).reshape(nf, bw + 1)
        bad_at = _factor(band)
        if bad_at is not None:
            dof = int(free_a[perm[bad_at]])
            raise UnstableStructure([solver._describe_dof(truss, dof)], {})
        z = _solve_band(band, (s * rhs)[perm])
        zo = np.empty(nf)
        zo[perm] = z
        U[free_a] = s * zo
        resid_vec = np.bincount(fr_r, weights=fr_v * U[free_a][fr_c], minlength=nf) - rhs
        residual = float(np.abs(resid_vec).max())
    else:
        bw, residual = 0, 0.0

    Rfull = np.bincount(R_, weights=V_ * U[C_], minlength=n) - F  # elements only, as the solver
    R: dict[int, tuple[float, float]] = {}
    Rm: dict[int, float] = {}
    for nd in truss.nodes:
        if nd.support != Support.FREE or nd.kx or nd.ky:
            ru, rv = (True, True) if nd.support == Support.INCLINED else nd.held
            R[nd.id] = (float(Rfull[pos[(nd.id, 0)]]) if ru else 0.0,
                        float(Rfull[pos[(nd.id, 1)]]) if rv else 0.0)
        if nd.support == Support.FIXED and (nd.id, 2) in pos:
            Rm[nd.id] = float(Rfull[pos[(nd.id, 2)]])

    P: dict[int, float] = {}
    sigma: dict[int, float] = {}
    for mem, d, kl, T, fl, keep in elements:
        L = length(truss, mem)
        if mem.frame:
            dg = np.zeros(6)
            dg[keep] = U[d]
            q = member_q.get(mem.id, (0.0, 0.0, 0.0, 0.0))
            dia = frame.diagram(kl @ (T @ dg) - fl, q[:2], q[2:], L)
            p = dia.N[0] if abs(dia.N[0]) >= abs(dia.N[-1]) else dia.N[-1]
        else:
            l, m = cosines(truss, mem)
            ui, vi = U[pos[(mem.i, 0)]], U[pos[(mem.i, 1)]]
            uj, vj = U[pos[(mem.j, 0)]], U[pos[(mem.j, 1)]]
            p = mem.E * mem.A / L * (l * (uj - ui) + m * (vj - vi)) - (
                mem.E * mem.A * mem.alpha * mem.dT)
        P[mem.id] = float(p)
        sigma[mem.id] = float(p) / mem.A

    u = {nd.id: (float(U[pos[(nd.id, 0)]]), float(U[pos[(nd.id, 1)]])) for nd in truss.nodes}
    rot = {nid: float(U[k]) for k, (nid, dd) in enumerate(lay) if dd == 2}
    extra = sum(len(d) - 3 for _, d, _, _, _, _ in elements) + len(fixed) + int(
        np.count_nonzero(S[free_a])) - n
    determinacy = ("Statically determinate" if extra == 0
                   else f"Statically indeterminate (degree {extra})")
    seconds = time.perf_counter() - t0
    return Result(
        u=u, P=P, sigma=sigma, R=R, residual=residual, cond=1.0, determinacy=determinacy,
        rot=rot, Rm=Rm, load_title=load_title, deflection=solver._deflection(truss, u),
        steps=[("Large model (sparse solve)", (
            f"{n} DOF, {len(truss.members)} elements, free DOFs {nf}, band width {bw} after "
            f"reverse Cuthill–McKee, {seconds:.1f} s. The step-by-step text, the matrices and "
            "the code checks are on the dense path (solve()), not here."))],
    )

"""Stability: second-order (P-Δ) analysis, tension-only and compression-only members, and
global linear buckling. Built on core.solver; solve() calls analyse() when a member has
"only" set or the truss has second_order set.

P-Δ: each pass uses the element forces of the previous pass in the geometric stiffness,
until the displacements settle. Tension-only and compression-only members are switched off
or on from the elongation they would have at the current displacements, until no state
changes. Buckling: K φ = λ(−K_g) φ, with K_g from the element forces of the analysed loads;
λ multiplies those loads at buckling.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from . import solver
from .geometry import cosines, length
from .model import Member, Truss
from .results import NotConverged, Result

MAX_CYCLES = 50  # passes of switching members before the states are said not to settle
MAX_PDELTA = 100  # P-Δ passes before "does not converge"
REL_TOL = 1e-9  # largest change, relative to the largest displacement (or force)
GROWTH = 1e6  # a P-Δ displacement this many times the first-order one means buckling


@dataclass
class Mode:
    """A buckling mode: the load factor at which the structure buckles, and its shape
    (node id -> (u, v), largest component 1)."""

    load_factor: float
    u: dict[int, tuple[float, float]]


def analyse(truss: Truss) -> Result:
    """Solve with the tension/compression-only members switched, and with P-Δ if asked."""
    flagged = [m for m in truss.members if m.only]
    off: frozenset[int] = frozenset()
    r = _second_order(truss, off)
    passes = 1
    if flagged:
        seen: set[frozenset[int]] = set()
        for _ in range(MAX_CYCLES):
            wanted = _wanted_slack(truss, flagged, r, off)
            if wanted == off:
                break
            if wanted in seen:
                raise NotConverged(_cycle_message(seen | {wanted}))
            seen.add(off)
            off = wanted
            r = _second_order(truss, off)
            passes += 1
        else:
            raise NotConverged(f"The tension-only and compression-only members do not settle "
                               f"after {MAX_CYCLES} passes. Re-brace the structure or check "
                               "which members should carry force.")
    names = ", ".join(str(m.id) for m in truss.members if m.id in off) or "none"
    r.steps.append(("Tension-only and compression-only members", (
        f"Passes: {passes}. Slack members (inactive in this state): {names}.")))
    return r


def _second_order(truss: Truss, off: frozenset[int]) -> Result:
    """One linear solve; with P-Δ, passes until the displacements stop changing."""
    first = solver._solve_linear(truss, off)
    if not truss.second_order:
        return first
    r = first
    for n in range(1, MAX_PDELTA + 1):
        nxt = solver._solve_linear(truss, off, dict(r.P))
        umax = _largest(nxt)
        if not math.isfinite(umax) or umax > GROWTH * _largest(first):
            raise NotConverged("P-Δ does not converge: the axial forces are at or above the "
                               "critical load (see Buckling modes).")
        change = max((math.hypot(nxt.u[k][0] - r.u[k][0], nxt.u[k][1] - r.u[k][1])
                      for k in nxt.u), default=0.0)
        r = nxt
        if change <= REL_TOL * max(umax, 1e-300):
            if not _stiff(truss, off, r.P):
                raise NotConverged("P-Δ: the second-order stiffness is no longer positive "
                                   "definite, so the axial forces are at or above the "
                                   "critical load (see Buckling modes).")
            big1, big2 = _largest(first), umax
            amp = big2 / big1 if big1 else 1.0
            r.steps.append(("P-Δ (second order)", (
                f"Converged after {n} passes. Largest displacement {big1:.6g} → {big2:.6g} "
                f"{truss.units.length} (amplification {amp:.4f}). Each pass uses the element "
                "forces of the one before in the geometric stiffness K_g.")))
            return r
    raise NotConverged(f"P-Δ does not converge after {MAX_PDELTA} passes: the axial forces "
                       "are close to the critical load (see Buckling modes).")


def _stiff(truss: Truss, off: frozenset[int], axial: dict[int, float]) -> bool:
    """True when K + K_g is positive definite on the free DOFs (Cholesky succeeds)."""
    free, _ = solver._partition(truss)
    K = solver.assemble(truss, off, axial) + np.diag(solver._springs(truss))
    T = solver._rotation(truss)
    Kff = (T @ K @ T.T)[np.ix_(free, free)]
    try:
        np.linalg.cholesky(Kff)
    except np.linalg.LinAlgError:
        return False
    return True


def _largest(r: Result) -> float:
    return max((math.hypot(*uv) for uv in r.u.values()), default=0.0)


def _wanted_slack(truss: Truss, flagged: list[Member], r: Result,
                  off: frozenset[int]) -> frozenset[int]:
    """Slack set for the next pass. A member is slack when the force its elongation gives
    (at the current displacements) is one it may not carry; zero forces keep their state."""
    force = {m.id: _chord_force(truss, m, r) for m in flagged}
    scale = max((abs(p) for p in force.values()), default=0.0)
    wanted = set(off)
    for m in flagged:
        p = force[m.id]
        if abs(p) <= REL_TOL * max(scale, 1e-300):
            continue
        slack = p < 0 if m.only == "tension" else p > 0
        if slack:
            wanted.add(m.id)
        else:
            wanted.discard(m.id)
    return frozenset(wanted)


def _chord_force(truss: Truss, m: Member, r: Result) -> float:
    """Axial force the member has (or would have if active) at the displacements of r."""
    L = length(truss, m)
    c, s = cosines(truss, m)
    (ui, vi), (uj, vj) = r.u[m.i], r.u[m.j]
    return m.E * m.A / L * (c * (uj - ui) + s * (vj - vi)) - m.E * m.A * m.alpha * m.dT


def _cycle_message(states: set[frozenset[int]]) -> str:
    ids = ", ".join(str(i) for i in sorted({i for s in states for i in s}))
    return (f"The tension-only and compression-only members switch on and off forever "
            f"(elements {ids}). Re-brace the structure so the set settles.")


def buckling_modes(truss: Truss, count: int = 3,
                   axial: dict[int, float] | None = None) -> list[Mode]:
    """The lowest `count` positive buckling load factors and their mode shapes.

    The element forces come from the analysed loads (the governing combination for an
    envelope) unless `axial` is given (element id → force, tension positive). Slack members
    carry nothing, so they add no stiffness.
    """
    off: frozenset[int] = frozenset()
    if axial is None:
        ref = solver.solve(truss)
        axial, off = ref.P, frozenset(ref.slack)
    free, _ = solver._partition(truss)
    if not free:
        return []
    K = solver.assemble(truss, off) + np.diag(solver._springs(truss))
    Kg = solver.assemble(truss, off, axial) - solver.assemble(truss, off)
    T = solver._rotation(truss)
    Kff = (T @ K @ T.T)[np.ix_(free, free)]
    B = -(T @ Kg @ T.T)[np.ix_(free, free)]
    Li = np.linalg.inv(np.linalg.cholesky(Kff))
    w, Y = np.linalg.eigh(Li @ B @ Li.T)  # w = μ = 1/λ
    tol = 1e-10 * max(float(np.abs(w).max()), 1e-300)
    pos = solver._positions(truss)
    modes: list[Mode] = []
    for k in np.argsort(-w):
        if w[k] <= tol or len(modes) == count:
            break
        Ut = np.zeros(K.shape[0])
        Ut[free] = Li.T @ Y[:, k]
        U = T.T @ Ut
        uv = {n.id: (float(U[pos[(n.id, 0)]]), float(U[pos[(n.id, 1)]])) for n in truss.nodes}
        peak = max((max(abs(a), abs(b)) for a, b in uv.values()), default=0.0) or 1.0
        modes.append(Mode(1.0 / float(w[k]), {i: (a / peak, b / peak)
                                              for i, (a, b) in uv.items()}))
    return modes

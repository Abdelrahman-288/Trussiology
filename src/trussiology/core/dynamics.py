"""Mass matrices and modal analysis: natural frequencies, mode shapes, participation.

Mass comes from self-weight (the unit weight γ divided by g) and from nodal masses. Two
forms: consistent (the default; the element's own shape functions) and lumped (half of each
element's mass at each end, translation only). Rotations at frame ends have no mass in the
lumped form, and a DOF with no mass is condensed out of K first. That is exact here: a
massless DOF has no inertia force, so its equilibrium equation is purely static.

Supports carry no mass: the eigenproblem runs on free DOFs only, so mass sitting on a
restrained DOF is left out of the dynamic model (it still counts in the total mass).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from . import frame
from .geometry import cosines, length
from .model import Member, Truss
from .results import InputError, UnstableStructure
from .solver import (
    _member_dofs,
    _partition,
    _positions,
    _rotation,
    _springs,
    assemble,
    find_mechanism,
)
from .validation import Severity, validate

Matrix = npt.NDArray[np.float64]
STANDARD_GRAVITY = 9.80665  # m/s²


def gravity(truss: Truss) -> float:
    """g in the truss's length unit per s²."""
    return STANDARD_GRAVITY / truss.units.length_in_metre


def _local_mass(mAL: float, L: float, consistent: bool, frame_elem: bool) -> Matrix:  # noqa: N803
    """6 × 6 element mass in local axes (u_i, v_i, θ_i, u_j, v_j, θ_j), before end release.
    mAL is ρ·A·L, the element's total mass."""
    M = np.zeros((6, 6))
    if not consistent:
        for k in (0, 1, 3, 4):
            M[k, k] = mAL / 2
        return M
    axial = mAL / 6 * np.array([[2.0, 1.0], [1.0, 2.0]])
    M[np.ix_([0, 3], [0, 3])] = axial
    if not frame_elem:  # a bar: the transverse DOFs are the same as the axial ones
        M[np.ix_([1, 4], [1, 4])] = axial
        return M
    # Euler-Bernoulli cubic shape functions (v, θ at each end)
    bend = (
        mAL
        / 420
        * np.array(
            [
                [156, 22 * L, 54, -13 * L],
                [22 * L, 4 * L * L, 13 * L, -3 * L * L],
                [54, 13 * L, 156, -22 * L],
                [-13 * L, -3 * L * L, -22 * L, 4 * L * L],
            ]
        )
    )
    M[np.ix_([1, 2, 4, 5], [1, 2, 4, 5])] = bend
    return M


def _element_mass(truss: Truss, mem: Member, consistent: bool) -> Matrix:
    """Element mass in global axes on the element's own DOFs (as _member_dofs orders them)."""
    L = length(truss, mem)
    l, m = cosines(truss, mem)  # noqa: E741
    rho = (truss.unit_weight or 0.0) / gravity(truss)
    Mloc = _local_mass(rho * mem.A * L, L, consistent, mem.frame)
    rel = frame.released(mem.frame, mem.hinge_i, mem.hinge_j)
    keep = [k for k in range(6) if k not in rel]
    if mem.frame and rel:  # a pinned end: its rotation is condensed, as in the stiffness
        K = frame.local_stiffness(mem.E, mem.A, mem.I_used, L)
        C = np.zeros((6, 6))
        C[np.ix_(keep, keep)] = np.eye(len(keep))
        C[np.ix_(rel, keep)] = -np.linalg.solve(K[np.ix_(rel, rel)], K[np.ix_(rel, keep)])
        Mloc = C.T @ Mloc @ C
    Mg = frame.rotation(l, m).T @ Mloc @ frame.rotation(l, m)
    return Mg[np.ix_(keep, keep)]


def mass_matrix(truss: Truss, consistent: bool = True) -> Matrix:
    """Global mass matrix over every DOF of the layout (same order as the stiffness)."""
    lay = frame.layout(truss)
    pos = _positions(truss)
    M = np.zeros((len(lay), len(lay)))
    if truss.unit_weight:
        for mem in truss.members:
            dofs = _member_dofs(pos, mem)
            M[np.ix_(dofs, dofs)] += _element_mass(truss, mem, consistent)
    for n in truss.nodes:
        for dof in (0, 1):
            if n.mass and (n.id, dof) in pos:
                M[pos[(n.id, dof)], pos[(n.id, dof)]] += n.mass
    return M


@dataclass
class Mode:
    """One natural mode. shape is mass-normalised (φᵀMφ = 1) and scaled so its largest
    translation is 1, for drawing; phi keeps the mass-normalised values (global axes)."""

    n: int  # 1-based
    omega: float  # rad/s
    freq: float  # Hz
    period: float  # s
    shape: dict[int, tuple[float, float]]
    phi: Matrix
    gamma: tuple[float, float]  # participation factors for ground motion in x and y
    eff_mass: tuple[float, float]  # Γ², effective modal mass
    ratio: tuple[float, float]  # effective mass / total mass


@dataclass
class Modal:
    modes: list[Mode]
    total_mass: tuple[float, float]  # total structural mass in x and y (supports included)
    condensed: list[str] = field(default_factory=list)  # massless DOFs condensed out

    def cumulative(self, d: int) -> list[float]:
        """Sum of the mass ratios in direction d (0 = x, 1 = y) after each mode."""
        out: list[float] = []
        s = 0.0
        for m in self.modes:
            s += m.ratio[d]
            out.append(s)
        return out

    def modes_for(self, mass_share: float = 0.9) -> int:
        """Fewest modes whose effective mass reaches mass_share in both directions (EN 1998
        cl. 4.3.3.3.1); all modes if it is never reached."""
        for k in range(1, len(self.modes) + 1):
            if all(self.cumulative(d)[k - 1] >= mass_share for d in (0, 1)):
                return k
        return len(self.modes)


def modal(truss: Truss, n_modes: int | None = None, consistent: bool = True) -> Modal:
    """Natural frequencies and mode shapes of the free DOFs: K φ = ω² M φ.

    Massless DOFs are condensed out of K (exact, see the module note). The reduced problem
    is solved with the Cholesky factor of M (no scipy): A = L⁻¹ K L⁻ᵀ, eigh(A), φ = L⁻ᵀ y.
    """
    errors = [
        i.message for i in validate(truss, check_mechanism=False) if i.severity == Severity.ERROR
    ]
    if errors:
        raise InputError(errors)
    dofs, mode = find_mechanism(truss)
    if dofs:
        raise UnstableStructure(dofs, mode)
    M_full = mass_matrix(truss, consistent)
    if not M_full.any():
        raise InputError(["No mass: give a unit weight γ (Units step) or a nodal mass."])

    lay = frame.layout(truss)
    T = _rotation(truss)
    K = T @ (assemble(truss) + np.diag(_springs(truss))) @ T.T
    M = T @ M_full @ T.T
    free, _ = _partition(truss)
    Kf, Mf = K[np.ix_(free, free)], M[np.ix_(free, free)]
    tol = 1e-12 * max(float(np.abs(np.diag(Mf)).max()), 1e-300)
    m_idx = [k for k in range(len(free)) if Mf[k, k] > tol]
    z_idx = [k for k in range(len(free)) if Mf[k, k] <= tol]
    if not m_idx:
        raise InputError(["No mass on any free DOF: add a unit weight or a nodal mass."])

    Kmm, Mmm = Kf[np.ix_(m_idx, m_idx)], Mf[np.ix_(m_idx, m_idx)]
    Kzz = Kf[np.ix_(z_idx, z_idx)]
    Kmz = Kf[np.ix_(m_idx, z_idx)]
    try:
        Kzz_inv_Kzm = np.linalg.solve(Kzz, Kmz.T) if z_idx else np.zeros((0, len(m_idx)))
    except np.linalg.LinAlgError:
        raise InputError(
            [
                "A DOF has neither mass nor stiffness (a rotation of a lumped "
                "frame end with no spring)."
            ]
        ) from None
    Kred = Kmm - Kmz @ Kzz_inv_Kzm
    Lc = np.linalg.cholesky(Mmm)
    Li = np.linalg.inv(Lc)
    w2, Y = np.linalg.eigh(Li @ Kred @ Li.T)
    if w2[0] <= 0:
        raise UnstableStructure([], {})
    count = len(m_idx) if n_modes is None else min(n_modes, len(m_idx))
    phi_m = Li.T @ Y[:, :count]  # columns: mass-normalised on the massive DOFs
    phi_free = np.zeros((len(free), count))
    phi_free[m_idx] = phi_m
    if z_idx:  # static expansion of the condensed DOFs
        phi_free[z_idx] = -Kzz_inv_Kzm @ phi_m

    # influence of a unit ground translation in x and y, in each node's own axes
    phi_t = np.zeros((len(lay), count))
    phi_t[free] = phi_free
    phi_g = T.T @ phi_t  # back to global u, v, θ
    pos = _positions(truss)
    total = []
    for dd in (0, 1):
        r = np.zeros(len(lay))
        for k, (_, d) in enumerate(lay):
            if d == dd:
                r[k] = 1.0
        total.append(float(r @ M_full @ r))
    modes: list[Mode] = []
    for k in range(count):
        gam, eff, rat = [], [], []
        for dd in (0, 1):
            r_glob = np.zeros(len(lay))
            for kk, (_, d) in enumerate(lay):
                if d == dd:
                    r_glob[kk] = 1.0
            r = (T @ r_glob)[free]
            g = float(phi_free[:, k] @ Mf @ r)
            gam.append(g)
            eff.append(g * g)
            rat.append(g * g / total[dd] if total[dd] > 0 else 0.0)
        shape_raw = {
            n.id: (float(phi_g[pos[(n.id, 0)], k]), float(phi_g[pos[(n.id, 1)], k]))
            for n in truss.nodes
        }
        peak = max(max(abs(a), abs(b)) for a, b in shape_raw.values()) or 1.0
        shape = {nid: (a / peak, b / peak) for nid, (a, b) in shape_raw.items()}
        omega = float(np.sqrt(w2[k]))
        modes.append(
            Mode(
                n=k + 1,
                omega=omega,
                freq=omega / (2 * np.pi),
                period=2 * np.pi / omega,
                shape=shape,
                phi=phi_g[:, k].copy(),
                gamma=(gam[0], gam[1]),
                eff_mass=(eff[0], eff[1]),
                ratio=(rat[0], rat[1]),
            )
        )
    names_z = [f"{'uvθ'[lay[free[k]][1]]}{lay[free[k]][0]}" for k in z_idx]
    return Modal(modes=modes, total_mass=(total[0], total[1]), condensed=names_z)

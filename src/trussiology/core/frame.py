"""2D frame (beam-column) element: axial force plus Euler-Bernoulli bending.

Local DOF order (u_i, v_i, θ_i, u_j, v_j, θ_j); local x runs from node i to node j and
local y is x turned 90° anticlockwise. A pinned end (hinge) is a moment release, removed by
static condensation, so a frame with both ends pinned is a truss bar in stiffness.

Sign convention of the internal forces: N > 0 is tension; M > 0 sags (tension on the local
−y side, the bottom of a beam drawn left to right); V = dM/dx.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import numpy.typing as npt

from .model import MemberLoad, Truss

Matrix = npt.NDArray[np.float64]
SAMPLES = 20  # diagram intervals; the point of zero shear (largest M) is added exactly


def layout(truss: Truss) -> list[tuple[int, int]]:
    """Every DOF as (node id, 0 = u, 1 = v, 2 = θ). A node has θ only where a frame end is
    rigidly joined to it, so a pure truss keeps the 2-DOF numbering u1, v1, u2, v2, …"""
    rigid = {m.i for m in truss.members if m.frame and not m.hinge_i} | {
        m.j for m in truss.members if m.frame and not m.hinge_j}
    return [(n.id, d) for n in truss.nodes for d in ((0, 1, 2) if n.id in rigid else (0, 1))]


def released(frame: bool, hinge_i: bool, hinge_j: bool) -> list[int]:
    """Local DOFs not joined to the node: the rotations at pinned ends (all of them for a
    truss bar, which has no bending)."""
    if not frame:
        return [2, 5]
    return [k for k, h in ((2, hinge_i), (5, hinge_j)) if h]


def local_stiffness(E: float, A: float, I: float, L: float) -> Matrix:  # noqa: E741
    """The full 6 × 6 frame stiffness in local axes, both ends rigid."""
    a, b, c, d, e = E * A / L, 12 * E * I / L**3, 6 * E * I / L**2, 4 * E * I / L, 2 * E * I / L
    return np.array([
        [a, 0, 0, -a, 0, 0],
        [0, b, c, 0, -b, c],
        [0, c, d, 0, -c, e],
        [-a, 0, 0, a, 0, 0],
        [0, -b, -c, 0, b, -c],
        [0, c, e, 0, -c, d],
    ], dtype=float)


def geometric_local(P: float, L: float) -> Matrix:
    """Geometric (P-Δ) stiffness in local axes for axial force P (tension positive): it
    softens a compressed element and stiffens a tensioned one. With both ends pinned, the
    condensed result is the truss bar's (P/L)·[1 −1; −1 1] in v."""
    c = P / (30 * L)
    return np.asarray(c * np.array([
        [0, 0, 0, 0, 0, 0],
        [0, 36, 3 * L, 0, -36, 3 * L],
        [0, 3 * L, 4 * L * L, 0, -3 * L, -L * L],
        [0, 0, 0, 0, 0, 0],
        [0, -36, -3 * L, 0, 36, -3 * L],
        [0, 3 * L, -L * L, 0, -3 * L, 4 * L * L],
    ], dtype=float), dtype=float)


def rotation(l: float, m: float) -> Matrix:  # noqa: E741
    """T with d_local = T · d_global."""
    r = np.array([[l, m, 0], [-m, l, 0], [0, 0, 1]], dtype=float)
    T = np.zeros((6, 6))
    T[:3, :3] = r
    T[3:, 3:] = r
    return T


def condense(k: Matrix, f: Matrix, rel: list[int]) -> tuple[Matrix, Matrix]:
    """Static condensation of released DOFs: k_cc − k_cr k_rr⁻¹ k_rc and f_c − k_cr k_rr⁻¹ f_r.
    The released rows and columns come back as zeros."""
    if not rel:
        return k, f
    krr_inv = np.linalg.inv(k[np.ix_(rel, rel)])
    kc = k - k[:, rel] @ krr_inv @ k[rel, :]
    fc = f - k[:, rel] @ krr_inv @ f[rel]
    kc[rel, :] = 0.0
    kc[:, rel] = 0.0
    fc[rel] = 0.0
    return kc, fc


def load_parts(w: MemberLoad, l: float, m: float) -> tuple[float, float, float, float]:  # noqa: E741
    """(axial at i, axial at j, transverse at i, transverse at j), per unit length in local
    axes. A global direction is split into the parts along and across the element."""
    a = math.radians(w.angle)
    ca, sa = (math.cos(a), math.sin(a)) if w.local else (
        l * math.cos(a) + m * math.sin(a), -m * math.cos(a) + l * math.sin(a))
    return w.w1 * ca, w.w2 * ca, w.w1 * sa, w.w2 * sa


def equivalent_loads(qa: tuple[float, float], qt: tuple[float, float], L: float) -> Matrix:
    """Fixed-end equivalent nodal loads (local) of linear axial qa and transverse qt loads:
    the negative of the fixed-end reactions (e.g. wL/2 and ±wL²/12 for a uniform w)."""
    q1, q2 = qa
    p1, p2 = qt
    return np.array([
        L * (2 * q1 + q2) / 6, L * (7 * p1 + 3 * p2) / 20, L**2 * (3 * p1 + 2 * p2) / 60,
        L * (q1 + 2 * q2) / 6, L * (3 * p1 + 7 * p2) / 20, -L**2 * (2 * p1 + 3 * p2) / 60,
    ])


@dataclass
class Diagram:
    """Internal forces along one element, x measured from node i."""

    end: list[float]  # local end forces on the element: N_i, V_i, M_i, N_j, V_j, M_j
    x: list[float]
    N: list[float]
    V: list[float]
    M: list[float]

    def peak(self, which: str) -> tuple[float, float]:
        """(x, value) where |N|, |V| or |M| is largest."""
        vals = getattr(self, which)
        k = max(range(len(vals)), key=lambda k: abs(vals[k]))
        return self.x[k], vals[k]


def diagram(end: Matrix, qa: tuple[float, float], qt: tuple[float, float], L: float) -> Diagram:
    """N, V and M along the element from its local end forces and loads (exact for linear
    loads: N and V are at most quadratic, M cubic)."""
    fx, fy, mi = float(end[0]), float(end[1]), float(end[2])
    q1, q2 = qa
    p1, p2 = qt
    xs = [L * k / SAMPLES for k in range(SAMPLES + 1)]
    # V(x) = fy + p1 x + (p2 − p1) x²/(2L) = 0: where M peaks between the ends
    a, b, c = (p2 - p1) / (2 * L), p1, fy
    roots = ([-c / b] if b else []) if abs(a) < 1e-300 else (
        [(-b + s * math.sqrt(b * b - 4 * a * c)) / (2 * a) for s in (1, -1)]
        if b * b - 4 * a * c >= 0 else [])
    xs = sorted({*xs, *(r for r in roots if 0 < r < L)})
    N = [-fx - (q1 * x + (q2 - q1) * x * x / (2 * L)) for x in xs]
    V = [fy + p1 * x + (p2 - p1) * x * x / (2 * L) for x in xs]
    M = [-mi + fy * x + p1 * x * x / 2 + (p2 - p1) * x**3 / (6 * L) for x in xs]
    return Diagram([float(v) for v in end], xs, N, V, M)

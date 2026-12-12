"""Response spectrum analysis to EN 1998-1:2004: elastic and design spectra (cl. 3.2.2), modal
combination (SRSS or CQC) and the seismic effects of one horizontal direction.

The spectrum is in fractions of g; the modal results come from core.dynamics. Each mode gives
a pseudo-static load p = Γ·M·φ·Sa, whose static solution is u = Γ·φ·Sa/ω² (the same as the
modal displacement). Its member forces and reactions come from that displacement, so the
combined results follow the same stiffness rules as a static analysis.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Literal

import numpy as np
import numpy.typing as npt

from . import frame
from .dynamics import Modal, gravity, modal
from .geometry import cosines, length
from .model import Truss
from .solver import (
    _member_dofs,
    _partition,
    _positions,
    _rotation,
    _springs,
    assemble,
    member_matrix,
)

Matrix = npt.NDArray[np.float64]
Method = Literal["CQC", "SRSS"]

# EN 1998-1 Table 3.2 (type 1, Ms > 5.5) and Table 3.3 (type 2): S, TB, TC, TD per ground type
TYPE1: dict[str, tuple[float, float, float, float]] = {
    "A": (1.00, 0.15, 0.40, 2.0),
    "B": (1.20, 0.15, 0.50, 2.0),
    "C": (1.15, 0.20, 0.60, 2.0),
    "D": (1.35, 0.20, 0.80, 2.0),
    "E": (1.40, 0.15, 0.50, 2.0),
}
TYPE2: dict[str, tuple[float, float, float, float]] = {
    "A": (1.00, 0.05, 0.25, 1.2),
    "B": (1.35, 0.05, 0.25, 1.2),
    "C": (1.50, 0.10, 0.25, 1.2),
    "D": (1.80, 0.10, 0.30, 1.2),
    "E": (1.60, 0.05, 0.25, 1.2),
}
# EN 1998-1 Table 4.3: importance classes I–IV for buildings
IMPORTANCE: dict[str, float] = {"I": 0.8, "II": 1.0, "III": 1.2, "IV": 1.4}
BETA = 0.2  # lower bound of the design spectrum, cl. 3.2.2.5(4)


@dataclass(frozen=True)
class Spectrum:
    """The EN 1998-1 horizontal spectrum. agR is the reference peak ground acceleration as a
    fraction of g; ag = γI · agR. q = 1 gives the elastic spectrum."""

    agR: float  # noqa: N815
    ground: str = "C"
    stype: int = 1
    importance: str = "II"
    q: float = 1.5
    xi: float = 0.05  # damping ratio (5 %)

    def __post_init__(self) -> None:
        if self.ground not in TYPE1 or self.stype not in (1, 2):
            raise ValueError(f"Unknown spectrum: type {self.stype}, ground type {self.ground}")
        if self.importance not in IMPORTANCE:
            raise ValueError(f"Unknown importance class {self.importance}")
        if self.agR <= 0 or self.q < 1 or not 0 < self.xi < 1:
            raise ValueError(
                "agR must be positive, q at least 1 and the damping ratio between "
                "0 and 1 (5 % = 0.05)."
            )

    @property
    def params(self) -> tuple[float, float, float, float]:
        """(S, TB, TC, TD) for the ground type and spectrum type."""
        return (TYPE1 if self.stype == 1 else TYPE2)[self.ground]

    @property
    def ag(self) -> float:
        """Design ground acceleration as a fraction of g: γI · agR."""
        return IMPORTANCE[self.importance] * self.agR

    @property
    def eta(self) -> float:
        """Damping correction η = √(10/(5 + ξ)) with ξ in %, not below 0.55."""
        return max(math.sqrt(10 / (5 + 100 * self.xi)), 0.55)

    def elastic(self, T: float) -> float:
        """Se(T) / g, cl. 3.2.2.2."""
        S, TB, TC, TD = self.params
        base = self.ag * S
        if T <= TB:
            return base * (1 + T / TB * (self.eta * 2.5 - 1))
        if T <= TC:
            return base * self.eta * 2.5
        if T <= TD:
            return base * self.eta * 2.5 * TC / T
        return base * self.eta * 2.5 * TC * TD / (T * T)

    def design(self, T: float) -> float:
        """Sd(T) / g, cl. 3.2.2.5: the elastic spectrum divided by q, with the lower bound
        β·ag on the descending branches. For q = 1 it is the elastic spectrum."""
        if self.q <= 1:
            return self.elastic(T)
        S, TB, TC, TD = self.params
        base = self.ag * S
        if T <= TB:
            return base * (2 / 3 + T / TB * (2.5 / self.q - 2 / 3))
        if T <= TC:
            return base * 2.5 / self.q
        if T <= TD:
            return max(base * 2.5 / self.q * TC / T, BETA * self.ag)
        return max(base * 2.5 / self.q * TC * TD / (T * T), BETA * self.ag)


def _rho(wi: float, wj: float, xi: float) -> float:
    """CQC correlation coefficient (Der Kiureghian), equal damping ξ in both modes."""
    r = wj / wi
    return float(
        8 * xi * xi * (1 + r) * r**1.5 / ((1 - r * r) ** 2 + 4 * xi * xi * r * (1 + r) ** 2)
    )


def combine(
    values: Matrix, omegas: list[float], method: Method = "CQC", xi: float = 0.05
) -> Matrix:
    """Modal combination. values has one row per mode (signed); returns the magnitude of
    each column. SRSS: √Σ vᵢ². CQC: √Σᵢⱼ ρᵢⱼ vᵢ vⱼ."""
    n = values.shape[0]
    flat = values.reshape(n, -1)
    if method == "SRSS":
        out = np.sqrt((flat * flat).sum(axis=0))
    else:
        w = np.asarray(omegas, dtype=float)
        rho = np.array(
            [
                [_rho(w[min(i, j)], w[max(i, j)], xi) if i != j else 1.0 for j in range(n)]
                for i in range(n)
            ]
        )
        out = np.sqrt(np.maximum(np.einsum("iq,ij,jq->q", flat, rho, flat), 0.0))
    return out.reshape(values.shape[1:])


@dataclass
class Response:
    """Seismic effects of one horizontal direction, combined over the modes. Values are
    magnitudes (the sign of a modal combination is not defined)."""

    direction: str  # "x" or "y"
    method: str
    u: dict[int, tuple[float, float]]
    R: dict[int, tuple[float, float]]  # reactions at restrained DOFs
    base: float  # base shear in this direction
    P: dict[int, float]  # truss bars: axial force
    end: dict[int, list[float]]  # frame elements: end forces (N_i, V_i, M_i, N_j, V_j, M_j)
    diagrams: dict[int, tuple[list[float], list[float], list[float]]]  # N, V, M along x
    Sa: list[float] = field(default_factory=list)  # spectral acceleration per mode
    base_modes: list[float] = field(default_factory=list)  # signed base shear per mode


@dataclass
class Seismic:
    """Modal results and the response in x and y (each direction alone)."""

    modal: Modal
    spectrum: Spectrum
    x: Response
    y: Response
    modes_used: int


def _restrained_rows(truss: Truss) -> list[int]:
    """Global DOF indices of restrained (or spring-held) DOFs, in the rotated axes."""
    free, fixed = _partition(truss)
    return fixed


def response(
    truss: Truss, res: Modal, spec: Spectrum, d: int, method: Method = "CQC", n: int | None = None
) -> Response:
    """Seismic effects in direction d (0 = x, 1 = y) from the first n modes."""
    count = len(res.modes) if n is None else min(n, len(res.modes))
    lay = frame.layout(truss)
    pos = _positions(truss)
    g = gravity(truss)
    T = _rotation(truss)
    Kt = T @ (assemble(truss) + np.diag(_springs(truss))) @ T.T
    fixed = _restrained_rows(truss)
    d_rows = [k for k, (_, dd) in enumerate(lay) if dd == d]
    omegas = [m.omega for m in res.modes[:count]]
    Sa = [spec.design(1 / m.freq) * g for m in res.modes[:count]]

    U_all = np.zeros((count, len(lay)))
    R_all = np.zeros((count, len(lay)))
    base_modes: list[float] = []
    for k, mode in enumerate(res.modes[:count]):
        U = mode.gamma[d] * mode.phi * Sa[k] / mode.omega**2  # = K⁻¹ · p for the mode load p
        U_all[k] = U
        Rt = np.zeros(len(lay))
        Rt[fixed] = (Kt @ (T @ U))[fixed]
        R_all[k] = T.T @ Rt
        base_modes.append(float(sum(R_all[k][i] for i in d_rows)))

    U_c = combine(U_all, omegas, method, spec.xi)
    R_c = combine(R_all, omegas, method, spec.xi)
    base = float(combine(np.asarray(base_modes).reshape(count, 1), omegas, method, spec.xi)[0])
    u = {nd.id: (float(U_c[pos[(nd.id, 0)]]), float(U_c[pos[(nd.id, 1)]])) for nd in truss.nodes}
    R = {
        nd.id: (float(R_c[pos[(nd.id, 0)]]), float(R_c[pos[(nd.id, 1)]]))
        for nd in truss.nodes
        if any(pos.get((nd.id, dd), -1) in fixed for dd in (0, 1))
    }

    P: dict[int, float] = {}
    end: dict[int, list[float]] = {}
    diagrams: dict[int, tuple[list[float], list[float], list[float]]] = {}
    for mem in truss.members:
        ke, kl, Tm, fl, keep = member_matrix(truss, mem)
        dofs = _member_dofs(pos, mem)
        L = length(truss, mem)
        l, m = cosines(truss, mem)  # noqa: E741
        if mem.frame:
            ends = np.zeros((count, 6))
            rows: list[tuple[list[float], list[float], list[float]]] = []
            for k in range(count):
                dg = np.zeros(6)
                dg[keep] = U_all[k][dofs]
                e = kl @ (Tm @ dg)
                ends[k] = e
                dia = frame.diagram(e, (0.0, 0.0), (0.0, 0.0), L)
                rows.append((dia.N, dia.V, dia.M))
            end[mem.id] = combine(ends, omegas, method, spec.xi).tolist()
            nn, vv, mm = (
                combine(np.array([r[c] for r in rows]), omegas, method, spec.xi).tolist()
                for c in range(3)
            )
            diagrams[mem.id] = (nn, vv, mm)
        else:
            p = np.array(
                [
                    mem.E
                    * mem.A
                    / L
                    * (
                        l * (U_all[k][pos[(mem.j, 0)]] - U_all[k][pos[(mem.i, 0)]])
                        + m * (U_all[k][pos[(mem.j, 1)]] - U_all[k][pos[(mem.i, 1)]])
                    )
                    for k in range(count)
                ]
            )
            P[mem.id] = float(combine(p.reshape(count, 1), omegas, method, spec.xi)[0])
    return Response(
        direction="xy"[d],
        method=method,
        u=u,
        R=R,
        base=abs(base),
        P=P,
        end=end,
        diagrams=diagrams,
        Sa=Sa,
        base_modes=base_modes,
    )


def analyse(
    truss: Truss,
    spec: Spectrum,
    n_modes: int | None = None,
    method: Method = "CQC",
    consistent: bool = True,
) -> Seismic:
    """Modal analysis, then the response in x and y. n_modes None: the fewest modes whose
    effective mass reaches 90 % in both directions (cl. 4.3.3.3.1)."""
    res = modal(truss, n_modes=None, consistent=consistent)
    count = res.modes_for(0.9) if n_modes is None else min(n_modes, len(res.modes))
    x = response(truss, res, spec, 0, method, count)
    y = response(truss, res, spec, 1, method, count)
    return Seismic(modal=res, spectrum=spec, x=x, y=y, modes_used=count)

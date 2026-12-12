"""Result contract and solver errors."""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .frame import Diagram


@dataclass
class ElementMatrix:
    """One element's stiffness in global coordinates."""

    dofs: list[int]  # indices into Matrices.dof_names: (ui, vi, uj, vj), θ for frames
    k: float  # EA/L
    L: float
    angle: float  # degrees
    l: float  # noqa: E741  (cos φ, the method's own symbol)
    m: float
    ke: list[list[float]]
    # frame elements: the 6 × 6 local matrix (after hinges are condensed) and T
    local: list[list[float]] = field(default_factory=list)
    T: list[list[float]] = field(default_factory=list)
    EI: float = 0.0


@dataclass
class Matrices:
    """What the method builds on the way to the answer, for display and the PDF report."""

    dof_names: list[str]
    K: list[list[float]]
    free: list[int]
    F: list[float]
    U: list[float]
    elements: dict[int, ElementMatrix] = field(default_factory=dict)
    # in each node's own axes (differ from the global ones only at inclined rollers)
    local_names: list[str] = field(default_factory=list)
    K_local: list[list[float]] = field(default_factory=list)
    F_free: list[float] = field(default_factory=list)  # loads on free DOFs, incl. settlement
    U_local: list[float] = field(default_factory=list)
    dof_of: list[tuple[int, int]] = field(default_factory=list)  # (node id, 0 u / 1 v / 2 θ)


@dataclass
class EnvelopeRow:
    """Worst values of one element over every combination, with the combination."""

    p_max: float
    by_max: str
    p_min: float
    by_min: str
    ratio: float  # worst check ratio (0 without an allowable stress)
    by_ratio: str


@dataclass
class Result:
    u: dict[int, tuple[float, float]]
    P: dict[int, float]
    sigma: dict[int, float]
    R: dict[int, tuple[float, float]]
    steps: list[tuple[str, str]] = field(default_factory=list)
    report: str = ""
    csv: str = ""
    unstable_dofs: list[str] = field(default_factory=list)
    # Checks
    residual: float = 0.0
    cond: float = 1.0
    determinacy: str = ""
    matrices: Matrices | None = None
    # compression elements: element id -> (Euler P_cr, |P| / P_cr)
    buckling: dict[int, tuple[float, float]] = field(default_factory=dict)
    buckling_notes: list[str] = field(default_factory=list)
    # with an allowable stress: element id -> |σ| / allowable
    utilisation: dict[int, float] = field(default_factory=dict)
    load_title: str = ""  # what was analysed, e.g. "Case D" or "1.2D + 1.6L, self-weight"
    # element id -> (slenderness KL/r, limit: 200 in compression, 300 otherwise)
    slenderness: dict[int, tuple[float, float]] = field(default_factory=dict)
    # deflection check: (largest |v|, allowed = span / limit, node) when a limit is set
    deflection: tuple[float, float, int] | None = None
    # several combinations: element id -> envelope row
    envelope: dict[int, EnvelopeRow] = field(default_factory=dict)
    governing: str = ""  # the combination shown when there is an envelope
    # frame elements
    rot: dict[int, float] = field(default_factory=dict)  # node rotation θ (radians)
    Rm: dict[int, float] = field(default_factory=dict)  # moment reaction at fixed supports
    diagrams: dict[int, Diagram] = field(default_factory=dict)  # element id -> N, V, M
    # tension-only / compression-only members that carry no force in this result
    slack: list[int] = field(default_factory=list)

    def check_ratio(self, k: int) -> float | None:
        """Worst of |σ|/σ_allow and |P|/P_cr for an element; None without σ_allow."""
        if k not in self.utilisation:
            return None
        if k in self.envelope:
            return self.envelope[k].ratio
        lam, limit = self.slenderness.get(k, (0.0, 1.0))
        return max(self.utilisation[k], self.buckling.get(k, (0.0, 0.0))[1], lam / limit)

    def key_results(self) -> list[tuple[str, int, float]]:
        """(what, element or node id, value): largest tension, compression, displacement."""
        out: list[tuple[str, int, float]] = []
        if self.P:
            kt = max(self.P, key=lambda k: self.P[k])
            kc = min(self.P, key=lambda k: self.P[k])
            if self.P[kt] > 0:
                out.append(("Largest tension", kt, self.P[kt]))
            if self.P[kc] < 0:
                out.append(("Largest compression", kc, self.P[kc]))
        if self.u:
            kd = max(self.u, key=lambda k: math.hypot(*self.u[k]))
            out.append(("Largest displacement", kd, math.hypot(*self.u[kd])))
        if self.utilisation:
            ku = max(self.utilisation, key=lambda k: self.check_ratio(k) or 0.0)
            out.append(("Highest utilisation", ku, self.check_ratio(ku) or 0.0))
        return out


class SolveError(Exception):
    """Base class for errors raised by the solver."""


class InputError(SolveError):
    """The truss has input errors (see core.validation)."""

    def __init__(self, messages: list[str]) -> None:
        super().__init__("; ".join(messages))
        self.messages = messages


class NotConverged(SolveError):
    """An iteration (P-Δ, or switching tension/compression-only members) did not settle."""


class UnstableStructure(SolveError):
    """K_ff is singular: the truss is a mechanism."""

    def __init__(
        self,
        unstable_dofs: list[str],
        mode: dict[int, tuple[float, float]],
    ) -> None:
        super().__init__(
            "The truss can move without stretching any element: " + ", ".join(unstable_dofs)
        )
        self.unstable_dofs = unstable_dofs
        self.mode = mode  # node_id -> (du, dv), unit-length motion shape

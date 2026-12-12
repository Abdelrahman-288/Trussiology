"""Result contract and solver errors."""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ElementMatrix:
    """One element's stiffness in global coordinates."""

    dofs: list[int]  # indices into Matrices.dof_names: (ui, vi, uj, vj)
    k: float  # EA/L
    L: float
    angle: float  # degrees
    l: float  # noqa: E741  (cos φ, the method's own symbol)
    m: float
    ke: list[list[float]]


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


class SolveError(Exception):
    """Base class for errors raised by the solver."""


class InputError(SolveError):
    """The truss has input errors (see core.validation)."""

    def __init__(self, messages: list[str]) -> None:
        super().__init__("; ".join(messages))
        self.messages = messages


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

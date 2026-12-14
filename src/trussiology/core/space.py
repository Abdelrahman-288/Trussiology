"""3D model: pin-jointed space truss bars (3 DOF per node) and 3D frame elements (6 DOF).

Node DOFs in global axes: ux, uy, uz, rx, ry, rz. A rotation exists at a node only where a
frame end is rigidly joined to it (as in the 2D layout), so a pure truss has 3 DOF per node.
Member local axes: x runs from node i to node j; y and z come from the default axes (y in
the vertical plane through the member with a positive global Z component; a vertical member
takes global X for y), then turn about x by the roll angle.

Sign convention: N is positive in tension. Frame end actions are the forces the node exerts
on the member, in local axes: (N, Vy, Vz, T, My, Mz) at i, then the same at j.
"""

from __future__ import annotations

import copy
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from .frame import condense
from .results import InputError, NotConverged, SolveError
from .units import DEFAULT_UNITS, UnitSystem

Matrix = npt.NDArray[np.float64]
Key = tuple[int, int]  # (node id, DOF 0..5)
Flags = tuple[bool, bool, bool]  # rotations rx, ry, rz
Fix = tuple[bool, bool, bool, bool, bool, bool]
DOF_NAMES = ("ux", "uy", "uz", "rx", "ry", "rz")
# restraint of (ux, uy, uz, rx, ry, rz): the presets; a node may also take any 6-tuple
PRESETS: dict[str, Fix] = {
    "free": (False,) * 6,
    "pin": (True, True, True, False, False, False),
    "fixed": (True,) * 6,
}
PIVOT_MIN = 1e-13  # a scaled Cholesky pivot below this is a mechanism


class SpaceUnstable(SolveError):
    """The 3D model is a mechanism: some DOF can move without stretching a member."""


@dataclass
class SNode:
    id: int
    x: float
    y: float
    z: float
    fix: Fix = (False,) * 6
    F: tuple[float, float, float, float, float, float] = (0.0,) * 6  # Fx Fy Fz Mx My Mz


@dataclass
class SMember:
    id: int
    i: int
    j: int
    E: float
    A: float
    G: float = 0.0  # frame only: shear modulus, torsion constant and second moments
    J: float = 0.0
    Iy: float = 0.0
    Iz: float = 0.0
    roll: float = 0.0  # degrees, about the member axis
    frame: bool = False  # False = pin-ended truss bar
    rel_i: Flags = (False, False, False)  # rotations released at each end (rx, ry, rz)
    rel_j: Flags = (False, False, False)
    gamma: float = 0.0  # unit weight (force/volume): self-weight is gamma·A per length
    section: str = ""  # section name from the library or a catalogue (sets the buckling curve)
    only: str = (
        ""  # truss bar: "tension" or "compression" carries that force only (cables, X-bracing)
    )


@dataclass
class SLoad:
    """A load in a case. kind: "node" (vec = Fx..Mz at node `target`), "uniform" (vec = q per
    length, member `target`), "point" (vec = P at `at` from node i, member `target`) or
    "selfweight" (vec = a direction; the weight is gamma·A per length of each member)."""

    kind: str
    case: str
    target: int
    vec: tuple[float, ...]
    at: float = 0.0
    axes: str = "global"  # "local" or "global": the axes vec is given in (member loads)


BASE_CASE = "L"  # the case of node loads written as load= and of loads given no case


@dataclass(frozen=True)
class Grid:
    """A grid line: x = at (axis "x", a numbered line) or y = at (axis "y", a lettered line)."""

    name: str
    axis: str
    at: float


@dataclass(frozen=True)
class Storey:
    """A named level at height z (the storey's floor)."""

    name: str
    z: float


@dataclass
class Space:
    name: str = "My 3D model"
    units: UnitSystem = DEFAULT_UNITS
    nodes: list[SNode] = field(default_factory=list)
    members: list[SMember] = field(default_factory=list)
    loads: list[SLoad] = field(default_factory=list)
    combos: dict[str, dict[str, float]] = field(default_factory=dict)  # name → case → factor
    allowable: float = 0.0  # allowable stress (0 = not set): the utilisation check needs it
    code: str = ""  # "" = allowable stress; "EN 1993-1-1" = the steel check (as in 2D)
    second_order: bool = False  # P-Δ: the axial forces stiffen or soften the members
    grids: list[Grid] = field(default_factory=list)
    storeys: list[Storey] = field(default_factory=list)

    def node(self, node_id: int) -> SNode:
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise KeyError(f"No node {node_id}")

    def member(self, member_id: int) -> SMember:
        for m in self.members:
            if m.id == member_id:
                return m
        raise KeyError(f"No element {member_id}")

    def next_node_id(self) -> int:
        return max((n.id for n in self.nodes), default=0) + 1

    def next_member_id(self) -> int:
        return max((m.id for m in self.members), default=0) + 1


@dataclass
class SpaceResult:
    u: dict[int, list[float]]  # 6 values per node (zero where the DOF does not exist)
    reactions: dict[int, list[float]]  # 6 values per node; zero where not restrained
    N: dict[int, float]  # axial force, tension positive
    stress: dict[int, float]  # N / A
    ends: dict[int, tuple[list[float], list[float]]]  # frame members: end actions at i, j
    slack: list[int] = field(default_factory=list)  # bars switched off (tension/compression-only)


def validate(model: Space) -> list[str]:
    """Input problems in words; an empty list means the model can be solved."""
    problems: list[str] = []
    nodes = {n.id: n for n in model.nodes}
    if len(nodes) != len(model.nodes):
        problems.append("Two nodes have the same number.")
    if len({m.id for m in model.members}) != len(model.members):
        problems.append("Two members have the same number.")
    for m in model.members:
        if m.i == m.j or m.i not in nodes or m.j not in nodes:
            problems.append(f"Member {m.id} needs two different existing nodes.")
            continue
        if m.E <= 0 or m.A <= 0:
            problems.append(f"Member {m.id}: E and A must be positive.")
        if m.frame and min(m.G, m.J, m.Iy, m.Iz) <= 0:
            problems.append(f"Frame member {m.id}: G, J, Iy and Iz must be positive.")
        if _span(nodes[m.i], nodes[m.j]) <= 0:
            problems.append(f"Member {m.id} has zero length.")
        if m.gamma < 0:
            problems.append(f"Member {m.id}: the unit weight must not be negative.")
        if m.only not in ("", "tension", "compression"):
            problems.append(f"Member {m.id}: only is tension or compression.")
        if m.only and m.frame:
            problems.append(f"Member {m.id}: only applies to a truss bar, not a frame.")
    members = {m.id: m for m in model.members}
    for ld in model.loads:
        if ld.kind == "node":
            if ld.target not in nodes:
                problems.append(f"A node load names node {ld.target}, which does not exist.")
        elif ld.kind in ("uniform", "point"):
            target = members.get(ld.target)
            if target is None:
                problems.append(f"A member load names member {ld.target}, which does not exist.")
            elif not target.frame:
                problems.append(
                    f"Member {ld.target} is a truss bar: only a frame takes "
                    "member loads (use nodal loads on a truss)."
                )
            elif _axial(nodes, target, ld) != 0.0:
                problems.append(f"Member {ld.target}: axial member loads are not in 3D yet.")
            elif ld.kind == "point" and not 0.0 <= ld.at <= _span(nodes[target.i], nodes[target.j]):
                problems.append(f"Member {ld.target}: a point load must lie on the member.")
    cases = case_names(model)
    for name, factors in model.combos.items():
        for case in factors:
            if case not in cases:
                problems.append(f"Combination {name} uses case {case}, which has no loads.")
    return problems


def _axial(nodes: dict[int, SNode], m: SMember, ld: SLoad) -> float:
    """The component of a member load along the member (in its local x)."""
    vec = np.array(ld.vec[:3], dtype=float)
    if ld.axes != "local":
        vec = axes(nodes[m.i], nodes[m.j], m.roll) @ vec
    return float(vec[0])


def case_names(model: Space) -> set[str]:
    """The load cases that have loads (node loads are the base case)."""
    cases = {ld.case for ld in model.loads}
    if any(any(n.F) for n in model.nodes):
        cases.add(BASE_CASE)
    return cases


def _span(a: SNode, b: SNode) -> float:
    return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))


def axes(a: SNode, b: SNode, roll: float) -> Matrix:
    """Rows: the local x, y and z directions of the member from a to b, in global axes."""
    x = np.array([b.x - a.x, b.y - a.y, b.z - a.z]) / _span(a, b)
    if abs(x[2]) > 1 - 1e-12:  # vertical member: y along global X
        y0 = np.array([1.0, 0.0, 0.0])
    else:  # Z − (Z·x)x, normalised: it has a positive Z component
        y0 = np.array([0.0, 0.0, 1.0]) - x[2] * x
        y0 /= np.linalg.norm(y0)
    z0 = np.cross(x, y0)
    t = math.radians(roll)
    return np.array([x, math.cos(t) * y0 + math.sin(t) * z0, -math.sin(t) * y0 + math.cos(t) * z0])


def dof_map(model: Space) -> dict[Key, int]:
    """Every DOF that exists, numbered node by node. A node has its three rotations when a
    frame end there keeps any rotation (releases are in each member's local axes, so a
    global rotation is never dropped on their account; a node with every end released has
    no rotational stiffness and is reported as a mechanism)."""
    rigid: set[int] = set()
    for m in model.members:
        if m.frame:
            if not all(m.rel_i):
                rigid.add(m.i)
            if not all(m.rel_j):
                rigid.add(m.j)
    keys: list[Key] = []
    for n in model.nodes:
        keys += [(n.id, d) for d in range(3)]
        if n.id in rigid:
            keys += [(n.id, d) for d in range(3, 6)]
    return {key: k for k, key in enumerate(keys)}


def _element(a: SNode, b: SNode, m: SMember) -> tuple[Matrix, Matrix, list[int], list[int]]:
    """(local 12 × 12 k, T (12 × 12, d_local = T d_global), kept local DOFs, released).
    A bar keeps only its 6 translations (local 0-2 at i, 6-8 at j)."""
    L = _span(a, b)
    R = axes(a, b, m.roll)
    T: Matrix = np.kron(np.eye(4), R).astype(np.float64)
    k = np.zeros((12, 12))
    k[np.ix_([0, 6], [0, 6])] = m.E * m.A / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
    if not m.frame:
        return k, T, [0, 1, 2, 6, 7, 8], []
    k = _frame_k(m.E, m.A, m.G, m.J, m.Iy, m.Iz, L)
    rel = [3 + q for q in range(3) if m.rel_i[q]] + [9 + q for q in range(3) if m.rel_j[q]]
    return k, T, [d for d in range(12) if d not in rel], rel


def _frame_k(E: float, A: float, G: float, J: float, Iy: float, Iz: float, L: float) -> Matrix:
    """Local 12 × 12 stiffness (Przemieniecki): axial, torsion, bending in x-y (v, rz) and in
    x-z (w, ry); the x-z coupling terms change sign because θy = −dw/dx."""
    k = np.zeros((12, 12))
    k[np.ix_([0, 6], [0, 6])] = E * A / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
    k[np.ix_([3, 9], [3, 9])] = G * J / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
    for dofs, EI, s in (([1, 5, 7, 11], E * Iz, 1.0), ([2, 4, 8, 10], E * Iy, -1.0)):
        b, c = 12 * EI / L**3, 6 * EI / L**2
        d, e = 4 * EI / L, 2 * EI / L
        k[np.ix_(dofs, dofs)] = [
            [b, s * c, -b, s * c],
            [s * c, d, -s * c, e],
            [-b, -s * c, b, -s * c],
            [s * c, e, -s * c, d],
        ]
    return k


def _uniform_fe(L: float, q: Matrix) -> Matrix:
    """Fixed-end (equivalent nodal) forces of a uniform load q = (qx, qy, qz) per length, in
    local axes, for a fully fixed frame element. The transverse terms are the consistent
    ones: ∫N·q dx with the cubic shape functions (the θ terms change sign for z)."""
    f = np.zeros(12)
    qy, qz = float(q[1]), float(q[2])
    f[1], f[5], f[7], f[11] = qy * L / 2, qy * L * L / 12, qy * L / 2, -qy * L * L / 12
    f[2], f[4], f[8], f[10] = qz * L / 2, -qz * L * L / 12, qz * L / 2, qz * L * L / 12
    return f


def _point_fe(L: float, at: float, P: Matrix) -> Matrix:
    """Fixed-end forces of a point load P = (Px, Py, Pz) at distance `at` from node i."""
    f = np.zeros(12)
    x = at / L
    N1, N2 = 1 - 3 * x * x + 2 * x**3, L * (x - 2 * x * x + x**3)
    N3, N4 = 3 * x * x - 2 * x**3, L * (-x * x + x**3)
    f[0], f[6] = P[0] * (1 - x), P[0] * x
    f[1], f[5], f[7], f[11] = P[1] * N1, P[1] * N2, P[1] * N3, P[1] * N4
    f[2], f[4], f[8], f[10] = P[2] * N1, -P[2] * N2, P[2] * N3, -P[2] * N4
    return f


def _factors(model: Space, combo: str | None) -> dict[str, float]:
    """Case factors for a solve: the named combination, or every case at factor 1."""
    if combo is None:
        return {c: 1.0 for c in case_names(model)}
    if combo not in model.combos:
        raise InputError([f"No combination {combo}."])
    return dict(model.combos[combo])


def _fixed_end(model: Space, a: SNode, b: SNode, m: SMember, factors: dict[str, float]) -> Matrix:
    """Fixed-end forces of a frame member in local axes (zero for a truss bar) for the cases
    in `factors`: its uniform and point loads, and its self-weight."""
    fe = np.zeros(12)
    if not m.frame:
        return fe
    L = _span(a, b)
    R = axes(a, b, m.roll)
    for ld in model.loads:
        f = factors.get(ld.case, 0.0)
        if f == 0.0 or ld.kind not in ("uniform", "point") or ld.target != m.id:
            continue
        vec = np.array(ld.vec, dtype=float) * f
        vec = vec if ld.axes == "local" else R @ vec
        fe += _uniform_fe(L, vec) if ld.kind == "uniform" else _point_fe(L, ld.at, vec)
    w = self_weight(model, m, factors)
    if any(w):
        fe += _uniform_fe(L, R @ np.array(w))
    return fe


def self_weight(model: Space, m: SMember, factors: dict[str, float]) -> tuple[float, ...]:
    """Self-weight per length of member m in global axes (zero without gamma)."""
    total = [0.0, 0.0, 0.0]
    if m.gamma == 0.0:
        return (0.0, 0.0, 0.0)
    for ld in model.loads:
        f = factors.get(ld.case, 0.0)
        if f and ld.kind == "selfweight":
            for k in range(3):
                total[k] += f * m.gamma * m.A * ld.vec[k]
    return (total[0], total[1], total[2])


def _loads(model: Space, dofs: dict[Key, int], factors: dict[str, float]) -> Matrix:
    """The global load vector: nodal loads, the equivalent loads of frame members, and the
    self-weight of truss bars (half of each bar at each end)."""
    F = np.zeros(len(dofs))
    nodes = {n.id: n for n in model.nodes}
    for n in model.nodes:
        for d in range(6):
            value = n.F[d] * factors.get(BASE_CASE, 0.0)
            if value != 0.0:
                if (n.id, d) not in dofs:
                    raise InputError(
                        [
                            f"Node {n.id}: a moment needs a rotational DOF, which "
                            "needs a frame element with a rigid end there."
                        ]
                    )
                F[dofs[(n.id, d)]] += value
    for ld in model.loads:
        f = factors.get(ld.case, 0.0)
        if ld.kind != "node" or f == 0.0:
            continue
        for d in range(6):
            if ld.vec[d] == 0.0:
                continue
            if (ld.target, d) not in dofs:
                raise InputError(
                    [
                        f"A nodal load on node {ld.target} needs a rotational DOF "
                        "there (a frame element with a rigid end)."
                    ]
                )
            F[dofs[(ld.target, d)]] += f * ld.vec[d]
    for m in model.members:
        a, b = nodes[m.i], nodes[m.j]
        if not m.frame:
            w = self_weight(model, m, factors)  # per length, global
            for node in (m.i, m.j):  # a bar's weight is shared equally by its two ends
                for k in range(3):
                    F[dofs[(node, k)]] += w[k] * _span(a, b) / 2
            continue
        k_local, T, keep, rel = _element(a, b, m)
        fe = _fixed_end(model, a, b, m, factors)
        if not any(fe):
            continue
        fc = condense(k_local, fe, rel)[1]
        g = T.T @ fc
        idx = [dofs[(m.i if d < 6 else m.j, d % 6)] for d in keep]
        F[idx] += g[keep]
    return F


def _geo_local(m: SMember, N: float, L: float) -> Matrix:  # noqa: N803
    """Local geometric stiffness of a bar or frame with axial force N (tension positive): the
    transverse terms that a compressed member softens by. Releases are ignored here
    (shortcut: a released end keeps its geometric term, so P-Δ and buckling of a member with a
    hinge are a little stiff; upgrade by condensing this matrix with the releases)."""
    kg = np.zeros((12, 12))
    if N == 0.0:
        return kg
    if not m.frame:  # the transverse pair of a pin-ended bar: N/L (I - nn^T) in y and z
        for dofs in ([1, 7], [2, 8]):
            kg[np.ix_(dofs, dofs)] = N / L * np.array([[1.0, -1.0], [-1.0, 1.0]])
        return kg
    p = N / (30.0 * L)
    for dofs, s in (([1, 5, 7, 11], 1.0), ([2, 4, 8, 10], -1.0)):  # x-y, then x-z (θy = −dw/dx)
        kg[np.ix_(dofs, dofs)] = p * np.array(
            [
                [36.0, 3.0 * L * s, -36.0, 3.0 * L * s],
                [3.0 * L * s, 4.0 * L * L, -3.0 * L * s, -L * L],
                [-36.0, -3.0 * L * s, 36.0, -3.0 * L * s],
                [3.0 * L * s, -L * L, -3.0 * L * s, 4.0 * L * L],
            ]
        )
    return kg


def assemble(
    model: Space,
    dofs: dict[Key, int],
    off: frozenset[int] = frozenset(),
    axial: dict[int, float] | None = None,
) -> Matrix:
    """Global stiffness. Bars in `off` (switched off) are left out; `axial` (member id → N)
    adds the geometric stiffness of those forces."""
    nodes = {n.id: n for n in model.nodes}
    K = np.zeros((len(dofs), len(dofs)))
    for m in model.members:
        if m.id in off:
            continue
        a, b = nodes[m.i], nodes[m.j]
        k, T, keep, rel = _element(a, b, m)
        kc, _ = condense(k, np.zeros(12), rel)
        kg = (T.T @ kc @ T)[np.ix_(keep, keep)]
        if axial is not None:
            geo = T.T @ _geo_local(m, axial.get(m.id, 0.0), _span(a, b)) @ T
            kg = kg + geo[np.ix_(keep, keep)]
        idx = [dofs[(m.i if d < 6 else m.j, d % 6)] for d in keep]
        K[np.ix_(idx, idx)] += kg
    return K


MAX_CYCLES = 50  # passes of switching tension/compression-only bars before "does not settle"
MAX_PDELTA = 100  # P-Δ passes before "does not converge"
REL_TOL = 1e-9  # P-Δ: largest change, relative to the largest displacement
GROWTH = 1e6  # P-Δ: a displacement this many times the first-order one means buckling


def _free_dofs(
    model: Space, dofs: dict[Key, int], K: Matrix
) -> tuple[dict[int, int], set[int], list[int], dict[int, Key]]:
    """(restrained DOFs, hinged DOFs, free DOFs, DOF names). A rotation that
    every member releases has no stiffness: it is not a DOF (a hinge)."""
    names = {idx: key for key, idx in dofs.items()}
    restrained = {
        dofs[(n.id, d)]: d for n in model.nodes for d in range(6) if n.fix[d] and (n.id, d) in dofs
    }
    # initial: an empty model has no K
    scale = max(float(np.abs(K).max(initial=0.0)), 1.0)
    hinged = {
        k for k, key in names.items() if key[1] >= 3 and not np.any(np.abs(K[k]) > 1e-12 * scale)
    }
    free = [k for k in range(len(dofs)) if k not in restrained and k not in hinged]
    return restrained, hinged, free, names


def _linear(
    model: Space,
    dofs: dict[Key, int],
    factors: dict[str, float],
    off: frozenset[int],
    axial: dict[int, float] | None,
) -> tuple[Matrix, Matrix, dict[int, int]]:
    """One static solve: (u, reactions-plus-loads residual, restrained DOFs)."""
    K = assemble(model, dofs, off, axial)
    F = _loads(model, dofs, factors)
    restrained, hinged, free, names = _free_dofs(model, dofs, K)
    if any(F[k] != 0.0 for k in hinged):
        raise InputError(
            ["A load or moment sits on a hinge (a rotation that every member releases there)."]
        )
    u = np.zeros(len(dofs))
    if free:
        Kff = K[np.ix_(free, free)]
        diag = np.diag(Kff)
        if not _stable(Kff, diag):
            if axial is not None:
                raise SolveError(
                    "The members buckle under the P-Δ forces: the frame is not "
                    "stable at these loads."
                )
            raise SpaceUnstable(_unstable(names, free, diag))
        u[free] = np.linalg.solve(Kff, F[free])
    return u, K @ u - F, restrained


def _solve_state(
    model: Space, dofs: dict[Key, int], factors: dict[str, float], off: frozenset[int]
) -> tuple[Matrix, Matrix, dict[int, int]]:
    """A static solve for the bars switched on; with P-Δ, the forces are re-applied until the
    displacements settle (the first pass is the linear one)."""
    u, R, restrained = _linear(model, dofs, factors, off, None)
    if not model.second_order:
        return u, R, restrained
    u0 = max(float(np.abs(u).max(initial=0.0)), 1e-300)
    for _ in range(MAX_PDELTA):
        res = _result(model, dofs, u, R, restrained, factors, off)
        new, new_R, new_restrained = _linear(model, dofs, factors, off, res.N)
        change = float(np.abs(new - u).max(initial=0.0))
        if change <= REL_TOL * max(float(np.abs(new).max(initial=0.0)), 1e-300):
            return new, new_R, new_restrained
        if float(np.abs(new).max(initial=0.0)) > GROWTH * u0:
            raise SolveError(
                "The P-Δ displacements grow without limit: the frame buckles at these loads."
            )
        u, R, restrained = new, new_R, new_restrained
    raise NotConverged("The P-Δ analysis does not converge (it is too close to buckling).")


def _elongation(model: Space, dofs: dict[Key, int], u: Matrix, m: SMember) -> float:
    """Axial elongation of a bar at the displacements u (tension positive)."""
    nodes = {n.id: n for n in model.nodes}
    a, b = nodes[m.i], nodes[m.j]
    _k, T, _keep, _rel = _element(a, b, m)
    g = np.zeros(12)
    for d in (0, 6):
        g[d] = u[dofs[(m.i if d == 0 else m.j, 0)]]
        g[d + 1] = u[dofs[(m.i if d == 0 else m.j, 1)]]
        g[d + 2] = u[dofs[(m.i if d == 0 else m.j, 2)]]
    loc = T @ g
    return float(loc[6] - loc[0])


def _switch(
    model: Space, dofs: dict[Key, int], u: Matrix, res: SpaceResult, off: frozenset[int]
) -> frozenset[int]:
    """The bars that are off in the next state: a bar carrying the wrong force goes off; an
    off bar whose elongation would give the force it may carry comes back on."""
    nodes = {n.id: n for n in model.nodes}
    new = set(off)
    for m in model.members:
        if not m.only:
            continue
        if m.id in off:
            N = m.E * m.A / _span(nodes[m.i], nodes[m.j]) * _elongation(model, dofs, u, m)
        else:
            N = res.N[m.id]
        wanted = N > 0 if m.only == "tension" else N < 0
        if m.id in off and wanted:
            new.discard(m.id)
        elif m.id not in off and not wanted and N != 0:
            new.add(m.id)
    return frozenset(new)


def solve(model: Space, combo: str | None = None) -> SpaceResult:
    """Solve the model for one combination (named), or for every case together (None).
    Tension-only and compression-only bars are switched on and off until the states settle;
    with `second_order` the P-Δ forces are included."""
    problems = validate(model)
    if problems:
        raise InputError(problems)
    factors = _factors(model, combo)
    dofs = dof_map(model)
    off: frozenset[int] = frozenset()
    seen: set[frozenset[int]] = set()
    for _ in range(MAX_CYCLES):
        u, R, restrained = _solve_state(model, dofs, factors, off)
        res = _result(model, dofs, u, R, restrained, factors, off)
        new = _switch(model, dofs, u, res, off)
        if new == off:
            return res
        seen.add(off)
        if new in seen:
            ids = ", ".join(str(i) for i in sorted(new ^ off))
            raise NotConverged(
                f"The tension-only and compression-only bars switch on and off forever "
                f"(bars {ids}). Re-brace the structure so the set settles."
            )
        off = new
    raise NotConverged(
        f"The tension-only and compression-only bars do not settle in {MAX_CYCLES} passes."
    )


def buckling_factors(model: Space, count: int = 3, combo: str | None = None) -> list[float]:
    """The lowest `count` buckling load factors (λ): the loads times λ buckle the structure.
    K φ = λ(−K_g) φ with K_g from the first-order bar and member forces of the combination.
    Empty when nothing is in compression."""
    first = copy.copy(model)
    first.second_order = False
    res = solve(first, combo)
    off = frozenset(res.slack)
    dofs = dof_map(model)
    K = assemble(model, dofs, off)
    Kg = assemble(model, dofs, off, res.N) - K
    restrained, hinged, free, _names = _free_dofs(model, dofs, K)
    if not free:
        return []
    Kff = K[np.ix_(free, free)]
    if not _stable(Kff, np.diag(Kff)):
        return []
    Li = np.linalg.inv(np.linalg.cholesky(Kff))
    w = np.linalg.eigvalsh(Li @ (-Kg[np.ix_(free, free)]) @ Li.T)  # w = 1/λ
    tol = 1e-10 * max(float(np.abs(w).max(initial=0.0)), 1e-300)
    lam = sorted(1.0 / float(x) for x in w if x > tol)
    return lam[:count]


def _stable(Kff: Matrix, diag: Matrix) -> bool:
    """Cholesky of the diagonally scaled K_ff: a mechanism shows as a failed or tiny pivot.
    (Cheaper than a condition number, which needs an SVD.)"""
    if np.any(diag <= 0):
        return False
    scaled = Kff / np.sqrt(np.outer(diag, diag))
    try:
        L = np.linalg.cholesky(scaled)
    except np.linalg.LinAlgError:
        return False
    return bool(np.min(np.diag(L)) ** 2 > PIVOT_MIN)


def _unstable(names: dict[int, Key], free: list[int], diag: Matrix) -> str:
    weak = [free[k] for k in np.where(diag <= 0)[0]] or free[:1]
    listed = ", ".join(f"node {names[k][0]} {DOF_NAMES[names[k][1]]}" for k in weak[:4])
    return (
        "The 3D model is a mechanism: it can move without stretching a member ("
        f"{listed}). Add supports or members."
    )


def _result(
    model: Space,
    dofs: dict[Key, int],
    u: Matrix,
    R: Matrix,
    restrained: dict[int, int],
    factors: dict[str, float],
    off: frozenset[int] = frozenset(),
) -> SpaceResult:
    nodes = {n.id: n for n in model.nodes}
    disp: dict[int, list[float]] = {n.id: [0.0] * 6 for n in model.nodes}
    for (nid, d), idx in dofs.items():
        disp[nid][d] = float(u[idx])
    reac: dict[int, list[float]] = {n.id: [0.0] * 6 for n in model.nodes}
    for (nid, d), idx in dofs.items():
        if idx in restrained:
            reac[nid][d] = float(R[idx])
    N: dict[int, float] = {}
    stress: dict[int, float] = {}
    ends: dict[int, tuple[list[float], list[float]]] = {}
    for m in model.members:
        a, b = nodes[m.i], nodes[m.j]
        k, T, keep, rel = _element(a, b, m)
        g = np.zeros(12)
        for d in range(12):
            key = (m.i if d < 6 else m.j, d % 6)
            if key in dofs:
                g[d] = u[dofs[key]]
        loc = T @ g
        fe = _fixed_end(model, a, b, m, factors)
        if rel:  # released end rotations follow from the kept DOFs (zero end moment)
            loc[rel] = np.linalg.solve(
                k[np.ix_(rel, rel)], fe[rel] - k[np.ix_(rel, keep)] @ loc[keep]
            )
        f = k @ loc - fe
        L = _span(a, b)
        N[m.id] = 0.0 if m.id in off else m.E * m.A / L * float(loc[6] - loc[0])
        stress[m.id] = N[m.id] / m.A
        if m.frame:
            ends[m.id] = (list(map(float, f[:6])), list(map(float, f[6:])))
    return SpaceResult(disp, reac, N, stress, ends, sorted(off))


# ---- text input: one node or member per line; key=value options; "#" starts a comment ----
# node <id> <x> <y> <z> [fix=free|pin|fixed|xx-x--] [load=Fx,Fy,Fz,Mx,My,Mz]
# member <id> <i> <j> <E> <A> [frame] [G=.. J=.. Iy=.. Iz=..] [roll=deg]
#   [relI=r-- relJ=--r] [gamma=..]
# mload member=<id> uniform|point q=qx,qy,qz | P=Px,Py,Pz [at=dist] [axes=local|global] [case=C]
# nload node=<id> load=Fx,Fy,Fz,Mx,My,Mz [case=C]
# selfweight [dir=x,y,z] [case=C]          (weight = gamma·A per length, default dir 0,0,-1)
# combo <name> <case>=<factor> ...         (e.g. combo ULS D=1.35 L=1.5)
# design allowable=<stress> [code=en]     (en = EN 1993-1-1 axial check; default allowable)
# Loads without case= belong to case L (node load= lines are L too).
FIX_TEXT: dict[str, Fix] = {"free": (False,) * 6, "pin": PRESETS["pin"], "fixed": PRESETS["fixed"]}


def _fix_from_text(text: str, line: int) -> Fix:
    if text in FIX_TEXT:
        return FIX_TEXT[text]
    if len(text) == 6 and set(text) <= {"x", "-"}:
        c = [ch == "x" for ch in text]
        return (c[0], c[1], c[2], c[3], c[4], c[5])
    raise InputError(
        [f"Line {line}: fix must be free, pin, fixed or six of x and - (got {text!r})."]
    )


def _rel_from_text(text: str, line: int) -> Flags:
    if len(text) != 3 or not set(text) <= {"r", "-"}:
        raise InputError([f"Line {line}: a release is three of r and - (got {text!r})."])
    return (text[0] == "r", text[1] == "r", text[2] == "r")


def _numbers(tokens: list[str], line: int, count: int) -> list[float]:
    try:
        vals = [float(t) for t in tokens]
    except ValueError as exc:
        raise InputError([f"Line {line}: a number is not valid ({exc})."]) from exc
    if len(vals) != count:
        raise InputError([f"Line {line}: {count} numbers expected, got {len(vals)}."])
    return vals


def parse(text: str) -> Space:
    """Read the text input (format above). Raises InputError that names the line."""
    model = Space()
    for line_no, raw in enumerate(text.splitlines(), start=1):
        words = raw.split("#", 1)[0].split()
        if not words:
            continue
        kind = words[0].lower()
        plain = [w for w in words[1:] if "=" not in w]
        opts: dict[str, str] = dict(w.split("=", 1) for w in words[1:] if "=" in w)
        if kind == "mload":
            model.loads.append(_member_load_from_text(plain, opts, line_no))
            opts = {}
        elif kind == "nload":
            node = _int_opt(opts.pop("node", None), line_no, "node")
            v = _numbers(opts.pop("load", "").split(","), line_no, 6)
            case = opts.pop("case", BASE_CASE)
            model.loads.append(SLoad("node", case, node, tuple(v)))
        elif kind == "selfweight":
            d = _numbers(opts.pop("dir", "0,0,-1").split(","), line_no, 3)
            model.loads.append(SLoad("selfweight", opts.pop("case", BASE_CASE), 0, tuple(d)))
        elif kind == "combo":
            if len(plain) != 1:
                raise InputError([f"Line {line_no}: write: combo name CASE=factor ..."])
            factors: dict[str, float] = {}
            for w in words[2:]:
                if "=" not in w:
                    raise InputError(
                        [f"Line {line_no}: a combination term is CASE=factor (got {w!r})."]
                    )
                case, value = w.split("=", 1)
                factors[case] = _numbers([value], line_no, 1)[0]
            opts = {}
            model.combos[plain[0]] = factors
        elif kind == "design":
            model.allowable = _numbers([opts.pop("allowable", "0")], line_no, 1)[0]
            code = opts.pop("code", "")
            if code not in ("", "en"):
                raise InputError([f"Line {line_no}: code is en or left out."])
            model.code = "EN 1993-1-1" if code == "en" else ""
        elif kind == "pdelta":
            if plain:
                raise InputError([f"Line {line_no}: write: pdelta (no other words)."])
            model.second_order = True
        elif kind == "grid":
            if len(plain) != 3 or plain[1].lower() not in ("x", "y"):
                raise InputError([f"Line {line_no}: write: grid name x|y at"])
            at = _numbers([plain[2]], line_no, 1)[0]
            model.grids.append(Grid(plain[0], plain[1].lower(), at))
        elif kind == "storey":
            if len(plain) != 2:
                raise InputError([f"Line {line_no}: write: storey name z"])
            model.storeys.append(Storey(plain[0], _numbers([plain[1]], line_no, 1)[0]))
        elif kind == "node":
            if len(plain) != 4:
                raise InputError([f"Line {line_no}: write: node id x y z"])
            nid, x, y, z = _numbers(plain, line_no, 4)
            fix = _fix_from_text(opts.pop("fix", "free"), line_no)
            load = (0.0,) * 6
            if "load" in opts:
                v = _numbers(opts.pop("load").split(","), line_no, 6)
                load = (v[0], v[1], v[2], v[3], v[4], v[5])
            model.nodes.append(SNode(int(nid), x, y, z, fix, load))
        elif kind == "member":
            frame = "frame" in plain
            plain = [w for w in plain if w != "frame"]
            if len(plain) != 5:
                raise InputError([f"Line {line_no}: write: member id i j E A [frame]"])
            mid, i, j, E, A = _numbers(plain, line_no, 5)
            m = SMember(int(mid), int(i), int(j), E, A, frame=frame)
            if "section" in opts:
                m.section = opts.pop("section").replace("_", " ")
            for key in ("G", "J", "Iy", "Iz", "roll", "gamma"):
                if key in opts:
                    setattr(m, key, _numbers([opts.pop(key)], line_no, 1)[0])
            m.only = opts.pop("only", "")
            if "relI" in opts:
                m.rel_i = _rel_from_text(opts.pop("relI"), line_no)
            if "relJ" in opts:
                m.rel_j = _rel_from_text(opts.pop("relJ"), line_no)
            model.members.append(m)
        else:
            raise InputError(
                [f"Line {line_no}: unknown line {kind!r} (use node, member, grid or storey)."]
            )
        if opts:
            raise InputError([f"Line {line_no}: unknown option {', '.join(opts)}."])
    for kind_name, names in (
        ("grid", [g.name for g in model.grids]),
        ("storey", [s.name for s in model.storeys]),
    ):
        dup = next((n for n in names if names.count(n) > 1), None)
        if dup is not None:
            raise InputError([f"The {kind_name} name {dup!r} is used more than once."])
    return model


def _int_opt(text: str | None, line: int, name: str) -> int:
    if text is None:
        raise InputError([f"Line {line}: {name}=<id> is needed."])
    return int(_numbers([text], line, 1)[0])


def _member_load_from_text(plain: list[str], opts: dict[str, str], line: int) -> SLoad:
    if len(plain) != 1 or plain[0] not in ("uniform", "point"):
        raise InputError([f"Line {line}: a member load is uniform or point."])
    kind = plain[0]
    target = _int_opt(opts.pop("member", None), line, "member")
    axes_name = opts.pop("axes", "global")
    if axes_name not in ("local", "global"):
        raise InputError([f"Line {line}: axes is local or global."])
    key = "q" if kind == "uniform" else "P"
    if key not in opts:
        raise InputError([f"Line {line}: a {kind} member load needs {key}=x,y,z."])
    vec = tuple(_numbers(opts.pop(key).split(","), line, 3))
    at = _numbers([opts.pop("at")], line, 1)[0] if "at" in opts else 0.0
    if kind == "uniform" and "at" in opts:
        raise InputError([f"Line {line}: at= is for point loads."])
    return SLoad(kind, opts.pop("case", BASE_CASE), target, vec, at, axes_name)


def to_text(model: Space) -> str:
    """The text input for a model (parse(to_text(m)) gives the same model)."""

    def num(x: float) -> str:
        return f"{x:.12g}"

    lines: list[str] = []
    for n in model.nodes:
        text = f"node {n.id} {num(n.x)} {num(n.y)} {num(n.z)}"
        if any(n.fix):
            text += " fix=" + "".join("x" if f else "-" for f in n.fix)
        if any(n.F):
            text += " load=" + ",".join(num(v) for v in n.F)
        lines.append(text)
    for m in model.members:
        text = f"member {m.id} {m.i} {m.j} {num(m.E)} {num(m.A)}"
        if m.frame:
            text += f" frame G={num(m.G)} J={num(m.J)} Iy={num(m.Iy)} Iz={num(m.Iz)}" + "".join(
                f" {k}={''.join('r' if f else '-' for f in flags)}"
                for k, flags in (("relI", m.rel_i), ("relJ", m.rel_j))
                if any(flags)
            )
        elif m.Iy or m.Iz:  # a truss bar keeps its second moments: the buckling check reads them
            text += f" Iy={num(m.Iy)} Iz={num(m.Iz)}"
        if m.roll:
            text += f" roll={num(m.roll)}"
        if m.gamma:
            text += f" gamma={num(m.gamma)}"
        if m.section:
            text += " section=" + m.section.replace(" ", "_")
        if m.only:
            text += f" only={m.only}"
        lines.append(text)
    for ld in model.loads:
        lines.append(_load_text(ld, num))
    for name, factors in model.combos.items():
        lines.append(f"combo {name} " + " ".join(f"{c}={num(f)}" for c, f in factors.items()))
    if model.allowable:
        code = " code=en" if model.code == "EN 1993-1-1" else ""
        lines.append(f"design allowable={num(model.allowable)}{code}")
    if model.second_order:
        lines.append("pdelta")
    for g in model.grids:
        lines.append(f"grid {g.name} {g.axis} {num(g.at)}")
    for s in model.storeys:
        lines.append(f"storey {s.name} {num(s.z)}")
    return "\n".join(lines) + "\n"


def _load_text(ld: SLoad, num: Callable[[float], str]) -> str:
    case = "" if ld.case == BASE_CASE else f" case={ld.case}"
    vec = ",".join(num(v) for v in ld.vec)
    if ld.kind == "node":
        return f"nload node={ld.target} load={vec}{case}"
    if ld.kind == "selfweight":
        return f"selfweight dir={vec}{case}"
    key = "q" if ld.kind == "uniform" else "P"
    at = f" at={num(ld.at)}" if ld.kind == "point" else ""
    axes_text = "" if ld.axes == "global" else " axes=local"
    return f"mload member={ld.target} {ld.kind} {key}={vec}{at}{axes_text}{case}"

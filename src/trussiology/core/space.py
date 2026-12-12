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

import math
from dataclasses import dataclass, field

import numpy as np
import numpy.typing as npt

from .frame import condense
from .results import InputError, SolveError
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


@dataclass
class Space:
    name: str = "My 3D model"
    units: UnitSystem = DEFAULT_UNITS
    nodes: list[SNode] = field(default_factory=list)
    members: list[SMember] = field(default_factory=list)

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
    return problems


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
    return np.array([x, math.cos(t) * y0 + math.sin(t) * z0,
                     -math.sin(t) * y0 + math.cos(t) * z0])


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


def assemble(model: Space, dofs: dict[Key, int]) -> Matrix:
    nodes = {n.id: n for n in model.nodes}
    K = np.zeros((len(dofs), len(dofs)))
    for m in model.members:
        a, b = nodes[m.i], nodes[m.j]
        k, T, keep, rel = _element(a, b, m)
        kc, _ = condense(k, np.zeros(12), rel)
        kg = (T.T @ kc @ T)[np.ix_(keep, keep)]
        idx = [dofs[(m.i if d < 6 else m.j, d % 6)] for d in keep]
        K[np.ix_(idx, idx)] += kg
    return K


def _loads(model: Space, dofs: dict[Key, int]) -> Matrix:
    F = np.zeros(len(dofs))
    for n in model.nodes:
        for d in range(6):
            if n.F[d] == 0.0:
                continue
            if (n.id, d) not in dofs:
                raise InputError([f"Node {n.id}: a moment needs a rotational DOF, which "
                                  "needs a frame element with a rigid end there."])
            F[dofs[(n.id, d)]] += n.F[d]
    return F


def solve(model: Space) -> SpaceResult:
    problems = validate(model)
    if problems:
        raise InputError(problems)
    dofs = dof_map(model)
    names = {idx: key for key, idx in dofs.items()}
    K = assemble(model, dofs)
    F = _loads(model, dofs)
    restrained = {dofs[(n.id, d)]: d for n in model.nodes for d in range(6)
                  if n.fix[d] and (n.id, d) in dofs}
    # a rotation that every member releases has no stiffness at all (a hinge): it is not a
    # DOF. Translations stay, so a free node with no members is still a mechanism.
    scale = max(float(np.abs(K).max(initial=0.0)), 1.0)  # initial: an empty model has no K
    hinged = {k for k, key in names.items()
              if key[1] >= 3 and not np.any(np.abs(K[k]) > 1e-12 * scale)}
    if any(F[k] != 0.0 for k in hinged):
        raise InputError(["A load or moment sits on a hinge (a rotation that every member "
                          "releases there)."])
    free = [k for k in range(len(dofs)) if k not in restrained and k not in hinged]
    u = np.zeros(len(dofs))
    if free:
        Kff = K[np.ix_(free, free)]
        diag = np.diag(Kff)
        if not _stable(Kff, diag):
            raise SpaceUnstable(_unstable(names, free, diag))
        u[free] = np.linalg.solve(Kff, F[free])
    R = K @ u - F
    return _result(model, dofs, u, R, restrained)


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
    return ("The 3D model is a mechanism: it can move without stretching a member ("
            f"{listed}). Add supports or members.")


def _result(model: Space, dofs: dict[Key, int], u: Matrix, R: Matrix,
            restrained: dict[int, int]) -> SpaceResult:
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
        if rel:  # released end rotations follow from the kept DOFs (zero end moment)
            loc[rel] = -np.linalg.solve(k[np.ix_(rel, rel)], k[np.ix_(rel, keep)] @ loc[keep])
        f = k @ loc
        L = _span(a, b)
        N[m.id] = m.E * m.A / L * float(loc[6] - loc[0])
        stress[m.id] = N[m.id] / m.A
        if m.frame:
            ends[m.id] = (list(map(float, f[:6])), list(map(float, f[6:])))
    return SpaceResult(disp, reac, N, stress, ends)



# ---- text input: one node or member per line; key=value options; "#" starts a comment ----
# node <id> <x> <y> <z> [fix=free|pin|fixed|xx-x--] [load=Fx,Fy,Fz,Mx,My,Mz]
# member <id> <i> <j> <E> <A> [frame] [G=.. J=.. Iy=.. Iz=..] [roll=deg] [relI=r-- relJ=--r]
FIX_TEXT: dict[str, Fix] = {"free": (False,) * 6, "pin": PRESETS["pin"],
                            "fixed": PRESETS["fixed"]}


def _fix_from_text(text: str, line: int) -> Fix:
    if text in FIX_TEXT:
        return FIX_TEXT[text]
    if len(text) == 6 and set(text) <= {"x", "-"}:
        c = [ch == "x" for ch in text]
        return (c[0], c[1], c[2], c[3], c[4], c[5])
    raise InputError([f"Line {line}: fix must be free, pin, fixed or six of x and - "
                      f"(got {text!r})."])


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
        if kind == "node":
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
            for key in ("G", "J", "Iy", "Iz", "roll"):
                if key in opts:
                    setattr(m, key, _numbers([opts.pop(key)], line_no, 1)[0])
            if "relI" in opts:
                m.rel_i = _rel_from_text(opts.pop("relI"), line_no)
            if "relJ" in opts:
                m.rel_j = _rel_from_text(opts.pop("relJ"), line_no)
            model.members.append(m)
        else:
            raise InputError([f"Line {line_no}: unknown line {kind!r} (use node or member)."])
        if opts:
            raise InputError([f"Line {line_no}: unknown option {', '.join(opts)}."])
    return model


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
            text += (f" frame G={num(m.G)} J={num(m.J)} Iy={num(m.Iy)} Iz={num(m.Iz)}"
                     + "".join(f" {k}={''.join('r' if f else '-' for f in flags)}"
                               for k, flags in (("relI", m.rel_i), ("relJ", m.rel_j))
                               if any(flags)))
        if m.roll:
            text += f" roll={num(m.roll)}"
        lines.append(text)
    return "\n".join(lines) + "\n"

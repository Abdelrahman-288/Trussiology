"""The sheet questions the ordinary solve does not answer: "is [K] invertible?" and the
inverse problem "these displacements were found: what loads caused them?"."""

from __future__ import annotations

import copy
import math
import re
from typing import Any

import numpy as np

from . import frame
from .formatting import num
from .model import Member, Node, Support, Truss
from .results import SolveError
from .solver import _partition, _springs, assemble, find_mechanism, matrix_text


def determinant(truss: Truss) -> tuple[float, float, str]:
    """(det K before supports, det K_ff after supports, the guide's explanation)."""
    K = assemble(truss) + np.diag(_springs(truss))
    free, _ = _partition(truss)
    Kff = K[np.ix_(free, free)]
    det_all = float(np.linalg.det(K))
    det_ff = float(np.linalg.det(Kff)) if free else 1.0
    singular = not free or bool(find_mechanism(truss)[0])  # rank test: det's size is unit-bound
    names = [f"{'uvθ'[d]}{nid}" for nid, d in frame.layout(truss)]
    text = (
        "Before the supports are applied, K always has det = 0: the whole structure can "
        f"slide and turn as a rigid body.\ndet K = {num(det_all)}\n\n"
        "After deleting the rows and columns of the restrained DOFs:\n"
        + matrix_text(Kff, [names[k] for k in free], [names[k] for k in free])
        + f"\n\ndet K_ff = {num(det_ff)}\n"
        + ("det = 0, so K_ff has NO inverse: the truss is a mechanism (or has too few "
           "supports) and K·u = F cannot be solved." if singular else
           "det ≠ 0, so K_ff has an inverse: the truss is stable and K·u = F has one "
           "solution."))
    return det_all, det_ff, text


def loads_from_displacements(truss: Truss, given: dict[int, tuple[float, float]]
                             ) -> tuple[Truss, str]:
    """A copy of the truss loaded by the joint forces F = K·U that the given displacements
    need (supports keep u = v = 0), and the guide's explanation. Solving the copy then gives
    the element forces, stresses and reactions in the usual steps."""
    if any(m.frame for m in truss.members) or any(n.support == Support.INCLINED
                                                  for n in truss.nodes):
        raise SolveError("Given displacements: pin-jointed bars and x/y supports only.")
    if any(m.dT for m in truss.members) or truss.member_loads:
        # shortcut: thermal and member loads would add their equivalent loads to F = K·U;
        # add them when a sheet asks for an inverse problem with them
        raise SolveError("Given displacements: remove the temperature and member loads first.")
    layout = frame.layout(truss)
    U = np.array([given.get(nid, (0.0, 0.0))[d] for nid, d in layout])
    K = assemble(truss) + np.diag(_springs(truss))
    F = K @ U
    out = copy.deepcopy(truss)
    lines = ["F = K·U, with U the given displacements (zero at the supports):"]
    for (nid, d), f in zip(layout, F, strict=True):
        node = out.node(nid)
        if node.support.restrained[d]:
            continue  # a support takes this one: it is a reaction, found in the solve
        f = 0.0 if abs(f) < 1e-9 * (abs(F).max() or 1.0) else float(f)
        if d == 0:
            node.Fx = f
        else:
            node.Fy = f
        lines.append(f"  F{'xy'[d]} at node {nid} = {num(f)}")
    lines.append("These loads are now applied, and the usual solve finds the element forces, "
                 "stresses and reactions.")
    return out, "\n".join(lines)


def truss_from_draft(data: dict[str, Any]) -> Truss:
    """A truss from an AI draft (ai_draft.SCHEMA). Checked like any input: ids must exist and
    the values be numbers; nothing is added or repaired."""
    from .units import unit_system

    t = Truss(name="Sheet problem (AI draft)", units=unit_system(str(data["units"])))
    for n in data["nodes"]:
        t.nodes.append(Node(int(n["id"]), float(n["x"]), float(n["y"]), Support(n["support"]),
                            Fx=float(n["Fx"]), Fy=float(n["Fy"])))
    ids = {n.id for n in t.nodes}
    for k, m in enumerate(data["members"], 1):
        if m["i"] not in ids or m["j"] not in ids or m["i"] == m["j"]:
            raise SolveError(f"The draft's member {k} joins nodes that are not there.")
        t.members.append(Member(k, int(m["i"]), int(m["j"]), float(m["E"]), float(m["A"])))
    return t


RULES = {
    "transformation": "Transformation: a bar at angle θ has c = cos θ = Δx/L and s = sin θ = Δy/L;"
                      " T turns its local axial displacement into global (u, v) at each end.",
    "element stiffness": "Element stiffness: k = (EA/L)·[c² cs −c² −cs; cs s² −cs −s²; …], the "
                         "local EA/L spring turned to global axes with c and s.",
    "assembly": "Assembly: each element's 4 × 4 k is added into the global K at the rows and "
                "columns of its two nodes' DOFs (u, v).",
    "determinant": "Invertibility: K_ff (after the supports) has an inverse exactly when det ≠ 0;"
                   " det = 0 means a mechanism.",
    "given displacements": "Inverse problem: with the displacements known, the loads are F = K·U "
                           "and the reactions come from the restrained rows.",
    "displacements": "Displacements: delete the restrained rows and columns, then solve "
                     "K_ff·u_f = F_f.",
    "stresses": "Stress: σ = (E/L)·[−c −s c s]·{u_i v_i u_j v_j}; positive = tension.",
    "forces": "Element force: P = σ·A = (EA/L)·(c·(u_j − u_i) + s·(v_j − v_i)).",
    "reactions": "Reactions: R = K_rf·u_f − F_r, from the rows of the restrained DOFs.",
    "equilibrium": "Equilibrium check: the reactions and loads must sum to zero in x and y, and "
                   "the forces at each joint must balance.",
    "temperature": "Temperature: a bar heated by ΔT wants to grow by α·ΔT·L; held back, it adds "
                   "the equivalent loads ±EAαΔT along its axis at both ends.",
}

_TIMES_TEN = re.compile(r"[x×*]\s*10\s*\^?\s*\(?[-−⁻]?\s*[\d⁰¹²³⁴⁵⁶⁷⁸⁹]+\)?")
_NUMBER = re.compile(r"(?<![A-Za-z\d.])[-−]?\d+(?:\.\d+)?")


def answer_numbers(answer: str) -> list[float]:
    """The numbers of a printed answer, without its '× 10⁻³' factors and unit exponents."""
    text = _TIMES_TEN.sub(" ", answer)
    return [float(m.group().replace("−", "-")) for m in _NUMBER.finditer(text)]


def compare(answer: str, values: list[float], tol: float = 0.02) -> tuple[int, int]:
    """(how many of the sheet's numbers the app found, how many there are). A number matches
    an app value within tol, after a power of ten (the sheet prints 1.14 for 1.14 × 10⁻³)."""
    nums = answer_numbers(answer)
    big = max((abs(v) for v in values), default=0.0) or 1.0
    found = 0
    for s in nums:
        if s == 0:
            found += any(abs(v) <= 1e-6 * big for v in values)
            continue
        found += any(v != 0 and abs(v / 10 ** round(math.log10(abs(v / s))) - s) <= tol * abs(s)
                     for v in values)
    return found, len(nums)

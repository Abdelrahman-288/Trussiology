"""Internal forces along 3D members: N, Vy, Vz, T, My and Mz at stations from node i to j.

Sign convention (the same as the 2D solver's N, V, M, README decision 101): N > 0 tension;
Mz > 0 sagging in the local x-y plane (tension on the local −y side); My > 0 is the same
for the local x-z plane. T is the torsion of the section. Each value is the internal action
on the section, found from the end actions of the member and the loads between node i and
the station (statics on the piece from node i to the station, with the sign flipped).
"""

from __future__ import annotations

import numpy as np
import numpy.typing as npt

from .space import SMember, SNode, Space, SpaceResult, _factors, _span, axes, self_weight

Matrix = npt.NDArray[np.float64]
QUANTITIES = ("N", "Vy", "Vz", "T", "My", "Mz")


def _local_loads(model: Space, a: SNode, b: SNode, m: SMember,
                 factors: dict[str, float]) -> tuple[list[Matrix], list[tuple[float, Matrix]]]:
    """Uniform loads (local q, per length) and point loads (distance, local P) on member m."""
    R = axes(a, b, m.roll)
    uniform: list[Matrix] = []
    points: list[tuple[float, Matrix]] = []

    for ld in model.loads:
        f = factors.get(ld.case, 0.0)
        if f == 0.0 or ld.target != m.id or ld.kind not in ("uniform", "point"):
            continue
        vec = np.array(ld.vec, dtype=float) * f
        vec = vec if ld.axes == "local" else R @ vec
        if ld.kind == "uniform":
            uniform.append(vec)
        else:
            points.append((ld.at, vec))
    w = self_weight(model, m, factors)
    if any(w):
        uniform.append(R @ np.array(w))
    return uniform, points


def member_profile(model: Space, res: SpaceResult, member_id: int,
                   combo: str | None = None, stations: int = 21) -> dict[str, list[float]]:
    """The six internal actions at `stations` points from node i (x = 0) to node j (x = L).
    Truss bars have N only (their other entries are zero)."""
    factors = _factors(model, combo)
    m = model.member(member_id)
    nodes = {n.id: n for n in model.nodes}
    a, b = nodes[m.i], nodes[m.j]
    L = _span(a, b)
    out: dict[str, list[float]] = {q: [] for q in QUANTITIES}
    if not m.frame:
        out["N"] = [res.N[member_id]] * stations
        for q in QUANTITIES[1:]:
            out[q] = [0.0] * stations
        return out
    f_i, _f_j = res.ends[member_id]
    uniform, points = _local_loads(model, a, b, m, factors)
    qy = sum((q[1] for q in uniform), 0.0)
    qz = sum((q[2] for q in uniform), 0.0)
    for k in range(stations):
        x = L * k / (stations - 1)
        Fx, Fy, Fz = f_i[0], f_i[1] + qy * x, f_i[2] + qz * x
        Mz_left = f_i[5] - f_i[1] * x - qy * x * x / 2
        My_left = f_i[4] + f_i[2] * x + qz * x * x / 2
        T_left = f_i[3]
        for at, P in points:
            if at <= x:
                Fy += P[1]
                Fz += P[2]
                Mz_left += P[1] * (at - x)
                My_left -= P[2] * (at - x)
        out["N"].append(-Fx)
        out["Vy"].append(Fy)
        out["Vz"].append(Fz)
        out["T"].append(-T_left)
        out["My"].append(-My_left)
        out["Mz"].append(-Mz_left)
    return out

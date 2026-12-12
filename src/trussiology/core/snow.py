"""Snow on a duo- or mono-pitch roof, EN 1991-1-3 (uniform arrangement only).

s = μ1 · Ce · Ct · sk, with Ce = Ct = 1 (normal exposure, no heating) and sk the characteristic
ground snow load. μ1 (table 5.2) is 0.8 up to 30°, falls linearly to 0 at 60°, and is 0 above.
s acts on the horizontal projection of the roof, so each top-chord node carries s times the
horizontal length of roof it is responsible for (half the span to each neighbour). Not done:
the asymmetric arrangement, drifting, and the exposure and thermal coefficients.
"""

from __future__ import annotations

from .model import Truss


def mu1(slope_deg: float) -> float:
    """Shape coefficient for a roof slope (degrees from the horizontal)."""
    if slope_deg <= 30:
        return 0.8
    if slope_deg >= 60:
        return 0.0
    return 0.8 * (60 - slope_deg) / 30


def snow_loads(truss: Truss, roof_nodes: list[int], sk: float, slope_deg: float
               ) -> dict[int, tuple[float, float]]:
    """Downward node loads for the top chord nodes (sorted by x). sk is in the truss's
    force/length² units. A node's share is half the horizontal distance to each neighbour;
    the end nodes take half to their one neighbour."""
    if len(roof_nodes) < 2:
        raise ValueError("A snow load needs at least two roof nodes.")
    xs = [(truss.node(nid).x, nid) for nid in roof_nodes]
    xs.sort()
    q = mu1(slope_deg) * sk
    out: dict[int, tuple[float, float]] = {}
    for k, (x, nid) in enumerate(xs):
        left = x - xs[k - 1][0] if k > 0 else 0.0
        right = xs[k + 1][0] - x if k < len(xs) - 1 else 0.0
        out[nid] = (0.0, -q * (left + right) / 2)
    return out


def add_snow_case(truss: Truss, roof_nodes: list[int], sk: float, slope_deg: float,
                  case: str = "S") -> None:
    """Write the snow loads into load case `case` (replacing that case's node loads)."""
    loads = snow_loads(truss, roof_nodes, sk, slope_deg)
    if case == truss.case:
        for n in truss.nodes:
            n.Fx, n.Fy = loads.get(n.id, (0.0, 0.0))
    else:
        truss.cases[case] = {nid: v for nid, v in loads.items() if v != (0.0, 0.0)}

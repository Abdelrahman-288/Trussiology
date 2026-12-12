"""Time the 3D solver on a space-truss grid (README: Decisions, timings). Usage:
python scripts/time_space.py 300 3000

Each size: a grid of nodes (nx × ny × nz, pinned along the bottom, loaded at the top), every
node joined to all neighbours in the cell (edges, face and body diagonals). The solve is
dense: DOFs = 3 × nodes for a truss, so memory grows with the square of the node count
(about 650 MB of K for 3000 nodes; a frame with 6 DOFs per node is four times that)."""

from __future__ import annotations

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trussiology.core import space as sp  # noqa: E402


def grid(nodes: int) -> sp.Space:
    nz = 12 if nodes <= 300 else 30
    side = max(2, round((nodes / nz) ** 0.5))
    nx = ny = side
    nz = max(2, nodes // (nx * ny))
    idx = {}
    model = sp.Space()
    for k in range(nz):
        for j in range(ny):
            for i in range(nx):
                nid = len(idx) + 1
                idx[(i, j, k)] = nid
                model.nodes.append(sp.SNode(
                    nid, 100.0 * i, 100.0 * j, 100.0 * k,
                    fix=sp.PRESETS["pin"] if k == 0 else (False,) * 6,
                    F=(0.0, 0.0, -100.0, 0.0, 0.0, 0.0) if k == nz - 1 else (0.0,) * 6))
    pairs = []
    for (i, j, k), a in idx.items():
        for di in (0, 1):
            for dj in (-1, 0, 1):
                for dk in (-1, 0, 1):
                    if (di, dj, dk) == (0, 0, 0) or (di == 0 and (dj, dk) < (0, 0)):
                        continue
                    b = idx.get((i + di, j + dj, k + dk))
                    if b is not None:
                        pairs.append((a, b))
    model.members = [sp.SMember(m + 1, a, b, 2.0e7, 20.0) for m, (a, b) in enumerate(pairs)]
    return model


if __name__ == "__main__":
    for size in (int(a) for a in sys.argv[1:] if a.isdigit()) or [300]:
        t = grid(size)
        t0 = time.perf_counter()
        r = sp.solve(t)
        dt = time.perf_counter() - t0
        top = max(n.z for n in t.nodes)
        peak = max(abs(v) for n in t.nodes for v in r.u[n.id][:3])
        print(f"{len(t.nodes)} nodes, {len(t.members)} bars, {3 * len(t.nodes)} DOFs: "
              f"{dt:.2f} s (top at z={top:.0f}, largest |u| {peak:.4g})", flush=True)

"""Time the analysis of large models (README: Decisions, timings). Usage:
python scripts/time_models.py 300 3000
python scripts/time_models.py --large 300 3000 33000 50000

Each size: the static solve as a truss and as a rigid frame grid, with --dynamics also
the modal analysis (all modes, dense) and the EN 1998-1 response spectrum (10 modes, CQC),
and with --stability (only sensible for small models: the work is dense) the buckling
modes and a P-Δ solve of the frame grid. A size is a number of nodes: 50000 nodes is a
truss of 100,000 DOF, 33000 nodes a rigid frame grid of about 100,000 DOF.
--large times the sparse solver (core.sparse) instead of the dense one, and prints the DOF
count; it does the linear static solve only."""

from __future__ import annotations

import math
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from trussiology.core import frame, sparse  # noqa: E402
from trussiology.core.dynamics import modal  # noqa: E402
from trussiology.core.model import Member, Node, Support, Truss  # noqa: E402
from trussiology.core.solver import solve  # noqa: E402
from trussiology.core.spectrum import Spectrum, analyse  # noqa: E402
from trussiology.core.stability import buckling_modes  # noqa: E402


def model(nodes: int, frames: bool) -> Truss:
    """A braced grid about three times as wide as it is tall, pinned along the bottom and
    loaded along the top. With frames, the horizontals and verticals are rigid frame
    elements and the diagonals stay truss bars."""
    ny = max(2, round(math.sqrt(nodes / 3)))
    nx = max(2, round(nodes / ny))
    t = Truss()
    t.nodes = [Node(j * nx + i + 1, 100.0 * i, 100.0 * j,
                    Support.NORMAL if j == 0 else Support.FREE,
                    Fx=10.0 if j == ny - 1 else 0.0, Fy=-100.0 if j == ny - 1 else 0.0)
               for j in range(ny) for i in range(nx)]
    pairs = [(j * nx + i + 1, j * nx + i + 2) for j in range(ny) for i in range(nx - 1)]
    pairs += [(j * nx + i + 1, (j + 1) * nx + i + 1) for j in range(ny - 1) for i in range(nx)]
    straight = len(pairs)
    pairs += [(j * nx + i + 1, (j + 1) * nx + i + 2) for j in range(ny - 1)
              for i in range(nx - 1)]
    t.members = [Member(k + 1, a, b, 2.0e7, 20.0, 150.0, frame=frames and k < straight)
                 for k, (a, b) in enumerate(pairs)]
    t.unit_weight = 1.0e-4  # self-weight gives the mass for the modal analysis
    return t


if __name__ == "__main__":
    args = sys.argv[1:]
    stability = "--stability" in args
    dynamics = "--dynamics" in args
    large = "--large" in args
    for size in (int(a) for a in args if a.isdigit()) or [300]:
        for frames in (False, True):
            t = model(size, frames)
            label = f"{len(t.nodes)} nodes, {len(t.members)} elements, " + (
                "rigid frame grid" if frames else "truss")
            t0 = time.perf_counter()
            if large:
                r = sparse.solve_large(t)
                dt = time.perf_counter() - t0
                dofs = len(frame.layout(t))
                print(f"{len(t.nodes)} nodes, {dofs} DOF, {len(t.members)} elements, "
                      f"{'rigid frame grid' if frames else 'truss'} (sparse): {dt:.2f} s, "
                      f"residual {r.residual:.1e}", flush=True)
                continue
            solve(t)
            print(f"{label}: static solve {time.perf_counter() - t0:.2f} s", flush=True)
            if dynamics:
                t0 = time.perf_counter()
                md = modal(t)
                print(f"{label}: modal analysis, {len(md.modes)} modes "
                      f"{time.perf_counter() - t0:.2f} s", flush=True)
                t0 = time.perf_counter()
                analyse(t, Spectrum(0.25, "C", 1, "II", q=1.5), n_modes=10)
                print(f"{label}: response spectrum, 10 modes {time.perf_counter() - t0:.2f} s",
                      flush=True)
        if stability:
            t = model(size, True)
            t0 = time.perf_counter()
            modes = buckling_modes(t, 1)
            print(f"  buckling modes, rigid frame grid: {time.perf_counter() - t0:.2f} s "
                  f"(first load factor {modes[0].load_factor:.4g})" if modes else "  no buckling",
                  flush=True)
            t.second_order = True
            t0 = time.perf_counter()
            solve(t)
            print(f"  P-delta solve, rigid frame grid: "
                  f"{time.perf_counter() - t0:.2f} s", flush=True)

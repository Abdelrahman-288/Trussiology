"""Compare Trussiology with anaStruct, an independent open-source structural program.

Not part of the app or its tests: run it with a Python that has anaStruct installed,
    python -m venv xcheck && xcheck\\Scripts\\pip install anastruct
    xcheck\\Scripts\\python scripts\\cross_check.py docs\\cross-check.md
It writes a Markdown table of the largest differences for each truss.

anaStruct's conventions differ: rollers are named by the way they roll, reactions are the
force on the support (opposite sign) and node displacements use its own signs. Element
forces are compared with their sign (+ tension); displacements and reactions by size.
"""

from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from anastruct import SystemElements  # noqa: E402

from trussiology.core.loads import prepared  # noqa: E402
from trussiology.core.model import Member, Node, Support, Truss  # noqa: E402
from trussiology.core.solver import solve  # noqa: E402
from trussiology.core.templates import make  # noqa: E402
from trussiology.persistence.project_file import load  # noqa: E402


def anastruct_solve(t: Truss) -> tuple[dict[int, float], dict[int, float], dict[int, float]]:
    """Forces per element, |displacement| and |reaction| per node."""
    ss = SystemElements()
    for m in t.members:
        a, b = t.node(m.i), t.node(m.j)
        ss.add_truss_element([[a.x, a.y], [b.x, b.y]], EA=m.E * m.A)
    ids = {n.id: ss.find_node_id([n.x, n.y]) for n in t.nodes}
    for n in t.nodes:
        k = ids[n.id]
        if n.support == Support.NORMAL:
            ss.add_support_hinged(k)
        elif n.support == Support.ROLLER_Y:  # holds y, rolls along x
            ss.add_support_roll(k, direction="x")
        elif n.support == Support.ROLLER_X:
            ss.add_support_roll(k, direction="y")
        elif n.support != Support.FREE:
            raise ValueError(f"support {n.support} not compared")
        if n.kx:
            ss.add_support_spring(k, translation=1, k=n.kx)
        if n.ky:
            ss.add_support_spring(k, translation=2, k=n.ky)
        if n.Fx or n.Fy:
            ss.point_load(k, Fx=n.Fx, Fy=n.Fy)
    ss.solve()
    forces = {m.id: float(ss.get_element_results(k + 1)["Nmax"])
              for k, m in enumerate(t.members)}
    disp, reac = {}, {}
    for n in t.nodes:
        r = ss.get_node_results_system(ids[n.id])
        disp[n.id] = math.hypot(r["ux"], r["uy"])
        reac[n.id] = math.hypot(r["Fx"], r["Fy"])
    return forces, disp, reac


def compare(name: str, t: Truss) -> list[str]:
    ours = solve(copy.deepcopy(t))
    t = prepared(t)  # anaStruct gets the loads actually analysed: combination, self-weight
    if any(m.dT for m in t.members):
        raise ValueError("temperature is not compared")
    forces, disp, reac = anastruct_solve(t)
    pmax = max(abs(p) for p in ours.P.values())
    dmax = max(math.hypot(*u) for u in ours.u.values())
    df = max(abs(ours.P[k] - forces[k]) for k in forces)
    dd = max(abs(math.hypot(*ours.u[k]) - disp[k]) for k in disp)
    supported = [n.id for n in t.nodes if n.support != Support.FREE or n.kx or n.ky]
    dr = max(abs(math.hypot(*ours.R.get(k, (0.0, 0.0))) - reac[k]) for k in supported)
    rmax = max(math.hypot(*ours.R[k]) for k in ours.R)
    ok = df <= 1e-6 * pmax and dd <= 1e-6 * dmax and dr <= 1e-6 * rmax
    u = t.units
    return [f"| {name} | {len(t.nodes)} / {len(t.members)} | {ours.determinacy} | "
            f"{pmax:.4g} {u.force} | {df / pmax:.1e} | {dd / dmax:.1e} | {dr / rmax:.1e} | "
            f"{'agree' if ok else '**DIFFER**'} |"]


def cases() -> list[tuple[str, Truss]]:
    out = []
    for k, combo in ((3, "1.35D + 1.5L"), (4, "1.35D + 1.5W"), (5, "")):
        t = load(ROOT / "examples" / f"example{k}.truss")
        t.combo = combo  # one combination: anaStruct has no envelope
        out.append((f"Example {k}: {t.name}" + (f", {combo}" if combo else ""), t))
    for kind in ("Howe", "Warren"):
        t = Truss(name=kind)
        make(kind, 16, 2.5, 8 if kind == "Howe" else 5, 2.1e7, 12.0, t)
        for n in t.nodes:  # vertical and sideways loads, not symmetric
            if n.support == Support.FREE:
                n.Fy, n.Fx = -1000.0 - 37 * n.id, 150.0 if n.y > 0 else 0.0
        out.append((f"{kind} truss, uneven vertical and sideways loads", t))
    pin = Support.NORMAL
    t = Truss(name="Three-bar", nodes=[Node(1, -3, 4, pin), Node(2, 0, 4, pin),
                                       Node(3, 3, 4, pin), Node(4, 0, 0, Fx=20.0, Fy=-50.0)],
              members=[Member(1, 1, 4, 2e8, 1e-3), Member(2, 2, 4, 2e8, 2e-3),
                       Member(3, 3, 4, 2e8, 1e-3)])
    out.append(("Three-bar indeterminate, inclined load", t))
    return out


if __name__ == "__main__":
    rows = ["| Truss | Nodes / elements | Structure | Largest force | Force difference "
            "| Displacement difference | Reaction difference | Result |",
            "|---|---|---|---|---|---|---|---|"]
    for name, t in cases():
        rows += compare(name, t)
    text = "\n".join(rows) + "\n"
    print(text)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(text, encoding="utf-8")

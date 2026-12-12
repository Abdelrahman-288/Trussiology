"""Write the five feature examples into examples/ (run again after changing the model)."""

from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from trussiology.core.design import auto_size  # noqa: E402
from trussiology.core.materials import material_in  # noqa: E402
from trussiology.core.model import Member, MemberLoad, Node, Support, Truss  # noqa: E402
from trussiology.core.sections import section_in  # noqa: E402
from trussiology.core.solver import solve  # noqa: E402
from trussiology.core.templates import make  # noqa: E402
from trussiology.core.units import unit_system  # noqa: E402
from trussiology.persistence.project_file import save  # noqa: E402

KNM = unit_system("kN·m")


def steel(t: Truss, grade: str = "Steel S275") -> None:
    E, fy, g = material_in(grade, t.units)
    t.material, t.allowable, t.unit_weight = grade, fy, g
    for m in t.members:
        m.E = E


def sized(t: Truss) -> None:
    choice, _ = auto_size(t)
    for mid, name in choice.items():
        t.member(mid).A, t.member(mid).I = section_in(name, t.units)


def bridge() -> Truss:
    """Pratt footbridge: dead and live load on the deck, two combinations, EN 1993 check."""
    t = Truss(name="Pratt footbridge", units=KNM)
    make("Pratt", 18, 3, 6, 2.1e8, 1e-3, t)
    steel(t)
    t.design_code, t.defl_limit, t.project_no = "EN 1993-1-1", 300.0, "EX-1"
    deck = [n for n in t.nodes if n.y == 0 and n.support == Support.FREE]
    for n in deck:
        n.Fy = -9.0  # deck slab and finishes, 3 kN/m over 3 m panels
    t.cases = {"L": {n.id: (0.0, -15.0) for n in deck}}  # 5 kN/m² crowd, 1 m strip
    t.combo = "1.35D + 1.5L; 1.0D + 1.5L"
    sized(t)
    return t


def roof() -> Truss:
    """Fink roof truss: dead load down, wind uplift, the envelope shows the reversals."""
    t = Truss(name="Fink roof with wind", units=KNM)
    make("Fink", 12, 3, 3, 2.1e8, 1e-3, t)
    steel(t, "Steel S235")
    t.project_no = "EX-2"
    top = [n for n in t.nodes if n.y > 0]
    for n in top:
        n.Fy = -4.0
    t.cases = {"W": {n.id: (0.0, 6.0) for n in top}}  # suction lifts the roof
    t.combo = "1.35D; 1.35D + 1.5W; 1.0D + 1.5W"
    sized(t)
    return t


def indeterminate() -> Truss:
    """Braced panel with both diagonals and a spring support: statically indeterminate."""
    t = Truss(name="Braced panel on a spring", units=KNM)
    E, A = 2.1e8, 2e-3
    t.nodes = [Node(1, 0, 0, Support.NORMAL), Node(2, 4, 0, Support.ROLLER_X, ky=2e4),
               Node(3, 4, 3, Fx=50.0, Fy=-30.0), Node(4, 0, 3)]
    t.members = [Member(k, i, j, E, A) for k, (i, j) in enumerate(
        ((1, 2), (2, 3), (3, 4), (4, 1), (1, 3), (2, 4)), start=1)]
    t.project_no = "EX-3"
    return t


def thermal() -> Truss:
    """Warren truss with a heated bottom chord and a settling support."""
    t = Truss(name="Heated chord and settlement", units=KNM)
    make("Warren", 10, 2, 4, 2.1e8, 1e-3, t)
    t.project_no = "EX-4"
    for m in t.members:
        if t.node(m.i).y == 0 and t.node(m.j).y == 0:
            m.alpha, m.dT = 12e-6, 40.0  # steel, sun on the bottom chord
    for n in t.nodes:
        if n.support == Support.ROLLER_Y:
            n.settle_v = -0.01  # right bearing settles 10 mm
    # a third support makes it indeterminate, so heat and settlement cause forces
    mid = min((n for n in t.nodes if n.y == 0), key=lambda n: abs(n.x - 5))
    mid.support = Support.ROLLER_Y
    return t


def portal() -> Truss:
    """Steel portal frame: fixed bases, rigid knees, roof load along the beam, wind at the
    eaves; two combinations. Columns ~HEB 200, beam ~IPE 300 (catalogue A and I)."""
    t = Truss(name="Portal frame", units=KNM, project_no="EX-5")
    t.nodes = [Node(1, 0, 0, Support.FIXED), Node(2, 0, 5, Fx=12.0), Node(3, 12, 5),
               Node(4, 12, 0, Support.FIXED)]
    col, beam = (78.1e-4, 5696e-8), (53.8e-4, 8356e-8)
    t.members = [Member(1, 1, 2, 2.1e8, *col, frame=True),
                 Member(2, 2, 3, 2.1e8, *beam, frame=True),
                 Member(3, 4, 3, 2.1e8, *col, frame=True)]
    steel(t)
    t.case = "W"  # the wind load on node 2 belongs to case W
    t.member_loads = [MemberLoad(2, 6.0, 6.0, case="D"), MemberLoad(2, 4.0, 4.0, case="L")]
    t.combo = "1.35D + 1.5L; 1.0D + 1.5W + 0.75L"
    t.defl_limit = 250
    return t


if __name__ == "__main__":
    for k, build in enumerate((bridge, roof, indeterminate, thermal, portal), start=3):
        t = build()
        solve(copy.deepcopy(t))  # every example must solve
        save(t, ROOT / "examples" / f"example{k}.truss")
        print(f"example{k}.truss  {t.name}")

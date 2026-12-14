"""Python API: build, solve, read and save a truss or frame without the GUI.

A thin layer over core: every call uses the same model, solver, sparse solver and file code
as the app. Typical use (docs/api.md has a parametric study that runs as a test):

    from trussiology import api
    t = api.new_truss("Bridge", units="N·m")
    a = api.add_node(t, 0, 0, "normal")
    b = api.add_node(t, 4, 0, "roller_y", Fy=-1000)
    api.add_member(t, a, b, E=2.0e11, A=1e-3)
    r = api.solve(t)
    print(r.u[b])

Units are those of the truss (`units` is one of the names in core.units). Nothing is converted.
"""

from __future__ import annotations

from pathlib import Path

from .core import frame, solver, sparse
from .core.model import Member, MemberLoad, Node, Support, Truss
from .core.results import Result
from .core.units import unit_system
from .persistence import ifc, project_file

__all__ = [
    "new_truss", "add_node", "add_member", "add_member_load", "solve", "load", "save",
    "export_ifc", "import_ifc", "Result", "Support", "Truss",
]


def new_truss(name: str = "My truss", units: str = "N·cm") -> Truss:
    """An empty truss in the named unit system (N·cm, N·m, lb·in, kN·m, kN·mm, kip·ft)."""
    return Truss(name=name, units=unit_system(units))


def add_node(truss: Truss, x: float, y: float, support: Support | str = Support.FREE,
             Fx: float = 0.0, Fy: float = 0.0) -> int:
    """Add a node; returns its id. support is a Support or its value ("normal", "roller_x",
    "roller_y", "fixed", "free"). Fx and Fy are the nodal loads."""
    nid = truss.next_node_id()
    truss.nodes.append(Node(nid, float(x), float(y), Support(support), float(Fx), float(Fy)))
    return nid


def add_member(truss: Truss, i: int, j: int, E: float, A: float, *, I: float | None = None,
               frame_element: bool = False, hinge_i: bool = False, hinge_j: bool = False,
               K: float = 1.0, alpha: float = 0.0, dT: float = 0.0) -> int:
    """Add an element from node i to node j; returns its id. frame_element=True makes a
    beam-column (axial and bending, needs I); hinges release the moment at an end."""
    mid = truss.next_member_id()
    truss.members.append(Member(mid, i, j, float(E), float(A),
                                None if I is None else float(I), float(alpha), float(dT),
                                float(K), frame_element, hinge_i, hinge_j))
    return mid


def add_member_load(truss: Truss, member: int, w1: float, w2: float | None = None, *,
                    angle: float = -90.0, local: bool = False, case: str = "D") -> None:
    """A load along a frame element: w1 at node i, w2 at node j (per unit length), in the
    direction angle (degrees from +x, default down)."""
    truss.member_loads.append(MemberLoad(member, float(w1), float(w1 if w2 is None else w2),
                                         angle, local, case))


def solve(truss: Truss, *, large: bool | None = None) -> Result:
    """Analyse the truss. Large models (more than sparse.DENSE_DOFS DOFs) take the sparse
    solver when it can do the analysis (see sparse.unsupported); small ones the dense solver,
    which also fills the step-by-step text and matrices. large=True or False forces a choice."""
    if large is None:
        large = len(frame.layout(truss)) > sparse.DENSE_DOFS and not sparse.unsupported(truss)
    return sparse.solve_large(truss) if large else solver.solve(truss)


def load(path: str | Path) -> Truss:
    """Open a .truss (or .json) project."""
    return project_file.load(path)


def save(truss: Truss, path: str | Path) -> None:
    """Save a .truss project."""
    project_file.save(truss, path)


def export_ifc(truss: Truss, path: str | Path) -> None:
    """Write the members as an IFC4 structural analysis model (SI units)."""
    ifc.export_ifc(truss, path)


def import_ifc(path: str | Path) -> Truss:
    """Read the members of an IFC4 file (SI units). Supports and loads are not imported."""
    return ifc.import_ifc(path)

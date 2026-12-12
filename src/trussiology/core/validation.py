"""Input checks. Returns issues; never changes the truss."""

from __future__ import annotations

import math
from collections import Counter
from dataclasses import dataclass
from enum import StrEnum

from .loads import combo_problem
from .model import Support, Truss


class Severity(StrEnum):
    ERROR = "error"
    WARNING = "warning"


@dataclass(frozen=True)
class Issue:
    severity: Severity
    message: str
    node_id: int | None = None
    member_id: int | None = None
    step: str = "Nodes"  # the step panel where the user fixes it


def validate(truss: Truss, check_mechanism: bool = True) -> list[Issue]:
    issues: list[Issue] = []

    def error(
        msg: str, node_id: int | None = None, member_id: int | None = None, step: str = "Nodes"
    ) -> None:
        issues.append(Issue(Severity.ERROR, msg, node_id, member_id, step))

    def warning(
        msg: str, node_id: int | None = None, member_id: int | None = None, step: str = "Nodes"
    ) -> None:
        issues.append(Issue(Severity.WARNING, msg, node_id, member_id, step))

    if not truss.nodes:
        error("Add at least one node.", step="Nodes")
        return issues

    for nid, count in Counter(n.id for n in truss.nodes).items():
        if count > 1:
            error(f"Node id {nid} is used {count} times.", node_id=nid, step="Nodes")
    for mid, count in Counter(m.id for m in truss.members).items():
        if count > 1:
            error(f"Element id {mid} is used {count} times.", member_id=mid, step="Elements")

    for n in truss.nodes:
        if not all(math.isfinite(v) for v in (n.x, n.y, n.Fx, n.Fy)):
            error(f"Node {n.id} has a value that is not a number.", node_id=n.id, step="Nodes")

    if all(n.support == Support.FREE and not (n.kx or n.ky) for n in truss.nodes):
        error("Add at least one support.", step="Supports")
    for n in truss.nodes:
        if not (math.isfinite(n.kx) and math.isfinite(n.ky) and n.kx >= 0 and n.ky >= 0):
            error(f"Node {n.id}: spring stiffness must be zero or positive.", node_id=n.id,
                  step="Supports")
    if truss.design_code and truss.material and not truss.material.startswith("Steel"):
        warning(f"{truss.design_code} is a steel code, but the material is {truss.material}. "
                "Use the allowable-stress check for it.", step="Units")
    problem = combo_problem(truss)
    if problem:
        error(problem, step="Loads")
    for value, what in ((truss.allowable, "The allowable stress"),
                        (truss.unit_weight, "The unit weight"),
                        (truss.defl_limit, "The deflection limit")):
        if value is not None and not (math.isfinite(value) and value > 0):
            error(f"{what} must be a positive number.", step="Units")

    ids = {n.id for n in truss.nodes}
    for m in truss.members:
        if m.i == m.j:
            error(f"Element {m.id} starts and ends at node {m.i}.", member_id=m.id, step="Elements")
            continue
        missing = [k for k in (m.i, m.j) if k not in ids]
        if missing:
            error(
                f"Element {m.id} points to missing node {missing[0]}.",
                member_id=m.id,
                step="Elements",
            )
            continue
        a, b = truss.node(m.i), truss.node(m.j)
        if math.hypot(b.x - a.x, b.y - a.y) == 0:
            error(f"Element {m.id} has zero length.", member_id=m.id, step="Elements")
        if not (math.isfinite(m.E) and m.E > 0):
            error(f"Element {m.id}: E must be positive.", member_id=m.id, step="Elements")
        if not (math.isfinite(m.A) and m.A > 0):
            error(f"Element {m.id}: A must be positive.", member_id=m.id, step="Elements")
        if not (math.isfinite(m.K) and m.K > 0):
            error(f"Element {m.id}: K must be positive.", member_id=m.id, step="Elements")
        if m.I is not None and not (math.isfinite(m.I) and m.I > 0):
            error(f"Element {m.id}: I must be positive (or left blank).", member_id=m.id,
                  step="Elements")
        if not (math.isfinite(m.alpha) and math.isfinite(m.dT)):
            error(f"Element {m.id}: α and ΔT must be numbers.", member_id=m.id,
                  step="Elements")

    for n in truss.nodes:
        if n.support == Support.INCLINED:
            ang = math.radians(n.support_angle)
            normal = -n.Fx * math.sin(ang) + n.Fy * math.cos(ang)
            if abs(normal) > 1e-12 * max(abs(n.Fx), abs(n.Fy), 1.0):
                error(f"Node {n.id} has a load into its inclined roller's surface. Only the "
                      "part along the surface can be applied.", node_id=n.id, step="Loads")
            if n.settle_u or n.settle_v:
                error(f"Node {n.id}: settlement is not available on an inclined roller.",
                      node_id=n.id, step="Supports")
            continue
        ru, rv = n.support.restrained
        if (n.settle_u and not ru) or (n.settle_v and not rv):
            error(f"Node {n.id} has a settlement in a free direction. Settlement only applies "
                  "where the support blocks movement.", node_id=n.id, step="Supports")
        if ru and n.Fx != 0:
            error(
                f"Node {n.id} has Fx in a restrained direction (u = 0).",
                node_id=n.id,
                step="Loads",
            )
        if rv and n.Fy != 0:
            error(
                f"Node {n.id} has Fy in a restrained direction (v = 0).",
                node_id=n.id,
                step="Loads",
            )

    members = {m.id: m for m in truss.members}
    for w in truss.member_loads:
        mw = members.get(w.member)
        if mw is None:
            error(f"A load along an element points to missing element {w.member}.",
                  step="Loads")
        elif not mw.frame:
            error(f"Element {mw.id} carries a load along its length but is a truss bar. Make "
                  "it a frame element, or spread the load to its nodes.", member_id=mw.id,
                  step="Loads")
        elif not all(math.isfinite(v) for v in (w.w1, w.w2, w.angle)):
            error(f"Element {mw.id}: the load along it has a value that is not a number.",
                  member_id=mw.id, step="Loads")
    if truss.allowable and any(m.frame for m in truss.members):
        warning("Frame elements get no member check (bending is not checked yet): read "
                "their N, V and M and check them by hand.", step="Units")

    connected = {k for m in truss.members for k in (m.i, m.j)}
    for n in truss.nodes:
        if n.id not in connected:
            warning(f"Node {n.id} is not connected to any element.", node_id=n.id, step="Elements")

    restraints = sum(sum(n.held) for n in truss.nodes)
    if restraints < 3:
        warning(
            f"Only {restraints} restraint(s). A truss needs at least three to stop "
            "rigid-body motion.",
            step="Supports",
        )

    has_error = any(i.severity == Severity.ERROR for i in issues)
    if check_mechanism and not has_error:
        from .solver import find_mechanism  # lazy: solver imports this module

        dofs, mode = find_mechanism(truss)
        if dofs:
            first = next(iter(mode), None)
            error(
                "The truss can move without stretching any element: " + ", ".join(dofs) + ".",
                node_id=first,
                step="Supports",
            )
    return issues

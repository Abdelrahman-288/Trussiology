"""The truss model: nodes, members, supports, loads."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any

from .units import DEFAULT_UNITS, UnitSystem, factors


class Support(StrEnum):
    FREE = "free"
    ROLLER_X = "roller_x"  # restrains u (horizontal)
    ROLLER_Y = "roller_y"  # restrains v (vertical)
    NORMAL = "normal"  # restrains u and v (pin)
    INCLINED = "inclined"  # roller on a sloped surface: restrains the normal direction
    FIXED = "fixed"  # restrains u, v and the rotation θ (frame elements)

    @property
    def restrained(self) -> tuple[bool, bool]:
        return {
            Support.FREE: (False, False),
            Support.ROLLER_X: (True, False),
            Support.ROLLER_Y: (False, True),
            Support.NORMAL: (True, True),
            # in the node's rotated axes (along the surface, normal to it)
            Support.INCLINED: (False, True),
            Support.FIXED: (True, True),
        }[self]

    @property
    def label(self) -> str:
        return {
            Support.FREE: "Free",
            Support.ROLLER_X: "Roller (x)",
            Support.ROLLER_Y: "Roller (y)",
            Support.NORMAL: "Normal (pin)",
            Support.INCLINED: "Roller (inclined)",
            Support.FIXED: "Fixed",
        }[self]

    @property
    def description(self) -> str:
        return {
            Support.FREE: "No support. Moves in both directions.",
            Support.ROLLER_X: "Blocks horizontal movement. u = 0.",
            Support.ROLLER_Y: "Blocks vertical movement. v = 0.",
            Support.NORMAL: "Blocks both directions. u = 0 and v = 0.",
            Support.INCLINED: "Rolls along a slope; blocks movement normal to it.",
            Support.FIXED: "Blocks u, v and rotation (a pin where no frame end is rigid).",
        }[self]

    def next(self) -> Support:
        """Support-tool cycle. Inclined needs an angle, so it is chosen in the list instead."""
        order: list[Support] = [s for s in Support if s != Support.INCLINED]
        if self not in order:
            return Support.FREE
        return order[(order.index(self) + 1) % len(order)]

    @classmethod
    def from_label(cls, label: str) -> Support:
        for s in cls:
            if s.label == label:
                return s
        raise ValueError(f"Unknown support {label!r}")


@dataclass
class Node:
    id: int
    x: float
    y: float
    support: Support = Support.FREE
    Fx: float = 0.0
    Fy: float = 0.0
    support_angle: float = 0.0  # inclined roller: surface direction, degrees from +x
    settle_u: float = 0.0  # support settlement: prescribed u at a restrained direction
    settle_v: float = 0.0
    kx: float = 0.0  # spring support stiffness (force / length) in x and y; 0 = none
    ky: float = 0.0
    mass: float = 0.0  # added nodal mass (force·s²/length), in x and y; 0 = none

    @property
    def held(self) -> tuple[bool, bool]:
        """Directions held by the support or by a spring (global x, y)."""
        ru, rv = self.support.restrained
        return ru or self.kx > 0, rv or self.ky > 0


@dataclass
class Member:
    id: int
    i: int
    j: int
    E: float
    A: float
    I: float | None = None  # noqa: E741  second moment of area; None = solid round bar
    alpha: float = 0.0  # thermal expansion coefficient, per degree
    dT: float = 0.0  # temperature change, degrees
    K: float = 1.0  # effective-length factor for buckling and slenderness
    frame: bool = False  # beam-column (axial + bending) instead of a pin-ended bar
    hinge_i: bool = False  # frame only: moment release (pin) at the start / end
    hinge_j: bool = False
    # "" = both ways; "tension" or "compression": the member carries that force only
    # (cables, X-bracing); the solver switches it on and off (core.stability)
    only: str = ""
    group: str = ""  # design group (Truss.groups): its elements share one section when auto-sized

    @property
    def I_used(self) -> float:  # noqa: N802
        """I for the buckling check: the given value, or a solid round bar of area A."""
        return self.I if self.I is not None else self.A**2 / (4 * math.pi)


@dataclass
class MemberLoad:
    """A linearly varying load per unit length along a frame element, w1 at node i to w2 at
    node j, acting in the direction `angle` (degrees from +x; from the element axis when
    `local`). It belongs to load case `case`."""

    member: int
    w1: float
    w2: float
    angle: float = -90.0  # down
    local: bool = False
    case: str = "D"


@dataclass
class Truss:
    name: str = "My truss"
    units: UnitSystem = DEFAULT_UNITS
    nodes: list[Node] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)
    allowable: float | None = None  # allowable stress for the utilisation check
    defl_limit: float | None = None  # deflection check: largest |v| ≤ span / defl_limit
    material: str = ""  # name from core.materials, for the reports
    design_code: str = ""  # "" = allowable stress; "EN 1993-1-1" = steel code check
    unit_weight: float | None = None  # γ (force / length³) for self-weight; None = off
    project_no: str = ""
    # load cases: node loads belong to the active case `case`; the others wait in `cases`
    case: str = "D"
    cases: dict[str, dict[int, tuple[float, float]]] = field(default_factory=dict)
    combo: str = ""  # e.g. "1.2D + 1.6L"; blank = analyse the active case
    member_loads: list[MemberLoad] = field(default_factory=list)  # every case
    second_order: bool = False  # P-Δ: the axial forces stiffen or soften (core.stability)
    load_kinds: dict[str, str] = field(default_factory=dict)  # EN load category per case
    annex: dict[str, Any] = field(default_factory=dict)  # national annex overrides only
    groups: list[str] = field(default_factory=list)  # design group names, in order
    _index: dict[int, int] = field(default_factory=dict, init=False, repr=False, compare=False)

    def node(self, node_id: int) -> Node:
        # cached position, checked on every use and rebuilt when stale (large models call this
        # once per DOF, and a linear search made the sparse solver quadratic)
        k = self._index.get(node_id)
        if k is None or k >= len(self.nodes) or self.nodes[k].id != node_id:
            self._index = {}
            for pos, n in enumerate(self.nodes):
                self._index.setdefault(n.id, pos)
            k = self._index.get(node_id)
            if k is None:
                raise KeyError(f"No node {node_id}")
        return self.nodes[k]

    def member(self, member_id: int) -> Member:
        for m in self.members:
            if m.id == member_id:
                return m
        raise KeyError(f"No element {member_id}")

    def has_node(self, node_id: int) -> bool:
        return any(n.id == node_id for n in self.nodes)

    def next_node_id(self) -> int:
        return max((n.id for n in self.nodes), default=0) + 1

    def next_member_id(self) -> int:
        return max((m.id for m in self.members), default=0) + 1

    def remove_node(self, node_id: int) -> None:
        self.nodes = [n for n in self.nodes if n.id != node_id]
        self.members = [m for m in self.members if node_id not in (m.i, m.j)]
        self._drop_orphan_loads()

    def remove_member(self, member_id: int) -> None:
        self.members = [m for m in self.members if m.id != member_id]
        self._drop_orphan_loads()

    def _drop_orphan_loads(self) -> None:
        ids = {m.id for m in self.members}
        self.member_loads = [w for w in self.member_loads if w.member in ids]

    def convert_to(self, units: UnitSystem) -> None:
        """Convert every stored value to another unit system (only when the user asks)."""
        ff, lf = factors(self.units, units)
        for n in self.nodes:
            n.x *= lf
            n.y *= lf
            n.Fx *= ff
            n.Fy *= ff
            n.settle_u *= lf
            n.settle_v *= lf
            n.kx *= ff / lf
            n.ky *= ff / lf
            n.mass *= ff / lf
        for m in self.members:
            m.E *= ff / lf**2
            m.A *= lf**2
            if m.I is not None:
                m.I *= lf**4
        if self.allowable is not None:
            self.allowable *= ff / lf**2
        if self.unit_weight is not None:
            self.unit_weight *= ff / lf**3
        for w in self.member_loads:
            w.w1 *= ff / lf
            w.w2 *= ff / lf
        self.cases = {c: {k: (fx * ff, fy * ff) for k, (fx, fy) in loads.items()}
                      for c, loads in self.cases.items()}
        self.units = units

    def case_names(self) -> list[str]:
        return sorted({self.case, *self.cases, *(w.case for w in self.member_loads)})

    def case_loads(self, name: str) -> dict[int, tuple[float, float]]:
        """Loads of one case: the active one lives on the nodes."""
        if name == self.case:
            return {n.id: (n.Fx, n.Fy) for n in self.nodes if n.Fx or n.Fy}
        return dict(self.cases.get(name, {}))

    def switch_case(self, name: str) -> None:
        """Make another case active (a new name starts empty)."""
        if name == self.case:
            return
        self.cases[self.case] = self.case_loads(self.case)
        loads = self.cases.pop(name, {})
        for n in self.nodes:
            n.Fx, n.Fy = loads.get(n.id, (0.0, 0.0))
        self.case = name

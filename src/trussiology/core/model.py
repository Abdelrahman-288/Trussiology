"""The truss model: nodes, members, supports, loads."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import StrEnum

from .units import DEFAULT_UNITS, UnitSystem, factors


class Support(StrEnum):
    FREE = "free"
    ROLLER_X = "roller_x"  # restrains u (horizontal)
    ROLLER_Y = "roller_y"  # restrains v (vertical)
    NORMAL = "normal"  # restrains u and v (pin)
    INCLINED = "inclined"  # roller on a sloped surface: restrains the normal direction

    @property
    def restrained(self) -> tuple[bool, bool]:
        return {
            Support.FREE: (False, False),
            Support.ROLLER_X: (True, False),
            Support.ROLLER_Y: (False, True),
            Support.NORMAL: (True, True),
            # in the node's rotated axes (along the surface, normal to it)
            Support.INCLINED: (False, True),
        }[self]

    @property
    def label(self) -> str:
        return {
            Support.FREE: "Free",
            Support.ROLLER_X: "Roller (x)",
            Support.ROLLER_Y: "Roller (y)",
            Support.NORMAL: "Normal (pin)",
            Support.INCLINED: "Roller (inclined)",
        }[self]

    @property
    def description(self) -> str:
        return {
            Support.FREE: "No support. Moves in both directions.",
            Support.ROLLER_X: "Blocks horizontal movement. u = 0.",
            Support.ROLLER_Y: "Blocks vertical movement. v = 0.",
            Support.NORMAL: "Blocks both directions. u = 0 and v = 0.",
            Support.INCLINED: "Rolls along a slope; blocks movement normal to it.",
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

    @property
    def I_used(self) -> float:  # noqa: N802
        """I for the buckling check: the given value, or a solid round bar of area A."""
        return self.I if self.I is not None else self.A**2 / (4 * math.pi)


@dataclass
class Truss:
    name: str = "My truss"
    units: UnitSystem = DEFAULT_UNITS
    nodes: list[Node] = field(default_factory=list)
    members: list[Member] = field(default_factory=list)

    def node(self, node_id: int) -> Node:
        for n in self.nodes:
            if n.id == node_id:
                return n
        raise KeyError(f"No node {node_id}")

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

    def remove_member(self, member_id: int) -> None:
        self.members = [m for m in self.members if m.id != member_id]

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
        for m in self.members:
            m.E *= ff / lf**2
            m.A *= lf**2
            if m.I is not None:
                m.I *= lf**4
        self.units = units

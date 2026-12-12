"""The truss model: nodes, members, supports, loads."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum

from .units import DEFAULT_UNITS, UnitSystem, factors


class Support(StrEnum):
    FREE = "free"
    ROLLER_X = "roller_x"  # restrains u (horizontal)
    ROLLER_Y = "roller_y"  # restrains v (vertical)
    NORMAL = "normal"  # restrains u and v (pin)

    @property
    def restrained(self) -> tuple[bool, bool]:
        return {
            Support.FREE: (False, False),
            Support.ROLLER_X: (True, False),
            Support.ROLLER_Y: (False, True),
            Support.NORMAL: (True, True),
        }[self]

    @property
    def label(self) -> str:
        return {
            Support.FREE: "Free",
            Support.ROLLER_X: "Roller (x)",
            Support.ROLLER_Y: "Roller (y)",
            Support.NORMAL: "Normal (pin)",
        }[self]

    @property
    def description(self) -> str:
        return {
            Support.FREE: "No support. Moves in both directions.",
            Support.ROLLER_X: "Blocks horizontal movement. u = 0.",
            Support.ROLLER_Y: "Blocks vertical movement. v = 0.",
            Support.NORMAL: "Blocks both directions. u = 0 and v = 0.",
        }[self]

    def next(self) -> Support:
        order = list(Support)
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


@dataclass
class Member:
    id: int
    i: int
    j: int
    E: float
    A: float


@dataclass
class Truss:
    name: str = "Untitled"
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
        for m in self.members:
            m.E *= ff / lf**2
            m.A *= lf**2
        self.units = units

"""Trust checks on a 3D model before it is solved: nodes that join nothing, members that repeat
another, and members that have no length. Pure: the window draws what these return."""

from __future__ import annotations

from dataclasses import dataclass

from .space import Space


@dataclass(frozen=True)
class Issue:
    kind: str  # "unconnected", "duplicate" or "zero length"
    nodes: tuple[int, ...]  # the nodes to mark
    members: tuple[int, ...]  # the members to mark
    text: str  # what to tell the user


def model_issues(model: Space) -> list[Issue]:
    """Every problem these checks find, in model order."""
    issues: list[Issue] = []
    joined: set[int] = set()
    for m in model.members:
        joined.update((m.i, m.j))
    loaded = {ld.target for ld in model.loads if ld.kind == "node"}
    nodes = {n.id: n for n in model.nodes}
    for n in model.nodes:
        if n.id not in joined and n.id not in loaded:
            issues.append(Issue("unconnected", (n.id,), (), f"Node {n.id} joins no member."))
    first: dict[frozenset[int], int] = {}
    for m in model.members:
        if m.i not in nodes or m.j not in nodes:
            continue
        a, b = nodes[m.i], nodes[m.j]
        if (a.x, a.y, a.z) == (b.x, b.y, b.z):
            issues.append(
                Issue("zero length", (m.i, m.j), (m.id,), f"Member {m.id} has zero length.")
            )
        pair = frozenset((m.i, m.j))
        if pair in first:
            issues.append(
                Issue(
                    "duplicate",
                    (m.i, m.j),
                    (m.id,),
                    f"Member {m.id} repeats member {first[pair]} between the same nodes.",
                )
            )
        else:
            first[pair] = m.id
    return issues

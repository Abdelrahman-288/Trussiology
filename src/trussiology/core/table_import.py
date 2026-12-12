"""Read nodes or elements from CSV text or cells pasted from Excel (pure, no GUI).

Nodes: one row per node, "x, y" or "id, x, y".
Elements: "i, j", "id, i, j", "i, j, E, A" or "id, i, j, E, A".
Columns may be split by commas, tabs, semicolons or spaces. Rows that start with text
(headers) and empty rows are skipped. Any bad row stops the import: nothing is added.
"""

from __future__ import annotations

import re

from .formatting import parse_num
from .model import Member, Node, Truss

_SPLIT = re.compile(r"[\t;,]|\s+")


class ImportProblem(ValueError):
    pass


def _rows(text: str) -> list[tuple[int, list[float]]]:
    out = []
    for k, line in enumerate(text.splitlines(), start=1):
        cells = [c for c in _SPLIT.split(line.strip()) if c]
        if not cells:
            continue
        try:
            out.append((k, [parse_num(c) for c in cells]))
        except ValueError:
            if out:  # text after the data starts is a mistake, not a header
                raise ImportProblem(f"Row {k}: {line.strip()!r} is not all numbers.") from None
    if not out:
        raise ImportProblem("No numbers found.")
    return out


def _whole(v: float, k: int, what: str) -> int:
    if v != int(v) or v < 1:
        raise ImportProblem(f"Row {k}: {what} must be a whole number of 1 or more, got {v}.")
    return int(v)


def nodes_from_text(truss: Truss, text: str) -> list[Node]:
    used = {n.id for n in truss.nodes}
    next_id = truss.next_node_id()
    out: list[Node] = []
    for k, v in _rows(text):
        if len(v) == 2:
            nid = next_id
        elif len(v) == 3:
            nid = _whole(v[0], k, "the node number")
            v = v[1:]
        else:
            raise ImportProblem(f"Row {k}: expected x, y or id, x, y ({len(v)} values found).")
        if nid in used:
            raise ImportProblem(f"Row {k}: node {nid} already exists.")
        used.add(nid)
        next_id = max(used) + 1
        out.append(Node(nid, v[0], v[1]))
    return out


def members_from_text(truss: Truss, text: str, E: float, A: float,
                      new_nodes: list[Node] | None = None) -> list[Member]:
    nodes = {n.id for n in truss.nodes} | {n.id for n in new_nodes or []}
    used = {m.id for m in truss.members}
    next_id = truss.next_member_id()
    out: list[Member] = []
    for k, v in _rows(text):
        if len(v) in (3, 5):
            mid = _whole(v[0], k, "the element number")
            v = v[1:]
        elif len(v) in (2, 4):
            mid = next_id
        else:
            raise ImportProblem(f"Row {k}: expected i, j (optionally with an id first and "
                                f"E, A after); {len(v)} values found.")
        i, j = _whole(v[0], k, "node i"), _whole(v[1], k, "node j")
        e, a = (v[2], v[3]) if len(v) == 4 else (E, A)
        for nid in (i, j):
            if nid not in nodes:
                raise ImportProblem(f"Row {k}: there is no node {nid}.")
        if i == j:
            raise ImportProblem(f"Row {k}: an element needs two different nodes.")
        if e <= 0 or a <= 0:
            raise ImportProblem(f"Row {k}: E and A must be positive.")
        if mid in used:
            raise ImportProblem(f"Row {k}: element {mid} already exists.")
        used.add(mid)
        next_id = max(used) + 1
        out.append(Member(mid, i, j, e, a))
    return out

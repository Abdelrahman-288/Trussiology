"""Tables for a 3D report: nodes, members, member forces, reactions and the take-off (the
length and weight of each section). The sheets go to the Excel writer and the PDF writer."""

from __future__ import annotations

import math

from .space import Space, SpaceResult
from .space_design import utilisation
from .xlsx import Cell, Sheet


def _length(model: Space, mem_id: int) -> float:
    m = model.member(mem_id)
    a, b = model.node(m.i), model.node(m.j)
    return math.dist((a.x, a.y, a.z), (b.x, b.y, b.z))


def takeoff_rows(model: Space) -> list[list[Cell]]:
    """Per section: the member count, the total length and the weight gamma·A·L (gamma is the
    unit weight of the member; zero when the member has none)."""
    groups: dict[str, list[int]] = {}
    for m in model.members:
        groups.setdefault(m.section or "(no section)", []).append(m.id)
    u = model.units
    rows: list[list[Cell]] = [["Section", "Members", f"Length [{u.length}]", "Weight (gamma·A·L)"]]
    for name in sorted(groups):
        total = 0.0
        weight = 0.0
        for mid in groups[name]:
            m = model.member(mid)
            L = _length(model, mid)
            total += L
            weight += m.gamma * m.A * L
        rows.append([name, len(groups[name]), total, weight])
    return rows


def report_sheets(model: Space, result: SpaceResult | None) -> list[Sheet]:
    """The report as named sheets: nodes, members, and (once solved) forces, reactions and the
    take-off. Forces and reactions are left out until the model has a result."""
    u = model.units
    nodes: list[list[Cell]] = [["Node", f"x [{u.length}]", f"y [{u.length}]", f"z [{u.length}]",
                                "Restraint"]]  # fmt: skip
    nodes += [[n.id, n.x, n.y, n.z, "".join("x" if f else "-" for f in n.fix)] for n in model.nodes]
    members: list[list[Cell]] = [["Member", "Start", "End", "Section", f"E [{u.stress}]",
                                  f"A [{u.area}]", f"Length [{u.length}]"]]  # fmt: skip
    members += [[m.id, m.i, m.j, m.section, m.E, m.A, _length(model, m.id)] for m in model.members]
    sheets: list[Sheet] = [("Nodes", nodes), ("Members", members)]
    if result is not None:
        util = utilisation(model, result)
        forces: list[list[Cell]] = [["Member", f"N [{u.force}]", f"σ [{u.stress}]",
                                     "Utilisation"]]  # fmt: skip
        forces += [
            [m.id, result.N[m.id], result.stress[m.id], util.get(m.id)] for m in model.members
        ]
        fu, mu = f"{u.force}", f"{u.force}·{u.length}"
        reactions: list[list[Cell]] = [
            [
                "Node",
                f"Fx [{fu}]",
                f"Fy [{fu}]",
                f"Fz [{fu}]",
                f"Mx [{mu}]",
                f"My [{mu}]",
                f"Mz [{mu}]",
            ]
        ]
        reactions += [[nid, *vals] for nid, vals in result.reactions.items() if any(vals)]
        sheets += [("Forces", forces), ("Reactions", reactions)]
    sheets.append(("Take-off", takeoff_rows(model)))
    return sheets

"""The support symbols as shapes, shared by the canvas, the 3D tab, the PDF report and the DXF
export, so all of them draw the same thing: a steel bearing (brackets round the joint's
collar, plates, rollers, stiffeners) standing on a concrete pad over hatched ground.
Coordinates are (along, down) in symbol units with the node at (0, 0); a caller scales them
and turns them by symbol_angle."""

from __future__ import annotations

from .model import Node, Support, Truss

Pt = tuple[float, float]
# (kind, points). Polygons: "steel" (brackets, stiffeners, the fixed stub), "plate" (a steel
# plate, lit along its top edge), "concrete" (the pad). Circles, as [centre, (radius, 0)]:
# "roller", "bolt". Lines: "hatch" (the ground under the pad).
Shape = tuple[str, list[Pt]]

STEEL = "#8a939c"  # bare steel, the same blue-grey as the elements


def symbol_angle(truss: Truss, node: Node) -> float:
    """How far the symbol turns (degrees, from +x): an inclined roller to its surface, a
    roller that holds u on its side against a wall, on the side away from the node's
    elements (left unless they mostly go left), others not at all."""
    if node.support == Support.INCLINED:
        return node.support_angle
    if node.support != Support.ROLLER_X:
        return 0.0
    ids = {n.id for n in truss.nodes}
    dx = sum(truss.node(m.j if m.i == node.id else m.i).x - node.x for m in truss.members
             if node.id in (m.i, m.j) and m.i in ids and m.j in ids)
    return 90.0 if dx < 0 else -90.0


def _rect(kind: str, half: float, top: float, height: float) -> Shape:
    return (kind, [(-half, top), (half, top), (half, top + height), (-half, top + height)])


def _pad(top: float, half: float, height: float) -> list[Shape]:
    """The concrete pad and the hatched ground under it."""
    out = [_rect("concrete", half, top, height)]
    d, k = top + height, -half + 0.2
    while k < half - 0.3:
        out.append(("hatch", [(k, d + 0.12), (k + 0.38, d + 0.5)]))
        k += 0.44
    return out


def _brackets(top: float) -> Shape:
    """Two cheek plates arched over the joint (a quadratic curve), so the collar sits in
    them."""
    w, end, peak = 0.69, -0.125, -1.0
    arch = [(0.7 * w * (2 * t - 1), (1 - t) ** 2 * end + 2 * t * (1 - t) * peak + t * t * end)
            for t in (0.0, 0.25, 0.5, 0.75, 1.0)]
    return ("steel", [(-w, top), *arch, (w, top)])


def support_shapes(support: Support) -> list[Shape]:
    """A pin is a bracket on a base plate, a roller the bracket on three rollers between two
    plates, a fixed support a stub welded to a plate with stiffeners and anchor bolts; each
    stands on a concrete pad. Drawn in this order, back to front. FREE draws nothing."""
    if support == Support.FREE:
        return []
    if support == Support.FIXED:
        top = 1.5
        return [*_pad(top + 0.5, 1.875, 0.875),
                ("steel", [(-0.375, 0.5), (-0.375, top), (-1.375, top)]),
                ("steel", [(0.375, 0.5), (0.375, top), (1.375, top)]),
                _rect("steel", 0.35, 0.0, top),
                _rect("plate", 1.56, top, 0.5),
                ("bolt", [(-1.19, top + 0.25), (0.15, 0.0)]),
                ("bolt", [(1.19, top + 0.25), (0.15, 0.0)])]
    if support == Support.NORMAL:
        top = 1.25
        return [*_pad(top + 0.44, 1.63, 0.81), _rect("plate", 1.25, top, 0.44),
                _brackets(top)]
    top = 1.125  # the rollers: ROLLER_X, ROLLER_Y and INCLINED, turned by symbol_angle
    return [*_pad(top + 1.31, 1.75, 0.75), _rect("plate", 1.375, top + 0.94, 0.375),
            *(("roller", [(a, top + 0.66), (0.29, 0.0)]) for a in (-0.69, 0.0, 0.69)),
            _rect("plate", 1.19, top, 0.375), _brackets(top)]


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two #rrggbb colours: t = 0 gives c1, 1 gives c2."""
    a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]
    b = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))


def tones(paper: str, grey: str) -> dict[str, tuple[str, str]]:
    """(fill, outline) for each kind: steel shaded as the elements are, concrete and ground
    blended from the paper colour towards a mid grey so they suit light and dark."""
    dark, light = "#000000", "#ffffff"
    return {"steel": (mix(STEEL, dark, 0.08), mix(STEEL, dark, 0.6)),
            "plate": (mix(STEEL, dark, 0.18), mix(STEEL, dark, 0.6)),
            "roller": (mix(STEEL, dark, 0.15), mix(STEEL, dark, 0.65)),
            "bolt": (mix(STEEL, dark, 0.5), mix(STEEL, dark, 0.75)),
            "concrete": (mix(paper, grey, 0.35), mix(paper, grey, 0.6)),
            "speck": (mix(paper, grey, 0.48), ""),
            "hatch": ("", mix(paper, grey, 0.45)),
            "shine": (mix(STEEL, light, 0.55), "")}


SPECKS = [(0.15, 0.35), (0.32, 0.7), (0.55, 0.3), (0.72, 0.62), (0.88, 0.4), (0.42, 0.5),
          (0.65, 0.8), (0.22, 0.78)]  # aggregate dots in a pad, as fractions of its size

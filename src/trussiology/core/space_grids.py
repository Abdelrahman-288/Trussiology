"""Grids and storeys of a 3D model: where grid lines cross, and which nodes sit on a storey.

A numbered grid is a line x = at (axis "x"); a lettered grid is a line y = at (axis "y").
Storeys are levels at a height z; a node is on a storey when its z is that height.
"""

from __future__ import annotations

import copy

from .space import Grid, Space, Storey

LEVEL_TOL = 1e-6  # heights closer than this are the same level (cm)


def intersections(model: Space) -> list[tuple[float, float, str]]:
    """Every crossing of an x grid with a y grid: (x, y, "A-1"), the lettered name first."""
    xs = [g for g in model.grids if g.axis == "x"]
    ys = [g for g in model.grids if g.axis == "y"]
    return [(gx.at, gy.at, f"{gy.name}-{gx.name}") for gx in xs for gy in ys]


def storey_nodes(model: Space, name: str) -> set[int]:
    """The ids of the nodes on the named storey. KeyError when there is no such storey."""
    storey = next((s for s in model.storeys if s.name == name), None)
    if storey is None:
        raise KeyError(f"No storey {name!r}")
    return {n.id for n in model.nodes if abs(n.z - storey.z) < LEVEL_TOL}


def add_grid(model: Space, name: str, axis: str, at: float) -> Space:
    """A new grid line. ValueError when the name is empty or used, or the axis is not x or y."""
    if not name or any(c.isspace() for c in name):
        raise ValueError("A grid name is one word.")
    if axis not in ("x", "y"):
        raise ValueError("A grid is x (numbered) or y (lettered).")
    if any(g.name == name for g in model.grids):
        raise ValueError(f"There is already a grid {name!r}.")
    out = copy.deepcopy(model)
    out.grids.append(Grid(name, axis, at))
    return out


def add_storey(model: Space, name: str, z: float) -> Space:
    """A new storey at height z. ValueError when the name is empty or used."""
    if not name or any(c.isspace() for c in name):
        raise ValueError("A storey name is one word.")
    if any(s.name == name for s in model.storeys):
        raise ValueError(f"There is already a storey {name!r}.")
    out = copy.deepcopy(model)
    out.storeys.append(Storey(name, z))
    return out

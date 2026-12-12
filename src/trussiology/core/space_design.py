"""Design checks for 3D truss bars: the axial check and auto-size, as in 2D.

The strength and buckling formulas are the 2D ones (core/checks.py, shared with the 2D
solver), so a planar 3D truss gives the 2D answer. Frame members are not checked, as in 2D
(README decision 102): the check covers axial force only, so a beam-column keeps its section.
"""

from __future__ import annotations

import copy

from .checks import curve_for, passes, strength_ratio
from .sections import section_dims, section_in
from .space import SMember, Space, SpaceResult, _span, solve

MAX_ROUNDS = 12  # forces move with stiffness, so the sections are re-chosen until they settle


def _length(model: Space, m: SMember) -> float:
    nodes = {n.id: n for n in model.nodes}
    return _span(nodes[m.i], nodes[m.j])  # K = 1: the buckling length is the bar


def _ratio(
    model: Space,
    m: SMember,
    N: float,
    A: float,
    I: float,  # noqa: E741, N803
    allowable: float,
) -> float:
    """The utilisation of bar m with area A and second moment I under force N (1 = at limit)."""
    return strength_ratio(
        m.E, A, I, _length(model, m), N, allowable, model.code, curve_for(m.section)
    )


def member_ratio(model: Space, res: SpaceResult, mem_id: int) -> float | None:
    """Utilisation of truss bar `mem_id` (1 = at its limit), or None for a frame member or a
    bar with no Iy and Iz (buckling cannot be checked without them)."""
    m = model.member(mem_id)
    if m.frame or min(m.Iy, m.Iz) <= 0:
        return None
    return _ratio(model, m, res.N[mem_id], m.A, min(m.Iy, m.Iz), model.allowable)


def utilisation(model: Space, res: SpaceResult) -> dict[int, float]:
    """Utilisation of every checked bar; empty unless an allowable stress is set."""
    if not model.allowable:
        return {}
    out: dict[int, float] = {}
    for m in model.members:
        ratio = member_ratio(model, res, m.id)
        if ratio is not None:
            out[m.id] = ratio
    return out


def auto_size(model: Space) -> tuple[Space, dict[int, str], list[int]]:
    """(a copy of the model with the chosen sections, bar id -> section name, bars that fail
    even with the largest section). Each truss bar gets the lightest section that passes its
    axial check; the sections are re-chosen until they settle. Frame members keep their
    sections. The input model is not changed."""
    if not model.allowable:
        raise ValueError("Set the allowable stress first (design allowable=…).")
    dims = section_dims()
    options = sorted(dims, key=lambda n: dims[n][0])  # lightest first
    t = copy.deepcopy(model)
    choice: dict[int, str] = {}
    failing: list[int] = []
    for round_ in range(MAX_ROUNDS + 1):  # the last round only checks the final choice
        res = solve(t)  # one solve per round: each candidate is checked against these forces
        new: dict[int, str] = {}
        failing = []
        for m in t.members:
            if m.frame:
                continue

            def fits(name: str, bar: SMember = m, forces: SpaceResult = res) -> bool:
                # the 2D rule: strength, Euler and KL/r over the bar's force (checks.passes)
                A, I = section_in(name, t.units)  # noqa: N806
                N = forces.N[bar.id]  # noqa: N806
                return passes(
                    bar.E, A, I, _length(t, bar), N, N, t.allowable, t.code, curve_for(name)
                )

            pick = next((n for n in options if fits(n)), options[-1])
            new[m.id] = pick
            if not fits(pick):
                failing.append(m.id)
        if new == choice or round_ == MAX_ROUNDS:
            break
        choice = new
        for m in t.members:
            if m.id in choice:
                m.A, I = section_in(choice[m.id], t.units)  # noqa: N806
                m.Iy = m.Iz = I
                m.section = choice[m.id]
    return t, choice, failing

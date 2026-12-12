"""Auto-size: the lightest section that passes every check, for each element or group."""

from __future__ import annotations

import copy

from .checks import curve_for, passes
from .geometry import length
from .model import Member, Truss
from .results import Result
from .sections import section_dims, section_in
from .solver import solve

MAX_ROUNDS = 12  # forces move with stiffness (indeterminate trusses, self-weight)


def _sizing_units(truss: Truss) -> dict[str | int, list[Member]]:
    """Truss bars that take one section each: a group shares one, others are sized alone."""
    units: dict[str | int, list[Member]] = {}
    for m in truss.members:
        if not m.frame:  # frames keep their section (see auto_size)
            units.setdefault(f"group {m.group}" if m.group else m.id, []).append(m)
    return units


def _passes_member(truss: Truss, m: Member, res: Result, name: str, allow: float) -> bool:
    env = res.envelope.get(m.id)
    p_max, p_min = (env.p_max, env.p_min) if env else (res.P[m.id], res.P[m.id])
    KL = m.K * length(truss, m)  # noqa: N806
    return passes(m.E, *section_in(name, truss.units), KL, p_max, p_min, allow,
                  truss.design_code, curve_for(name))


def auto_size(truss: Truss) -> tuple[dict[int, str], list[int]]:
    """(element id -> section name, elements that fail even with the largest section).

    Frame elements keep their section: the check covers axial force only, and sizing a
    beam-column on its axial force alone would be unsafe. Elements in the same group get one
    section, the lightest that passes for every member of the group. Needs an allowable stress.
    Re-analyses until the choice settles, so the forces used are
    the ones the chosen sections produce. The truss passed in is not changed.
    """
    if not truss.allowable:
        raise ValueError("Set the allowable stress first (Units step).")
    allow = truss.allowable
    dims = section_dims()
    options = sorted(dims, key=lambda n: dims[n][0])  # lightest first
    t = copy.deepcopy(truss)
    choice: dict[int, str] = {}
    failing: list[int] = []
    for round_ in range(MAX_ROUNDS + 1):  # the last round only checks the final choice
        res = solve(t)
        new: dict[int, str] = {}
        failing = []
        for members in _sizing_units(t).values():
            def ok(name: str) -> bool:
                return all(_passes_member(t, m, res, name, allow) for m in members)  # noqa: B023
            pick = next((n for n in options if ok(n)), options[-1])
            for m in members:
                new[m.id] = pick
            if not ok(pick):
                failing.extend(m.id for m in members)
        if new == choice or round_ == MAX_ROUNDS:
            break
        choice = new
        for m in t.members:
            if m.id in choice:
                m.A, m.I = section_in(choice[m.id], t.units)
    return choice, failing

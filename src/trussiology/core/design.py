"""Auto-size: the lightest library section that passes every check, for each element."""

from __future__ import annotations

import copy

from .checks import curve_for, passes
from .geometry import length
from .model import Truss
from .sections import SECTIONS, section_in
from .solver import solve

MAX_ROUNDS = 12  # forces move with stiffness (indeterminate trusses, self-weight)


def auto_size(truss: Truss) -> tuple[dict[int, str], list[int]]:
    """(element id -> section name, elements that fail even with the largest section).

    Frame elements keep their section: the check covers axial force only, and sizing a
    beam-column on its axial force alone would be unsafe. Needs an allowable stress.
    Re-analyses until the choice settles, so the forces used are
    the ones the chosen sections produce. The truss passed in is not changed.
    """
    if not truss.allowable:
        raise ValueError("Set the allowable stress first (Units step).")
    allow = truss.allowable
    options = sorted(SECTIONS, key=lambda n: SECTIONS[n][0])  # lightest first
    t = copy.deepcopy(truss)
    choice: dict[int, str] = {}
    failing: list[int] = []
    for round_ in range(MAX_ROUNDS + 1):  # the last round only checks the final choice
        res = solve(t)
        new: dict[int, str] = {}
        failing = []
        for m in t.members:
            if m.frame:
                continue
            env = res.envelope.get(m.id)
            p_max, p_min = (env.p_max, env.p_min) if env else (res.P[m.id], res.P[m.id])
            KL = m.K * length(t, m)  # noqa: N806
            def ok(name: str) -> bool:
                return passes(m.E, *section_in(name, t.units), KL, p_max, p_min,  # noqa: B023
                              allow, t.design_code, curve_for(name))
            new[m.id] = next((n for n in options if ok(n)), options[-1])
            if not ok(new[m.id]):
                failing.append(m.id)
        if new == choice or round_ == MAX_ROUNDS:
            break
        choice = new
        for m in t.members:
            if m.id in choice:
                m.A, m.I = section_in(choice[m.id], t.units)
    return choice, failing

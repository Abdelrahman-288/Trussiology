"""Auto-size: the lightest library section that passes every check, for each element."""

from __future__ import annotations

import copy
import math

from .geometry import length
from .model import Truss
from .sections import SECTIONS, section_in
from .solver import solve

MAX_ROUNDS = 12  # forces move with stiffness (indeterminate trusses, self-weight)


def _passes(E: float, A: float, I: float, KL: float, p_max: float, p_min: float,  # noqa: E741, N803
            allow: float) -> bool:
    """The solver's check for one element: stress, Euler buckling and slenderness KL/r."""
    r = math.sqrt(I / A)
    if max(abs(p_max), abs(p_min)) / A > allow:
        return False
    if p_min < 0:
        return -p_min <= math.pi**2 * E * I / KL**2 and KL / r <= 200
    return KL / r <= 300


def auto_size(truss: Truss) -> tuple[dict[int, str], list[int]]:
    """(element id -> section name, elements that fail even with the largest section).

    Needs an allowable stress. Re-analyses until the choice settles, so the forces used are
    the ones the chosen sections produce. The truss passed in is not changed.
    """
    if not truss.allowable:
        raise ValueError("Set the allowable stress first (Units step).")
    allow = truss.allowable
    options = sorted(SECTIONS, key=lambda n: SECTIONS[n][0])  # lightest first
    t = copy.deepcopy(truss)
    choice: dict[int, str] = {}
    failing: list[int] = []
    for _ in range(MAX_ROUNDS):
        res = solve(t)
        new: dict[int, str] = {}
        failing = []
        for m in t.members:
            env = res.envelope.get(m.id)
            p_max, p_min = (env.p_max, env.p_min) if env else (res.P[m.id], res.P[m.id])
            KL = m.K * length(t, m)  # noqa: N806
            new[m.id] = next((n for n in options if _passes(
                m.E, *section_in(n, t.units), KL, p_max, p_min, allow)), options[-1])
            if not _passes(m.E, *section_in(new[m.id], t.units), KL, p_max, p_min, allow):
                failing.append(m.id)
        if new == choice:
            break
        choice = new
        for m in t.members:
            m.A, m.I = section_in(choice[m.id], t.units)
    return choice, failing

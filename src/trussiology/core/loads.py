"""Load combinations and self-weight: the truss that is actually analysed."""

from __future__ import annotations

import copy
import re

from .geometry import length
from .model import MemberLoad, Truss

_TERM = re.compile(r"\s*([+-]?)\s*(\d+(?:[.,]\d*)?|[.,]\d+)?\s*\*?\s*([A-Za-z]\w*)\s*")


def parse_combo(text: str) -> list[tuple[float, str]]:
    """'1.2D + 1.6L' -> [(1.2, 'D'), (1.6, 'L')]. A missing factor means 1."""
    terms: list[tuple[float, str]] = []
    pos = 0
    text = text.strip()
    while pos < len(text):
        m = _TERM.match(text, pos)
        if not m or m.end() == pos or (terms and not m.group(1)):
            raise ValueError(f"Cannot read the combination {text!r}: write it like "
                             "1.2D + 1.6L.")
        factor = float((m.group(2) or "1").replace(",", "."))
        terms.append((-factor if m.group(1) == "-" else factor, m.group(3)))
        pos = m.end()
    return terms


def combinations(truss: Truss) -> list[str]:
    """The combinations in the field, separated by ';' (an envelope when there are several)."""
    return [c.strip() for c in truss.combo.split(";") if c.strip()]


def combo_problem(truss: Truss) -> str | None:
    """Why the combination cannot be used, or None."""
    terms: list[tuple[float, str]] = []
    try:
        for c in combinations(truss):
            terms += parse_combo(c)
    except ValueError as exc:
        return str(exc)
    missing = sorted({name for _, name in terms if name not in truss.case_names()})
    if missing:
        return (f"The combination uses load case {', '.join(missing)}, which does not "
                f"exist (cases: {', '.join(truss.case_names())}).")
    return None


def self_weight(truss: Truss) -> dict[int, float]:
    """Downward load at each node from half the weight γ·A·L of each truss element on it
    (frame elements carry their weight as a member load, see prepared())."""
    w: dict[int, float] = {}
    if not truss.unit_weight:
        return w
    ids = {n.id for n in truss.nodes}
    for m in truss.members:
        if not m.frame and m.i in ids and m.j in ids and m.i != m.j:
            half = truss.unit_weight * m.A * length(truss, m) / 2
            for nid in (m.i, m.j):
                w[nid] = w.get(nid, 0.0) + half
    return w


def analysed(truss: Truss, governing: str = "") -> Truss:
    """The truss as analysed: for an envelope, the governing combination."""
    if governing and len(combinations(truss)) > 1:
        truss = copy.deepcopy(truss)
        truss.combo = governing
    return prepared(truss)


def prepared(truss: Truss) -> Truss:
    """A copy whose node loads are the combination (or the active case) plus self-weight.

    Self-weight is dead load: it takes the factor of case D when the combination has one,
    otherwise 1.
    """
    if len(combinations(truss)) > 1:
        raise ValueError("prepared() takes one combination; solve() runs an envelope.")
    t = copy.deepcopy(truss)
    sw_factor = 1.0
    factors = {truss.case: 1.0}
    if truss.combo.strip():
        factors = {}
        total: dict[int, list[float]] = {}
        for factor, name in parse_combo(truss.combo):
            factors[name] = factors.get(name, 0.0) + factor
            for nid, (fx, fy) in truss.case_loads(name).items():
                acc = total.setdefault(nid, [0.0, 0.0])
                acc[0] += factor * fx
                acc[1] += factor * fy
            if name == "D":
                sw_factor = factor
        for n in t.nodes:
            n.Fx, n.Fy = total.get(n.id, (0.0, 0.0))
    for nid, w in self_weight(truss).items():
        t.node(nid).Fy -= sw_factor * w
    # member loads of the analysed cases, factored; the case name no longer matters
    t.member_loads = [MemberLoad(w.member, factors[w.case] * w.w1, factors[w.case] * w.w2,
                                 w.angle, w.local, "")
                      for w in truss.member_loads if factors.get(w.case)]
    if truss.unit_weight:  # a frame's own weight is a real load along it, not two node loads
        t.member_loads += [MemberLoad(m.id, sw_factor * truss.unit_weight * m.A,
                                      sw_factor * truss.unit_weight * m.A, -90.0, False, "")
                           for m in truss.members if m.frame]
    t.combo = ""  # γ stays for the member list; solve() prepares only once
    return t

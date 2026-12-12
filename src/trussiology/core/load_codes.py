"""Load combinations generated from the codes, as text for the Combination field.

EN 1990 (STR set B, eqs 6.10a/6.10b at ULS; characteristic, frequent and quasi-permanent at
SLS) uses load categories: a case's category comes from the truss's `load_kinds`, or from its
name (D permanent, L imposed category B, Lr roof H, S snow, W wind, T temperature).
ASCE 7 (LRFD, ASD) uses the case names as the load roles: D, L, Lr, S, R, W, E.

Only cases that exist in the truss are used. A term written "(A or B)" takes every available
alternative; "?" marks a term that is left out when none of its cases exists. The output joined
with ";" is an envelope, so the solver takes the governing combination as usual.
"""

from __future__ import annotations

import itertools
import re

from .model import Truss
from .national_annex import Annex
from .national_annex import from_dict as annex_from_dict

EN_ULS = "EN 1990 STR (ULS, set B)"
EN_SLS = "EN 1990 SLS"
ASCE_LRFD = "ASCE 7 LRFD"
ASCE_ASD = "ASCE 7 ASD"
CODES = (EN_ULS, EN_SLS, ASCE_LRFD, ASCE_ASD)

DEFAULT_KINDS = {"D": "permanent", "L": "B", "Lr": "H", "S": "snow", "W": "wind",
                 "T": "temperature"}

# ASCE 7-16 §2.3.2 (LRFD) and §2.4.1 (ASD); "(a or b)" = any one of them.
ASCE_SPECS: dict[str, list[str]] = {
    ASCE_LRFD: [
        "1.4D",
        "1.2D + 1.6L + 0.5(Lr or S or R)?",
        "1.2D + 1.6(Lr or S or R) + (L or 0.5W)",
        "1.2D + 1.0W + L + 0.5(Lr or S or R)?",
        "1.2D + 1.0E + L + 0.2S?",
        "0.9D + 1.0W",
        "0.9D + 1.0E",
    ],
    ASCE_ASD: [
        "D",
        "D + L",
        "D + (Lr or S or R)",
        "D + 0.75L + 0.75(Lr or S or R)?",
        "D + (0.6W or 0.7E)",
        "D + 0.75L + 0.45W + 0.75(Lr or S or R)?",
        "D + 0.525E + 0.75L + 0.75S?",
        "0.6D + 0.6W",
        "0.6D + 0.7E",
    ],
}

_SPEC = re.compile(r"^(?:(\d+(?:\.\d+)?)\s*)?(?:\((.*)\)|([A-Za-z]\w*))$")
_OPTION = re.compile(r"^(?:(\d+(?:\.\d+)?))?([A-Za-z]\w*)$")
Term = tuple[list[tuple[float, str]], bool]  # alternatives (factor, case), optional


def _spec(text: str) -> list[Term]:
    terms: list[Term] = []
    for raw in text.split("+"):
        body = raw.strip()
        optional = body.endswith("?")
        m = _SPEC.match(body.rstrip("?").strip())
        if m is None:
            raise ValueError(f"Bad combination spec {text!r}")
        group = float(m.group(1) or 1)
        parts = m.group(2).split(" or ") if m.group(2) is not None else [m.group(3)]
        alts = []
        for part in parts:
            om = _OPTION.match(part.strip())
            if om is None:
                raise ValueError(f"Bad combination spec {text!r}")
            alts.append((group * float(om.group(1) or 1), om.group(2)))
        terms.append((alts, optional))
    return terms


def _text(terms: list[tuple[float, str]]) -> str:
    return " + ".join(name if f == 1 else f"{f:g}{name}" for f, name in terms)


def _expand(spec: str, names: set[str]) -> list[str]:
    """Every combination text a spec gives for the cases that exist."""
    per_term: list[list[tuple[float, str] | None]] = []
    for alts, optional in _spec(spec):
        avail = [a for a in alts if a[1] in names]
        if avail:
            per_term.append(list(avail))
        elif optional:
            per_term.append([None])
        else:
            return []  # a required case is missing: this combination does not exist
    out: list[str] = []
    for choice in itertools.product(*per_term):
        terms = [c for c in choice if c is not None]
        if terms:
            out.append(_text(terms))
    return out


def _en_uls(kinds: dict[str, str], annex: Annex) -> list[list[tuple[float, str]]]:
    """Eq. 6.10a and 6.10b with each variable action as the leading one."""
    perm = [n for n, k in kinds.items() if k == "permanent"]
    var = [n for n, k in kinds.items() if k != "permanent"]
    out = []
    for lead in var:
        for variant in ("a", "b"):
            gG = annex.gamma_G_sup * (annex.xi if variant == "b" else 1.0)
            terms = [(gG, p) for p in perm]
            for n in var:
                psi0 = annex.psi[kinds[n]][0]
                f = annex.gamma_Q if (n == lead and variant == "b") else annex.gamma_Q * psi0
                terms.append((f, n))
            out.append([t for t in terms if t[0] != 0])
    return out


def _en_sls(kinds: dict[str, str], annex: Annex) -> list[list[tuple[float, str]]]:
    """Characteristic (6.14), frequent (6.15) and quasi-permanent (6.16)."""
    perm = [n for n, k in kinds.items() if k == "permanent"]
    var = [n for n, k in kinds.items() if k != "permanent"]
    out: list[list[tuple[float, str]]] = []
    for lead in var:  # characteristic and frequent: one leading action
        char = [(1.0, p) for p in perm] + [(1.0 if n == lead else annex.psi[kinds[n]][0], n)
                                          for n in var]
        freq = [(1.0, p) for p in perm] + [
            (annex.psi[kinds[n]][1] if n == lead else annex.psi[kinds[n]][2], n) for n in var]
        out += [char, freq]
    qp = [(1.0, p) for p in perm] + [(annex.psi[kinds[n]][2], n) for n in var]
    out.append(qp)
    return [[t for t in terms if t[0] != 0] for terms in out
            if any(t[0] != 0 for t in terms[len(perm):])]


def generate(code: str, truss: Truss) -> list[str]:
    """The combinations of one code for this truss, without duplicates. Empty if none apply.
    Raises ValueError when an EN case has no load category."""
    if code not in CODES:
        raise ValueError(f"Unknown code {code!r}: choose one of {', '.join(CODES)}.")
    names = set(truss.case_names())
    if code in ASCE_SPECS:
        texts = [t for spec in ASCE_SPECS[code] for t in _expand(spec, names)]
    else:
        kinds = {}
        for n in sorted(names):
            kind = truss.load_kinds.get(n) or DEFAULT_KINDS.get(n)
            if kind is None:
                raise ValueError(f"Case {n} has no load category: set it in load_kinds "
                                 f"(permanent, A–H, snow, wind or temperature).")
            kinds[n] = kind
        annex = annex_from_dict(truss.annex)
        built = _en_uls(kinds, annex) if code == EN_ULS else _en_sls(kinds, annex)
        texts = [_text(terms) for terms in built if terms]
    return list(dict.fromkeys(texts))


def combo_text(texts: list[str]) -> str:
    """The Combination field for a list of combinations (an envelope when several)."""
    return "; ".join(texts)

"""Member checks, shared by the solver and auto-size so they can never disagree.

Allowable stress: |σ| / σ_allow. EN 1993-1-1 (steel; σ_allow is then fy, γM0 = γM1 = 1.0):
tension N / (A·fy) (6.2.3), compression N / (χ·A·fy) with χ from 6.3.1.2:
λ̄ = √(A·fy / N_cr), Φ = 0.5·[1 + α(λ̄ − 0.2) + λ̄²], χ = 1 / (Φ + √(Φ² − λ̄²)) ≤ 1.
Buckling curves (table 6.2): hot-finished tubes and boxes a, angles b, solid bars and
anything else c.
"""

from __future__ import annotations

import math

from .catalogue import CURVE_OF_FAMILY, catalogue_sections

EC3 = "EN 1993-1-1"
CODES = ("Allowable stress", EC3)
ALPHA = {"a0": 0.13, "a": 0.21, "b": 0.34, "c": 0.49, "d": 0.76}


def curve_for(section: str | None) -> str:
    if section and section.startswith(("Tube", "Box")):
        return "a"
    if section and section.startswith("Angle"):
        return "b"
    entry = catalogue_sections().get(section or "")
    return CURVE_OF_FAMILY[entry.family] if entry else "c"


def chi(lam_bar: float, curve: str) -> float:
    if lam_bar <= 0.2:
        return 1.0
    phi = 0.5 * (1 + ALPHA[curve] * (lam_bar - 0.2) + lam_bar**2)
    return min(1.0, 1 / (phi + math.sqrt(phi**2 - lam_bar**2)))


def strength_ratio(E: float, A: float, I: float, KL: float, p: float, allow: float,  # noqa: E741, N803
                   code: str, curve: str) -> float:
    """The member's stress or resistance ratio under axial force p (+ tension)."""
    if code == EC3 and p < 0:
        ncr = math.pi**2 * E * I / KL**2
        return -p / (chi(math.sqrt(A * allow / ncr), curve) * A * allow)
    return abs(p) / A / allow


def passes(E: float, A: float, I: float, KL: float, p_max: float, p_min: float,  # noqa: E741, N803
           allow: float, code: str, curve: str) -> bool:
    """Every check for the force range [p_min, p_max]: strength, Euler buckling, KL/r."""
    r = math.sqrt(I / A)
    for p in {p_max, p_min}:
        if strength_ratio(E, A, I, KL, p, allow, code, curve) > 1:
            return False
        if p < 0 and (-p > math.pi**2 * E * I / KL**2 or KL / r > 200):
            return False
    return KL / r <= 300

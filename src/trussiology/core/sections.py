"""Steel sections: the calculated library ("Custom" family members) and the catalogue
(core.catalogue). The calculated A and I come from the dimensions (sharp corners, so a little
above catalogue values for rolled shapes); I is the weakest axis, for buckling."""

from __future__ import annotations

import math
from functools import cache

from .catalogue import FAMILIES, catalogue_sections
from .units import UnitSystem


def _round(d: float) -> tuple[float, float]:
    return math.pi * d**2 / 4, math.pi * d**4 / 64


def _tube(D: float, t: float) -> tuple[float, float]:  # noqa: N803
    d = D - 2 * t
    return math.pi * (D**2 - d**2) / 4, math.pi * (D**4 - d**4) / 64


def _box(B: float, t: float) -> tuple[float, float]:  # noqa: N803
    b = B - 2 * t
    return B**2 - b**2, (B**4 - b**4) / 12


def _angle(B: float, t: float) -> tuple[float, float]:  # noqa: N803
    """Equal angle as two rectangles; I about the weak (v-v) principal axis."""
    rects = [(B, t, B / 2, t / 2), (t, B - t, t / 2, t + (B - t) / 2)]  # w, h, cx, cy
    A = sum(w * h for w, h, _, _ in rects)
    cx = sum(w * h * x for w, h, x, _ in rects) / A
    cy = sum(w * h * y for w, h, _, y in rects) / A
    ix = sum(w * h**3 / 12 + w * h * (y - cy) ** 2 for w, h, _, y in rects)
    ixy = sum(w * h * (x - cx) * (y - cy) for w, h, x, y in rects)
    return A, ix - abs(ixy)  # Ix = Iy for an equal angle


# name -> (A in mm², I in mm⁴)
SECTIONS: dict[str, tuple[float, float]] = {
    **{f"Round bar Ø{d}": _round(d) for d in (10, 12, 16, 20, 25, 32)},
    **{f"Tube {D}×{t}": _tube(D, t) for D, t in ((48.3, 3.2), (60.3, 3.2), (76.1, 3.2),
                                                 (88.9, 4.0), (114.3, 4.0))},
    **{f"Box {B}×{B}×{t}": _box(B, t) for B, t in ((40, 3), (50, 3), (60, 4), (80, 4),
                                                   (100, 5))},
    **{f"Angle L{B}×{B}×{t}": _angle(B, t) for B, t in ((40, 4), (50, 5), (60, 6), (70, 7),
                                                       (80, 8), (100, 10))},
}


CALCULATED = ("Round bar", "Tube", "Box", "Angle")  # picker families, before the catalogue


@cache
def section_dims() -> dict[str, tuple[float, float]]:
    """name -> (A, I) in mm, for the calculated library and every catalogue section."""
    return {**SECTIONS, **{n: (s.A, s.I) for n, s in catalogue_sections().items()}}


def family_of(name: str) -> str:
    """Picker family of a section name ("" for a name not in either list)."""
    if name in catalogue_sections():
        return catalogue_sections()[name].family
    return next((fam for fam in CALCULATED if name.startswith(fam)), "")


def families() -> list[str]:
    """Picker families: the calculated ones, then each catalogue family that has entries."""
    present = {s.family for s in catalogue_sections().values()}
    return [*CALCULATED, *(f for f in FAMILIES if f in present)]


def names(family: str) -> list[str]:
    """The sections of one picker family, in table order."""
    return [n for n in section_dims() if family_of(n) == family]


def section_name(A: float, I: float | None, units: UnitSystem) -> str | None:  # noqa: E741
    """The library or catalogue section with this A and I, if there is one."""
    if I is None:
        return None
    return next((name for name in section_dims() if all(
        math.isclose(a, b, rel_tol=1e-6) for a, b in zip(section_in(name, units), (A, I),
                                                          strict=True))), None)


def section_in(name: str, units: UnitSystem) -> tuple[float, float]:
    """(A, I) of a library or catalogue section in the truss's units."""
    A, I = section_dims()[name]  # noqa: E741
    k = 0.001 / units.length_in_metre  # mm -> the length unit
    return A * k**2, I * k**4

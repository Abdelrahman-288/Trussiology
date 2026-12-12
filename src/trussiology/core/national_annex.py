"""National annex parameters: partial factors and ψ factors, as one editable table.

The defaults are the EN 1990 / EN 1993 recommended values. A national annex may change
them. A project stores only the values that differ from these defaults (optional key
`annex`), so an old file or a default project is unchanged.

ψ values (EN 1990 Table A1.1) are per category: ψ0 (combination), ψ1 (frequent), ψ2
(quasi-permanent). Keys are the load categories from core.load_codes (A–H, snow, wind,
temperature).
"""

from __future__ import annotations

from dataclasses import dataclass, field, fields
from typing import Any

PSI_DEFAULT: dict[str, tuple[float, float, float]] = {
    "A": (0.7, 0.5, 0.3), "B": (0.7, 0.5, 0.3), "C": (0.7, 0.7, 0.6), "D": (0.7, 0.7, 0.6),
    "E": (1.0, 0.9, 0.8), "F": (0.7, 0.7, 0.6), "G": (0.7, 0.5, 0.3), "H": (0.0, 0.0, 0.0),
    "snow": (0.5, 0.2, 0.0), "wind": (0.6, 0.2, 0.0), "temperature": (0.6, 0.5, 0.0),
}


@dataclass
class Annex:
    gamma_G_sup: float = 1.35  # permanent, unfavourable (EN 1990 Table A1.2(B))
    gamma_G_inf: float = 1.0  # permanent, favourable (not used by the default combinations)
    gamma_Q: float = 1.5  # variable, unfavourable
    xi: float = 0.85  # reduction of unfavourable permanent in eq. 6.10b
    gamma_M0: float = 1.0  # EN 1993-1-1 cross-section resistance
    gamma_M1: float = 1.0  # EN 1993-1-1 member buckling
    gamma_M2: float = 1.25  # EN 1993-1-8 / 1993-1-1 net section at holes
    psi: dict[str, tuple[float, float, float]] = field(default_factory=lambda: dict(PSI_DEFAULT))


def from_dict(data: dict[str, Any]) -> Annex:
    """The defaults with the stored overrides applied. Unknown keys are an error."""
    names = {f.name for f in fields(Annex)}
    unknown = set(data) - names
    if unknown:
        raise ValueError(f"Unknown national annex value(s): {', '.join(sorted(unknown))}")
    annex = Annex()
    for key, value in data.items():
        if key == "psi":
            annex.psi = {**PSI_DEFAULT, **{k: (float(a), float(b), float(c))
                                           for k, (a, b, c) in value.items()}}
        else:
            setattr(annex, key, float(value))
    return annex

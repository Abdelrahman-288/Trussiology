"""Unit systems. Values are stored in the truss's own units; conversion only happens on request."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class UnitSystem:
    key: str
    force: str
    length: str
    stress: str
    area: str
    force_in_newton: float
    length_in_metre: float
    grid_minor: float
    grid_major: float
    default_E: float
    default_A: float


N_CM = UnitSystem("N·cm", "N", "cm", "N/cm²", "cm²", 1.0, 0.01, 0.5, 5.0, 2.0e7, 1.0)
N_M = UnitSystem("N·m", "N", "m", "Pa", "m²", 1.0, 1.0, 0.5, 5.0, 2.0e11, 1.0e-4)
LB_IN = UnitSystem(
    "lb·in", "lb", "in", "psi", "in²", 4.4482216152605, 0.0254, 1.0, 12.0, 30.0e6, 1.0
)

UNIT_SYSTEMS: dict[str, UnitSystem] = {u.key: u for u in (N_CM, N_M, LB_IN)}
DEFAULT_UNITS = N_CM


def unit_system(key: str) -> UnitSystem:
    try:
        return UNIT_SYSTEMS[key]
    except KeyError:
        raise ValueError(f"Unknown unit system {key!r}") from None


def factors(src: UnitSystem, dst: UnitSystem) -> tuple[float, float]:
    """(force factor, length factor) that turn a value in src units into dst units."""
    return (
        src.force_in_newton / dst.force_in_newton,
        src.length_in_metre / dst.length_in_metre,
    )

"""Common materials: E, design (allowable) stress and unit weight, in SI.

Steel: fy with γM0 = 1.0 (EN 1993-1-1). Aluminium 6061-T6: f0 = 240 MPa / γM1 = 1.1.
Timber C24: ft,0,k = 14.5 MPa × kmod 0.8 / γM 1.3 (medium-term load, service class 1/2).
Unit weights: steel 78.5, aluminium 27, timber C24 4.2 kN/m³ (420 kg/m³ mean density).
"""

from __future__ import annotations

from .units import UnitSystem

# name -> (E [Pa], allowable stress [Pa], unit weight [N/m³])
MATERIALS: dict[str, tuple[float, float, float]] = {
    "Steel S235": (210e9, 235e6, 78.5e3),
    "Steel S275": (210e9, 275e6, 78.5e3),
    "Steel S355": (210e9, 355e6, 78.5e3),
    "Aluminium 6061-T6": (70e9, 240e6 / 1.1, 27.0e3),
    "Timber C24": (11e9, 14.5e6 * 0.8 / 1.3, 4.2e3),
}


def material_in(name: str, units: UnitSystem) -> tuple[float, float, float]:
    """(E, allowable stress, unit weight) in the truss's units."""
    E, f, g = MATERIALS[name]
    stress = units.length_in_metre**2 / units.force_in_newton  # Pa -> force/length²
    return E * stress, f * stress, g * stress * units.length_in_metre

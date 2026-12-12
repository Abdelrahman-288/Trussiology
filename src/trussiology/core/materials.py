"""Common materials: E, design (allowable) stress and unit weight, in SI.

Steel: fy with γM0 = 1.0 (EN 1993-1-1). Aluminium 6061-T6: f0 = 240 MPa / γM1 = 1.1.
Timber C24: ft,0,k = 14.5 MPa × kmod 0.8 / γM 1.3 (medium-term load, service class 1/2).
Unit weights: steel 78.5, aluminium 27, timber C24 4.2 kN/m³ (420 kg/m³ mean density).

Thickness-dependent yield strength (GRADE_BANDS, EN 10025-2 and ASTM A500/A992) is given per
band of nominal thickness. Without a thickness the first band (≤ 16 mm) is used, as before.
Sources, with the status of each value, are in docs/benchmark-sources.md.
"""

from __future__ import annotations

from .units import UnitSystem

# name -> (E [Pa], allowable stress [Pa], unit weight [N/m³])
MATERIALS: dict[str, tuple[float, float, float]] = {
    "Steel S235": (210e9, 235e6, 78.5e3),
    "Steel S275": (210e9, 275e6, 78.5e3),
    "Steel S355": (210e9, 355e6, 78.5e3),
    "Steel S460": (210e9, 460e6, 78.5e3),
    # E = 29 000 ksi is the AISC 360 value; fy 50 ksi for W shapes (A992); not checked
    # against the AISC text in the session that entered it (docs/benchmark-sources.md).
    "Steel A992": (200e9, 345e6, 78.5e3),
    "Steel A500 C round": (200e9, 317e6, 78.5e3),  # 46 ksi for round HSS
    "Steel A500 C rect": (200e9, 345e6, 78.5e3),  # 50 ksi for rectangular HSS
    "Aluminium 6061-T6": (70e9, 240e6 / 1.1, 27.0e3),
    "Timber C24": (11e9, 14.5e6 * 0.8 / 1.3, 4.2e3),
}

# name -> ((band upper limit [mm], fy [MPa]), ...), thinnest band first. EN 10025-2 bands
# are 16 / 40 / 63 / 80 mm. S355 from the SteelConstruction.info steel-properties page; S460
# from the ArcelorMittal resistance-table notes. fu is not entered (not confirmed).
GRADE_BANDS: dict[str, tuple[tuple[float, float], ...]] = {
    "Steel S355": ((16, 355), (40, 345), (63, 335), (80, 325)),
    "Steel S460": ((16, 460), (40, 440), (63, 430), (80, 410)),
}


def material_in(name: str, units: UnitSystem,
                thickness_mm: float | None = None) -> tuple[float, float, float]:
    """(E, allowable stress, unit weight) in the truss's units. For a banded grade the yield
    strength is taken from the band of `thickness_mm`; a thickness beyond the table is an error."""
    E, f, g = MATERIALS[name]
    if name in GRADE_BANDS and thickness_mm is not None:
        limit, fy = next(((lim, fy) for lim, fy in GRADE_BANDS[name]
                          if thickness_mm <= lim), (0.0, 0.0))
        if not limit:
            raise ValueError(f"{name} is listed up to "
                             f"{GRADE_BANDS[name][-1][0]:g} mm thick.")
        f = fy * 1e6
    stress = units.length_in_metre**2 / units.force_in_newton  # Pa -> force/length²
    return E * stress, f * stress, g * stress * units.length_in_metre

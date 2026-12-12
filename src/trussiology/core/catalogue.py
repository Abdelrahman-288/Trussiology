"""Catalogue steel sections read from bundled CSV files, one per family (pure, no GUI).

File format (src/trussiology/data/sections/<stem>.csv): '#' lines first, with `Source:`,
`Edition:` and `Units: mm` (values as published, in mm, mm², mm³, mm⁴, mm⁶ and kg/m), then a
header row and one row per size. Every cell is filled: use 0 where the table has no value
(Iw of a closed section, r of a hollow section). `Imin` is the axis that buckles (the
weak axis, or v-v for an unequal angle); it sets A and I for the checks.

A family whose file is not there has no entries and is not offered in the section picker.
"""

from __future__ import annotations

import csv
import io
import math
from dataclasses import dataclass, field
from functools import cache
from pathlib import Path

from ..resources import resource_path

COLUMNS = ("name", "A", "Iy", "Iz", "Imin", "Wel_y", "Wpl_y", "Wel_z", "Wpl_z", "iy", "iz",
           "It", "Iw", "mass", "r")

# family -> file stem; the order is the order in the picker
FAMILIES: dict[str, str] = {
    "IPE": "ipe", "HEA": "hea", "HEB": "heb", "UPN": "upn",
    "CHS": "chs", "SHS": "shs", "RHS": "rhs",
    "Angle equal": "angle_equal", "Angle unequal": "angle_unequal",
    "AISC W": "aisc_w", "AISC HSS": "aisc_hss", "AISC L": "aisc_l",
}

# EN 1993-1-1 table 6.2 curve for flexural buckling about the axis that governs (Imin).
# Channels are not a row of table 6.2 and get the lower curve c (conservative).
CURVE_OF_FAMILY: dict[str, str] = {
    "IPE": "b", "HEA": "b", "HEB": "b", "UPN": "c",
    "CHS": "a", "SHS": "a", "RHS": "a",
    "Angle equal": "b", "Angle unequal": "b",
    "AISC W": "b", "AISC HSS": "a", "AISC L": "b",
}


@dataclass(frozen=True)
class CatalogueSection:
    name: str
    family: str
    A: float  # mm²
    I: float  # mm⁴, Imin (used for buckling and bending)
    mass: float  # kg/m
    props: dict[str, float] = field(default_factory=dict)  # every other column, as published


@dataclass(frozen=True)
class CatalogueTable:
    family: str
    source: str
    edition: str
    sections: tuple[CatalogueSection, ...]


def parse_table(text: str, family: str) -> CatalogueTable:
    """Read one family's CSV text. Raises ValueError with the line and the problem."""
    header_info: dict[str, str] = {}
    body: list[str] = []
    for line in text.splitlines():
        if line.startswith("#") and not body:
            key, _, value = line[1:].partition(":")
            header_info[key.strip().lower()] = value.strip()
        elif line.strip():
            body.append(line)
    for key in ("source", "edition", "units"):
        if not header_info.get(key):
            raise ValueError(f"{family}: the file header has no '{key.title()}:' line.")
    if header_info["units"] != "mm":
        raise ValueError(f"{family}: the units must be 'mm' (got {header_info['units']!r}).")
    reader = csv.reader(io.StringIO("\n".join(body)))
    header = next(reader, [])
    if tuple(header) != COLUMNS:
        raise ValueError(f"{family}: the header row must be {', '.join(COLUMNS)}.")
    sections: list[CatalogueSection] = []
    names: set[str] = set()
    for line_no, cells in enumerate(reader, start=2):
        if len(cells) != len(COLUMNS):
            raise ValueError(f"{family} row {line_no}: expected {len(COLUMNS)} cells.")
        row = dict(zip(COLUMNS, cells, strict=True))
        name = row["name"].strip()
        where = f"{family} row {line_no} ({name or 'no name'})"
        if not name or name in names:
            raise ValueError(f"{where}: the name is blank or repeated.")
        names.add(name)
        try:
            v = {c: float(row[c]) for c in COLUMNS[1:]}
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{where}: every value must be a number.") from exc
        if any(not math.isfinite(x) for x in v.values()):
            raise ValueError(f"{where}: values must be finite.")
        if min(v["A"], v["Iy"], v["Iz"], v["Imin"], v["Wel_y"], v["Wpl_y"], v["Wel_z"],
               v["Wpl_z"], v["mass"]) <= 0 or min(v["It"], v["Iw"], v["r"]) < 0:
            raise ValueError(f"{where}: A, I, W and mass must be positive; It, Iw, r ≥ 0.")
        if v["Imin"] > max(v["Iy"], v["Iz"]) * (1 + 1e-9):
            raise ValueError(f"{where}: Imin is larger than the other axes.")
        for axis, I_ in (("y", v["Iy"]), ("z", v["Iz"])):  # i = √(I/A), to the published rounding
            i_pub = v["iy" if axis == "y" else "iz"]
            if abs(i_pub - math.sqrt(I_ / v["A"])) > 0.03 * i_pub:
                raise ValueError(f"{where}: i_{axis} does not match √(I/A).")
        sections.append(CatalogueSection(name, family, v["A"], v["Imin"], v["mass"],
                                         {c: x for c, x in v.items()
                                          if c not in ("A", "Imin", "mass")}))
    return CatalogueTable(family, header_info["source"], header_info["edition"],
                          tuple(sections))


def table_path(family: str) -> Path:
    return resource_path("src", "trussiology", "data", "sections", f"{FAMILIES[family]}.csv")


@cache
def tables() -> dict[str, CatalogueTable]:
    """Every family whose file is in the bundle, parsed once (cache_clear() to reload)."""
    out: dict[str, CatalogueTable] = {}
    for family in FAMILIES:
        path = table_path(family)
        if path.is_file():
            out[family] = parse_table(path.read_text(encoding="utf-8"), family)
    names = [s.name for t in out.values() for s in t.sections]
    if len(names) != len(set(names)):
        raise ValueError("A section name is used in two catalogue families.")
    return out


@cache
def catalogue_sections() -> dict[str, CatalogueSection]:
    return {s.name: s for t in tables().values() for s in t.sections}


def reload() -> None:
    """Forget the parsed files (tests, or after a file changes)."""
    from .sections import section_dims

    tables.cache_clear()
    catalogue_sections.cache_clear()
    section_dims.cache_clear()

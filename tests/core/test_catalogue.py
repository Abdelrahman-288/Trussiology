"""Catalogue files, the section picker's families, groups in auto-size and material bands.

The numbers in SAMPLE are invented test values for the parser (i = √(I/A) holds). They are
not catalogue data; no family is entered in the bundle yet (docs/verification.md)."""

import pytest

from trussiology.core import catalogue
from trussiology.core.catalogue import COLUMNS, FAMILIES, parse_table, tables
from trussiology.core.checks import curve_for
from trussiology.core.materials import material_in
from trussiology.core.sections import families, family_of, names, section_in, section_name
from trussiology.core.units import N_CM

HEADER = "# Source: test fixture\n# Edition: none\n# Units: mm\n"
ROW = "T-1,1000,10000000,2000000,2000000,100000,120000,30000,40000,100,44.72,5000,0,7.85,8"
ROW2 = "T-2,500,1000000,100000,100000,10000,12000,3000,4000,44.72,14.14,300,0,3.9,6"


def sample(extra: str = "") -> str:
    return HEADER + ",".join(COLUMNS) + "\n" + ROW + "\n" + ROW2 + "\n" + extra


def test_parse_reads_header_values_and_props():
    t = parse_table(sample(), "IPE")
    assert (t.family, t.source, t.edition) == ("IPE", "test fixture", "none")
    s = t.sections[0]
    assert (s.name, s.A, s.I, s.mass) == ("T-1", 1000.0, 2000000.0, 7.85)
    assert s.props["Wel_y"] == 100000.0 and s.props["r"] == 8.0 and "A" not in s.props


@pytest.mark.parametrize("text, problem", [
    (sample().replace("# Source: test fixture\n", ""), "'Source:'"),
    (sample().replace("# Units: mm", "# Units: cm"), "must be 'mm'"),
    (sample().replace(",".join(COLUMNS), "name,A,Iy"), "header row must be"),
    (sample().replace(ROW2, "T-1,500,1,1,1,1,1,1,1,1,1,1,1,1,1"), "repeated"),
    (sample().replace(ROW, ROW.replace(",1000,", ",x,")), "must be a number"),
    (sample().replace(ROW, ROW.replace(",1000,", ",-1000,")), "positive"),
    (sample().replace(ROW, ROW.replace(",100,44.72", ",300,44.72")), "i_y does not match"),
    (sample().replace(ROW, ROW.replace("2000000,2000000", "2000000,20000000")
                      .replace(",100,44.72", ",100,44.72")), "Imin is larger"),
    (sample().replace(ROW, "T-3,1000,1,2"), "expected 15 cells"),
])
def test_bad_files_are_refused_with_the_reason(text, problem):
    with pytest.raises(ValueError, match=problem):
        parse_table(text, "IPE")


def test_bundled_files_parse_and_use_known_families():
    assert set(tables()) <= set(FAMILIES)  # every bundled file is read by tables()


@pytest.fixture
def fake_catalogue(monkeypatch):
    """One fake IPE table in the caches, so the picker and the lookups see it."""
    table = parse_table(sample(), "IPE")

    def fake() -> dict[str, catalogue.CatalogueTable]:
        return {"IPE": table}
    fake.cache_clear = lambda: None  # type: ignore[attr-defined]
    monkeypatch.setattr(catalogue, "tables", fake)
    catalogue.reload()
    yield table
    monkeypatch.undo()
    catalogue.reload()


def test_catalogue_sections_join_the_picker_and_the_lookups(fake_catalogue):
    assert "IPE" in families() and names("IPE") == ["T-1", "T-2"]
    assert family_of("T-1") == "IPE" and family_of("Tube 48.3×3.2") == "Tube"
    assert family_of("Custom") == ""
    A, I = section_in("T-1", N_CM)  # noqa: N806
    assert (A, I) == pytest.approx((10.0, 2000000.0 * 0.1**4))  # mm → cm
    assert section_name(A, I, N_CM) == "T-1"
    assert curve_for("T-1") == "b" and curve_for("Round bar Ø10") == "c"


def test_empty_families_are_not_offered_and_calculated_ones_are_unchanged():
    if tables():  # a family has been entered: the empty-list rule covers the rest
        pytest.skip("catalogue data is bundled")
    assert families() == ["Round bar", "Tube", "Box", "Angle"]
    assert names("IPE") == []


def test_banded_grades_take_the_yield_of_the_thickness():
    E, f16, _ = material_in("Steel S355", N_CM)
    _, f40, _ = material_in("Steel S355", N_CM, 30.0)
    assert (f16, f40) == pytest.approx((35500.0, 34500.0))  # N/cm², S355 ≤ 16 and 16–40 mm
    _, f_460, _ = material_in("Steel S460", N_CM, 80.0)
    assert f_460 == pytest.approx(41000.0)
    with pytest.raises(ValueError, match="listed up to 80 mm"):
        material_in("Steel S355", N_CM, 100.0)


def test_new_grades_have_their_published_yield_strength():
    assert material_in("Steel A992", N_CM)[1] == pytest.approx(34500.0)  # 50 ksi = 345 MPa
    assert material_in("Steel A500 C round", N_CM)[1] == pytest.approx(31700.0)  # 46 ksi
    assert material_in("Steel A500 C rect", N_CM)[1] == pytest.approx(34500.0)  # 50 ksi

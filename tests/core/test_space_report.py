"""The 3D report: the take-off totals, the sheets, and the Excel and PDF files written from them."""

from trussiology.core import space
from trussiology.core.space_report import report_sheets, takeoff_rows
from trussiology.core.xlsx import write_xlsx
from trussiology.plotting.space_report_pdf import write_space_pdf

TEXT = (  # a tripod: node 3 hangs from three pinned supports, so the model is stable
    "node 1 0 0 0 fix=pin\nnode 2 300 0 0 fix=pin\nnode 3 150 0 200 load=0,0,-1000,0,0,0\n"
    "node 4 150 100 0 fix=pin\n"
    "member 1 1 3 2e7 2 section=S1 gamma=0.01\n"
    "member 2 2 3 2e7 2 section=S1 gamma=0.01\n"
    "member 3 4 3 2e7 2 section=S2 gamma=0.02\n"
)


def test_takeoff_totals_length_and_weight_per_section():
    model = space.parse(TEXT)
    rows = {r[0]: r for r in takeoff_rows(model)[1:]}
    bar = 250.0  # node 3 to a support: sqrt(150² + 200²)
    assert rows["S1"][1] == 2
    assert abs(rows["S1"][2] - 2 * bar) < 1e-9
    assert abs(rows["S1"][3] - 0.01 * 2 * 2 * bar) < 1e-9  # gamma · A · L
    s2 = (100.0**2 + 200.0**2) ** 0.5
    assert rows["S2"][1] == 1 and abs(rows["S2"][2] - s2) < 1e-9
    assert abs(rows["S2"][3] - 0.02 * 2 * s2) < 1e-9


def test_report_sheets_have_forces_and_reactions_only_once_solved(tmp_path):
    model = space.parse(TEXT)
    names = [name for name, _rows in report_sheets(model, None)]
    assert names == ["Nodes", "Members", "Take-off"]
    result = space.solve(model)
    names = [name for name, _rows in report_sheets(model, result)]
    assert names == ["Nodes", "Members", "Forces", "Reactions", "Take-off"]
    xlsx = tmp_path / "report.xlsx"
    write_xlsx(xlsx, report_sheets(model, result))
    assert xlsx.read_bytes()[:2] == b"PK"  # an Office Open XML package is a zip file
    pdf = tmp_path / "report.pdf"
    write_space_pdf(pdf, "Test: 3D report", report_sheets(model, result))
    assert pdf.read_bytes()[:4] == b"%PDF"

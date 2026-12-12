from trussiology.core.solver import solve
from trussiology.plotting.truss_plot import figure


def test_plot_saves_png(example1, tmp_path):
    fig = figure(example1, solve(example1))
    fig.savefig(tmp_path / "p.png")
    assert (tmp_path / "p.png").stat().st_size > 1000


def test_pdf_report(example1, example2, tmp_path):
    from trussiology.plotting.report_pdf import write_pdf

    for k, truss in enumerate((example1, example2)):
        path = tmp_path / f"r{k}.pdf"
        write_pdf(truss, solve(truss), path)
        data = path.read_bytes()
        assert data[:5] == b"%PDF-"
        assert data.count(b"/Type /Page") >= 4  # the /Pages tree plus at least 3 pages


def test_pdf_with_some_parts_and_a_logo(tmp_path):
    from pathlib import Path

    from trussiology.core.model import Truss
    from trussiology.core.solver import solve
    from trussiology.core.templates import make
    from trussiology.plotting.report_pdf import write_pdf

    t = Truss()
    make("Pratt", 12, 3, 6, 2e7, 1.0, t)
    t.nodes[3].Fy = -10.0
    logo = Path(__file__).resolve().parents[1] / "assets" / "icon" / "trussiology.png"
    out = tmp_path / "r.pdf"
    write_pdf(t, solve(t), out, parts={"members"}, logo=str(logo))
    small = out.stat().st_size
    write_pdf(t, solve(t), out)
    assert 0 < small < out.stat().st_size  # fewer sections, smaller file

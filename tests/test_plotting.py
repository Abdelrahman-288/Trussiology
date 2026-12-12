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

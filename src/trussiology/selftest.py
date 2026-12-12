"""Packaged-app check (used for the clean-machine test): python -m trussiology --self-test OUT.

Opens the real window, loads the bundled example 1, solves it, draws a small truss with the
same calls the tools use, saves it, reopens it, and writes PASS/FAIL lines to OUT.
"""

from __future__ import annotations

import tempfile
import traceback
from pathlib import Path


def run(out: str) -> int:
    lines: list[str] = []

    def check(name: str, ok: bool) -> None:
        lines.append(f"{'PASS' if ok else 'FAIL'} {name}")

    try:
        from .core.model import Support
        from .gui.app import MainWindow
        from .persistence.project_file import load
        from .resources import resource_path

        app = MainWindow()
        app.update()
        check("open examples/example1.json",
              app.open_path(resource_path("examples", "example1.json"), example=True))
        app.run_analysis()
        app.update()
        check("solve example 1: u2 = 8.28 × 10⁻⁴ cm",
              app.drawer.cards["u"].cget("text") == "8.28 × 10⁻⁴ cm")

        app.load_truss(app.truss.__class__(), None, "New project")
        app.add_node(0, 0)
        app.add_node(10, 0)
        app.add_node(5, 5)
        for i, j in ((1, 2), (2, 3), (3, 1)):
            app.canvas.chain = i
            node = app.truss.node(j)
            app.canvas.member_click(node, None)  # type: ignore[arg-type]
        app.edit(lambda t: setattr(t.node(1), "support", Support.NORMAL))
        app.edit(lambda t: setattr(t.node(2), "support", Support.ROLLER_Y))
        app.set_load(3, 0, -100)
        app.run_analysis()
        app.update()
        check("draw and solve a small truss",
              app.result is not None and len(app.truss.members) == 3)

        folder = Path(tempfile.mkdtemp(prefix="trussiology-selftest-"))
        app.path = folder / "drawn.json"
        check("save project", app.save())
        drawn = app.truss
        check("reopen project", app.open_path(folder / "drawn.json") and load(app.path) == drawn)
        from .core.solver import solve
        from .plotting.report_pdf import write_pdf

        pdf = folder / "report.pdf"
        write_pdf(app.truss, solve(app.truss), pdf)
        check("export PDF report", pdf.read_bytes()[:5] == b"%PDF-" and pdf.stat().st_size > 10000)
        app.set_tab("Stiffness matrix")
        app.run_analysis()
        app.set_tab("Stiffness matrix")
        app.update()
        check("stiffness matrix tab", len(app.panel.cards) == 4)
        app.destroy()
    except Exception:
        lines.append("FAIL exception\n" + traceback.format_exc())
    Path(out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if lines and all(x.startswith("PASS") for x in lines) else 1

"""The 3D report as a PDF: each sheet as aligned text, on as many A4 pages as it needs.
Plain matplotlib (no new dependency), so it works wherever the 2D report does."""

from __future__ import annotations

from pathlib import Path

from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure

from ..core.formatting import num
from ..core.xlsx import Sheet

LINES_PER_PAGE = 56


def _cell(c: object) -> str:
    if c is None:
        return ""
    if isinstance(c, float):
        return num(c)
    return str(c)


def write_space_pdf(path: Path | str, title: str, sheets: list[Sheet]) -> None:
    lines: list[str] = []
    for name, rows in sheets:
        lines += [name, ""]
        if rows:
            widths = [
                max(len(_cell(r[k])) for r in rows if k < len(r)) for k in range(len(rows[0]))
            ]
            for row in rows:
                lines.append("  ".join(_cell(c).ljust(widths[k]) for k, c in enumerate(row)))
        lines.append("")
    with PdfPages(path) as pdf:
        for start in range(0, max(len(lines), 1), LINES_PER_PAGE):
            fig = Figure(figsize=(8.27, 11.69))
            body = "\n".join(lines[start : start + LINES_PER_PAGE])
            fig.text(0.06, 0.96, title if start == 0 else f"{title} (continued)", fontsize=12)
            fig.text(0.06, 0.92, body, family="monospace", fontsize=7.5, va="top")
            pdf.savefig(fig)

"""Write docs/verification-manual.pdf from the benchmark tests (nothing is typed by hand).

Runs tests/core/test_benchmarks.py. Every test marked `verify` contributes its title, source,
docstring and the expected and computed values that `bench.check` recorded in that run.

    .venv\\Scripts\\python scripts\\make_verification_manual.py

Exit code 1 if a benchmark fails (the PDF is still written, with the failure marked).
"""

from __future__ import annotations

import datetime
import sys
import textwrap
from dataclasses import dataclass, field
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pytest  # noqa: E402
from matplotlib.backends.backend_pdf import PdfPages  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tests.bench import RESULTS, Row  # noqa: E402

from trussiology import __version__  # noqa: E402

TESTS = ROOT / "tests" / "core" / "test_benchmarks.py"
OUT = ROOT / "docs" / "verification-manual.pdf"
GREEN, GREY, RED = "#13855F", "#555555", "#B3261E"


class Collect:
    """pytest plugin: the marker (title, source, docstring) of each test and its outcome."""

    def __init__(self) -> None:
        self.meta: dict[str, tuple[dict[str, str], str]] = {}
        self.outcome: dict[str, str] = {}

    def pytest_collection_finish(self, session: pytest.Session) -> None:
        for item in session.items:
            marker = item.get_closest_marker("verify")
            if marker is not None:
                doc = " ".join((item.obj.__doc__ or "").split())
                self.meta[item.nodeid] = (dict(marker.kwargs), doc)

    def pytest_runtest_logreport(self, report: pytest.TestReport) -> None:
        if report.when == "call":
            self.outcome[report.nodeid] = report.outcome


@dataclass
class Problem:
    title: str
    source: str
    description: str
    rows: list[Row] = field(default_factory=list)
    passed: bool = True  # False if any test of this problem failed or did not run


def group(collect: Collect) -> list[Problem]:
    """One problem per title; parametrised cases (e.g. three angles) share one table."""
    problems: dict[str, Problem] = {}
    for nodeid, (marker, doc) in collect.meta.items():
        p = problems.setdefault(marker["title"], Problem(marker["title"], marker["source"], doc))
        p.rows += RESULTS.get(nodeid, [])
        p.passed &= collect.outcome.get(nodeid) == "passed"
    return list(problems.values())


def fmt(x: float) -> str:
    return "0" if x == 0 else f"{x:.6g}"


def wrap(text: str, width: int) -> list[str]:
    return textwrap.wrap(text, width)


class Sheet:
    """A4 pages drawn with matplotlib's PDF backend; a new page starts when one is full."""

    BOTTOM = 0.07

    def __init__(self, pdf: PdfPages) -> None:
        self.pdf = pdf
        self.pages = 0
        self.fig: plt.Figure | None = None
        self.y = 0.0
        self.new()

    def new(self) -> None:
        self.flush()
        self.fig = plt.figure(figsize=(8.27, 11.69))  # A4 portrait
        self.y = 0.94

    def flush(self) -> None:
        if self.fig is None:
            return
        self.pages += 1
        self.fig.text(0.5, 0.03, f"Trussiology verification manual · page {self.pages}",
                      fontsize=8, color=GREY, ha="center")
        self.pdf.savefig(self.fig)
        plt.close(self.fig)
        self.fig = None

    def room(self, height: float) -> None:
        if self.y - height < self.BOTTOM:
            self.new()

    def text(self, x: float, y: float, s: str, **kw: object) -> None:
        assert self.fig is not None
        self.fig.text(x, y, s, **kw)  # type: ignore[arg-type]

    def rule(self, y: float) -> None:
        assert self.fig is not None
        self.fig.add_artist(Line2D([0.06, 0.94], [y, y], transform=self.fig.transFigure,
                                   color="#bbbbbb", linewidth=0.6))


ROW_H = 0.0165  # height of one line of table text, in figure fractions
COLS = {"quantity": 0.06, "unit": 0.41, "expected": 0.56, "computed": 0.67,
        "difference": 0.78, "relative": 0.87, "result": 0.93}


def table_row(sheet: Sheet, y: float, r: Row | None, head: bool = False) -> None:
    """One row of a check table. `r` is None for the header."""
    size, weight = (7.5, "bold") if head else (8, "normal")
    if r is None:
        cells = {"quantity": "Quantity", "unit": "Unit", "expected": "Expected",
                 "computed": "Computed", "difference": "Difference", "relative": "Diff. %",
                 "result": "Result"}
        lines = ["Quantity"]
        ok = None
    else:
        lines = wrap(r.quantity, 50)
        diff = r.computed - r.expected
        ok = _row_ok(r)
        ch = "≤ " if r.kind == "≤" else ""
        cells = {"unit": r.unit, "expected": ch + fmt(r.expected), "computed": fmt(r.computed),
                 "difference": "—" if r.kind == "≤" else f"{diff:+.3g}",
                 "relative": "—" if r.kind == "≤" or r.expected == 0
                 else f"{diff / r.expected * 100:+.2g} %",
                 "result": "pass" if ok else "FAIL"}
    for k, col in COLS.items():
        if k == "quantity":
            for i, line in enumerate(lines):
                sheet.text(col, y - i * ROW_H, line, fontsize=size, weight=weight, va="top")
        elif k in cells:
            color = RED if k == "result" and ok is False else "#222222"
            sheet.text(col, y, cells[k], fontsize=size, weight=weight, va="top",
                       ha="left" if k == "unit" else "right", color=color)


def row_height(r: Row | None) -> float:
    return (len(wrap(r.quantity, 50)) if r else 1) * ROW_H + 0.008


def draw_cover(sheet: Sheet, problems: list[Problem]) -> None:
    sheet.text(0.07, 0.955, "Trussiology", fontsize=24, weight="bold", color=GREEN, va="top")
    sheet.text(0.07, 0.928, f"Verification manual  ·  version {__version__}  ·  "
               f"{datetime.date.today():%d %B %Y}", fontsize=11, color=GREY, va="top")
    intro = (
        "Each problem below is a benchmark test in tests/core/test_benchmarks.py. The expected "
        "value is the closed-form or published result named under the problem. The computed "
        "value is what the solver returned in the same test run. The difference is computed "
        "minus expected. A row passes when the values agree within the tolerance of its check "
        "(relative, or absolute where the expected value is zero); a ≤ row passes when the "
        "computed value is at or below the limit. The manual is written by "
        "scripts/make_verification_manual.py from those tests, so it cannot drift from them.")
    lines = wrap(intro, 105)
    for i, line in enumerate(lines):
        sheet.text(0.07, 0.885 - i * 0.017, line, fontsize=9, color="#222222", va="top")
    y = 0.885 - len(lines) * 0.017 - 0.012
    n_checks = sum(len(p.rows) for p in problems)
    n_ok = sum(1 for p in problems for r in p.rows if _row_ok(r))
    sheet.text(0.07, y, f"{len(problems)} problems, {n_checks} checks, {n_ok} passing.",
               fontsize=10, weight="bold", va="top")
    y -= 0.04
    sheet.text(0.07, y, "Index", fontsize=11, weight="bold", color=GREEN, va="top")
    y -= 0.025
    for n, p in enumerate(problems, 1):
        sheet.text(0.07, y, f"{n}. {p.title}", fontsize=9, va="top")
        sheet.text(0.82, y, "pass" if p.passed else "FAIL", fontsize=9, va="top", ha="right",
                   color=GREEN if p.passed else RED, weight="bold")
        y -= 0.0185
    note = ("Sources are the textbooks and standards named under each problem. Where no closed "
            "form or published value exists for a case, no benchmark is written, so no reference "
            "value is invented. NAFEMS benchmarks are not used: their documents are not "
            "available to the authors.")
    for i, line in enumerate(wrap(note, 115)):
        sheet.text(0.07, y - 0.02 - i * 0.015, line, fontsize=8, color=GREY, va="top")


def _row_ok(r: Row) -> bool:
    if r.kind == "≤":
        return r.computed <= r.expected
    return abs(r.computed - r.expected) <= max(r.rel * abs(r.expected), r.abs_tol)


def draw_problem(sheet: Sheet, n: int, p: Problem) -> None:
    src = wrap("Source: " + p.source, 115)
    desc = wrap(p.description, 115)
    head_h = 0.03 + (len(src) + len(desc)) * 0.0165 + 0.02 + 0.02
    sheet.room(head_h + row_height(p.rows[0] if p.rows else None))
    sheet.text(0.06, sheet.y, f"{n}. {p.title}", fontsize=12, weight="bold", color=GREEN,
               va="top")
    sheet.text(0.94, sheet.y, "pass" if p.passed else "FAIL", fontsize=10, weight="bold",
               va="top", ha="right", color=GREEN if p.passed else RED)
    sheet.y -= 0.03
    for line in src:
        sheet.text(0.06, sheet.y, line, fontsize=8.5, color=GREY, va="top")
        sheet.y -= 0.0165
    for line in desc:
        sheet.text(0.06, sheet.y, line, fontsize=8.5, color="#222222", va="top")
        sheet.y -= 0.0165
    sheet.y -= 0.012
    table_row(sheet, sheet.y, None, head=True)
    sheet.y -= ROW_H + 0.004
    sheet.rule(sheet.y)
    sheet.y -= 0.006
    for r in p.rows:
        sheet.room(row_height(r))
        table_row(sheet, sheet.y, r)
        sheet.y -= row_height(r)
    sheet.y -= 0.025


def main() -> int:
    collect = Collect()
    code = pytest.main(["-q", "-p", "no:cacheprovider", str(TESTS)], plugins=[collect])
    problems = group(collect)
    if not problems:
        print("No benchmark is marked `verify`; nothing written.")
        return 1
    with PdfPages(OUT) as pdf:
        sheet = Sheet(pdf)
        draw_cover(sheet, problems)
        for n, p in enumerate(problems, 1):
            draw_problem(sheet, n, p)
        sheet.flush()
    n_ok = sum(1 for p in problems if p.passed)
    print(f"Wrote {OUT}: {len(problems)} problems, {n_ok} passed.")
    return 0 if code == 0 and n_ok == len(problems) else 1


if __name__ == "__main__":
    raise SystemExit(main())

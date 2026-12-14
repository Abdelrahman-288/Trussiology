"""Problem sheet tutor: open a PDF exercise sheet, go through its problems one by one.
"Solve and explain" reads the problem's figure (core.figure_reader: no AI, nothing sent
anywhere), draws it on the main canvas, and writes a guide: what is asked, the rules, every
step, and the app's answer against the sheet's. Each problem keeps its own drawing, which the
student can correct on the canvas before solving again."""

from __future__ import annotations

import base64
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from ..core.figure_reader import FigureRead, draft_from_figure, guess_values, read_figure
from ..core.formatting import num
from ..core.model import Truss
from ..core.results import SolveError
from ..core.sheet import Problem, Sheet, read_sheet
from ..core.sheet_rules import (
    RULES,
    compare,
    determinant,
    loads_from_displacements,
    truss_from_draft,
)
from ..core.solver import solve
from . import theme
from .files import ask_open

if TYPE_CHECKING:
    from .app import MainWindow

FIGURE_W = 330  # figure width in the window, pixels


class SheetTutor(tk.Toplevel):
    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.app = app
        self.title("Problem sheet tutor")
        self.geometry("1180x640")
        self.sheet: Sheet | None = None
        self.index = 0
        self.models: dict[int, Truss] = {}  # problem number -> its drawing
        self.solved: set[int] = set()
        self.values: dict[int, str] = {}  # problem number -> its values line
        self.reads: dict[int, FigureRead] = {}  # problem number -> its figure, read
        self.built: dict[int, str] = {}  # problem number -> the values its drawing was built with
        self._figure: tk.PhotoImage | None = None  # kept, or Tk drops the image

        bar = ttk.Frame(self, padding=(10, 8))
        bar.pack(fill="x")
        ttk.Label(bar, text="Problem sheet tutor", font=theme.HEADING).pack(side="left")
        self.sheet_name = ttk.Label(bar, style="Secondary.TLabel")
        self.sheet_name.pack(side="left", padx=12)
        ttk.Button(bar, text="Next ▶", command=lambda: self.go(self.index + 1)).pack(side="right")
        ttk.Button(bar, text="◀ Previous", command=lambda: self.go(self.index - 1)
                   ).pack(side="right", padx=4)
        ttk.Button(bar, text="Open sheet…", command=self.open_sheet).pack(side="right", padx=4)

        body = ttk.Frame(self)
        body.pack(fill="both", expand=True)
        self.problems = tk.Listbox(body, width=17, activestyle="none", exportselection=False)
        self.problems.configure(background=theme.P["field"], foreground=theme.P["text"],
                                selectbackground=theme.P["accent"], font=theme.UI, relief="flat",
                                highlightthickness=1, highlightbackground=theme.P["border"])
        self.problems.pack(side="left", fill="y", padx=(10, 0), pady=(0, 10))
        self.problems.bind("<<ListboxSelect>>", self._picked)

        mid = ttk.Frame(body, padding=(10, 0), width=FIGURE_W + 20)
        mid.pack(side="left", fill="y", pady=(0, 10))
        self.figure = ttk.Label(mid)
        self.figure.pack(anchor="w")
        self.text = tk.Text(mid, width=44, height=12, wrap="word")
        theme.style_text(self.text)
        self.text.pack(fill="both", expand=True, pady=6)
        self.answer = ttk.Label(mid, wraplength=FIGURE_W, justify="left")
        self.answer.pack(anchor="w")
        given = ttk.Frame(mid)
        given.pack(fill="x", pady=(6, 0))
        ttk.Label(given, text="Values from the figure (the numbers printed in the picture)"
                  ).pack(anchor="w")
        self.values_entry = ttk.Entry(given)
        self.values_entry.pack(fill="x", pady=(0, 4))
        ttk.Label(given, text="Given displacements (node: u, v; …)").pack(anchor="w")
        self.given = ttk.Entry(given)
        self.given.pack(fill="x")
        buttons = ttk.Frame(mid)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="Solve and explain", style="Primary.TButton",
                   command=self.explain).pack(fill="x")

        right = ttk.Frame(body, padding=(0, 0, 10, 10))
        right.pack(side="left", fill="both", expand=True)
        ttk.Label(right, text="Guide", font=theme.HEADING).pack(anchor="w")
        self.guide = tk.Text(right, wrap="none")  # matrices stay in columns
        theme.style_text(self.guide)
        scroll = ttk.Scrollbar(right, command=self.guide.yview)
        across = ttk.Scrollbar(right, orient="horizontal", command=self.guide.xview)
        self.guide.configure(yscrollcommand=scroll.set, xscrollcommand=across.set)
        scroll.pack(side="right", fill="y")
        across.pack(side="bottom", fill="x")
        self.guide.pack(fill="both", expand=True)
        self._write(self.guide, "Open a PDF problem sheet to start. For each problem press "
                    "Solve and explain: the app reads the figure, draws it on the canvas and "
                    "solves it step by step.")
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.after(50, self.open_sheet)

    # --- the sheet and its problems ---------------------------------------------------------

    def open_sheet(self) -> None:
        path = ask_open(self, [("PDF problem sheet", "*.pdf")])
        if not path:
            return
        try:
            sheet = read_sheet(path)
        except Exception as exc:  # pypdf raises many kinds for a damaged or locked file
            messagebox.showerror("Problem sheet", f"Cannot read this PDF:\n{exc}", parent=self)
            return
        if not sheet.problems:
            messagebox.showinfo("Problem sheet", "No 'Problem 1.', 'Problem 2.' … headings were "
                                "found in this PDF's text (a scanned sheet has no text).",
                                parent=self)
            return
        if not self.app.confirm_discard():
            return
        self.sheet, self.models, self.solved, self.index = sheet, {}, set(), 0
        self.values, self.reads, self.built = {}, {}, {}
        self.sheet_name.configure(text=sheet.title or Path(path).name)
        self._fill_list()
        self.show(0)

    def _fill_list(self) -> None:
        assert self.sheet is not None
        self.problems.delete(0, "end")
        for p in self.sheet.problems:
            mark = "✓ " if p.number in self.solved else "   "
            self.problems.insert("end", f"{mark}Problem {p.number}{' (3D)' if p.space else ''}")

    def _picked(self, _event: object) -> None:
        sel = self.problems.curselection()
        if sel and sel[0] != self.index:
            self.go(sel[0])

    @property
    def problem(self) -> Problem | None:
        return self.sheet.problems[self.index] if self.sheet else None

    def go(self, index: int) -> None:
        if self.sheet is None or not 0 <= index < len(self.sheet.problems):
            return
        self._keep_drawing()
        self.show(index)

    def _keep_drawing(self) -> None:
        if self.problem is not None:
            self.values[self.problem.number] = self.values_entry.get()
            if self.app.truss.nodes:
                self.models[self.problem.number] = self.app.truss

    def show(self, index: int) -> None:
        assert self.sheet is not None
        self.index = index
        p = self.sheet.problems[index]
        self.problems.selection_clear(0, "end")
        self.problems.selection_set(index)
        self.problems.see(index)
        self._show_figure(p.figures[0] if p.figures else None)
        self._write(self.text, p.text)
        self.answer.configure(text=f"Sheet answer: {p.answer}" if p.answer else
                              "The sheet prints no answer for this problem.")
        self.given.delete(0, "end")
        self.values_entry.delete(0, "end")
        self.values_entry.insert(0, self.values.get(p.number) or guess_values(p.text))
        model = self.models.get(p.number) or Truss(name=f"Problem {p.number}",
                                                   units=self.app.truss.units)
        self.app.load_truss(model, None, f"Problem {p.number}")
        self._write(self.guide, self._asked(p) + (
            "\n\nThis is a space (3D) truss: draw it in the 3D tab, whose results list u, v, w "
            "and the forces. The rules above apply with a third direction cosine."
            if p.space else "\n\nPress Solve and explain: the app reads the figure, draws it on "
            "the canvas and solves it. Type the numbers printed in the picture (lengths, loads) "
            "in Values from the figure; '?' marks the ones still needed."))

    def _show_figure(self, png: bytes | None) -> None:
        if png is None:
            self._figure = None
            self.figure.configure(image="", text="(no figure on this page)")
            return
        img = tk.PhotoImage(master=self, data=base64.b64encode(png).decode("ascii"))
        step = max(1, -(-img.width() // FIGURE_W))  # whole-number shrink to fit the width
        self._figure = img.subsample(step, step) if step > 1 else img
        self.figure.configure(image=self._figure, text="")

    # --- the guide --------------------------------------------------------------------------

    @staticmethod
    def _asked(p: Problem) -> str:
        lines = [f"Problem {p.number}: what is asked"]
        lines += [f"  {k}. {t}" for k, t in p.parts] or ["  " + ", ".join(p.kinds or ["solve"])]
        if p.kinds:
            lines.append("\nRules used")
            lines += [f"• {RULES[k]}" for k in p.kinds]
        return "\n".join(lines)

    def explain(self) -> None:
        p = self.problem
        if p is None:
            return
        parts = [self._asked(p)]
        line = self.values_entry.get()
        self.values[p.number] = line
        built = self.built.get(p.number)
        if not p.space and (not self.app.truss.members or built not in (None, line)):
            report = self._from_figure(p, line)  # an empty canvas, or the values changed
            if report is None:
                return
            parts.append(report)
        truss = self.app.truss
        if not truss.members:
            messagebox.showinfo("Solve and explain", "Draw this space truss in the 3D tab; "
                                "the figure reader is for plane trusses.", parent=self)
            return
        values: list[float] = []
        try:
            if "determinant" in p.kinds:
                parts.append("Is K invertible?\n" + determinant(truss)[2])
            given = self._given()
            if given:
                truss, how = loads_from_displacements(truss, given)
                parts.append("Loads from the given displacements\n" + how)
                values += [f for n in truss.nodes for f in (n.Fx, n.Fy)]
            res = solve(truss)
        except (ValueError, SolveError) as exc:
            parts.append(f"The solve stops here:\n{exc}")
            self._write(self.guide, "\n\n".join(parts))
            return
        parts += [f"{title}\n{body}" for title, body in res.steps]
        u = [x for n in truss.nodes for x in res.u.get(n.id, (0.0, 0.0))]
        values += u + list(res.P.values()) + list(res.sigma.values())
        values += [r for xy in res.R.values() for r in xy]
        units = truss.units
        parts.append("Answer\n" + "\n".join(
            [f"  Node {nid}: u = {num(a)}, v = {num(b)} {units.length}"
             for nid, (a, b) in res.u.items()]
            + [f"  Element {k}: P = {num(f)} {units.force}, σ = {num(res.sigma[k])} "
               f"{units.stress}" for k, f in res.P.items()]))
        if p.answer:
            found, total = compare(p.answer, values)
            verdict = ("✓ Matches the sheet" if found == total else
                       f"{found} of {total} of the sheet's numbers match: check the drawing, "
                       "the units and the supports against the figure")
            parts.append(f"Sheet answer: {p.answer}\n{verdict}")
        self._write(self.guide, "\n\n".join(parts))
        self.solved.add(p.number)
        self._fill_list()
        self.problems.selection_set(self.index)

    def _given(self) -> dict[int, tuple[float, float]]:
        """'2: 0.001, -0.002; 3: 0, 0.5' -> {2: (0.001, -0.002), 3: (0, 0.5)}."""
        out: dict[int, tuple[float, float]] = {}
        for item in filter(None, (s.strip() for s in self.given.get().split(";"))):
            node, _, uv = item.partition(":")
            u, _, v = uv.partition(",")
            try:
                out[int(node)] = (float(u), float(v or 0))
            except ValueError:
                raise ValueError(f"Given displacements: cannot read {item!r} "
                                 "(write node: u, v).") from None
        return out

    # --- reading the figure -----------------------------------------------------------------

    def _from_figure(self, p: Problem, line: str) -> str | None:
        """Read the figure, put the values in, and draw the truss on the canvas. Returns what
        was read, for the guide; None (with the guide saying why) when it cannot."""
        head = self._asked(p)
        if not p.figures:
            self._write(self.guide, head + "\n\nThis problem has no figure to read: draw it on "
                        "the canvas, then press Solve and explain again.")
            return None
        read = self.reads.get(p.number)
        if read is None:
            try:
                read = self.reads[p.number] = read_figure(p.figures[0])
            except ValueError as exc:
                self._write(self.guide, f"{head}\n\nThe figure could not be read: {exc}\n"
                            "Draw it on the canvas, then press Solve and explain again.")
                return None
        seen = "Read from the figure (check it on the canvas)\n" + read.describe()
        try:
            truss = truss_from_draft(draft_from_figure(read, line))
        except (ValueError, SolveError) as exc:
            self._write(self.guide, f"{head}\n\n{seen}\n\n{exc}\nThe numbers printed in the "
                        "picture (lengths, loads) cannot be read from it,\nand a garbled one "
                        "in the text shows as '?'.\nExample: span = 12, height = 9, P = 60, "
                        "E = 30e6, d = 0.25, units = N·cm\nSpan and height are the overall "
                        "width and height of the joints.\nSeveral loads: P = 60 40, in the "
                        "order listed above.")
            self.values_entry.focus_set()
            return None
        truss.name = f"Problem {p.number}"
        self.app.load_truss(truss, None, f"Problem {p.number}")
        self.models[p.number], self.built[p.number] = truss, line
        return (seen + "\nJoints are numbered bottom row first, left to right; the sheet's "
                "numbers may differ.\nIf something is wrong, fix it on the canvas and press "
                "Solve and explain again.")

    # --- helpers ----------------------------------------------------------------------------

    @staticmethod
    def _write(widget: tk.Text, text: str) -> None:
        widget.configure(state="normal")
        widget.delete("1.0", "end")
        widget.insert("1.0", text)
        widget.configure(state="disabled")

    def close(self) -> None:
        self._keep_drawing()
        self.destroy()

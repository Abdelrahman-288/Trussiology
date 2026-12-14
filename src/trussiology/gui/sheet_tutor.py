"""Problem sheet tutor: open a PDF exercise sheet, go through its problems one by one. Each
problem keeps its own drawing (traced on the main canvas, or drafted by AI and confirmed);
"Solve and explain" writes a guide: what is asked, the rules, every step, and the app's
answer against the sheet's."""

from __future__ import annotations

import base64
import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Any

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
        self.api_key = os.environ.get("ANTHROPIC_API_KEY", "")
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
        ttk.Label(given, text="Given displacements (node: u, v; …)").pack(anchor="w")
        self.given = ttk.Entry(given)
        self.given.pack(fill="x")
        buttons = ttk.Frame(mid)
        buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(buttons, text="New drawing", command=self.new_drawing).pack(side="left")
        self.ai_button = ttk.Button(buttons, text="Draft with AI", command=self.draft_with_ai)
        self.ai_button.pack(side="left", padx=4)
        ttk.Button(buttons, text="Solve and explain", style="Primary.TButton",
                   command=self.explain).pack(side="right")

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
        self._write(self.guide, "Open a PDF problem sheet to start. For each problem: draw it on "
                    "the main canvas (or press Draft with AI and check the draft), then press "
                    "Solve and explain.")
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
        if self.problem is not None and self.app.truss.nodes:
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
        model = self.models.get(p.number) or Truss(name=f"Problem {p.number}",
                                                   units=self.app.truss.units)
        self.app.load_truss(model, None, f"Problem {p.number}")
        self._write(self.guide, self._asked(p) + (
            "\n\nThis is a space (3D) truss: draw it in the 3D tab, whose results list u, v, w "
            "and the forces. The rules above apply with a third direction cosine."
            if p.space else "\n\nDraw it on the canvas, or press Draft with AI, then press "
            "Solve and explain."))

    def _show_figure(self, png: bytes | None) -> None:
        if png is None:
            self._figure = None
            self.figure.configure(image="", text="(no figure on this page)")
            return
        img = tk.PhotoImage(master=self, data=base64.b64encode(png).decode("ascii"))
        step = max(1, -(-img.width() // FIGURE_W))  # whole-number shrink to fit the width
        self._figure = img.subsample(step, step) if step > 1 else img
        self.figure.configure(image=self._figure, text="")

    def new_drawing(self) -> None:
        if self.problem is None:
            return
        self.models.pop(self.problem.number, None)
        self.app.load_truss(Truss(name=f"Problem {self.problem.number}",
                                  units=self.app.truss.units), None,
                            f"Problem {self.problem.number}")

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
        truss = self.app.truss
        if not truss.members:
            messagebox.showinfo("Solve and explain", "Draw this problem's truss on the canvas "
                                "first (or press Draft with AI).", parent=self)
            return
        parts = [self._asked(p)]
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

    # --- Draft with AI (opt-in) -------------------------------------------------------------

    def draft_with_ai(self) -> None:
        p = self.problem
        if p is None:
            return
        if p.space:
            messagebox.showinfo("Draft with AI", "The AI draft is for plane trusses; draw this "
                                "one in the 3D tab.", parent=self)
            return
        if not messagebox.askyesno("Draft with AI", (
                "This sends this problem's figure and text to Anthropic's Claude API, using your "
                "own API key (usage is billed to that key). Nothing else is sent.\n\nContinue?"),
                parent=self):
            return
        if not self.api_key:
            key = simpledialog.askstring("Draft with AI", "Your Anthropic API key (kept only "
                                         "until the app closes):", show="•", parent=self)
            if not key:
                return
            self.api_key = key.strip()
        self.ai_button.configure(state="disabled", text="Drafting…")
        box: dict[str, Any] = {}

        def work() -> None:
            from ..ai_draft import DraftError, draft

            try:
                box["data"] = draft(p.text, p.figures[0] if p.figures else None, self.api_key)
            except DraftError as exc:
                box["error"] = str(exc)

        thread = threading.Thread(target=work, daemon=True)
        thread.start()
        self._wait(thread, box, p)

    def _wait(self, thread: threading.Thread, box: dict[str, Any], p: Problem) -> None:
        if thread.is_alive():
            self.after(200, self._wait, thread, box, p)
            return
        self.ai_button.configure(state="normal", text="Draft with AI")
        if "error" in box:
            messagebox.showerror("Draft with AI", box["error"], parent=self)
            return
        try:
            truss = truss_from_draft(box["data"])
        except (KeyError, ValueError, TypeError, SolveError) as exc:
            messagebox.showerror("Draft with AI", f"The draft cannot be used: {exc}", parent=self)
            return
        if self.problem is not p:  # the user moved on while it worked: keep it for later
            self.models[p.number] = truss
            return
        self.app.load_truss(truss, None, f"Problem {p.number} (AI draft)")
        self.app.dirty = True
        notes = box["data"].get("notes", "")
        messagebox.showinfo("Draft with AI", "The draft is on the canvas. Check every node, "
                            "support and load against the figure before solving."
                            + (f"\n\nThe AI noted: {notes}" if notes else ""), parent=self)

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

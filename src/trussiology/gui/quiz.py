"""Quiz mode: the student types each element's force, the app marks it."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.results import SolveError
from ..core.solver import solve
from . import theme
from .widgets.rows import ScrollFrame

if TYPE_CHECKING:
    from .app import MainWindow

TOLERANCE = 0.02  # 2 % of the answer, or 0.1 % of the largest force for near-zero members


def mark(answer: float, typed: float, largest: float) -> bool:
    return abs(typed - answer) <= max(TOLERANCE * abs(answer), 1e-3 * largest)


class QuizWindow(tk.Toplevel):
    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.app = app
        self.title("Quiz: element forces")
        self.transient(app)
        try:  # solved here, not shown on the canvas, so the answers stay hidden
            res = solve(app.truss)
        except (ValueError, SolveError) as exc:
            ttk.Label(self, text=f"The truss cannot be solved yet:\n{exc}", padding=16).grid()
            return
        # (element, what) -> answer: the force, and for frames the moments at both ends
        self.answers: dict[tuple[int, str], float] = {}
        for mid, p in res.P.items():
            self.answers[(mid, "N")] = p
            if mid in res.diagrams:
                d = res.diagrams[mid]
                self.answers[(mid, "M_i")], self.answers[(mid, "M_j")] = d.M[0], d.M[-1]
        self.largest = {w: max((abs(v) for (_, w2), v in self.answers.items() if w2[0] == w),
                               default=1.0) or 1.0 for w in "NM"}
        u = app.truss.units
        f = ttk.Frame(self, padding=14)
        f.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        f.columnconfigure(0, weight=1)
        f.rowconfigure(1, weight=1)
        ttk.Label(f, text=f"Type each element's force in {u.force}: + for tension, − for "
                          "compression. Frame elements also ask the bending moment at each "
                          f"end in {u.force}·{u.length} (+ sagging). Within 2 % counts as "
                          "right.",
                  wraplength=app.px(380)).grid(row=0, column=0, sticky="w", pady=(0, 8))
        scroll = ScrollFrame(f)
        scroll.grid(row=1, column=0, sticky="nsew")
        self.entries: dict[tuple[int, str], tk.StringVar] = {}
        self.marks: dict[tuple[int, str], ttk.Label] = {}
        for r, mid in enumerate(self.answers):
            m = app.truss.member(mid[0])
            text = (f"E{mid[0]}  ({m.i} → {m.j})" if mid[1] == "N"
                    else f"      {mid[1]} (at node {m.i if mid[1] == 'M_i' else m.j})")
            ttk.Label(scroll.inner, text=text).grid(
                row=r, column=0, sticky="w", padx=(0, 10), pady=1)
            v = tk.StringVar()
            ttk.Entry(scroll.inner, textvariable=v, width=12).grid(row=r, column=1, pady=1)
            self.entries[mid] = v
            self.marks[mid] = ttk.Label(scroll.inner, text="", width=22)
            self.marks[mid].grid(row=r, column=2, sticky="w", padx=8)
        bar = ttk.Frame(f)
        bar.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        self.score = ttk.Label(bar, text="")
        self.score.grid(row=0, column=0, sticky="w")
        bar.columnconfigure(0, weight=1)
        ttk.Button(bar, text="Show answers", command=self.reveal).grid(row=0, column=1, padx=4)
        ttk.Button(bar, text="Check", style="Primary.TButton", command=self.check).grid(
            row=0, column=2)
        self.bind("<Return>", lambda e: self.check())
        self.bind("<Escape>", lambda e: self.destroy())
        self.geometry(f"{app.px(470)}x{app.px(520)}")

    def check(self) -> None:
        right = tried = 0
        for mid, v in self.entries.items():
            text = v.get().strip().replace("−", "-").replace(",", ".")
            if not text:
                self.marks[mid].configure(text="")
                continue
            try:
                typed = float(text)
            except ValueError:
                self.marks[mid].configure(text="not a number", foreground=theme.P["danger"])
                continue
            tried += 1
            ok = mark(self.answers[mid], typed, self.largest[mid[1][0]])
            right += ok
            self.marks[mid].configure(text="✓ right" if ok else "✗ try again",
                                      foreground=theme.P["success" if ok else "danger"])
        n = len(self.entries)
        self.score.configure(text=f"{right} of {n} right" + (
            "  ·  well done!" if right == n else f"  ·  {n - tried} not answered"
            if tried < n else ""))

    def reveal(self) -> None:
        for mid, p in self.answers.items():
            self.marks[mid].configure(text=f"answer {num(p)}", foreground=theme.P["text2"])

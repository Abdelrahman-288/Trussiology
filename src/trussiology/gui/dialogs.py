"""Small modal dialogs: truss templates, spread a load, keyboard shortcuts."""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.geometry import length
from ..core.model import MemberLoad, Truss
from ..core.templates import KINDS, make
from .widgets.number_field import NumberField

if TYPE_CHECKING:
    from .app import MainWindow


class _Dialog(tk.Toplevel):
    def __init__(self, app: MainWindow, title: str) -> None:
        super().__init__(app)
        self.app = app
        self.title(title)
        self.transient(app)
        self.resizable(False, False)
        self.body = ttk.Frame(self, padding=16)
        self.body.grid(sticky="nsew")
        self.body.columnconfigure(0, weight=1)
        self.bind("<Escape>", lambda e: self.destroy())

    def buttons(self, row: int, ok_text: str, ok: Callable[[], None]) -> None:
        f = ttk.Frame(self.body)
        f.grid(row=row, column=0, sticky="e", pady=(12, 0))
        ttk.Button(f, text="Cancel", command=self.destroy).grid(row=0, column=0, padx=(0, 6))
        ttk.Button(f, text=ok_text, style="Primary.TButton", command=ok).grid(row=0, column=1)
        self.bind("<Return>", lambda e: ok())
        self.grab_set()


class TemplateDialog(_Dialog):
    """New truss from a template, in the current units."""

    def __init__(self, app: MainWindow) -> None:
        super().__init__(app, "New truss from a template")
        u = app.truss.units
        b = self.body
        ttk.Label(b, text="Type").grid(row=0, column=0, sticky="w")
        self.kind = ttk.Combobox(b, values=KINDS, state="readonly", width=12)
        self.kind.set("Pratt")
        self.kind.grid(row=1, column=0, sticky="w", pady=(2, 8))
        self.kind.bind("<<ComboboxSelected>>", lambda e: self._kind())
        self.span = NumberField(b, "Span", u.length, positive=True, width=10)
        self.height = NumberField(b, "Height", u.length, positive=True, width=10)
        self.panels = NumberField(b, "Panels", "", positive=True, width=10)
        for k, (field, v) in enumerate(((self.span, 12.0 / u.length_in_metre),
                                        (self.height, 3.0 / u.length_in_metre),
                                        (self.panels, 6.0))):
            field.set(round(v, 1))
            field.grid(row=2 + k, column=0, sticky="ew", pady=2)
        self.note = ttk.Label(b, text="", style="Secondary.TLabel", wraplength=app.px(260))
        self.note.grid(row=5, column=0, sticky="w", pady=(6, 0))
        self._kind()
        self.buttons(6, "Create", self.create)

    def _kind(self) -> None:
        self.note.configure(text={
            "Pratt": "Diagonals fall towards mid-span. Panels are made even.",
            "Howe": "Diagonals rise towards mid-span. Panels are made even.",
            "Warren": "No verticals: the diagonals alternate.",
            "Fink": "Triangular roof truss with three bottom panels (Panels is ignored).",
        }[self.kind.get()])

    def create(self) -> None:
        span, height, panels = self.span.get(), self.height.get(), self.panels.get()
        if span is None or height is None or panels is None:
            return
        units, app, kind = self.app.truss.units, self.app, self.kind.get()
        self.destroy()
        if not app.confirm_discard():
            return
        from .files import NEW_NAME

        app.load_truss(Truss(units=units), None, NEW_NAME)
        app.edit(lambda t: make(kind, span, height, max(1, round(panels)), app.default_E,
                                app.default_A, t), f"{kind} template")
        app.canvas.fit()
        app.toast(f"{kind} truss created: pin on the left, roller on the right. "
                  "Add the loads next.")


ACROSS = "Across (to the right of i → j)"  # local −y: down for a beam drawn left to right


class SpreadDialog(_Dialog):
    """A load per unit length along elements. Frame elements carry it as a real load along
    them (uniform or trapezoidal); truss bars share it out to their end nodes (w·L/2 each)."""

    def __init__(self, app: MainWindow) -> None:
        super().__init__(app, "Load along elements")
        u = app.truss.units
        b = self.body
        ttk.Label(b, text=f"Elements, for example 1, 2, 5 (load case {app.truss.case})"
                  ).grid(row=0, column=0, sticky="w")
        self.ids = tk.StringVar(value=", ".join(str(k) for k in self._preset()))
        ttk.Entry(b, textvariable=self.ids, width=30).grid(row=1, column=0, sticky="ew",
                                                           pady=(2, 8))
        self.w = NumberField(b, "w", f"{u.force}/{u.length}", width=10)
        self.w.grid(row=2, column=0, sticky="ew")
        self.w2 = NumberField(b, "w at j", f"{u.force}/{u.length}", width=10)
        self.w2.grid(row=7, column=0, sticky="ew", pady=(6, 0))
        ttk.Label(b, text="Direction").grid(row=3, column=0, sticky="w", pady=(8, 0))
        self.dir = ttk.Combobox(b, values=["Down (−y)", "Up (+y)", "Right (+x)", "Left (−x)",
                                           ACROSS], state="readonly", width=22)
        self.dir.set("Down (−y)")
        self.dir.grid(row=4, column=0, sticky="w", pady=(2, 0))
        ttk.Label(b, text="Frame elements carry it along their length (w at node i, rising "
                          "or falling to 'w at j'; blank = uniform). Truss bars pass "
                          "w·L/2 to each of their two nodes.", style="Secondary.TLabel",
                  wraplength=app.px(260)).grid(row=5, column=0, sticky="w", pady=(8, 0))
        self.buttons(8, "Add loads", self.apply)

    def _preset(self) -> list[int]:
        sel = self.app.selection
        return [sel[1]] if sel and sel[0] == "member" else []

    def apply(self) -> None:
        w = self.w.get()
        if w is None:
            return
        try:
            ids = [int(s) for s in self.ids.get().replace(";", ",").split(",") if s.strip()]
        except ValueError:
            self.app.toast("Type element numbers separated by commas.")
            return
        t = self.app.truss
        missing = [k for k in ids if k not in {m.id for m in t.members}]
        if not ids or missing:
            self.app.toast(f"No element {', '.join(map(str, missing))}." if missing
                           else "Type at least one element number.")
            return
        across = self.dir.get() == ACROSS
        dx, dy = {"Down (−y)": (0, -1), "Up (+y)": (0, 1), "Right (+x)": (1, 0),
                  "Left (−x)": (-1, 0)}.get(self.dir.get(), (0, -1))
        w2 = self.w2.get() if self.w2.var.get().strip() else w
        if w2 is None:
            return
        if (across or w2 != w) and not all(t.member(k).frame for k in ids):
            self.app.toast("A load across the element, or one that varies, needs frame "
                           "elements (Elements step: type Frame).")
            return

        def spread(tr: Truss) -> None:
            for k in ids:
                m = tr.member(k)
                if m.frame:  # a real load along the element, in the active case
                    tr.member_loads.append(MemberLoad(
                        k, w, w2, -90.0 if across else math.degrees(math.atan2(dy, dx)),
                        across, tr.case))
                    continue
                half = w * length(tr, m) / 2
                for nid in (m.i, m.j):
                    n = tr.node(nid)
                    n.Fx += dx * half
                    n.Fy += dy * half
        total = sum((w + w2) / 2 * length(t, t.member(k)) for k in ids)
        self.destroy()
        if self.app.edit(spread, "load along elements"):
            self.app.toast(f"Added {num(total)} {t.units.force} in total to "
                           f"{len(ids)} element(s).")


SHORTCUTS = [
    ("Ctrl+N", "New truss"), ("Ctrl+O", "Open"), ("Ctrl+S", "Save"),
    ("Ctrl+Z / Ctrl+Y", "Undo / Redo"), ("Ctrl+R or F5", "Run analysis"),
    ("V N M S L", "Tools: Select, Node, Element, Support, Load"), ("Del", "Delete tool, or "
     "delete the picked nodes"),
    ("Ctrl+A", "Pick every node"), ("Ctrl+C / Ctrl+V", "Copy / paste the picked nodes"),
    ("Esc", "Cancel what is being drawn"),
    ("Shift while drawing", "Snap to 0°, 30°, 45°, 60°, 90°…"),
    ("Mouse wheel", "Zoom"), ("Middle or right drag", "Pan"),
    ("Double-click", "Edit a node or element"),
]


def show_shortcuts(app: MainWindow) -> None:
    d = _Dialog(app, "Keyboard shortcuts")
    for k, (keys, what) in enumerate(SHORTCUTS):
        ttk.Label(d.body, text=keys, font=("Consolas", 10)).grid(row=k, column=0, sticky="w",
                                                                  padx=(0, 18), pady=1)
        ttk.Label(d.body, text=what).grid(row=k, column=1, sticky="w", pady=1)
    ttk.Button(d.body, text="Close", command=d.destroy).grid(row=len(SHORTCUTS), column=1,
                                                             sticky="e", pady=(12, 0))
    d.grab_set()


class ReportOptions(tk.Toplevel):
    """Which PDF sections to include, and a logo for the title block (kept in settings)."""

    LABELS = {"input": "Input (nodes, elements, supports, loads)",
              "results": "Results (displacements, forces, reactions, checks)",
              "members": "Member list, connection forces and hand check",
              "method": "Direct stiffness method (matrices, step by step)"}

    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.title("Report options")
        self.transient(app)
        self.resizable(False, False)
        from .. import config
        from .files import PDF_PARTS
        on = set(config.get_setting("report_parts", ",".join(PDF_PARTS)).split(","))
        f = ttk.Frame(self, padding=16)
        f.grid(sticky="nsew")
        ttk.Label(f, text="The PDF always starts with the summary. Also include:").grid(
            row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
        self.vars = {}
        for k, key in enumerate(PDF_PARTS, start=1):
            v = tk.BooleanVar(value=key in on)
            ttk.Checkbutton(f, text=self.LABELS[key], variable=v).grid(
                row=k, column=0, columnspan=3, sticky="w")
            self.vars[key] = v
        self.logo = tk.StringVar(value=config.get_setting("report_logo", ""))
        ttk.Label(f, text="Logo (PNG or JPG) in the title block").grid(
            row=6, column=0, columnspan=3, sticky="w", pady=(12, 2))
        ttk.Entry(f, textvariable=self.logo, width=44, state="readonly").grid(
            row=7, column=0, sticky="ew")
        ttk.Button(f, text="Choose…", command=self._choose).grid(row=7, column=1, padx=4)
        ttk.Button(f, text="Clear", command=lambda: self.logo.set("")).grid(row=7, column=2)
        bar = ttk.Frame(f)
        bar.grid(row=8, column=0, columnspan=3, sticky="e", pady=(14, 0))
        ttk.Button(bar, text="Cancel", command=self.destroy).grid(row=0, column=0, padx=4)
        ttk.Button(bar, text="Save", style="Primary.TButton", command=self._save).grid(
            row=0, column=1)
        self.bind("<Escape>", lambda e: self.destroy())
        self.grab_set()

    def _choose(self) -> None:
        from .files import ask_open
        path = ask_open(self, [("Images", "*.png *.jpg *.jpeg"), ("All files", "*.*")])
        if path:
            self.logo.set(path)

    def _save(self) -> None:
        from .. import config
        config.set_setting("report_parts", ",".join(k for k, v in self.vars.items() if v.get()))
        config.set_setting("report_logo", self.logo.get())
        self.destroy()

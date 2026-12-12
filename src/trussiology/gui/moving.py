"""Moving load and influence lines window."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.influence import deck_nodes, influence, moving_load, parse_vehicle
from ..core.results import SolveError
from . import theme

if TYPE_CHECKING:
    from .app import MainWindow


class MovingLoadWindow(tk.Toplevel):
    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.app = app
        self.title("Moving load and influence lines")
        self.transient(app)
        self.lines: dict[int, list[float]] = {}
        self.xs: list[float] = []
        u = app.truss.units
        f = ttk.Frame(self, padding=14)
        f.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(4, weight=1)
        ttk.Label(f, text="Deck").grid(row=0, column=0, sticky="w")
        self.chord = ttk.Combobox(f, values=["bottom", "top"], state="readonly", width=8)
        self.chord.set("bottom")
        self.chord.grid(row=0, column=1, sticky="w", pady=2)
        ttk.Label(f, text=f"Vehicle [{u.force}@{u.length}]").grid(row=1, column=0, sticky="w")
        self.vehicle = tk.StringVar(value="100")
        ttk.Entry(f, textvariable=self.vehicle, width=34).grid(row=1, column=1, sticky="ew",
                                                                pady=2)
        ttk.Label(f, text="One load (100) or axles: load@distance behind the first, e.g. "
                          "100@0, 150@4.3, 150@8.6. The vehicle drives left to right.",
                  style="Secondary.TLabel", wraplength=app.px(520)).grid(
            row=2, column=0, columnspan=3, sticky="w")
        ttk.Button(f, text="Run", style="Primary.TButton", command=self.run).grid(
            row=0, column=2, rowspan=2, padx=(10, 0))
        top = ttk.Frame(f)
        top.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(10, 4))
        ttk.Label(top, text="Influence line of").grid(row=0, column=0)
        self.pick = ttk.Combobox(top, state="readonly", width=8)
        self.pick.grid(row=0, column=1, padx=6)
        self.pick.bind("<<ComboboxSelected>>", lambda e: self.plot())
        self.plot_c = tk.Canvas(f, height=app.px(170), highlightthickness=0,
                                background=theme.P["canvas"])
        self.plot_c.grid(row=4, column=0, columnspan=3, sticky="nsew")
        self.plot_c.bind("<Configure>", lambda e: self.plot())
        self.table = tk.Text(f, height=12, width=78, wrap="none")
        self.table.grid(row=5, column=0, columnspan=3, sticky="nsew", pady=(10, 0))
        theme.style_text(self.table)
        self.bind("<Return>", lambda e: self.run())
        self.bind("<Escape>", lambda e: self.destroy())
        self.run()

    def run(self) -> None:
        t, u = self.app.truss, self.app.truss.units
        try:
            axles = parse_vehicle(self.vehicle.get())
            deck = deck_nodes(t, self.chord.get())
            if len(deck) < 2:
                raise ValueError("The deck needs at least two nodes on the chosen chord.")
            self.lines = influence(t, deck)
            result = moving_load(t, deck, axles)
        except (ValueError, SolveError) as exc:
            self._show(f"Cannot run the moving load:\n{exc}")
            return
        self.xs = [t.node(k).x for k in deck]
        rows = [f"{'element':>8} {'max [' + u.force + ']':>14} {'front at':>10} "
                f"{'min [' + u.force + ']':>14} {'front at':>10}"]
        for k, (hi, xhi, lo, xlo) in result.items():
            rows.append(f"{'E' + str(k):>8} {num(hi):>14} {num(xhi):>10} {num(lo):>14} "
                        f"{num(xlo):>10}")
        self._show(f"Deck nodes {', '.join(map(str, deck))}; positions in {u.length} from "
                   "x = 0. Max = most tension, min = most compression.\n\n" + "\n".join(rows))
        ids = [f"E{k}" for k in self.lines]
        self.pick.configure(values=ids)
        if self.pick.get() not in ids:
            sel = self.app.selection
            self.pick.set(f"E{sel[1]}" if sel and sel[0] == "member" else ids[0])
        self.plot()

    def _show(self, text: str) -> None:
        self.table.configure(state="normal")
        self.table.delete("1.0", "end")
        self.table.insert("1.0", text)
        self.table.configure(state="disabled")

    def plot(self) -> None:
        c, P = self.plot_c, theme.P
        c.delete("all")
        name = self.pick.get()
        if not name or not self.xs:
            return
        ys = self.lines[int(name[1:])]
        w, h = c.winfo_width(), c.winfo_height()
        pad = self.app.px(30)
        x0, x1 = min(self.xs), max(self.xs)
        top = max(max(map(abs, ys)), 1e-12)

        def sx(x: float) -> float:
            return pad + (x - x0) / ((x1 - x0) or 1) * (w - 2 * pad)

        def sy(v: float) -> float:
            return h / 2 - v / top * (h / 2 - pad / 1.5)

        c.create_line(sx(x0), sy(0), sx(x1), sy(0), fill=P["text2"])
        pts = [p for x, v in zip(self.xs, ys, strict=True) for p in (sx(x), sy(v))]
        poly = [sx(x0), sy(0), *pts, sx(x1), sy(0)]
        c.create_polygon(poly, fill=theme.mix(P["canvas"], P["accent"], 0.25), outline="")
        c.create_line(pts, fill=P["accent"], width=2)
        for x, v in zip(self.xs, ys, strict=True):
            c.create_oval(sx(x) - 3, sy(v) - 3, sx(x) + 3, sy(v) + 3, fill=P["accent"],
                          outline="")
            if v:
                c.create_text(sx(x), sy(v) + (-10 if v > 0 else 10), text=num(v),
                              fill=P["text"], font=theme.CAPTION)
        c.create_text(pad, h - 6, anchor="sw", fill=P["text2"], font=theme.CAPTION,
                      text=f"{name}: force for a unit load at each deck node (+ tension)")

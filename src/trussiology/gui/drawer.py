"""Results drawer (below the canvas): Summary, Displacements, Element forces, Reactions, Checks."""

from __future__ import annotations

import math
import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.reporting import state
from .widgets.tables import Table

if TYPE_CHECKING:
    from .app import MainWindow


class Drawer(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent)
        self.app = app
        self.expanded = True
        self.columnconfigure(0, weight=1)
        head = ttk.Frame(self)
        head.grid(row=0, column=0, sticky="ew")
        head.columnconfigure(0, weight=1)
        ttk.Label(head, text="Results", style="Heading.TLabel").grid(row=0, column=0,
                                                                     sticky="w", padx=8)
        self.toggle_btn = ttk.Button(head, text="Hide ▾", style="PanelGhost.TButton",
                                     command=self.toggle)
        self.toggle_btn.grid(row=0, column=1, sticky="e")
        self.tabs = ttk.Notebook(self, height=app.px(170))
        self.tabs.grid(row=1, column=0, sticky="nsew")

        # Summary
        self.summary = ttk.Frame(self.tabs, padding=8)
        top = ttk.Frame(self.summary)
        top.grid(row=0, column=0, columnspan=4, sticky="w")
        ttk.Label(top, text="Node").grid(row=0, column=0, padx=(0, 4))
        self.node_choice = ttk.Combobox(top, width=6, state="readonly")
        self.node_choice.grid(row=0, column=1)
        self.node_choice.bind("<<ComboboxSelected>>", lambda e: self.refresh())
        self.cards: dict[str, ttk.Label] = {}
        self.card_titles: dict[str, ttk.Label] = {}
        for k, key in enumerate(("u", "v", "P", "sigma")):
            card = ttk.Frame(self.summary, padding=10, relief="solid", borderwidth=1)
            card.grid(row=1, column=k, sticky="nsew", padx=(0, 8), pady=8)
            self.summary.columnconfigure(k, weight=1)
            self.card_titles[key] = ttk.Label(card, text="", style="Secondary.TLabel")
            self.card_titles[key].grid(row=0, column=0, sticky="w")
            self.cards[key] = ttk.Label(card, text="—", style="Metric.TLabel")
            self.cards[key].grid(row=1, column=0, sticky="e")
            card.columnconfigure(0, weight=1)

        self.disp = Table(self.tabs, [("Node", 60, True), ("u", 140, True), ("v", 140, True)])
        self.forces = Table(self.tabs, [("Element", 60, True), ("Nodes", 70, False),
                                        ("P", 120, True), ("σ", 120, True),
                                        ("State", 110, False)])
        self.reactions = Table(self.tabs, [("Node", 60, True), ("Rx", 140, True),
                                           ("Ry", 140, True)])
        self.checks = ttk.Frame(self.tabs, padding=8)
        self.checks_text = ttk.Label(self.checks, text="", justify="left")
        self.checks_text.grid(row=0, column=0, sticky="w")
        for w, name in ((self.summary, "Summary"), (self.disp, "Displacements"),
                        (self.forces, "Element forces"), (self.reactions, "Reactions"),
                        (self.checks, "Checks")):
            self.tabs.add(w, text=name)

    def toggle(self) -> None:
        self.expanded = not self.expanded
        if self.expanded:
            self.tabs.grid()
        else:
            self.tabs.grid_remove()
        self.toggle_btn.configure(text="Hide ▾" if self.expanded else "Show ▴")

    def expand(self) -> None:
        if not self.expanded:
            self.toggle()

    def show_tab(self, name: str) -> None:
        tab = {"Summary": self.summary, "Checks": self.checks}[name]
        self.tabs.select(tab)

    def refresh(self) -> None:
        t, u, res = self.app.truss, self.app.truss.units, self.app.result
        self.card_titles["u"].configure(text=f"u of node [{u.length}]")
        self.card_titles["v"].configure(text=f"v of node [{u.length}]")
        self.card_titles["P"].configure(text=f"Largest force [{u.force}]")
        self.card_titles["sigma"].configure(text=f"Largest stress [{u.stress}]")
        self.disp.tree.heading("u", text=f"u [{u.length}]")
        self.disp.tree.heading("v", text=f"v [{u.length}]")
        self.forces.tree.heading("P", text=f"P [{u.force}]")
        self.forces.tree.heading("σ", text=f"σ [{u.stress}]")
        self.reactions.tree.heading("Rx", text=f"Rx [{u.force}]")
        self.reactions.tree.heading("Ry", text=f"Ry [{u.force}]")

        mech = self.app.mechanism
        if mech:
            self.checks_text.configure(
                text="Mechanism: the truss can move without stretching any element.\n"
                     "Free DOFs that can move:\n  " + "\n  ".join(mech.unstable_dofs),
                foreground=self.app.palette["danger"])
        elif res:
            self.checks_text.configure(
                text=f"Equilibrium residual  {num(res.residual)} {u.force}\n"
                     f"Structure  {res.determinacy}\n"
                     f"Condition number of K_ff  {num(res.cond)}",
                foreground=self.app.palette["text"])
        else:
            self.checks_text.configure(text="Run the analysis to see the checks.",
                                       foreground=self.app.palette["text2"])

        if not res:
            for key in self.cards:
                self.cards[key].configure(text="—")
            for tbl in (self.disp, self.forces, self.reactions):
                tbl.fill([])
            self.node_choice.configure(values=[])
            self.node_choice.set("")
            return

        ids = [str(k) for k in res.u]
        self.node_choice.configure(values=ids)
        sel = self.app.selection
        if sel and sel[0] == "node" and str(sel[1]) in ids:
            self.node_choice.set(str(sel[1]))
        elif self.node_choice.get() not in ids:
            biggest = max(res.u, key=lambda k: math.hypot(*res.u[k]))
            self.node_choice.set(str(biggest))
        du, dv = res.u[int(self.node_choice.get())]
        self.cards["u"].configure(text=f"{num(du)} {u.length}")
        self.cards["v"].configure(text=f"{num(dv)} {u.length}")
        if res.P:
            pk = max(res.P, key=lambda k: abs(res.P[k]))
            sk = max(res.sigma, key=lambda k: abs(res.sigma[k]))
            self.cards["P"].configure(text=f"{num(res.P[pk])} {u.force}")
            self.cards["sigma"].configure(text=f"{num(res.sigma[sk])} {u.stress}")
            self.card_titles["P"].configure(text=f"Largest force, E{pk} [{u.force}]")
            self.card_titles["sigma"].configure(text=f"Largest stress, E{sk} [{u.stress}]")

        self.disp.fill([(str(k), [str(k), num(a), num(b)], [k, a, b], "")
                        for k, (a, b) in res.u.items()])
        members = {m.id: m for m in t.members}
        self.forces.fill([
            (str(k), [f"E{k}", f"{members[k].i}→{members[k].j}", num(p), num(res.sigma[k]),
                      state(p)], [k, members[k].i, p, res.sigma[k], state(p)], state(p))
            for k, p in res.P.items() if k in members
        ])
        self.reactions.fill([(str(k), [str(k), num(a), num(b)], [k, a, b], "")
                             for k, (a, b) in res.R.items()])

"""Left column: a tree of everything in the truss, plus a short analysis status."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.frame import layout
from ..core.geometry import length
from ..core.model import Support
from ..core.validation import Severity
from . import theme
from .steps import load_parts

if TYPE_CHECKING:
    from .app import MainWindow


class ModelTree(ttk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=(8, 8))
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="MODEL TREE", style="Step.TLabel").grid(row=0, column=0,
                                                                     sticky="w")
        self.tree = ttk.Treeview(self, show="tree", selectmode="browse", style="Tree.Treeview")
        self.tree.grid(row=1, column=0, sticky="nsew", pady=(4, 8))
        self.tree.bind("<<TreeviewSelect>>", lambda e: self.on_select())
        self.closed: set[str] = set()
        self.tree.bind("<<TreeviewClose>>", lambda e: self.closed.add(self.tree.focus()))
        self.tree.bind("<<TreeviewOpen>>", lambda e: self.closed.discard(self.tree.focus()))
        self.tree.bind("<Button-3>", self.on_right_click)
        self.tree.bind("<Delete>", lambda e: (self.delete(self.tree.focus()), "break")[1])
        ttk.Label(self, text="ANALYSIS", style="Step.TLabel").grid(row=2, column=0, sticky="w")
        box = ttk.Frame(self, padding=8, relief="solid", borderwidth=1)
        box.grid(row=3, column=0, sticky="ew", pady=(4, 0))
        box.columnconfigure(1, weight=1)
        self.status = ttk.Label(box, text="", font=theme.UI_BOLD)
        self.status.grid(row=0, column=0, columnspan=2, sticky="w")
        ttk.Label(box, text="Degrees of freedom", style="Secondary.TLabel").grid(
            row=1, column=0, sticky="w")
        self.dof = ttk.Label(box, text="", font=theme.NUM)
        self.dof.grid(row=1, column=1, sticky="e")
        self.shown = ""  # item selected by refresh(); selecting it again is not a click

    def refresh(self) -> None:
        t, u = self.app.truss, self.app.truss.units
        tree = self.tree
        tree.delete(*tree.get_children())
        groups = {
            "Units": ("Units and material", [("setup:units", f"Units   {u.key}"),
                                        ("setup:name", f"Name   {t.name}")]),
            "Nodes": (f"Nodes   ({len(t.nodes)})",
                      [(f"node:{n.id}", f"N{n.id}   ({num(n.x)}, {num(n.y)}) {u.length}")
                       for n in t.nodes]),
            "Elements": (f"Elements   ({len(t.members)})",
                         [(f"member:{m.id}", f"E{m.id}   {m.i} → {m.j}" + (
                             f" · {num(length(t, m))} {u.length}"
                             if t.has_node(m.i) and t.has_node(m.j) else ""))
                          for m in t.members]),
            "Supports": (f"Supports   ({sum(n.support != Support.FREE for n in t.nodes)})",
                         [(f"support:{n.id}", f"{n.support.label} at node {n.id}")
                          for n in t.nodes if n.support != Support.FREE]),
            "Loads": (f"Loads   ({sum(bool(n.Fx or n.Fy) for n in t.nodes)})",
                      [(f"load:{n.id}", f"{num(load_parts(n.Fx, n.Fy)[0])} {u.force} at "
                                        f"{n.id}, {num(load_parts(n.Fx, n.Fy)[2])}°")
                       for n in t.nodes if n.Fx or n.Fy]),
        }
        bad = {i.step for i in self.app.issues if i.severity == Severity.ERROR and t.nodes}
        for step, (text, children) in groups.items():
            gid = f"step:{step}"
            mark = "  ●" if step in bad else ""
            tree.insert("", "end", iid=gid, text=text + mark, open=gid not in self.closed,
                        tags=("bad",) if mark else ())
            for iid, ctext in children:
                tree.insert(gid, "end", iid=iid, text=ctext)
            if not children:
                tree.insert(gid, "end", iid=f"none:{step}", text="none yet", tags=("none",))
        tree.tag_configure("bad", foreground=theme.P["danger"])
        tree.tag_configure("none", foreground=theme.P["text2"])
        sel = self.app.selection
        iid = f"{sel[0]}:{sel[1]}" if sel else f"step:{self.app.step}"
        self.shown = iid if tree.exists(iid) else ""
        if self.shown:
            tree.selection_set(iid)
            tree.see(iid)

        P = theme.P
        name = self.app.state_name()
        errors = sum(i.severity == Severity.ERROR for i in self.app.issues)
        text, color = {
            "Solved": ("● Solved", P["success"]),
            "Mechanism": ("● Unstable: mechanism", P["danger"]),
        }.get(name, ("● Empty: add nodes to begin", P["text2"]) if not t.nodes
              else (f"● {errors} input problem{'s' * (errors != 1)}", P["danger"])
              if errors else ("● Ready to run", P["text2"]))
        self.status.configure(text=text, foreground=color)
        lay = [(nid, d) for nid, d in layout(t) if t.has_node(nid)]
        r = sum(1 for nid, d in lay if (t.node(nid).support == Support.FIXED if d == 2
                                       else t.node(nid).support.restrained[d]))
        self.dof.configure(text=f"{len(lay)} ({len(lay) - r} free)")

    def delete(self, iid: str) -> None:
        """Delete the item behind a tree row (Delete key or the right-click menu)."""
        kind, _, key = iid.partition(":")
        app = self.app
        if kind == "support":
            app.set_support(int(key), Support.FREE)
        elif kind == "load":
            app.set_load(int(key), 0.0, 0.0)
        elif kind == "node":
            app.delete_node(int(key))
        elif kind == "member":
            app.delete_element(int(key))
        elif iid == "step:Supports":
            app.delete_all_supports()

    def on_right_click(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        iid = self.tree.identify_row(e.y)
        kind, _, key = iid.partition(":")
        label = {"support": f"Delete support at node {key}", "load": f"Delete load at node {key}",
                 "node": f"Delete node {key}", "member": f"Delete element E{key}"}.get(kind)
        if iid == "step:Supports":
            label = "Delete all supports"
        if not label:
            return
        m = tk.Menu(self, tearoff=False)
        m.add_command(label=label, command=lambda: self.delete(iid))
        m.tk_popup(e.x_root, e.y_root)

    def on_select(self) -> None:
        sel = self.tree.selection()
        if not sel or sel[0] == self.shown:  # refresh() re-selected it: not a user click
            return
        self.shown = sel[0]
        kind, _, key = sel[0].partition(":")
        app = self.app
        if kind == "step":
            app.set_step(key)
        elif kind in ("setup", "none"):
            app.set_step("Units" if kind == "setup" else key)
        elif kind == "node":
            app.show_item("Nodes", ("node", int(key)))
        elif kind == "member":
            app.show_item("Elements", ("member", int(key)))
        elif kind == "support":
            app.show_item("Supports", ("node", int(key)))
        elif kind == "load":
            app.show_item("Loads", ("node", int(key)))

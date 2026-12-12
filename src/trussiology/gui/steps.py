"""Right-hand step panels (Setup → Nodes → Elements → Supports → Loads) and the wide text tabs.

Each step is a short explanation, a list of editable rows, an "+ Add" button, and Back / Next.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from itertools import combinations
from tkinter import filedialog, ttk
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from ..core.formatting import num
from ..core.geometry import angle_deg, length
from ..core.model import Member, Support, Truss
from ..core.reporting import state
from ..core.units import UNIT_SYSTEMS
from . import theme
from .import_dialog import ImportDialog
from .matrix_view import StiffnessPanel
from .widgets.number_field import NumberField
from .widgets.rows import Cell, NodeCombo, Rows, ScrollFrame

if TYPE_CHECKING:
    from .app import MainWindow

STEPS = ["Setup", "Nodes", "Elements", "Supports", "Loads"]
DIRECTIONS = {"Down": -90.0, "Up": 90.0, "Left": 180.0, "Right": 0.0}
SUPPORT_BUTTONS = [(Support.NORMAL, "Pin"), (Support.ROLLER_Y, "Roller y"),
                   (Support.ROLLER_X, "Roller x"), (Support.INCLINED, "Inclined")]


def load_parts(fx: float, fy: float) -> tuple[float, str, float]:
    """(size, direction name, angle in degrees anticlockwise from +x)."""
    mag = math.hypot(fx, fy)
    ang = math.degrees(math.atan2(fy, fx)) if mag else -90.0
    for name, a in DIRECTIONS.items():
        if abs((ang - a + 180) % 360 - 180) < 1e-9:
            return mag, name, a
    return mag, "Custom", ang


def load_components(mag: float, ang: float) -> tuple[float, float]:
    fx, fy = mag * math.cos(math.radians(ang)), mag * math.sin(math.radians(ang))
    tiny = 1e-12 * abs(mag)
    return (0.0 if abs(fx) <= tiny else fx), (0.0 if abs(fy) <= tiny else fy)


class StepPanel(ttk.Frame):
    title = ""
    subtitle = ""
    info = ""

    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=12)
        self.app = app
        self.columnconfigure(0, weight=1)
        ttk.Label(self, text=self.title, style="Heading.TLabel").grid(row=0, column=0,
                                                                      sticky="w")
        if self.title in STEPS:
            ttk.Label(self, text=f"STEP {STEPS.index(self.title) + 1}/5",
                      style="Step.TLabel").grid(row=0, column=1, sticky="e")
        ttk.Label(self, text=self.subtitle, style="Secondary.TLabel").grid(
            row=1, column=0, columnspan=2, sticky="w")
        if self.info:
            box = ttk.Frame(self, style="Info.TFrame", padding=10)
            box.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(8, 8))
            ttk.Label(box, text="ⓘ  " + self.info, style="Info.TLabel",
                      wraplength=app.px(235), justify="left").grid(sticky="w")
        self.body = ttk.Frame(self)
        self.body.grid(row=3, column=0, columnspan=2, sticky="nsew")
        self.body.columnconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self.build()
        if self.title in STEPS:
            self._footer()

    @property
    def truss(self) -> Truss:
        return self.app.truss

    def _footer(self) -> None:
        k = STEPS.index(self.title)
        f = ttk.Frame(self)
        f.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(10, 0))
        f.columnconfigure(1, weight=1)
        if k > 0:
            ttk.Button(f, text=f"‹ {STEPS[k - 1]}", style="PanelGhost.TButton",
                       command=lambda: self.app.set_step(STEPS[k - 1])).grid(row=0, column=0)
        if k < len(STEPS) - 1:
            ttk.Button(f, text=f"Next: {STEPS[k + 1]} ›", style="Next.TButton",
                       command=lambda: self.app.set_step(STEPS[k + 1])).grid(row=0, column=2)
        else:
            ttk.Button(f, text="▶ Run analysis", style="Next.TButton",
                       command=self.app.run_analysis).grid(row=0, column=2)

    def build(self) -> None:
        pass

    def refresh(self) -> None:
        pass

    def focus_first(self) -> None:
        self.focus_set()

    def focus_key(self, key: Any) -> None:
        self.focus_first()


class SetupPanel(StepPanel):
    title = "Setup"
    subtitle = "Name, units and material"
    info = ("Name the truss and pick the units. E and A below are used for every new "
            "element (stiffness k = EA/L).")

    def build(self) -> None:
        b = self.body
        ttk.Label(b, text="Truss name").grid(row=0, column=0, sticky="w")
        self.name = tk.StringVar()
        self.name_entry = ttk.Entry(b, textvariable=self.name)
        self.name_entry.grid(row=1, column=0, sticky="ew", pady=(2, 10))
        self.name_entry.bind("<Return>", lambda e: self.rename())
        self.name_entry.bind("<FocusOut>", lambda e: self.rename())
        ttk.Label(b, text="Units").grid(row=2, column=0, sticky="w")
        seg = ttk.Frame(b)
        seg.grid(row=3, column=0, sticky="w", pady=(2, 10))
        self.unit_buttons: dict[str, ttk.Button] = {}
        for k, key in enumerate(UNIT_SYSTEMS):
            btn = ttk.Button(seg, text=key, style="Seg.TButton",
                             command=lambda u=key: self.app.set_units(u))
            btn.grid(row=0, column=k, padx=(0, 4))
            self.unit_buttons[key] = btn
        ttk.Label(b, text="New elements use").grid(row=4, column=0, sticky="w")
        self.E = NumberField(b, "E", on_commit=lambda v: setattr(self.app, "default_E", v),
                             positive=True, width=11)
        self.E.grid(row=5, column=0, sticky="ew", pady=2)
        self.A = NumberField(b, "A", on_commit=lambda v: setattr(self.app, "default_A", v),
                             positive=True, width=11)
        self.A.grid(row=6, column=0, sticky="ew", pady=2)
        ttk.Button(b, text="Apply E and A to all elements", command=self.apply_all).grid(
            row=7, column=0, sticky="ew", pady=(8, 0))
        b.rowconfigure(0, weight=0)

    def apply_all(self) -> None:
        E, A = self.E.get(), self.A.get()
        if E is not None and A is not None:
            self.app.apply_EA_to_all(E, A)

    def rename(self) -> None:
        name = self.name.get().strip() or "Untitled"
        if name != self.truss.name:
            self.app.edit(lambda t: setattr(t, "name", name), "rename")

    def refresh(self) -> None:
        u = self.truss.units
        if self.focus_get() is not self.name_entry:
            self.name.set(self.truss.name)
        for key, btn in self.unit_buttons.items():
            btn.configure(style="SegOn.TButton" if key == u.key else "Seg.TButton")
        self.E.set(self.app.default_E, u.stress)
        self.A.set(self.app.default_A, u.area)

    def focus_first(self) -> None:
        self.name_entry.focus_set()


class _RowsPanel(StepPanel):
    """Header + editable rows + '+ Add' + count."""

    columns: list[tuple[str, int]] = []
    add_text = ""
    kind = "node"  # what a row selects

    def build(self) -> None:
        self.scroll = ScrollFrame(self.body)
        self.scroll.grid(row=0, column=0, sticky="nsew")
        inner = self.scroll.inner
        self.header = ttk.Frame(inner)
        self.header.grid(row=0, column=0, sticky="ew")
        self.header_labels = []
        for k, (text, width) in enumerate(self.columns):
            self.header.columnconfigure(k, minsize=self.app.px(width))
            lab = ttk.Label(self.header, text=text, style="Secondary.TLabel")
            lab.grid(row=0, column=k, sticky="w", padx=2)
            self.header_labels.append(lab)
        ttk.Separator(inner).grid(row=1, column=0, sticky="ew", pady=(2, 0))
        self.rows = Rows(inner, self._build_row, self._update_row)
        self.rows.grid(row=2, column=0, sticky="ew")
        self.empty = ttk.Label(inner, text="", style="Secondary.TLabel")
        self.empty.grid(row=3, column=0, sticky="w", pady=6)
        bottom = ttk.Frame(self.body)
        bottom.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        bottom.columnconfigure(1, weight=1)
        ttk.Button(bottom, text=f"+  {self.add_text}", command=self.add).grid(row=0, column=0)
        self.bottom = bottom
        self.count = ttk.Label(bottom, text="", style="Secondary.TLabel")
        self.count.grid(row=0, column=2, sticky="e")

    def grid_row(self, f: ttk.Frame) -> None:
        for k, (_text, width) in enumerate(self.columns):
            f.columnconfigure(k, minsize=self.app.px(width))

    def id_label(self, f: ttk.Frame, text: str, key: int) -> ttk.Label:
        lab = ttk.Label(f, text=text, cursor="hand2", width=3)
        lab.grid(row=0, column=0, sticky="w", padx=2)
        lab.bind("<Button-1>", lambda e: self.app.select((self.kind, key)))
        return lab

    def x_button(self, f: ttk.Frame, col: int, command: Callable[[], None]) -> None:
        ttk.Button(f, text="✕", style="RowX.TButton", width=2, command=command).grid(
            row=0, column=col, sticky="e")

    def mark(self, lab: ttk.Label, key: int) -> None:
        selected = self.app.selection == (self.kind, key)
        lab.configure(foreground=theme.P["accent"] if selected else theme.P["text"],
                      font=theme.UI_BOLD if selected else theme.UI)

    def keys(self) -> list[int]:
        return []

    def refresh(self) -> None:
        keys = self.keys()
        self.rows.sync(keys)
        self.count.configure(text=f"Count  {len(keys)}")
        self.empty.configure(text="" if keys else self.empty_text())
        self.update_headers()

    def update_headers(self) -> None:
        pass

    def empty_text(self) -> str:
        return ""

    def add(self) -> None:
        pass

    def _build_row(self, f: ttk.Frame, key: Any) -> Any:
        raise NotImplementedError

    def _update_row(self, r: Any, key: Any) -> None:
        raise NotImplementedError

    def focus_key(self, key: Any) -> None:
        self.update_idletasks()
        r = self.rows.rows.get(key)
        if r is not None:
            r.first.focus_set()
            if isinstance(r.first, ttk.Entry):
                r.first.select_range(0, "end")
            self.scroll.canvas.yview_moveto(
                max(0.0, r.first.winfo_y() / max(self.scroll.inner.winfo_height(), 1)))

    def focus_first(self) -> None:
        keys = self.keys()
        if keys:
            self.focus_key(keys[0])


class NodesPanel(_RowsPanel):
    title = "Nodes"
    subtitle = "Where the joints are"
    info = "Type each node's x and y, or click on the canvas with the Node tool (N)."
    columns = [("#", 30), ("x", 96), ("y", 96), ("", 28)]
    add_text = "Add node"

    def keys(self) -> list[int]:
        return [n.id for n in self.truss.nodes]

    def build(self) -> None:
        super().build()
        ttk.Button(self.bottom, text="Import…", style="PanelGhost.TButton",
                   command=lambda: ImportDialog(self.app, "nodes")).grid(
            row=0, column=1, sticky="w", padx=6)

    def update_headers(self) -> None:
        u = self.truss.units.length
        self.header_labels[1].configure(text=f"x ({u})")
        self.header_labels[2].configure(text=f"y ({u})")

    def empty_text(self) -> str:
        return "No nodes yet. Click + Add node."

    def _build_row(self, f: ttk.Frame, nid: int) -> Any:
        self.grid_row(f)
        r = SimpleNamespace(id=self.id_label(f, str(nid), nid))
        r.x = Cell(f, lambda v: self.app.edit(lambda t: setattr(t.node(nid), "x", v),
                                              "move node"), width=10)
        r.y = Cell(f, lambda v: self.app.edit(lambda t: setattr(t.node(nid), "y", v),
                                              "move node"), width=10)
        r.x.grid(row=0, column=1, padx=2, sticky="ew")
        r.y.grid(row=0, column=2, padx=2, sticky="ew")
        self.x_button(f, 3, lambda: self.app.edit(lambda t: t.remove_node(nid), "delete node"))
        r.first = r.x
        return r

    def _update_row(self, r: Any, nid: int) -> None:
        n = self.truss.node(nid)
        r.x.set(n.x)
        r.y.set(n.y)
        self.mark(r.id, nid)

    def add(self) -> None:
        nodes = self.truss.nodes
        g = self.truss.units.grid_major
        x, y = (nodes[-1].x + g, nodes[-1].y) if nodes else (0.0, 0.0)
        nid = self.truss.next_node_id()
        self.app.add_node(x, y)
        self.app.focus_row(nid)


class ElementsPanel(_RowsPanel):
    title = "Elements"
    subtitle = "Which nodes each bar connects"
    info = ("Pick the start and end node of each element. Length and angle are worked out "
            "for you.")
    columns = [("#", 30), ("Start node", 92), ("End node", 92), ("", 28)]
    add_text = "Add element"
    kind = "member"

    def build(self) -> None:
        super().build()
        ttk.Checkbutton(self.body, text="Element properties: E, A, I and temperature",
                        variable=self.app.own_EA,
                        command=self.rebuild_rows).grid(row=2, column=0, sticky="w",
                                                        pady=(6, 0))

        ttk.Button(self.bottom, text="Import…", style="PanelGhost.TButton",
                   command=lambda: ImportDialog(self.app, "elements")).grid(
            row=0, column=1, sticky="w", padx=6)

    def rebuild_rows(self) -> None:
        self.rows.sync([])
        self.refresh()

    def keys(self) -> list[int]:
        return [m.id for m in self.truss.members]

    def empty_text(self) -> str:
        return ("Add at least two nodes first." if len(self.truss.nodes) < 2
                else "No elements yet. Click + Add element.")

    def _set(self, mid: int, attr: str, v: float | None) -> None:
        self.app.edit(lambda t: setattr(t.member(mid), attr, v), "edit element")

    def _build_row(self, f: ttk.Frame, mid: int) -> Any:
        self.grid_row(f)
        r = SimpleNamespace(id=self.id_label(f, f"E{mid}", mid))
        r.i = NodeCombo(f, lambda v: self._set(mid, "i", v))
        r.j = NodeCombo(f, lambda v: self._set(mid, "j", v))
        r.i.grid(row=0, column=1, padx=2, sticky="w")
        r.j.grid(row=0, column=2, padx=2, sticky="w")
        self.x_button(f, 3, lambda: self.app.edit(lambda t: t.remove_member(mid),
                                                  "delete element"))
        r.geom = ttk.Label(f, text="", style="Secondary.TLabel")
        r.geom.grid(row=1, column=1, columnspan=3, sticky="w", padx=2)
        r.first = r.i
        if self.app.own_EA.get():
            ea = ttk.Frame(f)
            ea.grid(row=2, column=1, columnspan=3, sticky="w", padx=2, pady=(2, 0))
            r.E = Cell(ea, lambda v: self._set(mid, "E", v), width=9, positive=True)
            r.A = Cell(ea, lambda v: self._set(mid, "A", v), width=7, positive=True)
            r.Eu = ttk.Label(ea, text="E", style="Secondary.TLabel")
            r.Au = ttk.Label(ea, text="A", style="Secondary.TLabel")
            for k, w in enumerate((r.Eu, r.E, r.Au, r.A)):
                w.grid(row=0, column=k, padx=(0, 4))
            r.I = Cell(ea, lambda v: self._set(mid, "I", v), width=9, positive=True,
                       blank=True)
            r.al = Cell(ea, lambda v: self._set(mid, "alpha", v), width=7)
            r.dT = Cell(ea, lambda v: self._set(mid, "dT", v), width=7)
            r.Iu = ttk.Label(ea, text="I", style="Secondary.TLabel")
            for k, w in enumerate((r.Iu, r.I, ttk.Label(ea, text="α", style="Secondary.TLabel"),
                                   r.al)):
                w.grid(row=1, column=k, padx=(0, 4), pady=(2, 0))
            ttk.Label(ea, text="ΔT", style="Secondary.TLabel").grid(row=2, column=2,
                                                                    padx=(0, 4), pady=(2, 0))
            r.dT.grid(row=2, column=3, padx=(0, 4), pady=(2, 0))
            ttk.Label(ea, text="I blank = solid round bar of area A", style="Secondary.TLabel"
                      ).grid(row=2, column=0, columnspan=2, sticky="w")
        return r

    def _update_row(self, r: Any, mid: int) -> None:
        t = self.truss
        m = t.member(mid)
        ids = [n.id for n in t.nodes]
        r.i.show(ids, m.i)
        r.j.show(ids, m.j)
        ok = t.has_node(m.i) and t.has_node(m.j) and m.i != m.j
        L = length(t, m) if ok else 0.0
        r.geom.configure(text=f"L = {num(L)} {t.units.length} · θ = {num(angle_deg(t, m))}°"
                         if L else "Pick two different nodes.")
        if hasattr(r, "E"):
            r.E.set(m.E)
            r.A.set(m.A)
            r.Eu.configure(text=f"E ({t.units.stress})")
            r.Au.configure(text=f"A ({t.units.area})")
            r.I.set(m.I)
            r.al.set(m.alpha)
            r.dT.set(m.dT)
            r.Iu.configure(text=f"I ({t.units.length}⁴)")
        self.mark(r.id, mid)

    def add(self) -> None:
        t = self.truss
        ids = [n.id for n in t.nodes]
        if len(ids) < 2:
            self.app.toast("Add at least two nodes first.")
            return
        joined = {frozenset((m.i, m.j)) for m in t.members}
        pairs = [(ids[-2], ids[-1]), *combinations(ids, 2)]
        pair = next((p for p in pairs if frozenset(p) not in joined), None)
        if pair is None:
            self.app.toast("Every pair of nodes is already joined. Add a node first.")
            return
        mid = t.next_member_id()
        E, A = self.app.default_E, self.app.default_A
        self.app.edit(lambda tr: tr.members.append(Member(mid, pair[0], pair[1], E, A)),
                      "add element")
        self.app.focus_row(mid)


class SupportsPanel(_RowsPanel):
    title = "Supports"
    subtitle = "How the truss is held"
    info = ("A pin blocks x and y (2 restraints). A roller blocks one direction (1 restraint). "
            "You need at least 3 restraints in total.")
    columns = [("#", 30), ("Node", 92), ("", 92), ("", 28)]
    add_text = "Add support"

    def keys(self) -> list[int]:
        return [n.id for n in self.truss.nodes if n.support != Support.FREE]

    def empty_text(self) -> str:
        return "No supports yet. Click + Add support."

    def _move(self, old: int, new: int) -> None:
        if new == old:
            return
        if self.truss.node(new).support != Support.FREE:
            self.app.toast(f"Node {new} already has a support.")
            self.refresh()
            return

        def move(t: Truss) -> None:
            t.node(new).support, t.node(old).support = t.node(old).support, Support.FREE
        self.app.edit(move, "move support")

    def build(self) -> None:
        super().build()
        ttk.Button(self.bottom, text="Delete all", style="PanelGhost.TButton",
                   command=self.app.delete_all_supports).grid(row=0, column=1, sticky="w",
                                                              padx=6)

    def _set(self, nid: int, sup: Support) -> None:
        self.app.set_support(nid, sup)

    def _build_row(self, f: ttk.Frame, nid: int) -> Any:
        self.grid_row(f)
        k = self.keys().index(nid) + 1
        r = SimpleNamespace(id=self.id_label(f, f"S{k}", nid))
        r.node = NodeCombo(f, lambda v: self._move(nid, v))
        r.node.grid(row=0, column=1, padx=2, sticky="w")
        ttk.Button(f, text="🗑 Delete", style="RowX.TButton",
                   command=lambda: self._set(nid, Support.FREE)).grid(row=0, column=2,
                                                                    columnspan=2, sticky="e")
        seg = ttk.Frame(f)
        seg.grid(row=1, column=0, columnspan=4, sticky="w", padx=2, pady=(3, 0))
        r.buttons = {}
        for c, (sup, label) in enumerate(SUPPORT_BUTTONS):
            b = ttk.Button(seg, text=label, style="Seg.TButton",
                           command=lambda s=sup: self._set(nid, s))
            b.grid(row=0, column=c, padx=(0, 2))
            r.buttons[sup] = b
        r.desc = ttk.Label(f, text="", style="Secondary.TLabel")
        r.desc.grid(row=2, column=0, columnspan=4, sticky="w", padx=2)
        # inclined: surface angle; other supports: optional settlement
        r.extra = ttk.Frame(f)
        r.extra.grid(row=3, column=0, columnspan=4, sticky="w", padx=2, pady=(2, 0))
        r.angle_lab = ttk.Label(r.extra, text="Surface angle (°)", style="Secondary.TLabel")
        r.angle = Cell(r.extra, lambda v: self._attr(nid, "support_angle", v), width=7)
        r.su_lab = ttk.Label(r.extra, text="Settlement u", style="Secondary.TLabel")
        r.su = Cell(r.extra, lambda v: self._attr(nid, "settle_u", v), width=8)
        r.sv_lab = ttk.Label(r.extra, text="v", style="Secondary.TLabel")
        r.sv = Cell(r.extra, lambda v: self._attr(nid, "settle_v", v), width=8)
        r.first = r.node
        return r

    def _attr(self, nid: int, attr: str, v: float) -> None:
        self.app.edit(lambda t: setattr(t.node(nid), attr, v), "edit support")

    def _update_row(self, r: Any, nid: int) -> None:
        n = self.truss.node(nid)
        r.node.show([x.id for x in self.truss.nodes], nid)
        for sup, b in r.buttons.items():
            b.configure(style="SegOn.TButton" if sup == n.support else "Seg.TButton")
        r.desc.configure(text=n.support.description)
        for w in r.extra.winfo_children():
            w.grid_remove()
        if n.support == Support.INCLINED:
            r.angle_lab.grid(row=0, column=0, padx=(0, 4))
            r.angle.grid(row=0, column=1)
            r.angle.set(n.support_angle)
        else:
            ru, rv = n.support.restrained
            unit = self.truss.units.length
            if ru:
                r.su_lab.configure(text=f"Settlement u ({unit})")
                r.su_lab.grid(row=0, column=0, padx=(0, 4))
                r.su.grid(row=0, column=1, padx=(0, 8))
                r.su.set(n.settle_u)
            if rv:
                r.sv_lab.configure(text=f"Settlement v ({unit})")
                r.sv_lab.grid(row=1, column=0, padx=(0, 4), pady=(2, 0), sticky="w")
                r.sv.grid(row=1, column=1, pady=(2, 0))
                r.sv.set(n.settle_v)
        self.mark(r.id, nid)

    def add(self) -> None:
        nid = next((n.id for n in self.truss.nodes if n.support == Support.FREE), None)
        if nid is None:
            self.app.toast("Every node already has a support." if self.truss.nodes
                           else "Add a node first.")
            return
        self._set(nid, Support.NORMAL)
        self.app.focus_row(nid)


class LoadsPanel(_RowsPanel):
    title = "Loads"
    subtitle = "Forces applied at the nodes"
    info = ("Pick a node, type the force, then choose a direction. Custom takes any angle, "
            "measured anticlockwise from +x.")
    columns = [("#", 30), ("Node", 64), ("Force", 120), ("", 28)]
    add_text = "Add load"

    def keys(self) -> list[int]:
        return [n.id for n in self.truss.nodes if n.Fx or n.Fy]

    def update_headers(self) -> None:
        self.header_labels[2].configure(text=f"Force ({self.truss.units.force})")

    def empty_text(self) -> str:
        return "No loads yet. Click + Add load."

    def _move(self, old: int, new: int) -> None:
        if new == old:
            return
        t = self.truss
        if t.node(new).Fx or t.node(new).Fy:
            self.app.toast(f"Node {new} already has a load.")
            self.refresh()
            return

        def move(tr: Truss) -> None:
            a, b = tr.node(old), tr.node(new)
            b.Fx, b.Fy, a.Fx, a.Fy = a.Fx, a.Fy, 0.0, 0.0
        self.app.edit(move, "move load")

    def _size(self, nid: int, mag: float) -> None:
        n = self.truss.node(nid)
        _, _, ang = load_parts(n.Fx, n.Fy)
        self.app.set_load(nid, *load_components(mag, ang))

    def _direction(self, nid: int, name: str, angle: float | None = None) -> None:
        n = self.truss.node(nid)
        mag, _, ang = load_parts(n.Fx, n.Fy)
        if name in DIRECTIONS:
            ang = DIRECTIONS[name]
        elif angle is not None:
            ang = angle
        else:  # Custom picked: keep the angle, unlock the field
            self.custom.add(nid)
            self.refresh()
            return
        self.app.set_load(nid, *load_components(mag, ang))

    def _build_row(self, f: ttk.Frame, nid: int) -> Any:
        self.grid_row(f)
        k = self.keys().index(nid) + 1
        r = SimpleNamespace(id=self.id_label(f, f"P{k}", nid))
        r.node = NodeCombo(f, lambda v: self._move(nid, v))
        r.node.grid(row=0, column=1, padx=2, sticky="w")
        r.size = Cell(f, lambda v: self._size(nid, v), width=10, positive=True)
        r.size.grid(row=0, column=2, padx=2, sticky="ew")
        self.x_button(f, 3, lambda: self.app.set_load(nid, 0.0, 0.0))
        line = ttk.Frame(f)
        line.grid(row=1, column=1, columnspan=3, sticky="w", padx=2, pady=(3, 0))
        r.dir = ttk.Combobox(line, values=[*DIRECTIONS, "Custom"], state="readonly", width=8)
        r.dir.grid(row=0, column=0)
        r.dir.bind("<<ComboboxSelected>>", lambda e: self._direction(nid, r.dir.get()))
        r.angle = Cell(line, lambda v: self._direction(nid, "Custom", v), width=7)
        r.angle.grid(row=0, column=1, padx=(6, 2))
        ttk.Label(line, text="°", style="Secondary.TLabel").grid(row=0, column=2)
        r.parts = ttk.Label(f, text="", style="Secondary.TLabel")
        r.parts.grid(row=2, column=1, columnspan=3, sticky="w", padx=2)
        r.first = r.size
        return r

    def _update_row(self, r: Any, nid: int) -> None:
        n = self.truss.node(nid)
        mag, name, ang = load_parts(n.Fx, n.Fy)
        if nid in self.custom:
            name = "Custom"
        r.node.show([x.id for x in self.truss.nodes], nid)
        r.size.set(mag)
        r.dir.set(name)
        r.angle.set(ang)
        r.angle.configure(state="normal" if name == "Custom" else "disabled")
        f = self.truss.units.force
        r.parts.configure(text=f"Fx = {num(n.Fx)}, Fy = {num(n.Fy)} {f}")
        self.mark(r.id, nid)

    def build(self) -> None:
        self.custom: set[int] = set()
        super().build()

    def add(self) -> None:
        t = self.truss
        free = [n for n in t.nodes if not (n.Fx or n.Fy)]
        if not free:
            self.app.toast("Every node already has a load." if t.nodes else "Add a node first.")
            return
        n = next((x for x in free if not x.support.restrained[1]), free[0])
        self.app.set_load(n.id, 0.0, -10.0)
        self.app.focus_row(n.id)


class ResultsSummary(ttk.Frame):
    """Right panel of the Results tab."""

    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=12)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="Results summary", style="Heading.TLabel").grid(row=0, column=0,
                                                                             sticky="w")
        self.scroll = ScrollFrame(self)
        self.scroll.grid(row=1, column=0, sticky="nsew", pady=(6, 0))

    def focus_key(self, key: Any) -> None:
        pass

    def focus_first(self) -> None:
        pass

    def refresh(self) -> None:
        P, app, inner = theme.P, self.app, self.scroll.inner
        for w in inner.winfo_children():
            w.destroy()
        t, res, u = app.truss, app.result, app.truss.units
        row = 0

        def section(title: str, lines: list[tuple[str, str, str]]) -> None:
            nonlocal row
            box = ttk.Frame(inner, padding=8, relief="solid", borderwidth=1)
            box.grid(row=row, column=0, sticky="ew", pady=(0, 8))
            box.columnconfigure(1, weight=1)
            ttk.Label(box, text=title, style="Secondary.TLabel").grid(row=0, column=0,
                                                                      columnspan=2, sticky="w")
            if len(lines) > 30:  # long lists: one scrolling text box, not a widget per value
                txt = tk.Text(box, height=12, width=34, font=theme.NUM, wrap="none",
                              relief="flat", background=P["panel"], foreground=P["text"])
                txt.grid(row=1, column=0, columnspan=2, sticky="ew")
                for left, right, color in lines:
                    tag = color or "plain"
                    txt.tag_configure(tag, foreground=color or P["text"])
                    txt.insert("end", f"{left:<16}{right:>20}\n", tag)
                txt.configure(state="disabled")
            else:
                r = 1
                for left, right, color in lines:
                    ttk.Label(box, text=left).grid(row=r, column=0, sticky="w")
                    wide = len(left) + len(right) > 30  # too wide: value on its own line
                    r += wide
                    ttk.Label(box, text=right, font=theme.NUM, anchor="e",
                              foreground=color or P["text"]).grid(
                        row=r, column=0 if wide else 1, columnspan=2 if wide else 1,
                        sticky="e")
                    r += 1
            row += 1

        def button(text: str, cmd: Callable[[], None]) -> None:
            nonlocal row
            ttk.Button(inner, text=text, command=cmd).grid(row=row, column=0, sticky="ew",
                                                           pady=(0, 6))
            row += 1

        if app.mechanism:
            ttk.Label(inner, text="Unstable structure", foreground=P["danger"],
                      font=theme.UI_BOLD).grid(row=row, column=0, sticky="w")
            ttk.Label(inner, text="The truss can move without stretching any element:\n"
                      + "\n".join(app.mechanism.unstable_dofs)
                      + "\nAdd an element or a support.", wraplength=app.px(250),
                      justify="left").grid(row=row + 1, column=0, sticky="w", pady=(2, 8))
            row += 2
            button("Back to the model", lambda: app.set_tab("Model"))
            return
        if not res:
            ttk.Label(inner, text="No results yet. Finish the model and press Run analysis.",
                      wraplength=app.px(250), justify="left").grid(row=row, column=0,
                                                                   sticky="w")
            row += 1
            button("Back to the model", lambda: app.set_tab("Model"))
            return
        section(f"Nodal displacements (u, v) [{u.length}]",
                [(f"Node {k}", f"{num(a)}, {num(b)}", "") for k, (a, b) in res.u.items()])
        section(f"Element force P [{u.force}] and stress σ [{u.stress}]",
                [(f"E{k} {state(p).lower()}", f"{num(p)} · {num(res.sigma[k])}",
                  P["tension"] if p > 0 else P["compression"] if p < 0 else P["text2"])
                 for k, p in res.P.items()])
        if res.buckling:
            section(f"Buckling: P_cr [{u.force}] · |P| / P_cr",
                    [(f"E{k} {'BUCKLES' if ratio >= 1 else 'ok'}",
                      f"{num(pcr)} · {ratio:.0%}",
                      P["danger"] if ratio >= 1 else "")
                     for k, (pcr, ratio) in res.buckling.items()])
        section(f"Support reactions (Rx, Ry) [{u.force}]",
                [(f"Node {k} · {t.node(k).support.label.lower()}", f"{num(a)}, {num(b)}", "")
                 for k, (a, b) in res.R.items()])
        section("Checks", [("Equilibrium residual", num(res.residual), ""),
                           ("Structure", res.determinacy.replace("Statically ", ""), ""),
                           ("cond(K_ff)", num(res.cond), "")])
        button("Open the stiffness matrix", lambda: app.set_tab("Stiffness matrix"))
        button("Open the report", lambda: app.set_tab("Report"))
        ttk.Button(inner, text="⤓  Export PDF report…", style="Primary.TButton",
                   command=app.export_pdf).grid(row=row, column=0, sticky="ew")


class _TextPanel(StepPanel):
    def build(self) -> None:
        self.text = tk.Text(self.body, wrap="none", height=10)
        ys = ttk.Scrollbar(self.body, orient="vertical", command=self.text.yview)
        xs = ttk.Scrollbar(self.body, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")

    def show(self, content: str) -> None:
        theme.style_text(self.text)
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")


class ReportPanel(_TextPanel):
    title = "Report"
    subtitle = ("Export a PDF report for printing or handing in. Below is a plain-text "
                "preview; the CSV holds every table for a spreadsheet.")

    def build(self) -> None:
        top = ttk.Frame(self.body)
        top.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Button(top, text="⤓  Export PDF report…", style="Primary.TButton",
                   command=self.app.export_pdf).grid(row=0, column=0)
        ttk.Label(top, text="Summary, drawing, input, results and every stiffness matrix, "
                            "on A4 pages.", style="Secondary.TLabel").grid(row=0, column=1,
                                                                          padx=10)
        holder = ttk.Frame(self.body)
        holder.grid(row=1, column=0, columnspan=2, sticky="nsew")
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=0)
        self.body.rowconfigure(1, weight=1)
        body, self.body = self.body, holder
        super().build()
        self.body = body
        f = ttk.Frame(self.body)
        f.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        for k, (label, cmd) in enumerate((
            ("Copy report", lambda: self.copy("report")),
            ("Copy CSV", lambda: self.copy("csv")),
            ("Save report…", lambda: self.save("report")),
            ("Save CSV…", lambda: self.save("csv")),
            ("Save plot…", self.app.save_plot),
            ("Save project…", self.app.save_as),
        )):
            ttk.Button(f, text=label, command=cmd).grid(row=0, column=k, padx=(0, 6))

    def refresh(self) -> None:
        res = self.app.result
        self.show(res.report if res else "Run the analysis to build the report.")

    def copy(self, what: str) -> None:
        res = self.app.result
        if not res:
            self.app.toast("Run the analysis first.")
            return
        self.clipboard_clear()
        self.clipboard_append(res.report if what == "report" else res.csv)
        self.app.toast("Copied the report." if what == "report" else "Copied the CSV.")

    def save(self, what: str) -> None:
        res = self.app.result
        if not res:
            self.app.toast("Run the analysis first.")
            return
        ext = ".txt" if what == "report" else ".csv"
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=ext,
            filetypes=[("Text", "*.txt")] if what == "report" else [("CSV", "*.csv")])
        if path:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(res.report if what == "report" else res.csv)
            self.app.toast(f"Saved {path}")


STEP_PANELS: dict[str, type[StepPanel]] = {
    "Setup": SetupPanel, "Nodes": NodesPanel, "Elements": ElementsPanel,
    "Supports": SupportsPanel, "Loads": LoadsPanel,
}
WIDE_PANELS: dict[str, type[Any]] = {"Stiffness matrix": StiffnessPanel,
                                           "Report": ReportPanel}

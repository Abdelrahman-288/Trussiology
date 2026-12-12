"""Right-hand step panels (Units → Nodes → Elements → Supports → Loads) and the wide text tabs.

Each step is a short explanation, a list of editable rows, an "+ Add" button, and Back / Next.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from itertools import combinations
from tkinter import simpledialog, ttk
from types import SimpleNamespace
from typing import TYPE_CHECKING, Any

from ..core import load_codes
from ..core.checks import CODES
from ..core.formatting import num
from ..core.geometry import angle_deg, length
from ..core.materials import MATERIALS
from ..core.model import Member, Support, Truss
from ..core.sections import families, family_of, names, section_in, section_name
from ..core.units import UNIT_SYSTEMS
from . import theme
from .dialogs import SpreadDialog
from .widgets.number_field import NumberField
from .widgets.rows import Cell, NodeCombo, Rows, ScrollFrame

if TYPE_CHECKING:
    from .app import MainWindow

STEPS = ["Units", "Nodes", "Elements", "Supports", "Loads"]
DIRECTIONS = {"Down": -90.0, "Up": 90.0, "Left": 180.0, "Right": 0.0}
SUPPORT_BUTTONS = [(Support.NORMAL, "Pin"), (Support.ROLLER_Y, "Roller y"),
                   (Support.ROLLER_X, "Roller x"), (Support.INCLINED, "Inclined"),
                   (Support.FIXED, "Fixed")]
ELEMENT_TYPES = ["Truss bar", "Frame"]
ONLY = {"": "Both ways", "tension": "Tension only", "compression": "Compression only"}
NO_GROUP = "(none)"  # the group list entry that takes an element out of its group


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
    title = "Units"
    subtitle = "Name, units and material"
    info = ("Name the truss and pick the units. E and A below are used for every new "
            "element (stiffness k = EA/L).")

    def build(self) -> None:
        scroll = ScrollFrame(self.body)  # scrolls on short screens (768 px laptops)
        scroll.grid(row=0, column=0, sticky="nsew")
        b = scroll.inner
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
            btn.grid(row=k // 3, column=k % 3, padx=(0, 4), pady=(0, 4), sticky="ew")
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
        ttk.Label(b, text="Design checks and report").grid(row=8, column=0, sticky="w",
                                                           pady=(12, 0))
        g = ttk.Frame(b)
        g.grid(row=9, column=0, sticky="ew", pady=(2, 0))
        g.columnconfigure(1, weight=1)
        self.allow = Cell(g, lambda v: self._set("allowable", v), width=10, positive=True,
                          blank=True)
        self.gamma = Cell(g, lambda v: self._set("unit_weight", v), width=10, positive=True,
                          blank=True)
        self.project = tk.StringVar()
        self.project_entry = ttk.Entry(g, textvariable=self.project, width=10)
        for seq in ("<Return>", "<FocusOut>"):
            self.project_entry.bind(seq, lambda e: self._set_project())
        self.allow_l, self.gamma_l = (ttk.Label(g, style="Secondary.TLabel") for _ in range(2))
        self.material = ttk.Combobox(g, values=list(MATERIALS), state="readonly", width=10)
        self.material.bind("<<ComboboxSelected>>", lambda e: self.app.set_material(
            self.material.get()))
        self.defl = Cell(g, lambda v: self._set("defl_limit", v), width=10, positive=True,
                         blank=True)
        self.code = ttk.Combobox(g, values=list(CODES), state="readonly", width=10)
        self.code.bind("<<ComboboxSelected>>", lambda e: self._set_code())

        def lab(text: str) -> ttk.Label:
            return ttk.Label(g, text=text, style="Secondary.TLabel")
        for k, (lab_, w) in enumerate(((lab("Material"), self.material),
                                       (lab("Check to"), self.code),
                                       (self.allow_l, self.allow), (self.gamma_l, self.gamma),
                                       (lab("Deflection span /"), self.defl),
                                       (lab("Project no."), self.project_entry))):
            lab_.grid(row=k, column=0, sticky="w", padx=(0, 8), pady=1)
            w.grid(row=k, column=1, sticky="ew", pady=1)
        ttk.Label(b, text="Blank = check off: σ allow (utilisation), γ (self-weight), "
                          "span / (deflection, e.g. 250).", style="Secondary.TLabel",
                  wraplength=self.app.px(250)).grid(row=10, column=0, sticky="w", pady=(2, 0))
        self.p_delta = tk.BooleanVar()
        ttk.Checkbutton(b, text="Second-order (P-Δ) analysis", variable=self.p_delta,
                        command=self._set_p_delta).grid(row=11, column=0, sticky="w",
                                                        pady=(8, 0))

    def _set_p_delta(self) -> None:
        on = self.p_delta.get()
        if on != self.truss.second_order:
            self.app.edit(lambda t: setattr(t, "second_order", on), "second-order analysis")

    def _set(self, attr: str, v: float | None) -> None:
        if v != getattr(self.truss, attr):
            self.app.edit(lambda t: setattr(t, attr, v), attr.replace("_", " "))

    def _set_code(self) -> None:
        code = "" if self.code.get() == CODES[0] else self.code.get()
        if code != self.truss.design_code:
            self.app.edit(lambda t: setattr(t, "design_code", code), "design code")

    def _set_project(self) -> None:
        text = self.project.get().strip()
        if text != self.truss.project_no:
            self.app.edit(lambda t: setattr(t, "project_no", text), "project number")

    def apply_all(self) -> None:
        E, A = self.E.get(), self.A.get()
        if E is not None and A is not None:
            self.app.apply_EA_to_all(E, A)

    def rename(self) -> None:
        name = self.name.get().strip() or "My truss"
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
        self.allow.set(self.truss.allowable)
        self.material.set(self.truss.material or "Custom")
        self.defl.set(self.truss.defl_limit)
        self.code.set(self.truss.design_code or CODES[0])
        self.allow_l.configure(text=f"{'fy' if self.truss.design_code else 'σ allow'} "
                                    f"({u.stress})")
        self.gamma.set(self.truss.unit_weight)
        self.p_delta.set(self.truss.second_order)
        self.gamma_l.configure(text=f"γ ({u.force}/{u.length}³)")
        if self.focus_get() is not self.project_entry:
            self.project.set(self.truss.project_no)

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
            "for you. A truss bar carries axial force only; a frame also bends, with rigid "
            "ends unless pinned.")
    columns = [("#", 30), ("Start node", 92), ("End node", 92), ("", 28)]
    add_text = "Add element"
    kind = "member"

    def build(self) -> None:
        super().build()
        ttk.Checkbutton(self.body, text="Element properties: E, A, I and temperature",
                        variable=self.app.own_EA,
                        command=self.rebuild_rows).grid(row=2, column=0, sticky="w",
                                                        pady=(6, 0))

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
        # truss bar or frame (beam-column); a frame end is rigid unless pinned
        kind = ttk.Frame(f)
        kind.grid(row=3, column=0, columnspan=4, sticky="w", padx=(28, 2), pady=(3, 0))
        r.kind = ttk.Combobox(kind, values=ELEMENT_TYPES, state="readonly", width=9)
        r.kind.grid(row=0, column=0, padx=(0, 6))
        r.kind.bind("<<ComboboxSelected>>", lambda e: self._set(
            mid, "frame", r.kind.get() == "Frame"))
        # tension-only / compression-only (cables, X-bracing): the solver switches them
        r.only = ttk.Combobox(kind, values=list(ONLY.values()), state="readonly", width=15)
        r.only.grid(row=0, column=3, padx=(6, 0))
        r.only.bind("<<ComboboxSelected>>", lambda e: self._set(
            mid, "only", next(k for k, v in ONLY.items() if v == r.only.get())))
        r.pin_i, r.pin_j = tk.BooleanVar(), tk.BooleanVar()
        r.pin_i_b = ttk.Checkbutton(kind, text="Pin at i", variable=r.pin_i, command=lambda: (
            self._set(mid, "hinge_i", r.pin_i.get())))
        r.pin_j_b = ttk.Checkbutton(kind, text="Pin at j", variable=r.pin_j, command=lambda: (
            self._set(mid, "hinge_j", r.pin_j.get())))
        r.first = r.i
        if self.app.own_EA.get():
            # one property per line, so every field fits the panel width
            ea = ttk.Frame(f)
            ea.grid(row=2, column=0, columnspan=4, sticky="ew", padx=(28, 2), pady=(4, 0))
            ea.columnconfigure(1, weight=1)
            r.E = Cell(ea, lambda v: self._set(mid, "E", v), width=8, positive=True)
            r.A = Cell(ea, lambda v: self._set(mid, "A", v), width=8, positive=True)
            r.I = Cell(ea, lambda v: self._set(mid, "I", v), width=8, positive=True,
                       blank=True)
            r.al = Cell(ea, lambda v: self._set(mid, "alpha", v), width=8)
            r.dT = Cell(ea, lambda v: self._set(mid, "dT", v), width=8)
            r.K = Cell(ea, lambda v: self._set(mid, "K", v), width=8, positive=True)
            r.Eu, r.Au, r.Iu = (ttk.Label(ea, style="Secondary.TLabel") for _ in range(3))
            # family first, then the size: the catalogue families are long lists
            sec_box = ttk.Frame(ea)
            r.fam = ttk.Combobox(sec_box, values=families(), state="readonly", width=12)
            r.sec = ttk.Combobox(sec_box, values=[], state="readonly", width=14)
            r.fam.grid(row=0, column=0, padx=(0, 4), sticky="w")
            r.sec.grid(row=0, column=1, sticky="w")
            r.fam.bind("<<ComboboxSelected>>", lambda e: self._family(r))
            r.sec.bind("<<ComboboxSelected>>", lambda e: self._section(mid, r.sec.get()))
            fields = ((ttk.Label(ea, text="Section", style="Secondary.TLabel"), sec_box),
                      (r.Eu, r.E), (r.Au, r.A), (r.Iu, r.I),
                      (ttk.Label(ea, text="α (1/°)", style="Secondary.TLabel"), r.al),
                      (ttk.Label(ea, text="ΔT (°)", style="Secondary.TLabel"), r.dT),
                      (ttk.Label(ea, text="K (buckling)", style="Secondary.TLabel"), r.K))
            for k, (lab, cell) in enumerate(fields):
                lab.grid(row=k, column=0, sticky="w", padx=(0, 8), pady=1)
                cell.grid(row=k, column=1, sticky="ew", pady=1)
            ttk.Label(ea, text="Leave I blank for a solid round bar.",
                      style="Secondary.TLabel").grid(row=7, column=0, columnspan=2,
                                                     sticky="w", pady=(2, 0))
        # design group: elements in one group share one section when auto-sized
        grp = ttk.Frame(f)
        grp.grid(row=4, column=0, columnspan=4, sticky="w", padx=(28, 2), pady=(3, 0))
        ttk.Label(grp, text="Group", style="Secondary.TLabel").grid(row=0, column=0,
                                                                   padx=(0, 6))
        r.grp = ttk.Combobox(grp, values=[], state="readonly", width=16)
        r.grp.grid(row=0, column=1, padx=(0, 6))
        r.grp.bind("<<ComboboxSelected>>", lambda e: self._group(mid, r.grp.get()))
        ttk.Button(grp, text="New group…", command=lambda: self._new_group(mid)).grid(
            row=0, column=2)
        return r

    def _section(self, mid: int, name: str) -> None:
        A, I = section_in(name, self.truss.units)  # noqa: E741

        def apply(t: Truss) -> None:
            t.member(mid).A, t.member(mid).I = A, I
        self.app.edit(apply, f"section {name}")

    def _family(self, r: Any) -> None:
        r.sec.configure(values=names(r.fam.get()))
        r.sec.set("")

    def _group(self, mid: int, name: str) -> None:
        group = "" if name == NO_GROUP else name

        def apply(t: Truss) -> None:
            t.member(mid).group = group
        self.app.edit(apply, "group")

    def _new_group(self, mid: int) -> None:
        name = (simpledialog.askstring("New group", "Name the group, for example Top chord:",
                                       parent=self) or "").strip()
        if not name or name == NO_GROUP:
            return

        def apply(t: Truss) -> None:
            if name not in t.groups:
                t.groups.append(name)
            t.member(mid).group = name
        self.app.edit(apply, "new group")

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
        r.kind.set(ELEMENT_TYPES[m.frame])
        r.pin_i.set(m.hinge_i)
        r.pin_j.set(m.hinge_j)
        r.only.set(ONLY[m.only])
        for col, b in ((1, r.pin_i_b), (2, r.pin_j_b)):
            if m.frame:
                b.grid(row=0, column=col, padx=(0, 4))
            else:
                b.grid_remove()
        if hasattr(r, "E"):
            r.E.set(m.E)
            r.A.set(m.A)
            r.Eu.configure(text=f"E ({t.units.stress})")
            r.Au.configure(text=f"A ({t.units.area})")
            r.I.set(m.I)
            r.al.set(m.alpha)
            r.dT.set(m.dT)
            r.K.set(m.K)
            r.Iu.configure(text=f"I ({t.units.length}⁴)")
            name = section_name(m.A, m.I, t.units) or "Custom"
            r.fam.set(family_of(name) or "Custom")
            r.sec.configure(values=names(family_of(name)))
            r.sec.set(name)
        groups = [*t.groups, *([m.group] if m.group and m.group not in t.groups else [])]
        r.grp.configure(values=[NO_GROUP, *groups])
        r.grp.set(m.group or NO_GROUP)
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
            "Fixed also blocks rotation, for frames. You need at least 3 restraints in total.")
    columns = [("#", 30), ("Node", 92), ("", 92), ("", 28)]
    add_text = "Add support"

    def keys(self) -> list[int]:
        return [n.id for n in self.truss.nodes if n.support != Support.FREE or n.kx or n.ky]

    def empty_text(self) -> str:
        return "No supports yet. Click + Add support."

    def _move(self, old: int, new: int) -> None:
        if new == old:
            return
        if new in self.keys():
            self.app.toast(f"Node {new} already has a support.")
            self.refresh()
            return

        def move(t: Truss) -> None:
            a, b = t.node(new), t.node(old)
            a.support, a.kx, a.ky = b.support, b.kx, b.ky
            b.support, b.kx, b.ky = Support.FREE, 0.0, 0.0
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
            b.grid(row=c // 3, column=c % 3, padx=(0, 2), pady=(0, 2), sticky="ew")
            r.buttons[sup] = b  # two rows of three: fits the 300 px panel at 1366 × 768
        r.spring = ttk.Button(seg, text="Spring", style="Seg.TButton",
                              command=lambda: self.app.set_support(nid, Support.FREE, True))
        n_b = len(SUPPORT_BUTTONS)
        r.spring.grid(row=n_b // 3, column=n_b % 3, padx=(0, 2), pady=(0, 2), sticky="ew")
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
        r.kx_lab = ttk.Label(r.extra, text="Spring kx", style="Secondary.TLabel")
        r.kx = Cell(r.extra, lambda v: self._attr(nid, "kx", v), width=8)
        r.ky_lab = ttk.Label(r.extra, text="Spring ky", style="Secondary.TLabel")
        r.ky = Cell(r.extra, lambda v: self._attr(nid, "ky", v), width=8)
        r.first = r.node
        return r

    def _attr(self, nid: int, attr: str, v: float) -> None:
        self.app.edit(lambda t: setattr(t.node(nid), attr, v), "edit support")

    def _update_row(self, r: Any, nid: int) -> None:
        n = self.truss.node(nid)
        r.node.show([x.id for x in self.truss.nodes], nid)
        on_springs = n.support == Support.FREE
        for sup, b in r.buttons.items():
            b.configure(style="SegOn.TButton" if sup == n.support else "Seg.TButton")
        r.spring.configure(style="SegOn.TButton" if on_springs else "Seg.TButton")
        r.desc.configure(text="Springs: held by stiffness kx, ky (force per length); 0 = free."
                         if on_springs else n.support.description)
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
            k_unit = f"{self.truss.units.force}/{unit}"
            for row, held, lab_, cell, value, name in (
                    (2, ru, r.kx_lab, r.kx, n.kx, "kx"), (3, rv, r.ky_lab, r.ky, n.ky, "ky")):
                if not held:
                    lab_.configure(text=f"Spring {name} ({k_unit})")
                    lab_.grid(row=row, column=0, padx=(0, 4), pady=(2, 0), sticky="w")
                    cell.grid(row=row, column=1, pady=(2, 0))
                    cell.set(value)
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

    def build(self) -> None:
        self.custom: set[int] = set()
        super().build()
        b = self.body
        self.scroll.grid(row=1)
        self.bottom.grid(row=2)
        b.rowconfigure(0, weight=0)
        b.rowconfigure(1, weight=1)
        top = ttk.Frame(b)
        top.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="Load case").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.case = ttk.Combobox(top, state="readonly", width=8)
        self.case.grid(row=0, column=1, sticky="ew")
        self.case.bind("<<ComboboxSelected>>", lambda e: self.app.edit(
            lambda t: t.switch_case(self.case.get()), "switch load case"))
        ttk.Button(top, text="+ New case", style="PanelGhost.TButton",
                   command=self.new_case).grid(row=0, column=2, padx=(6, 0))
        ttk.Label(top, text="Combination").grid(row=1, column=0, sticky="w", padx=(0, 8),
                                                pady=(6, 0))
        self.combo = tk.StringVar()
        self.combo_entry = ttk.Entry(top, textvariable=self.combo)
        self.combo_entry.grid(row=1, column=1, columnspan=2, sticky="ew", pady=(6, 0))
        for seq in ("<Return>", "<FocusOut>"):
            self.combo_entry.bind(seq, lambda e: self.set_combo())
        ttk.Label(top, text="e.g. 1.2D + 1.6L; blank: this case",
                  style="Secondary.TLabel").grid(row=2, column=1, columnspan=2, sticky="w")
        gen = ttk.Frame(top)  # combinations generated from a code, into the field above
        gen.grid(row=3, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        gen.columnconfigure(0, weight=1)
        self.code = ttk.Combobox(gen, state="readonly", values=load_codes.CODES)
        self.code.set(load_codes.CODES[0])
        self.code.grid(row=0, column=0, sticky="ew")
        ttk.Button(gen, text="Fill from code", style="PanelGhost.TButton",
                   command=self.fill_from_code).grid(row=0, column=1, padx=(6, 0))
        ttk.Button(top, text="Load along elements…", command=lambda: SpreadDialog(self.app)
                   ).grid(row=4, column=0, columnspan=3, sticky="ew", pady=(6, 0))
        self.wlist = ttk.Frame(top)  # loads along frame elements in this case
        self.wlist.grid(row=5, column=0, columnspan=3, sticky="ew", pady=(4, 0))

    def new_case(self) -> None:
        from tkinter import simpledialog

        name = simpledialog.askstring("New load case", "Short name, for example L, W or S:",
                                      parent=self)
        if name is None:
            return
        name = name.strip()
        if not name.isidentifier():
            self.app.toast("Use letters and digits only, starting with a letter.")
        elif name in self.truss.case_names():
            self.app.toast(f"There is already a case {name}.")
        else:
            self.app.edit(lambda t: t.switch_case(name), f"new load case {name}")

    def fill_from_code(self) -> None:
        code = self.code.get()
        try:
            texts = load_codes.generate(code, self.truss)
        except ValueError as exc:
            self.app.toast(str(exc))
            return
        if not texts:
            self.app.toast(f"No {code} combination fits the load cases in this truss.")
            return
        text = load_codes.combo_text(texts)
        self.app.edit(lambda t: setattr(t, "combo", text), f"{code} combinations")

    def set_combo(self) -> None:
        text = self.combo.get().strip()
        if text != self.truss.combo:
            self.app.edit(lambda t: setattr(t, "combo", text), "load combination")

    def refresh(self) -> None:
        super().refresh()
        self.case.configure(values=self.truss.case_names())
        self.case.set(self.truss.case)
        if self.focus_get() is not self.combo_entry:
            self.combo.set(self.truss.combo)
        for w in self.wlist.winfo_children():
            w.destroy()
        t = self.truss
        unit = f"{t.units.force}/{t.units.length}"
        for k, w in enumerate(t.member_loads):
            if w.case != t.case:
                continue
            _, name, _ = load_parts(math.cos(math.radians(w.angle)),
                                    math.sin(math.radians(w.angle)))
            size = num(w.w1) if w.w1 == w.w2 else f"{num(w.w1)} → {num(w.w2)}"
            where = (f"{num(w.angle)}° from the axis" if w.local else
                     name.lower() if name != "Custom" else f"{num(w.angle)}°")
            ttk.Label(self.wlist, text=f"E{w.member}: w = {size} {unit}, {where}",
                      style="Secondary.TLabel").grid(row=k, column=0, sticky="w")
            ttk.Button(self.wlist, text="✕", style="RowX.TButton", width=3,
                       command=lambda k=k: self.app.edit(
                           lambda tr: tr.member_loads.pop(k), "delete element load")
                       ).grid(row=k, column=1, sticky="e")
        self.wlist.columnconfigure(0, weight=1)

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

    def add(self) -> None:
        t = self.truss
        free = [n for n in t.nodes if not (n.Fx or n.Fy)]
        if not free:
            self.app.toast("Every node already has a load." if t.nodes else "Add a node first.")
            return
        n = next((x for x in free if not x.support.restrained[1]), free[0])
        self.app.set_load(n.id, 0.0, -10.0)
        self.app.focus_row(n.id)


STEP_PANELS: dict[str, type[StepPanel]] = {
    "Units": SetupPanel, "Nodes": NodesPanel, "Elements": ElementsPanel,
    "Supports": SupportsPanel, "Loads": LoadsPanel,
}

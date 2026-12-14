"""3D model window: draw with the mouse or type the input, see the results and the 3D view.

Modes (the row under the toolbar): Turn (left-drag turns the view), Node (click the work
plane to add a node, snapped to the grid), Member (click two nodes, or empty plane points,
to add a member), Select (click to select, Ctrl-click to add, drag selected nodes to move).
Right-drag pans, the wheel zooms. Every drawing edit rewrites the text input, so typing and
drawing stay in step; Ctrl+Z and Ctrl+Y undo and redo whole edits. Opened from
File > New 3D model. It keeps its own model and file; the 2D project is not touched.
"""

from __future__ import annotations

import math
import time
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Any

import numpy as np

from ..core import space, space_results, space_templates
from ..core import space_design as design
from ..core.formatting import num
from ..core.model import Support
from ..core.results import InputError, SolveError
from ..core.space import axes, buckling_factors
from ..core.space_checks import model_issues
from ..core.space_draw import (
    WorkPlane,
    add_member,
    add_node,
    array_linear,
    copy_to_level,
    delete,
    keep_comments,
    merge_nodes,
    midpoints,
    move,
    ortho_point,
    parse_point,
    plane_point,
    set_design,
    set_field,
    set_second_order,
)
from ..core.space_grids import add_grid, add_storey, intersections, storey_nodes
from ..core.space_report import report_sheets, takeoff_rows
from ..core.xlsx import write_xlsx
from ..persistence import project_file
from ..plotting.space_report_pdf import write_space_pdf
from . import theme
from .viewport3d import Viewport
from .widgets.support_symbol import draw_support

if TYPE_CHECKING:
    pass

EXAMPLE = """# Space truss (tripod): apex loaded down, three pinned legs. Units: N, cm.
node 1 0 0 300 load=0,0,-1000,0,0,0
node 2 200 0 0 fix=pin
node 3 -100 173.2 0 fix=pin
node 4 -100 -173.2 0 fix=pin
member 1 1 2 2e7 1.5
member 2 1 3 2e7 1.5
member 3 1 4 2e7 1.5
"""
NODE_COLUMNS = ("id", "x", "y", "z", "fix", "Fx", "Fy", "Fz", "Mx", "My", "Mz")
FORCE_COLUMNS = ("member", "end", "N", "Vy", "Vz", "T", "My", "Mz")
DIAGRAMS = (
    "no diagram",
    "Mz (bending in x-y)",
    "My (bending in x-z)",
    "N (axial)",
    "Vy (shear)",
    "Vz (shear)",
    "T (torsion)",
    "reactions",
)
DIAGRAM_KEYS = {"N (axial)": "N", "Vy (shear)": "Vy", "Vz (shear)": "Vz", "T (torsion)": "T",
                "Mz (bending in x-y)": "Mz", "My (bending in x-z)": "My"}  # fmt: skip
CHIP_ROW = ("Model", "Utilisation", "Deflection", "N", "My", "Mz")  # shown in the toolbar row
# The chips above the view: each sets the colour, the diagram and the deflection scale.
CHIPS: dict[str, tuple[str, str, float]] = {
    "Model": ("force", DIAGRAMS[0], 0.0),
    "Utilisation": ("utilisation", DIAGRAMS[0], 0.0),
    "Deflection": ("force", DIAGRAMS[0], 100.0),
    "N": ("force", "N (axial)", 0.0),
    "My": ("force", "My (bending in x-z)", 0.0),
    "Mz": ("force", "Mz (bending in x-y)", 0.0),
    "Reactions": ("force", DIAGRAMS[-1], 0.0),
}
MEMBER_COLUMNS = ("id", "i", "j", "E", "A", "frame", "G", "J", "Iy", "Iz", "roll", "relI", "relJ")
SUPPORTS = ("pin", "fixed", "free")  # the presets of core.space (fix=...)
MODES = ("Turn", "Node", "Member", "Select", "Support", "Measure")
ALL_CASES = "all cases"
ALL_STOREYS = "all storeys"
LABELS = ("no labels", "node numbers", "member numbers", "both")
COLOUR_BY = ("force", "utilisation", "section")
UTIL_OK, UTIL_FULL = 0.8, 1.0  # utilisation colours: green up to 0.8, amber up to 1.0, then red
UTIL_COLOURS = ("#639922", "#EF9F27", "#E24B4A")  # the green, amber and red of the palette
SECTION_COLOURS = ("#8e44ad", "#d35400", "#16a085", "#2c3e50", "#c0392b", "#7f8c8d")
PLANES = {"XY": 2, "XZ": 1, "YZ": 0}  # plane name → normal axis
PICK_NODE_PX, PICK_MEMBER_PX, CLICK_PX = 10.0, 6.0, 4.0
SNAP_PX = 12.0  # object snap reaches this far (screen pixels)
ALIASES = {  # command line words → what they do (modes, or the tool's own action)
    "L": "Member",
    "LINE": "Member",
    "N": "Node",
    "NODE": "Node",
    "M": "Select",
    "MOVE": "Select",
    "SEL": "Select",
}


def _seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = (
        0.0
        if dx == dy == 0
        else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    )
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _number(text: str) -> float:
    try:
        return float(text)
    except ValueError:
        raise ValueError(f"{text!r} is not a number.") from None


class _Tip:
    """A small tooltip that shows beside a widget while the pointer is over it."""

    def __init__(self, widget: tk.Misc, text: str) -> None:
        self.widget, self.text, self.win = widget, text, None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, _e: tk.Event) -> None:
        if self.win is not None:
            return
        self.win = tk.Toplevel(self.widget)
        self.win.wm_overrideredirect(True)
        self.win.wm_geometry(f"+{self.widget.winfo_rootx() + 34}+{self.widget.winfo_rooty() + 4}")
        tk.Label(self.win, text=self.text, bg=theme.P["panel"], fg=theme.P["text"],
                 bd=1, relief="solid", padx=6, pady=2).pack()  # fmt: skip

    def _hide(self, _e: tk.Event) -> None:
        if self.win is not None:
            self.win.destroy()
            self.win = None


def support_kind(fix: tuple[bool, ...]) -> Support | None:
    """The 2D symbol that reads right for a 3D support: every direction held is fixed, the
    three translations a pin, some of them a roller; None when no translation is held."""
    if all(fix):
        return Support.FIXED
    if all(fix[:3]):
        return Support.NORMAL
    return Support.ROLLER_Y if any(fix[:3]) else None


class SpaceWindow(ttk.Frame):
    """The 3D editor. It lives in the main window's 3D tab (MainWindow.set_tab("3D"))."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.path: Path | None = None
        self.model: space.Space = space.Space()
        self.result: space.SpaceResult | None = None
        self._turn = False  # a left drag in Turn mode orbits the view
        self._turn_last: tuple[int, int] | None = None
        self._press_xy: tuple[float, float] | None = None  # left press in a drawing mode
        self._move: tuple[space.Space, str, set[int], tuple[float, float, float]] | None = None
        self._move_start: tuple[float, float, float] | None = None
        self.undo_stack: list[str] = []
        self.redo_stack: list[str] = []
        self.sel_nodes: set[int] = set()
        self.sel_members: set[int] = set()
        self.pending: int | None = None  # the first node of a member being drawn
        self.mode = tk.StringVar(value="Turn")
        self.support_kind = tk.StringVar(value="pin")
        self.plane_name = tk.StringVar(value="XY")
        self.plane_at = tk.StringVar(value="0")
        self.grid_var = tk.StringVar(value="100")
        self.copy_by = tk.StringVar(value="300")
        self.combo = tk.StringVar(value=ALL_CASES)
        self.choice: str | None = None
        self.diagram = tk.StringVar(value="no diagram")
        self.allow = tk.StringVar(value="0")
        self.pdelta = tk.BooleanVar(value=False)
        self.design_code = tk.StringVar(value="allowable")
        self.ortho = tk.BooleanVar(value=False)  # F8: drawn lines run along the axes
        self.osnap = tk.BooleanVar(value=True)  # snap to nodes and member midpoints
        self.last_point: tuple[float, float, float] | None = None  # last typed or drawn point
        self.saved_views: dict[str, tuple[float, float, tuple[float, ...], float, bool]] = {}
        self._measure_from: tuple[float, float, float] | None = None  # first point of a measure
        self._measure_line: tuple[tuple[float, float, float], tuple[float, float, float]] | None = (
            None
        )
        self.defl_pct = tk.DoubleVar(value=100.0)  # the deflection scale, in % of the auto scale
        self._anim = False  # the deflected shape moves while this is on
        self._phase = 0.0
        self._t0 = 0.0
        self.anim_kind = tk.StringVar(value="Bounce")  # as on the 2D canvas
        self.flow_var = tk.BooleanVar(value=True)  # flow marks: out in tension, in otherwise
        self._box: tuple[float, float] | None = None  # the window or crossing box in progress
        P = theme.P
        self.chip = tk.StringVar(value="Model")
        self.storey_var = tk.StringVar(value=ALL_STOREYS)
        self.labels_var = tk.StringVar(value=LABELS[0])
        self.colour_var = tk.StringVar(value=COLOUR_BY[0])
        self.view_name = tk.StringVar()
        self.perspective = tk.BooleanVar(value=False)
        self.live = tk.BooleanVar(value=True)  # every edit solves again while this is on
        self.snap_grid = tk.BooleanVar(value=True)
        self.grid_on = tk.BooleanVar(value=True)
        self._plan_fitted = False
        self._tool_buttons: list[tuple[tk.Button, str, str]] = []

        # the bottom rows first, so the main area never pushes them out of the window
        self.legend = ttk.Frame(self, padding=(8, 2))  # the status bar
        self.legend.pack(side="bottom", fill="x")
        for text, var in (("Snap", self.snap_grid), ("Grid", self.grid_on),
                          ("Ortho (F8)", self.ortho), ("Osnap", self.osnap)):  # fmt: skip
            tk.Checkbutton(
                self.legend, text=text, variable=var, indicatoron=0, bd=0, padx=8, pady=2,
                bg=P["chrome"], fg=P["text2"], selectcolor=P["accent_wash"],
                activebackground=P["chrome"], command=self.draw,
            ).pack(side="left", padx=(0, 4))  # fmt: skip
        self.ucs_label = ttk.Label(self.legend, style="Secondary.TLabel")
        self.ucs_label.pack(side="left", padx=(8, 12))
        self.legend_title = ttk.Label(self.legend, style="Secondary.TLabel")
        self.legend_title.pack(side="left")
        self._legend_labels = [ttk.Label(self.legend) for _ in range(3)]
        self.cursor_xyz = ttk.Label(self.legend, style="Secondary.TLabel", font=theme.NUM)
        self.cursor_xyz.pack(side="right")
        cmd_row = ttk.Frame(self, padding=(8, 4))
        cmd_row.pack(side="bottom", fill="x")
        self.cmd_prompt = ttk.Label(cmd_row, font=theme.NUM, text="Command:")
        self.cmd_prompt.pack(side="left")
        self.cmd = tk.Entry(
            cmd_row, font=theme.NUM, bd=0, highlightthickness=1, bg=P["field"], fg=P["text"],
            highlightbackground=P["border"], highlightcolor=P["accent"], insertbackground=P["text"],
        )  # fmt: skip
        self.cmd.pack(side="left", fill="x", expand=True, padx=6)
        self.cmd.bind("<Return>", lambda _e: self._command())
        self.cmd.bind("<Escape>", lambda _e: self._clear_selection())
        self.status = ttk.Label(cmd_row, style="Secondary.TLabel")
        self.status.pack(side="right")
        self.props = ttk.Label(
            self
        )  # the properties text, read by the tests; the card shows it now

        # one toolbar row: the views, the result modes, and the case and live solve on the right
        bar = ttk.Frame(self, padding=(8, 4))
        bar.pack(fill="x")
        for name in ("Top", "Front", "Iso"):
            ttk.Button(bar, text=name, width=6, command=lambda n=name: self.view.set_view(n)).pack(
                side="left", padx=2
            )
        ttk.Button(bar, text="Extents", width=8, command=self._zoom_extents).pack(
            side="left", padx=2
        )
        ttk.Frame(bar, width=16).pack(side="left")
        for name in CHIP_ROW:
            tk.Radiobutton(
                bar, text=name, value=name, variable=self.chip, indicatoron=0, bd=0, padx=9, pady=3,
                command=lambda n=name: self._chip_set(n), bg=P["chrome"], fg=P["text2"],
                selectcolor=P["accent_wash"], activebackground=P["chrome"],
                activeforeground=P["accent"],
            ).pack(side="left", padx=2)  # fmt: skip
        self.combo_box = ttk.Combobox(bar, width=16, state="readonly", textvariable=self.combo)
        self.combo_box.pack(side="right", padx=(4, 0))
        self.combo_box.bind("<<ComboboxSelected>>", lambda _e: self._run())
        ttk.Checkbutton(bar, text="Live solve", variable=self.live).pack(side="right", padx=4)
        ttk.Button(bar, text="Solve", command=self.solve).pack(side="right", padx=4)
        self.diagram = tk.StringVar(value="no diagram")  # set by the chips and the card

        main = ttk.Frame(self)
        main.pack(fill="both", expand=True)

        # the tool rail: icons with tooltips; tools that are not built say so
        rail = tk.Frame(main, bg=P["chrome"], width=34)
        rail.pack(side="left", fill="y")
        tools = (
            ("↖", "Select (S)", "mode", "Select"),
            ("╱", "Line: member (L)", "mode", "Member"),
            ("●", "Node (N)", "mode", "Node"),
            ("✥", "Move: drag the selection in Select", "mode", "Select"),
            ("⧉", "Copy selected to the level above (CO)", "call", "copy"),
            ("⇋", "Mirror (MI): not built yet", "off", ""),
            ("▦", "Array: type AR on the command line", "off", ""),
            ("✂", "Divide at intersections: not built yet", "off", ""),
            ("✕", "Delete (Del)", "call", "delete"),
            ("△", "Support", "mode", "Support"),
            ("↓", "Load: type loads in the input text (load tool not built yet)", "off", ""),
            ("⟷", "Measure", "mode", "Measure"),
        )  # fmt: skip
        calls = {"copy": self.copy_level, "delete": self.delete_selected}
        for glyph, tip, kind, arg in tools:
            b = tk.Button(
                rail, text=glyph, width=2, bd=0, relief="flat", font=("Segoe UI Symbol", 12),
                bg=P["chrome"], fg=P["text2"] if kind != "off" else P["border"],
                activebackground=P["hover"], activeforeground=P["accent"],
                command=lambda k=kind, a=arg, t=tip: self._tool(k, a, t),
            )  # fmt: skip
            b.pack(pady=2, padx=2)
            _Tip(b, tip)
            self._tool_buttons.append((b, kind, arg))
        self._calls = calls

        # the model browser
        side = self._scroll_panel(main, 240)
        ttk.Label(side, text="Storeys", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 2)
        )
        self.storey_list = tk.Listbox(
            side, height=5, exportselection=False, activestyle="none", bd=0, highlightthickness=0,
            bg=P["panel"], fg=P["text"], selectbackground=P["accent_wash"],
            selectforeground=P["accent"],
        )  # fmt: skip
        self.storey_list.pack(fill="x", padx=6)
        self.storey_list.bind("<<ListboxSelect>>", self._pick_storey)
        head = ttk.Frame(side)
        head.pack(fill="x", padx=8, pady=(8, 0))
        ttk.Label(head, text="Grids", style="Secondary.TLabel").pack(side="left")
        ttk.Button(head, text="+", width=2, command=self._add_grid_dialog).pack(side="right")
        self.grid_label = ttk.Label(side, text="none")
        self.grid_label.pack(anchor="w", padx=8)
        ttk.Label(side, text="Groups", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        ttk.Label(side, text="not built yet", style="Secondary.TLabel").pack(anchor="w", padx=8)
        ttk.Label(side, text="Sections", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        self.section_label = ttk.Label(side, text="none", justify="left")
        self.section_label.pack(anchor="w", padx=8)
        ttk.Label(side, text="Saved views", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        self.view_list = tk.Listbox(
            side, height=3, exportselection=False, activestyle="none", bd=0, highlightthickness=0,
            bg=P["panel"], fg=P["text"], selectbackground=P["accent_wash"],
            selectforeground=P["accent"],
        )  # fmt: skip
        self.view_list.pack(fill="x", padx=6)
        self.view_list.bind("<<ListboxSelect>>", self._pick_view)
        vbtns = ttk.Frame(side)
        vbtns.pack(fill="x", padx=8, pady=2)
        for text, action in (
            ("Add", self.save_view),
            ("Rename", self._rename_view),
            ("Delete", self._delete_view),
        ):  # noqa: E501
            ttk.Button(vbtns, text=text, width=7, command=action).pack(side="left", padx=1)
        ttk.Label(side, text="Checks", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        self.check_issues = ttk.Label(side, text="")
        self.check_issues.pack(anchor="w", padx=8)
        self.check_bars = ttk.Label(side, text="", cursor="hand2")
        self.check_bars.pack(anchor="w", padx=8)
        self.check_bars.bind("<Button-1>", lambda _e: self._select_checks("fail"))
        self.check_near = ttk.Label(side, text="", cursor="hand2")
        self.check_near.pack(anchor="w", padx=8)
        self.check_near.bind("<Button-1>", lambda _e: self._select_checks("near"))
        ttk.Label(side, text="Display", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        self.labels_box = ttk.Combobox(
            side, width=16, state="readonly", values=list(LABELS), textvariable=self.labels_var
        )  # noqa: E501
        self.labels_box.pack(anchor="w", padx=8, pady=1)
        self.colour_box = ttk.Combobox(
            side, width=16, state="readonly", values=list(COLOUR_BY), textvariable=self.colour_var
        )  # noqa: E501
        self.colour_box.pack(anchor="w", padx=8, pady=1)
        diagram_box = ttk.Combobox(
            side, width=16, state="readonly", values=list(DIAGRAMS), textvariable=self.diagram
        )  # noqa: E501
        diagram_box.pack(anchor="w", padx=8, pady=1)
        diagram_box.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        for box in (self.labels_box, self.colour_box):
            box.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        ttk.Scale(
            side,
            from_=0,
            to=200,
            length=160,
            variable=self.defl_pct,
            command=lambda _v: self.draw(),
        ).pack(anchor="w", padx=8)  # noqa: E501
        anim_row = ttk.Frame(side)
        anim_row.pack(anchor="w", padx=8, pady=3)
        self.anim_button = ttk.Button(anim_row, text="Animate", command=self._toggle_anim)
        self.anim_button.pack(side="left")
        ttk.Combobox(anim_row, textvariable=self.anim_kind, state="readonly", width=10,
                     values=["Bounce", "Load ramp"]).pack(side="left", padx=(4, 0))
        ttk.Checkbutton(side, text="Force flow", variable=self.flow_var,
                        command=self.draw).pack(anchor="w", padx=8)
        ttk.Checkbutton(
            side, text="Perspective", variable=self.perspective, command=self._toggle_perspective
        ).pack(anchor="w", padx=8)  # noqa: E501
        ttk.Label(side, text="Work plane", style="Secondary.TLabel").pack(
            anchor="w", padx=8, pady=(8, 0)
        )
        pl = ttk.Frame(side)
        pl.pack(anchor="w", padx=8)
        plane = ttk.Combobox(
            pl, width=5, state="readonly", values=list(PLANES), textvariable=self.plane_name
        )  # noqa: E501
        plane.pack(side="left")
        plane.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        for label, var, width in (("at", self.plane_at, 6), ("grid", self.grid_var, 5)):
            ttk.Label(pl, text=label).pack(side="left", padx=(4, 1))
            entry = ttk.Entry(pl, width=width, textvariable=var)
            entry.pack(side="left")
            entry.bind("<Return>", lambda _e: self.draw())
            entry.bind("<FocusOut>", lambda _e: self.draw())
        ttk.Combobox(
            side, width=10, state="readonly", values=list(SUPPORTS), textvariable=self.support_kind
        ).pack(anchor="w", padx=8, pady=2)  # noqa: E501
        ul = ttk.Frame(side)
        ul.pack(anchor="w", padx=8, pady=2)
        ttk.Button(ul, text="Undo", command=self.undo).pack(side="left", padx=1)
        ttk.Button(ul, text="Redo", command=self.redo).pack(side="left", padx=1)
        cl = ttk.Frame(side)
        cl.pack(anchor="w", padx=8, pady=2)
        ttk.Entry(cl, width=6, textvariable=self.copy_by).pack(side="left")
        ttk.Button(cl, text="Copy to level", command=self.copy_level).pack(side="left", padx=2)

        # the centre: the 3D view, and the plan of the chosen storey beneath it
        centre = ttk.Frame(main)
        centre.pack(side="left", fill="both", expand=True)
        vpan = ttk.PanedWindow(centre, orient="vertical")
        vpan.pack(fill="both", expand=True)
        upper = ttk.Frame(vpan)
        self.view = Viewport(upper, on_draw=self.draw)
        self.view.pack(fill="both", expand=True)
        lower = ttk.Frame(vpan)
        self.plan_label = ttk.Label(lower, style="Secondary.TLabel", padding=(8, 2))
        self.plan_label.pack(anchor="w")
        self.plan = Viewport(lower, on_draw=self._draw_plan)
        self.plan.pack(fill="both", expand=True)
        self.plan.on_left = (lambda _e: None, self._plan_pick, lambda _e: None)
        self.plan.set_view("Top")
        vpan.add(upper, weight=13)
        vpan.add(lower, weight=7)
        self.view.on_hover = self._hover
        self.view.on_left = (self._press, self._release, self._motion)
        self.view.on_menu = self._menu
        self.canvas = self.view  # the focus call uses this name
        for key, action in (
            ("<Delete>", self.delete_selected),
            ("<Control-z>", self.undo),
            ("<Control-y>", self.redo),
            ("<Escape>", self._clear_selection),
            ("<F8>", self._toggle_ortho),
        ):
            self.view.bind(key, lambda _e, f=action: f())

        # the member card (or the model summary when nothing is selected)
        card = ttk.Frame(main, width=270)
        card.pack(side="left", fill="y")
        card.pack_propagate(False)
        inner = ttk.Frame(card, padding=(10, 8))
        inner.pack(fill="both", expand=True)
        self.card_title = ttk.Label(inner, font=theme.HEADING)
        self.card_title.pack(anchor="w")
        self.card_sub = ttk.Label(inner, style="Secondary.TLabel")
        self.card_sub.pack(anchor="w", pady=(0, 6))
        self.member_block = ttk.Frame(inner)
        self.card_rows = [self._card_row(self.member_block) for _ in range(4)]
        self.card_plot = tk.Canvas(
            self.member_block, height=96, bg=P["canvas"], highlightthickness=0
        )
        self.card_plot.pack(fill="x", pady=6)
        self.card_peak = ttk.Label(self.member_block, style="Secondary.TLabel")
        self.card_peak.pack(anchor="w")
        self.card_rows += [self._card_row(self.member_block) for _ in range(2)]
        self.fail_bar = tk.Label(
            self.member_block, text="Fails · auto-size", bg=P["danger_wash"], fg=P["danger"],
            font=theme.UI_BOLD, cursor="hand2", pady=4,
        )  # fmt: skip
        self.fail_bar.bind("<Button-1>", lambda _e: self.auto_size())
        self.model_block = ttk.Frame(inner)
        self.summary_rows = [self._card_row(self.model_block) for _ in range(5)]
        ttk.Label(self.model_block, text="Design", style="Secondary.TLabel").pack(
            anchor="w", pady=(10, 2)
        )
        ar = ttk.Frame(self.model_block)
        ar.pack(fill="x")
        ttk.Label(ar, text="Allowable").pack(side="left")
        ttk.Entry(ar, width=10, textvariable=self.allow).pack(side="right")
        cr = ttk.Frame(self.model_block)
        cr.pack(fill="x", pady=2)
        ttk.Label(cr, text="Code").pack(side="left")
        ttk.Combobox(
            cr,
            width=13,
            state="readonly",
            values=["allowable", "EN 1993-1-1"],
            textvariable=self.design_code,
        ).pack(side="right")  # noqa: E501
        ttk.Checkbutton(
            self.model_block, text="P-Δ", variable=self.pdelta, command=self.toggle_pdelta
        ).pack(anchor="w")  # noqa: E501
        ttk.Button(self.model_block, text="Auto-size bars", command=self.auto_size).pack(
            fill="x", pady=2
        )  # noqa: E501
        ttk.Button(self.model_block, text="Tower…", command=self.tower).pack(fill="x")
        self.props.configure(text="")

        # the input text, the tables and the results: a tab under the card
        right_tabs = self._tabs_host = ttk.Frame(inner)
        right_tabs.pack(side="bottom", fill="both", expand=True, pady=(8, 0))
        self.results = tk.Text(right_tabs, height=3, font=("Consolas", 8), wrap="word")
        self.results.pack(side="bottom", fill="x")
        tabs = self.tabs = ttk.Notebook(right_tabs)
        tabs.pack(fill="both", expand=True)
        text_tab = ttk.Frame(tabs)
        self.editor = tk.Text(
            text_tab, width=30, height=8, font=("Consolas", 9), undo=True, wrap="none"
        )
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", EXAMPLE)
        tabs.add(text_tab, text="Input")
        self.node_table = self._table(tabs, "Nodes", NODE_COLUMNS, "node")
        self.member_table = self._table(tabs, "Members", MEMBER_COLUMNS, "member")
        self.force_table = self._table(tabs, "Forces", FORCE_COLUMNS, "", wide=104)
        self.member_block.pack(fill="x", before=self._tabs_host)
        self.solve()

    def _table(
        self, tabs: ttk.Notebook, title: str, columns: tuple[str, ...], kind: str, wide: int = 52
    ) -> ttk.Treeview:
        frame = ttk.Frame(tabs)
        tabs.add(frame, text=title)
        table = ttk.Treeview(
            frame, columns=columns, show="headings", selectmode="extended", height=12
        )
        for col in columns:
            table.heading(col, text=col)
            table.column(
                col,
                width=84
                if col in ("E", "G", "N", "Vy", "Vz", "T", "My", "Mz")
                else wide
                if col != "fix"
                else 66,
                minwidth=40,
                anchor="e",
                stretch=False,
            )
        ys = ttk.Scrollbar(frame, orient="vertical", command=table.yview)
        xs = ttk.Scrollbar(frame, orient="horizontal", command=table.xview)
        table.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        table.pack(side="top", fill="both", expand=True)
        ys.pack(side="right", fill="y")
        xs.pack(side="bottom", fill="x")
        table.bind("<Double-1>", lambda e, k=kind: self._edit_cell(e, k))
        table.bind("<<TreeviewSelect>>", lambda _e, k=kind: self._table_selected(k))
        table.bind("<Delete>", lambda _e: self.delete_selected())
        return table

    def _refresh_tables(self) -> None:
        for table, rows in (
            (self.node_table, self._node_rows()),
            (self.member_table, self._member_rows()),
        ):
            selected = set(table.selection())
            table.delete(*table.get_children())
            for iid, values in rows:
                table.insert("", "end", iid=iid, values=values)
            keep = [i for i in selected if table.exists(i)]
            if keep:
                table.selection_set(keep)

    def _node_rows(self) -> list[tuple[str, tuple[str, ...]]]:
        rows = []
        for n in self.model.nodes:
            fix = "".join("x" if f else "-" for f in n.fix)
            rows.append(
                (str(n.id), (str(n.id), num(n.x), num(n.y), num(n.z), fix, *(num(v) for v in n.F)))
            )
        return rows

    def _member_rows(self) -> list[tuple[str, tuple[str, ...]]]:
        def flags(f: tuple[bool, bool, bool]) -> str:
            return "".join("r" if x else "-" for x in f)

        rows = []
        for m in self.model.members:
            rows.append(
                (
                    str(m.id),
                    (
                        str(m.id),
                        str(m.i),
                        str(m.j),
                        num(m.E),
                        num(m.A),
                        "yes" if m.frame else "no",
                        num(m.G),
                        num(m.J),
                        num(m.Iy),
                        num(m.Iz),
                        num(m.roll),
                        flags(m.rel_i),
                        flags(m.rel_j),
                    ),
                )
            )
        return rows

    def _table_selected(self, kind: str) -> None:
        table = self.node_table if kind == "node" else self.member_table
        ids = {int(i) for i in table.selection()}
        if kind == "node":
            self.sel_nodes = ids
        else:
            self.sel_members = ids
        self.draw()

    def _edit_cell(self, event: tk.Event, kind: str) -> None:
        table = self.node_table if kind == "node" else self.member_table
        iid, col = table.identify_row(event.y), table.identify_column(event.x)
        if not iid or col in ("", "#0"):
            return
        columns = NODE_COLUMNS if kind == "node" else MEMBER_COLUMNS
        field = columns[int(col[1:]) - 1]
        if field == "id":
            return
        x, y, w, h = table.bbox(iid, col)
        entry = ttk.Entry(table)
        entry.insert(0, table.set(iid, field))
        entry.select_range(0, "end")
        entry.place(x=x, y=y, width=w, height=h)
        entry.focus_set()

        def commit(_e: tk.Event | None = None) -> None:
            text = entry.get()
            entry.destroy()
            self._edit(
                lambda m: set_field(m, kind, int(iid), field, text),
                f"{kind.capitalize()} {iid}: {field} set.",
            )
            self.draw()

        entry.bind("<Return>", commit)
        entry.bind("<FocusOut>", commit)
        entry.bind("<Escape>", lambda _e: entry.destroy())

    # ---- model and solve ----
    def solve(self) -> None:
        self._run()
        self.reset_view()

    def _run(self) -> None:
        """Parse the text input and solve it. Shows the results or the input error."""
        self.results.delete("1.0", "end")
        try:
            self.model = space.parse(self.editor.get("1.0", "end"))
        except InputError as exc:
            self.result = None
            self._show_text("Input error:\n" + "\n".join(exc.messages))
            return
        if self.result is None:  # the first solve: show the whole model, not the default view
            self._fit()
        self._refresh_tables()
        self.pdelta.set(self.model.second_order)
        names = [ALL_CASES, *self.model.combos]
        self.combo_box.configure(values=names)
        if self.combo.get() not in names:
            self.combo.set(ALL_CASES)
        try:
            self.choice = None if self.combo.get() == ALL_CASES else self.combo.get()
            self.result = space.solve(self.model, self.choice)
            self._refresh_forces()
            self._show_text(self._summary())
        except InputError as exc:
            self.result = None
            self._show_text("Input error:\n" + "\n".join(exc.messages))
        except SolveError as exc:
            self.result = None
            self._show_text(str(exc))

    def _summary(self) -> str:
        assert self.result is not None
        r, m = self.result, self.model
        lines = [f"Reactions ({m.units.force}, {m.units.length}); rows are node: Fx Fy Fz Mx My Mz"]
        for n in m.nodes:
            vals = r.reactions[n.id]
            if any(vals):
                lines.append(f"  node {n.id}: " + "  ".join(num(v) for v in vals))
        lines.append(f"Member forces ({m.units.force}), tension positive:")
        for mem in m.members:
            lines.append(
                f"  member {mem.id}: N = {num(r.N[mem.id])}, "
                f"σ = {num(r.stress[mem.id])} {m.units.stress}"
            )
        if any(mem.frame for mem in m.members):
            lines.append(
                f"End forces of frame members (i, then j; {m.units.force} and "
                f"{m.units.force}·{m.units.length}; see the Member forces tab):"
            )
            for row in self._force_rows():
                if row[1] != "-":
                    lines.append("  member " + "  ".join(str(v) for v in row))
        if m.allowable:
            util = design.utilisation(m, r)
            lines.append(
                f"Utilisation (allowable {num(m.allowable)}, "
                f"{'EN 1993-1-1' if m.code else 'allowable stress'}); 1 = at the limit:"
            )
            for mid, ratio in util.items():
                lines.append(f"  member {mid}: {ratio:.3f}")
            if not util:
                lines.append("  (no truss bar has Iy and Iz, so none is checked)")
        if r.slack:
            ids = ", ".join(str(i) for i in r.slack)
            lines.append(f"Slack bars (tension-only or compression-only, no force): {ids}")
        if any(v < 0 for v in r.N.values()):
            factors = buckling_factors(m, 3, self._combo_name())
            if factors:
                lines.append(
                    "Buckling load factors (loads times λ): "
                    + ", ".join(f"{x:.4g}" for x in factors)
                )
        biggest = max((abs(v) for vals in r.u.values() for v in vals[:3]), default=0.0)
        lines.append(f"Largest translation: {num(biggest)} {m.units.length}")
        return "\n".join(lines)

    def refresh(self) -> None:
        """The main window calls this on its panel; the 3D editor keeps its own state."""

    def _combo_name(self) -> str | None:
        return None if self.combo.get() in ("", ALL_CASES) else self.combo.get()

    def toggle_pdelta(self) -> None:
        """Turn the P-Δ (second-order) analysis on or off (one undo step)."""
        on = self.pdelta.get()
        self._edit(lambda m: set_second_order(m, on), "P-Δ on." if on else "P-Δ off.")

    def tower(self) -> None:
        """Replace the model with a square tower from width, height and levels (one undo step)."""
        text = simpledialog.askstring(
            "Tower",
            "Width, height and levels (for example 4 6 2):",
            parent=self,
            initialvalue="400 600 3",
        )
        if not text:
            return
        try:
            width, height, levels = (float(x) for x in text.replace(",", " ").split())
            new_levels = int(levels)
            if new_levels != levels:
                raise ValueError
        except ValueError:
            self._status("Write three numbers: width height levels (a whole number of levels).")
            return

        def op(model: space.Space) -> space.Space:
            tower = space_templates.tower(width, height, new_levels, 2e7, 10.0)
            tower.units = model.units
            return tower

        self._edit(op, "Tower made.")

    def set_design_from_fields(self) -> bool:
        try:
            allowable = float(self.allow.get())
        except ValueError:
            self._status("Allowable stress must be a number.")
            return False
        code = "EN 1993-1-1" if self.design_code.get() == "EN 1993-1-1" else ""
        return self._edit(lambda m: set_design(m, allowable, code), "Design set.")

    def auto_size(self) -> None:
        """Set the truss bars to the lightest sections that pass (one undo step)."""
        if not self.set_design_from_fields():
            return
        chosen: list[object] = []

        def op(model: space.Space) -> space.Space:
            out, choice, failing = design.auto_size(model)
            chosen.append((choice, failing))
            return out

        if self._edit(op, "Auto-sized."):
            choice, failing = chosen[0]  # type: ignore[misc]
            text = ", ".join(sorted(set(choice.values()))) or "no truss bars"
            msg = f"Sections: {text}."
            if failing:
                msg += f" Bars {failing} fail even with the largest section."
            self._status(msg)

    def _force_rows(self) -> list[tuple[str, ...]]:
        """Internal forces at the two ends of every member (truss bars: N only)."""
        assert self.result is not None
        rows: list[tuple[str, ...]] = []
        for mem in self.model.members:
            profile = space_results.member_profile(self.model, self.result, mem.id, self.choice, 2)
            for k, end in ((0, "i"), (-1, "j")):
                vals = [num(profile[q][k]) for q in FORCE_COLUMNS[2:]]
                if not mem.frame:
                    vals = [vals[0]] + ["-"] * 5
                rows.append((str(mem.id), end, *vals))
        return rows

    def _refresh_forces(self) -> None:
        self.force_table.delete(*self.force_table.get_children())
        if self.result is None:
            return
        for k, row in enumerate(self._force_rows()):
            self.force_table.insert("", "end", iid=str(k), values=row)

    def _show_text(self, text: str) -> None:
        self.results.delete("1.0", "end")
        self.results.insert("1.0", text)
        self.draw()

    def _status(self, text: str) -> None:
        self.status.configure(text=text)

    # ---- drawing edits ----
    def _edit(self, op: Callable[[space.Space], space.Space], message: str) -> bool:
        """Apply one edit to the model in the text input, as one undo step."""
        before = self.editor.get("1.0", "end")
        try:
            model = space.parse(before)
        except InputError as exc:
            self._show_text("Input error:\n" + "\n".join(exc.messages))
            return False
        try:
            new = op(model)
        except ValueError as exc:
            self._status(str(exc))
            return False
        self.undo_stack.append(before)
        self.redo_stack.clear()
        self._set_text(keep_comments(before, space.to_text(new)))
        self._status(message)
        if self.live.get():
            self._run()
        else:
            self.draw()
        self._fit_if_outside()
        return True

    def _set_text(self, text: str) -> None:
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", text)

    def undo(self) -> None:
        if self.undo_stack:
            self.redo_stack.append(self.editor.get("1.0", "end"))
            self._set_text(self.undo_stack.pop())
            self._clear_selection(redraw=False)
            self._run()
            self._status("Undone.")

    def redo(self) -> None:
        if self.redo_stack:
            self.undo_stack.append(self.editor.get("1.0", "end"))
            self._set_text(self.redo_stack.pop())
            self._clear_selection(redraw=False)
            self._run()
            self._status("Redone.")

    def _clear_selection(self, redraw: bool = True) -> None:
        self.sel_nodes.clear()
        self.sel_members.clear()
        self.pending = None
        self._box = None
        if redraw:
            self.draw()

    def delete_selected(self) -> None:
        nodes, members = set(self.sel_nodes), set(self.sel_members)
        if not nodes and not members:
            self._status("Nothing is selected.")
            return
        if self._edit(
            lambda m: delete(m, nodes, members),
            f"Deleted {len(nodes)} node(s) and {len(members)} member(s).",
        ):
            self._clear_selection(redraw=False)
            self.draw()

    def copy_level(self) -> None:
        plane = self._plane()
        try:
            distance = float(self.copy_by.get())
        except ValueError:
            self._status("The copy distance must be a number.")
            return
        if plane is None or not self.sel_nodes:
            self._status("Select nodes to copy, and check the plane.")
            return
        nodes = set(self.sel_nodes)
        self._edit(
            lambda m: copy_to_level(m, nodes, plane.normal, distance)[0],
            f"Copied to {plane.name} + {num(distance)} {self.model.units.length}.",
        )
        self.draw()

    # ---- mouse: mapping from the screen to the work plane and the model ----
    def _plane(self) -> WorkPlane | None:
        try:
            return WorkPlane(
                PLANES[self.plane_name.get()],
                float(self.plane_at.get()),
                float(self.grid_var.get()),
            )
        except (KeyError, ValueError):
            self._status("Plane: the offset and grid must be numbers (grid above zero).")
            return None

    def _to_px(self, p: tuple[float, float, float], M: Any) -> tuple[float, float]:
        return self.view.px_of(p, M)

    def _on_plane(self, x: float, y: float) -> tuple[float, float, float] | None:
        """The point under screen position (x, y): on the grid of the work plane, or on a node
        or member midpoint near the cursor (object snap), and kept on the axes with ortho."""
        plane = self._plane()
        if plane is None:
            return None
        M = self.view.get_proj()
        sx, sy = self.view.from_px(x, y, M)
        p = plane_point(M, float(sx), float(sy), plane)
        if p is None:
            return None
        a, b = plane.axes
        g = plane.point(*(plane.snap(p[a], p[b]) if self.snap_grid.get() else (p[a], p[b])))
        g = self._object_snap(x, y, g)
        if self.ortho.get() and self.pending is not None:
            g = ortho_point(self._pos(self.pending), g, plane)
        return g

    def _pos(self, nid: int) -> tuple[float, float, float]:
        n = self.model.node(nid)
        return (n.x, n.y, n.z)

    def _object_snap(
        self, x: float, y: float, g: tuple[float, float, float]
    ) -> tuple[float, float, float]:
        if not self.osnap.get():
            return g
        M = self.view.get_proj()
        best: tuple[float, tuple[float, float, float] | None] = (SNAP_PX, None)
        targets = [(n.x, n.y, n.z) for n in self.model.nodes] + midpoints(self.model)
        plane = self._plane()
        if plane is not None and plane.normal == 2:  # grid crossings on the working level
            targets += [(x, y, plane.offset) for x, y, _name in intersections(self.model)]
        for q in targets:
            px, py = self._to_px(q, M)
            best = min(best, (math.hypot(px - x, py - y), q), key=lambda t: t[0])
        return g if best[1] is None else best[1]

    def _toggle_ortho(self) -> None:
        self.ortho.set(not self.ortho.get())
        self._status(f"Ortho {'on' if self.ortho.get() else 'off'}.")

    def _node_at(self, x: float, y: float) -> int | None:
        M = self.view.get_proj()
        best = (PICK_NODE_PX, None)
        for n in self.model.nodes:
            px, py = self._to_px((n.x, n.y, n.z), M)
            best = min(best, (math.hypot(px - x, py - y), n.id), key=lambda t: t[0])
        return best[1]

    def _member_at(self, x: float, y: float) -> int | None:
        M = self.view.get_proj()
        pos = {n.id: self._to_px((n.x, n.y, n.z), M) for n in self.model.nodes}
        best = (PICK_MEMBER_PX, None)
        for mem in self.model.members:
            if mem.i in pos and mem.j in pos:
                d = _seg_dist((x, y), pos[mem.i], pos[mem.j])
                best = min(best, (d, mem.id), key=lambda t: t[0])
        return best[1]

    def _pick(self, x: float, y: float, add: bool) -> None:
        """Select the node or member under the click; Ctrl-click adds it, or removes it."""
        node, member = self._node_at(x, y), self._member_at(x, y)
        if not add:
            self.sel_nodes.clear()
            self.sel_members.clear()
        if node is not None:
            self._toggle(self.sel_nodes, node, add)
        elif member is not None:
            self._toggle(self.sel_members, member, add)
        self.draw()

    @staticmethod
    def _toggle(group: set[int], item: int, add: bool) -> None:
        if add and item in group:
            group.discard(item)
        else:
            group.add(item)

    def _press(self, event: tk.Event) -> None:
        self.view.focus_set()
        self._turn = self.mode.get() == "Turn"
        self._turn_last = (event.x, event.y)
        if self._turn:  # a drag orbits the view (see _motion)
            return
        mode = self.mode.get()
        self._press_xy = (float(event.x), float(event.y))
        if mode == "Select" and self._node_at(event.x, event.y) in self.sel_nodes:
            # a drag of the selected nodes moves them on the work plane
            self._move = (
                self.model,
                self.editor.get("1.0", "end"),
                set(self.sel_nodes),
                (0.0, 0.0, 0.0),
            )
            self._move_start = self._on_plane(event.x, event.y)
        elif (
            mode == "Select"
            and self._node_at(event.x, event.y) is None
            and (self._member_at(event.x, event.y) is None)
        ):
            self._box = (float(event.x), float(event.y))  # a drag draws a window or crossing box

    def _release(self, event: tk.Event) -> None:
        self._turn, self._turn_last = False, None
        box, self._box = self._box, None
        if box is not None and math.hypot(event.x - box[0], event.y - box[1]) > CLICK_PX:
            self._select_box(box, float(event.x), float(event.y), bool(event.state & 0x0004))
            self.draw()
            return
        press, self._press_xy = self._press_xy, None
        moving, self._move = self._move, None
        if moving is not None:
            base, text, nodes, delta = moving
            if any(delta):
                self.undo_stack.append(text)
                self.redo_stack.clear()
                self._set_text(space.to_text(move(base, nodes, delta)))
                self._run()
                self._status(f"Moved {len(nodes)} node(s).")
            self._move_start = None
            return
        if press is None:
            return
        if math.hypot(event.x - press[0], event.y - press[1]) > CLICK_PX:
            return
        ctrl = bool(event.state & 0x0004)
        if self.mode.get() == "Select":
            self._pick(float(event.x), float(event.y), add=ctrl)
        elif self.mode.get() == "Node":
            self._click_node(float(event.x), float(event.y))
        elif self.mode.get() == "Member":
            self._click_member(float(event.x), float(event.y))
        elif self.mode.get() == "Support":
            self._click_support(float(event.x), float(event.y))
        elif self.mode.get() == "Measure":
            self._click_measure(float(event.x), float(event.y))

    def _click_support(self, x: float, y: float) -> None:
        """Set the chosen support (pin, fixed or free) on the node clicked."""
        nid = self._node_at(x, y)
        if nid is None:
            self._status("Click a node to set its support.")
            return
        kind = self.support_kind.get()
        self._edit(lambda m: set_field(m, "node", nid, "fix", kind), f"Node {nid}: support {kind}.")

    def _click_node(self, x: float, y: float) -> None:
        """Add a node at the clicked plane point (a click on an existing node adds nothing)."""
        if self._node_at(x, y) is not None:
            return
        p = self._on_plane(x, y)
        if p is not None:
            self._edit(lambda m: add_node(m, *p)[0], f"Node added at {p}.")

    def _click_member(self, x: float, y: float) -> None:
        nid = self._node_at(x, y)
        if nid is None:
            p = self._on_plane(x, y)
            if p is None:
                return
            # an empty plane point starts or ends a member: the node is made here
            if not self._edit(lambda m: add_node(m, *p)[0], "Node added."):
                return
            nid = self._last_node_id(p)
            if nid is None:
                return
        if self.pending is None or self.pending == nid:
            self.pending = nid
            self._status(f"Node {nid} picked: click the other end of the member.")
            self.draw()
            return
        first = self.pending
        if self._edit(lambda m: add_member(m, first, nid)[0], f"Member {first}–{nid} added."):
            self.pending = nid  # chain: the next member starts where this one ends
        self.draw()

    def _last_node_id(self, p: tuple[float, float, float]) -> int | None:
        for n in self.model.nodes:
            if (n.x, n.y, n.z) == p:
                return n.id
        return None

    def _click_measure(self, x: float, y: float) -> None:
        """Measure: click two points (a node, or a snapped point on the plane). The status line
        gives the distance, the steps along each axis and the angle in the work plane."""
        nid = self._node_at(x, y)
        p = self._pos(nid) if nid is not None else self._on_plane(x, y)
        if p is None:
            return
        if self._measure_from is None:
            self._measure_from, self._measure_line = p, None
            self._status("First point set: click the second point.")
            self.draw()
            return
        a, self._measure_from = self._measure_from, None
        self._measure_line = (a, p)
        plane, unit = self._plane(), self.model.units.length
        angle = ""
        if plane is not None:
            u, v = plane.axes
            angle = (
                f" · angle {math.degrees(math.atan2(p[v] - a[v], p[u] - a[u])):.1f}° in the plane"
            )
        steps = " ".join(f"d{c} {num(p[k] - a[k])}" for k, c in enumerate("xyz"))
        self._status(f"Distance {num(math.dist(a, p))} {unit} · {steps}{angle}")
        self.draw()

    def _mode_changed(self) -> None:
        self.pending = None
        self._measure_from = None
        self._status(f"{self.mode.get()} mode.")
        self.draw()

    # ---- view ----
    def _fit(self) -> None:
        """Centre and size the view on the model."""
        self.view.fit([(n.x, n.y, n.z) for n in self.model.nodes])

    def _fit_if_outside(self) -> None:
        """After a drawing edit: re-centre only when a node has left the view."""
        c, half = self.view.center, self.view.half
        outside = any(
            max(abs(n.x - c[0]), abs(n.y - c[1]), abs(n.z - c[2])) > half for n in self.model.nodes
        )
        if outside:
            self._fit()

    def _zoom_extents(self) -> None:
        self._fit()
        self.view.redraw()

    def _toggle_perspective(self) -> None:
        self.view.perspective = self.perspective.get()
        self.view.redraw()

    def reset_view(self) -> None:
        self._fit()
        self.view.set_view("Iso")

    def _draw_grid(self, plane: WorkPlane, M: Any) -> None:
        if not self.grid_on.get():
            return
        a, b = plane.axes
        c, h = self.view.center, self.view.half
        lo = [c[k] - h for k in range(3)]
        hi = [c[k] + h for k in range(3)]
        step = plane.grid
        while 2 * h / step > 40:  # too many lines: coarser grid lines
            step *= 2
        for ua, ub in ((a, b), (b, a)):  # lines of constant ua, running along ub
            t = math.ceil(lo[ua] / step) * step
            while t <= hi[ua]:
                p0 = [0.0, 0.0, 0.0]
                p1 = [0.0, 0.0, 0.0]
                p0[plane.normal] = p1[plane.normal] = plane.offset
                p0[ua] = p1[ua] = t
                p0[ub], p1[ub] = lo[ub], hi[ub]
                self.view.line(p0, p1, M, fill=theme.P["grid_major"], width=1)
                t += step

    def draw(self) -> None:
        v, P = self.view, theme.P
        v.clear_scene()
        v.delete("rubber")
        self._update_props()
        M = v.get_proj()
        m, r = self.model, self.result
        pos = {n.id: (n.x, n.y, n.z) for n in m.nodes}
        shown = self._shown_nodes()
        if shown is not None:  # the storey filter: only its nodes and members are drawn
            pos = {k: v for k, v in pos.items() if k in shown}
        plane = self._plane()
        if plane is not None:
            self._draw_grid(plane, M)
        self._draw_model_grids(plane.offset if plane and plane.normal == 2 else 0.0, M)
        self._refresh_side()
        util = design.utilisation(m, r) if r is not None else {}
        issues = model_issues(m)
        bad_nodes = {n for i in issues for n in i.nodes}
        bad_members = {mm for i in issues for mm in i.members}
        sections = sorted({mem.section for mem in m.members})
        scale = 0.0
        if r is not None:
            peak = max((abs(x) for d in r.u.values() for x in d[:3]), default=0.0)
            scale = 0.1 * v.half / peak * self.defl_pct.get() / 100 if peak > 0 else 0.0
            if self._anim:
                scale *= self._anim_fraction()
        for mem in m.members:
            if mem.i not in pos or mem.j not in pos:
                continue
            a, b = pos[mem.i], pos[mem.j]
            color = self._member_colour(mem, r, util, sections)
            if mem.id in self.sel_members:
                v.line(a, b, M, fill=P["ring"], width=6)
            if self._anim and r is not None:  # the moving shape is the member; a ghost here
                v.line(a, b, M, fill=P["initial"], width=1, dash=(4, 4))
                self._draw_moving_member(mem, pos, M, r, scale, color)
                continue
            v.line(a, b, M, fill=color, width=3 if mem.frame else 2)
            if mem.id in bad_members:  # a model issue: a red dashed line over the member
                v.line(a, b, M, fill=P["compression"], width=2, dash=(2, 2))
            if r is not None and scale:
                da = [pos[mem.i][k] + scale * r.u[mem.i][k] for k in range(3)]
                db = [pos[mem.j][k] + scale * r.u[mem.j][k] for k in range(3)]
                v.line(da, db, M, fill=color, dash=(4, 3), width=1)
        fixes = {n.id: n.fix for n in m.nodes}
        for nid, p in pos.items():
            if r is not None and self._anim and scale:  # supports ride with their node
                p = tuple(p[k] + scale * r.u[nid][k] for k in range(3))  # type: ignore[assignment]
            sup = support_kind(fixes.get(nid, (False,) * 6))
            if sup is not None:
                x, y = v.px_of(p, M)
                draw_support(v, x, y, sup, 0.0, 9.0, P["text"], P["panel"], tag="scene")
            elif any(fixes.get(nid, ())):  # rotations held only: the old square
                x, y = v.px_of(p, M)
                v.create_rectangle(x - 5, y - 5, x + 5, y + 5, outline=P["text"], tags=("scene",))
            v.dot(p, M, 2.5, fill=P["text"], outline="")
        for nid in bad_nodes & set(pos):
            v.dot(pos[nid], M, 7, fill="", outline=P["compression"], width=2)
        if self._measure_line is not None:
            (p0, p1) = self._measure_line
            v.line(p0, p1, M, fill=P["accent"], width=2, dash=(4, 3))
        for nid in self.sel_nodes:
            if nid in pos:
                v.dot(pos[nid], M, 5, fill=P["accent"], outline="")
        if self.pending in pos:
            v.dot(pos[self.pending], M, 7, fill="", outline=P["accent"], width=2)
        self._draw_labels(pos, M)
        if r is not None and self.diagram.get() == DIAGRAMS[-1]:
            self._draw_reactions(pos, M)
        elif r is not None and self.diagram.get() != DIAGRAMS[0]:
            self._draw_diagram(pos, M)
        v.draw_overlay()
        self.plan.redraw()

    def _member_colour(
        self,
        mem: space.SMember,
        r: space.SpaceResult | None,
        util: dict[int, float],
        sections: list[str],
    ) -> str:
        """The colour of a member for the Colour by choice (force, utilisation or section)."""
        P = theme.P
        by = self.colour_var.get()
        if by == "section":
            return SECTION_COLOURS[sections.index(mem.section) % len(SECTION_COLOURS)]
        if by == "utilisation":
            if mem.id not in util:
                return P["text2"]  # not checked: no allowable stress, or no result yet
            ratio = util[mem.id]
            return UTIL_COLOURS[0 if ratio <= UTIL_OK else 1 if ratio <= UTIL_FULL else 2]
        if r is None:
            return P["text2"]
        n_force = r.N[mem.id]
        if n_force > 1e-9:
            return P["tension"]
        if n_force < -1e-9:
            return P["compression"]
        return P["text2"]

    def _draw_labels(self, pos: dict[int, tuple[float, float, float]], M: Any) -> None:
        """Node and member numbers (N1, M1) on demand, from the Labels choice."""
        choice = self.labels_var.get()
        P = theme.P
        if choice in ("node numbers", "both"):
            for nid, p in pos.items():
                x, y = self.view.px_of(p, M)
                self.view.create_text(
                    x + 6, y - 6, text=f"N{nid}", anchor="sw", fill=P["text"],
                    font=("Segoe UI", 8), tags=("scene",),
                )  # fmt: skip
        if choice in ("member numbers", "both"):
            for mem in self.model.members:
                if mem.i in pos and mem.j in pos:
                    mid = tuple((pos[mem.i][k] + pos[mem.j][k]) / 2 for k in range(3))
                    x, y = self.view.px_of(mid, M)  # type: ignore[arg-type]
                    self.view.create_text(
                        x, y, text=f"M{mem.id}", fill=P["text2"], font=("Segoe UI", 8),
                        tags=("scene",),
                    )  # fmt: skip

    BOUNCE_SECONDS = 2.0
    RAMP_SECONDS = 2.5

    def _toggle_anim(self) -> None:
        self._anim = not self._anim
        self._t0 = time.perf_counter()
        self.anim_button.configure(text="Stop" if self._anim else "Animate")
        self._tick()

    def _anim_fraction(self) -> float:
        """0 (unloaded) to 1 (deflected): a bounce, or the load put on once and held."""
        t = time.perf_counter() - self._t0
        if self.anim_kind.get() == "Load ramp":
            s = min(1.0, t / self.RAMP_SECONDS)
            return s * s * (3 - 2 * s)
        return 0.5 - 0.5 * math.cos(2 * math.pi * t / self.BOUNCE_SECONDS)

    def _tick(self) -> None:
        """One frame of the animation: the deflected shape moves on, while Animate is on."""
        if not self._anim:
            self.draw()
            return
        self.draw()
        if self.anim_kind.get() == "Load ramp" and \
                time.perf_counter() - self._t0 >= self.RAMP_SECONDS:
            return  # fully loaded: the shape stays (Stop goes back to the still view)
        self.after(30, self._tick)

    def _draw_moving_member(self, mem: space.SMember, pos: dict[int, Any], M: Any,
                            r: space.SpaceResult, scale: float, color: str) -> None:
        """A member on the moving shape: thicker for a larger force, with flow marks moving
        out of it in tension and into it in compression."""
        v = self.view
        da = [pos[mem.i][k] + scale * r.u[mem.i][k] for k in range(3)]
        db = [pos[mem.j][k] + scale * r.u[mem.j][k] for k in range(3)]
        peak = max((abs(n) for n in r.N.values()), default=0.0)
        n_force = r.N.get(mem.id, 0.0)
        width = 2 + 5 * abs(n_force) / peak if peak else 2
        v.line(da, db, M, fill=color, width=width, capstyle="round")
        if not (self.flow_var.get() and peak and abs(n_force) > 1e-9 * peak):
            return
        (xa, ya), (xb, yb) = v.px_of(da, M), v.px_of(db, M)
        mx, my = (xa + xb) / 2, (ya + yb) / 2
        step = 11
        shift = ((time.perf_counter() - self._t0) * 40) % step
        off = (step - shift) % step if n_force > 0 else shift
        for ex, ey in ((xa, ya), (xb, yb)):
            v.create_line(mx, my, ex, ey, fill=theme.mix(color, "#ffffff", 0.7), width=1.5,
                          dash=(2, step - 2), dashoffset=off, capstyle="round",
                          tags=("scene",))

    def _draw_reactions(self, pos: dict[int, tuple[float, float, float]], M: Any) -> None:
        """An arrow at each restrained node pointing into the structure, its length scaled so
        the largest reaction is 12 % of the view, and the force written at its tip."""
        if self.result is None:
            return
        forces = {nid: tuple(r[:3]) for nid, r in self.result.reactions.items() if nid in pos}
        peak = max((math.hypot(*f) for f in forces.values()), default=0.0)
        if peak == 0.0:
            return
        scale = 0.12 * self.view.half / peak
        unit = self.model.units.force
        for nid, f in forces.items():
            mag = math.hypot(*f)
            if mag == 0.0:
                continue
            p = pos[nid]
            tail = tuple(p[k] - scale * f[k] for k in range(3))
            self.view.line(tail, p, M, fill=theme.P["accent"], width=2, arrow="last")
            x, y = self.view.px_of(tail, M)
            self.view.create_text(
                x, y, text=f"{num(mag)} {unit}", anchor="s", fill=theme.P["text"],
                font=("Segoe UI", 8), tags=("scene",),
            )  # fmt: skip

    def _draw_diagram(self, pos: dict[int, tuple[float, float, float]], M: Any) -> None:
        """A bending-moment diagram drawn off each frame member, on the side of its local
        y (Mz) or local z (My), scaled so the largest value is 15 % of the view."""
        which = DIAGRAM_KEYS[self.diagram.get()]
        profiles = {}
        for mem in self.model.members:
            if (
                (mem.frame or which == "N")
                and mem.i in pos
                and mem.j in pos
                and self.result is not None
            ):
                profiles[mem.id] = space_results.member_profile(
                    self.model, self.result, mem.id, self.choice, 21
                )[which]
        peak = max((abs(v) for vals in profiles.values() for v in vals), default=0.0)
        if peak == 0.0:
            return
        scale = 0.15 * self.view.half / peak
        for mem in self.model.members:
            if mem.id not in profiles:
                continue
            a, b = pos[mem.i], pos[mem.j]
            side = axes(self.model.node(mem.i), self.model.node(mem.j), mem.roll)
            d = side[2] if which in ("My", "Vz") else side[1]  # offset in the plane of the action
            values = profiles[mem.id]
            n = len(values)
            pts = [
                [a[k] + (b[k] - a[k]) * t / (n - 1) + d[k] * scale * values[t] for k in range(3)]
                for t in range(n)
            ]
            flat = [c for p in pts for c in self.view.px_of(tuple(p), M)]
            self.view.create_line(*flat, fill="#8e44ad", width=2, tags=("scene",))

    def _motion(self, event: tk.Event) -> None:
        if self._turn and self._turn_last is not None:  # Turn mode: a left drag orbits
            dx, dy = event.x - self._turn_last[0], event.y - self._turn_last[1]
            self._turn_last = (event.x, event.y)
            self.view.orbit(dx, dy)
            return
        if self._box is not None:
            self._draw_box(float(event.x), float(event.y))
            return
        if self._move is not None:
            # dragging the selected nodes: the delta from the press, snapped to the grid
            now = self._on_plane(event.x, event.y)
            if now is not None and self._move_start is not None:
                start = self._move_start
                delta = (now[0] - start[0], now[1] - start[1], now[2] - start[2])
                base, text, nodes, _ = self._move
                self._move = (base, text, nodes, delta)
                self.model = move(base, nodes, delta)
                self.draw()

    def _hover(self, x: int, y: int) -> None:
        """The rubber band of a line being drawn, and a tooltip for the node or member under
        the cursor."""
        self.view.delete("rubber")
        p = self._on_plane(x, y)
        self.cursor_xyz.configure(
            text="" if p is None else f"x {num(p[0])}   y {num(p[1])}   z {num(p[2])}"
        )  # noqa: E501
        if self.mode.get() == "Member" and self.pending is not None:
            self._rubber_line(x, y)
        nid = self._node_at(x, y)
        if nid is not None:
            n = self.model.node(nid)
            self.view.show_tip(f"Node {nid}  ({num(n.x)}, {num(n.y)}, {num(n.z)})", x, y)
            return
        mid = self._member_at(x, y)
        if mid is not None:
            mem = self.model.member(mid)
            self.view.show_tip(f"Member {mid}: nodes {mem.i}–{mem.j}", x, y)
            return
        self.view.hide_tip()

    def _rubber_line(self, x: int, y: int) -> None:
        """The line from the pending node to the cursor, with its length and angle."""
        plane, p = self._plane(), self._on_plane(x, y)
        if plane is None or p is None:
            return
        start = self._pos(self.pending)  # type: ignore[arg-type]
        M = self.view.get_proj()
        (x0, y0), (x1, y1) = self.view.px_of(start, M), self.view.px_of(p, M)
        P = theme.P
        self.view.create_line(
            x0, y0, x1, y1, fill=P["accent"], dash=(4, 3), width=2, tags=("rubber",)
        )
        a, b = plane.axes
        angle = math.degrees(math.atan2(p[b] - start[b], p[a] - start[a]))
        text = f"{num(math.dist(start, p))} {self.model.units.length} · {angle:.1f}°"
        t = self.view.create_text(
            (x0 + x1) / 2 + 8,
            (y0 + y1) / 2 - 8,
            text=text,
            anchor="nw",
            fill=P["text"],
            font=("Segoe UI", 9),
            tags=("rubber",),
        )
        bx0, by0, bx1, by1 = self.view.bbox(t)  # a panel behind the label, as for tooltips
        self.view.create_rectangle(
            bx0 - 4,
            by0 - 3,
            bx1 + 4,
            by1 + 3,
            fill=P["panel"],
            outline=P["border"],
            tags=("rubber",),
        )
        self.view.tag_raise(t)

    def _draw_box(self, x: float, y: float) -> None:
        """The window (left to right, solid) or crossing (right to left, dashed) box."""
        self.view.delete("rubber")
        x0, y0 = self._box or (x, y)
        style: dict[str, Any] = {"dash": (3, 2)} if x < x0 else {}
        self.view.create_rectangle(
            x0, y0, x, y, outline=theme.P["accent"], tags=("rubber",), **style
        )

    def _select_box(self, box: tuple[float, float], x1: float, y1: float, add: bool) -> None:
        """Select what a window box holds (nodes and members with both ends in it), or what a
        crossing box touches, which is any node or member that crosses or sits in it."""
        (x0, y0), crossing = box, x1 < box[0]
        lo_x, hi_x, lo_y, hi_y = min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1)
        M = self.view.get_proj()
        pos = {n.id: self._to_px((n.x, n.y, n.z), M) for n in self.model.nodes}

        def inside(q: tuple[float, float]) -> bool:
            return lo_x <= q[0] <= hi_x and lo_y <= q[1] <= hi_y

        def crosses(a: tuple[float, float], b: tuple[float, float]) -> bool:
            return (
                inside(a)
                or inside(b)
                or any(
                    inside((a[0] + (b[0] - a[0]) * t / 20, a[1] + (b[1] - a[1]) * t / 20))
                    for t in range(1, 20)
                )
            )

        nodes = {nid for nid, q in pos.items() if inside(q)}
        members = set()
        for mem in self.model.members:
            if mem.i in pos and mem.j in pos:
                a, b = pos[mem.i], pos[mem.j]
                if crosses(a, b) if crossing else inside(a) and inside(b):
                    members.add(mem.id)
        if not add:
            self.sel_nodes, self.sel_members = set(), set()
        self.sel_nodes |= nodes
        self.sel_members |= members
        self._status(f"Selected {len(nodes)} node(s) and {len(members)} member(s).")

    def _select_all(self) -> None:
        self.sel_nodes = {n.id for n in self.model.nodes}
        self.sel_members = {m.id for m in self.model.members}
        self.draw()

    def _menu(self, event: tk.Event) -> None:
        """The right-click menu: edits, selection and the view."""
        menu = tk.Menu(self, tearoff=0)
        menu.add_command(label="Undo", command=self.undo)
        menu.add_command(label="Redo", command=self.redo)
        menu.add_separator()
        menu.add_command(label="Select all", command=self._select_all)
        menu.add_command(label="Delete selected", command=self.delete_selected)
        menu.add_command(label="Copy selected to level", command=self.copy_level)
        menu.add_separator()
        menu.add_command(label="Zoom extents", command=self._zoom_extents)
        try:
            menu.tk_popup(event.x_root, event.y_root)
        finally:
            menu.grab_release()

    def _update_props(self) -> None:
        """The properties line: the one selected node or member, or a count of the selection."""
        unit = self.model.units.length
        if len(self.sel_nodes) + len(self.sel_members) == 0:
            text = "Nothing selected. Click a node or member, or drag a box to select."
        elif len(self.sel_nodes) == 1 and not self.sel_members:
            n = self.model.node(next(iter(self.sel_nodes)))
            restr = "restrained" if any(n.fix) else "free"
            text = f"Node {n.id} · ({num(n.x)}, {num(n.y)}, {num(n.z)}) {unit} · {restr}"
        elif len(self.sel_members) == 1 and not self.sel_nodes:
            mem = self.model.member(next(iter(self.sel_members)))
            length = math.dist(self._pos(mem.i), self._pos(mem.j))
            text = (
                f"Member {mem.id} · nodes {mem.i}–{mem.j} · length {num(length)} {unit}"
                f" · E {num(mem.E)} · A {num(mem.A)}"
            )
            if self.result is not None:
                text += self._member_results(mem)
        else:
            text = f"{len(self.sel_nodes)} node(s), {len(self.sel_members)} member(s) selected."
        issues = model_issues(self.model)
        if issues and not self.sel_nodes and not self.sel_members:
            text = f"{len(issues)} model issue(s): {issues[0].text}"
        elif not self.sel_nodes and not self.sel_members:
            text = "Nothing selected. Click a node or member, or drag a box to select."
        if not self.sel_nodes and not self.sel_members:
            levels = ", ".join(f"{s.name} {num(s.z)}" for s in self.model.storeys)
            grids = " ".join(g.name for g in self.model.grids)
            text += (f" · storeys {levels}" if levels else "") + (
                f" · grids {grids}" if grids else ""
            )
        self.props.configure(text=text)

    def _card_row(self, parent: tk.Misc) -> tuple[ttk.Label, ttk.Label]:
        """One caption and value on a line; the value sits at the right edge."""
        row = ttk.Frame(parent)
        row.pack(fill="x", pady=1)
        cap = ttk.Label(row, style="Secondary.TLabel")
        cap.pack(side="left")
        val = ttk.Label(row)
        val.pack(side="right")
        return cap, val

    def _scroll_panel(self, parent: tk.Misc, width: int) -> ttk.Frame:
        """A vertical panel that scrolls when the browser is taller than the window."""
        canvas = tk.Canvas(parent, width=width, highlightthickness=0, bd=0,
                           bg=theme.P["panel"])  # fmt: skip
        bar = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas)
        canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>", lambda _e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.configure(yscrollcommand=bar.set)
        canvas.pack(side="left", fill="y")
        bar.pack(side="left", fill="y")
        return inner

    def _tool(self, kind: str, arg: str, tip: str) -> None:
        if kind == "mode":
            self.mode.set(arg)
            self._mode_changed()
        elif kind == "call":
            self._calls[arg]()
        else:
            self._status(f"{tip}.")

    def _sync_tools(self) -> None:
        P = theme.P
        for b, kind, arg in self._tool_buttons:
            on = kind == "mode" and self.mode.get() == arg
            b.configure(
                bg=P["accent_wash"] if on else P["chrome"],
                fg=P["accent"] if on else (P["text2"] if kind != "off" else P["border"]),
            )

    def _sync_prompt(self) -> None:
        self.cmd_prompt.configure(
            text="LINE — next point or [Undo/Close]:" if self.pending is not None else "Command:"
        )

    def _pick_storey(self, _e: tk.Event) -> None:
        sel = self.storey_list.curselection()
        if not sel:
            return
        i = int(sel[0])
        self.storey_var.set(ALL_STOREYS if i == 0 else self.model.storeys[i - 1].name)
        self.draw()

    def _chip_set(self, name: str) -> None:
        colour, diagram, defl = CHIPS[name]
        self.colour_var.set(colour)
        self.diagram.set(diagram)
        self.defl_pct.set(defl)
        self.draw()

    def _sync_chips(self) -> None:
        """Show the chip that matches the current colour, diagram and deflection."""
        d = self.diagram.get()
        if d != DIAGRAMS[0]:
            name = next((k for k, v in CHIPS.items() if v[1] == d), "")
        elif self.colour_var.get() == "utilisation":
            name = "Utilisation"
        elif self.defl_pct.get() > 0:
            name = "Deflection"
        else:
            name = "Model"
        self.chip.set(name)

    def _level(self, nid: int) -> str:
        """The storey name at a node's height, or its height when no storey matches."""
        n = self.model.node(nid)
        for st in self.model.storeys:
            if abs(st.z - n.z) < 1e-6:
                return st.name
        return f"z {num(n.z)}"

    def _select_checks(self, kind: str) -> None:
        """Select the members that fail (above 1.0) or sit near the limit (0.8 to 1.0)."""
        if self.result is None:
            self._status("Solve first to check the bars.")
            return
        util = design.utilisation(self.model, self.result)
        hit = {
            k
            for k, v in util.items()
            if (v > UTIL_FULL if kind == "fail" else UTIL_OK < v <= UTIL_FULL)
        }  # noqa: E501
        self.sel_nodes, self.sel_members = set(), hit
        self._status(f"{len(hit)} member(s) selected.")
        self.draw()

    def _refresh_views(self) -> None:
        self.view_list.delete(0, "end")
        for name in sorted(self.saved_views):
            self.view_list.insert("end", name)

    def _pick_view(self, _e: tk.Event) -> None:
        sel = self.view_list.curselection()
        if sel:
            self.view_name.set(self.view_list.get(sel[0]))
            self.go_view()

    def _rename_view(self) -> None:
        old = self.view_name.get()
        if old not in self.saved_views:
            self._status("Pick a saved view to rename.")
            return
        new = simpledialog.askstring("Rename view", "New name:", parent=self, initialvalue=old)
        if new and new not in self.saved_views:
            self.saved_views[new] = self.saved_views.pop(old)
            self.view_name.set(new)
            self._refresh_views()

    def _delete_view(self) -> None:
        name = self.view_name.get()
        if self.saved_views.pop(name, None) is not None:
            self.view_name.set("")
            self._refresh_views()
            self._status(f"View {name!r} deleted.")

    def _add_grid_dialog(self) -> None:
        """Add a grid line: a number makes a line along x, a letter a line along y."""
        name = simpledialog.askstring("Add grid", "Grid name (1, 2, … or A, B, …):", parent=self)
        if not name:
            return
        at = simpledialog.askfloat(
            "Add grid", f"Position of grid {name}:", parent=self, initialvalue=0.0
        )  # noqa: E501
        if at is None:
            return
        axis = "x" if name.isdigit() else "y"
        self._edit(lambda m: add_grid(m, name, axis, at), f"Grid {name} added.")

    def _plan_pick(self, e: tk.Event) -> None:
        """A click on the plan selects the nearest node, or else the nearest member."""
        M = self.plan.get_proj()
        shown = self._shown_nodes()
        nodes = [n for n in self.model.nodes if shown is None or n.id in shown]
        best_node = min(
            ((math.hypot(px - e.x, py - e.y), n.id) for n in nodes
             for px, py in (self.plan.px_of((n.x, n.y, n.z), M),)),
            default=(PICK_NODE_PX, None),
        )  # fmt: skip
        if best_node[1] is not None and best_node[0] <= PICK_NODE_PX:
            self.sel_nodes, self.sel_members = {best_node[1]}, set()
        else:
            best_mem = min(
                ((math.hypot(px - e.x, py - e.y), mem.id) for mem in self.model.members
                 for px, py in (self.plan.px_of(tuple(
                     (a + b) / 2 for a, b in zip(self._pos(mem.i), self._pos(mem.j), strict=True)
                 ), M),)),
                default=(PICK_MEMBER_PX, None),
            )  # fmt: skip
            self.sel_nodes = set()
            self.sel_members = (
                {best_mem[1]}
                if best_mem[0] <= PICK_MEMBER_PX and best_mem[1] is not None
                else set()
            )  # noqa: E501
        self.draw()

    def _refresh_side(self) -> None:
        """The browser, the checks, the status bar, the card and the chips for the model."""
        m, r, P = self.model, self.result, theme.P
        self.storey_list.delete(0, "end")
        self.storey_list.insert("end", ALL_STOREYS)
        pick = 0
        for k, st in enumerate(m.storeys, 1):
            self.storey_list.insert("end", f"{st.name}  {num(st.z)}")
            if st.name == self.storey_var.get():
                pick = k
        self.storey_list.selection_clear(0, "end")
        self.storey_list.selection_set(pick)
        self.grid_label.configure(text=" ".join(g.name for g in m.grids) or "none")
        counts: dict[str, int] = {}
        for mem in m.members:
            key = mem.section or "no section"
            counts[key] = counts.get(key, 0) + 1
        self.section_label.configure(
            text="\n".join(f"{k}  {v}" for k, v in sorted(counts.items())) or "none"
        )
        issues = model_issues(m)
        self.check_issues.configure(
            text=f"{len(issues)} model issue(s)" if issues else "No model issues",
            foreground=P["compression"] if issues else P["text2"],
        )
        if r is None:
            self.check_bars.configure(text="Solve to check bars", foreground=P["text2"])
            self.check_near.configure(text="")
        else:
            util = design.utilisation(m, r)
            fails = sum(1 for x in util.values() if x > UTIL_FULL)
            near = sum(1 for x in util.values() if UTIL_OK < x <= UTIL_FULL)
            self.check_bars.configure(
                text=f"{fails} fail", foreground=P["danger"] if fails else P["text2"]
            )
            self.check_near.configure(
                text=f"{near} near", foreground=UTIL_COLOURS[1] if near else P["text2"]
            )
        storey = self.storey_var.get()
        self.ucs_label.configure(text=f"UCS: {storey if storey != ALL_STOREYS else 'World'}")
        self._refresh_views()
        self._update_card()
        self._update_legend()
        self._sync_chips()
        self._sync_prompt()
        self._sync_tools()

    def _update_card(self) -> None:
        """The member card: the one selected member's results, or the model summary."""
        m, r, P = self.model, self.result, theme.P
        unit, f_unit = m.units.length, m.units.force
        default = ttk.Style(self).lookup("TLabel", "foreground")
        if len(self.sel_members) == 1 and not self.sel_nodes:
            self.model_block.pack_forget()
            self.member_block.pack(fill="x", before=self._tabs_host)
            mem = m.member(next(iter(self.sel_members)))
            self.card_title.configure(text=f"Member {mem.id}")
            self.card_sub.configure(text=f"{self._level(mem.i)} → {self._level(mem.j)}")
            rel = "free" if not any(mem.rel_i + mem.rel_j) else "released"
            values = [
                ("Section", mem.section or "—", default),
                ("Modulus E", num(mem.E), default),
                ("Area A", num(mem.A), default),
                ("Roll · releases", f"{mem.roll:g}° · {rel}", default),
                ("Axial check", "—", default),
                ("Case", self.combo.get(), default),
            ]
            self.card_peak.configure(text="")
            self.card_plot.delete("all")
            self.fail_bar.pack_forget()
            if r is not None:
                ratio = design.utilisation(m, r).get(mem.id)
                if ratio is not None:
                    colour = UTIL_COLOURS[0 if ratio <= UTIL_OK else 1 if ratio <= UTIL_FULL else 2]
                    values[4] = ("Axial check", f"{ratio:.2f}", colour)
                    if ratio > UTIL_FULL:
                        self.fail_bar.pack(fill="x", pady=4)
                key = {"My": "My", "Mz": "Mz"}.get(self.chip.get(), "N")
                prof = space_results.member_profile(m, r, mem.id, self.choice, 21)
                vals = prof[key]
                peak = max(vals, key=abs)
                unit_text = f_unit if key == "N" else f"{f_unit}·{unit}"
                self.card_peak.configure(text=f"{key} {num(peak)} {unit_text}")
                self._draw_card_plot(list(vals), key)
            for (cap, val), (text_cap, text_val, colour) in zip(
                self.card_rows, values, strict=True
            ):  # noqa: E501
                cap.configure(text=text_cap)
                val.configure(text=text_val, foreground=colour)
        else:
            self.member_block.pack_forget()
            self.model_block.pack(fill="x", before=self._tabs_host)
            issues = model_issues(m)
            self.card_title.configure(text="Model")
            self.card_sub.configure(text=f"{len(m.nodes)} nodes · {len(m.members)} members")
            try:  # a member naming a missing node has no length: show a dash
                weight_text = num(
                    sum(row[3] for row in takeoff_rows(m)[1:] if isinstance(row[3], float))
                )  # noqa: E501
            except KeyError:
                weight_text = "—"
            cases = [v for v in self.combo_box.cget("values") if v != ALL_CASES]
            values_sum = [
                ("Nodes", str(len(m.nodes)), default),
                ("Members", str(len(m.members)), default),
                ("Supports", str(sum(1 for n in m.nodes if any(n.fix))), default),
                ("Load cases", str(len(cases)), default),
                ("Total weight", weight_text, P["danger"] if issues else default),
            ]
            for (cap, val), (text_cap, text_val, colour) in zip(
                self.summary_rows, values_sum, strict=True
            ):  # noqa: E501
                cap.configure(text=text_cap)
                val.configure(text=text_val, foreground=colour)

    def _draw_card_plot(self, vals: list[float], key: str) -> None:
        """The force diagram of the selected member: the chosen result along its length."""
        c, P = self.card_plot, theme.P
        c.delete("all")
        w, h = max(c.winfo_width(), 200), 96
        peak = max((abs(x) for x in vals), default=0.0)
        if peak <= 0:
            return
        mid = h / 2
        pts: list[float] = [10.0, mid]
        for k, v in enumerate(vals):
            pts += [10 + (w - 20) * k / (len(vals) - 1), mid - v / peak * (mid - 10)]
        pts += [w - 10, mid]
        c.create_line(10, mid, w - 10, mid, fill=P["border"])
        c.create_polygon(*pts, fill=P["danger_wash"], outline=P["compression"], width=1)

    def _update_legend(self) -> None:
        """The key for the current colour: utilisation bands, force signs or nothing."""
        by, P = self.colour_var.get(), theme.P
        if by == "utilisation":
            bands = (("■ ≤ 0.8", 0), ("■ ≤ 1.0", 1), ("■ > 1.0", 2))
            title, items = "Utilisation", [(t, UTIL_COLOURS[i]) for t, i in bands]
        elif by == "force":
            title = "Force"
            items = [("■ tension", P["tension"]), ("■ compression", P["compression"])]
        else:
            title, items = "Sections", []
        self.legend_title.configure(text=title)
        for lab in self._legend_labels:
            lab.pack_forget()
        for lab, (text, colour) in zip(self._legend_labels, items, strict=False):
            lab.configure(text=text, foreground=colour)
            lab.pack(side="left", padx=8)

    def _draw_plan(self) -> None:
        """The plan: the members, nodes and grid lines of the chosen storey, seen from above."""
        v, P, m = self.plan, theme.P, self.model
        v.clear_scene()
        pos = {n.id: (n.x, n.y, n.z) for n in m.nodes}
        shown = self._shown_nodes()
        if shown is not None:
            pos = {k: p for k, p in pos.items() if k in shown}
        if pos and not self._plan_fitted:
            self._plan_fitted = True  # set first: fit redraws this canvas
            v.fit(list(pos.values()))
        name = self.storey_var.get()
        z = next((st.z for st in m.storeys if st.name == name), None)
        self.plan_label.configure(
            text="Plan · all storeys" if shown is None or z is None else f"Plan · {name} {z:+.1f}"
        )
        M, r = v.get_proj(), self.result
        util = design.utilisation(m, r) if r is not None else {}
        sections = sorted({mem.section for mem in m.members})
        for mem in m.members:
            if mem.i in pos and mem.j in pos:
                a, b = pos[mem.i], pos[mem.j]
                if mem.id in self.sel_members:
                    v.line(a, b, M, fill=P["ring"], width=5)
                colour = self._member_colour(mem, r, util, sections)
                v.line(a, b, M, fill=colour, width=3 if mem.frame else 2)
        bad = {
            nid for mem in m.members if util.get(mem.id, 0.0) > UTIL_FULL for nid in (mem.i, mem.j)
        }  # noqa: E501
        for nid, p in pos.items():
            x, y = v.px_of(p, M)
            colour = P["compression"] if nid in bad else P["accent"]
            v.create_rectangle(x - 3, y - 3, x + 3, y + 3, fill=colour, outline="", tags=("scene",))  # noqa: E501
        if pos:
            lo = [min(p[k] for p in pos.values()) for k in range(2)]
            hi = [max(p[k] for p in pos.values()) for k in range(2)]
            margin = max(hi[0] - lo[0], hi[1] - lo[1], 1.0) * 0.08
            for g in m.grids:
                if g.axis == "x":
                    a, b = (g.at, lo[1] - margin, 0.0), (g.at, hi[1] + margin, 0.0)
                    bub = (g.at, hi[1] + margin * 2.2, 0.0)
                else:
                    a, b = (lo[0] - margin, g.at, 0.0), (hi[0] + margin, g.at, 0.0)
                    bub = (lo[0] - margin * 2.2, g.at, 0.0)
                v.line(a, b, M, fill=P["accent"], dash=(4, 3), width=1)
                bx, by = v.px_of(bub, M)
                v.create_text(
                    bx, by, text=g.name, fill=P["accent"], font=("Segoe UI", 8), tags=("scene",)
                )  # noqa: E501

    def _member_results(self, mem: space.SMember) -> str:
        """The results of one member for the properties line: N, the largest bending moments,
        and the utilisation when the bar is checked."""
        res = self.result
        assert res is not None
        f_unit = self.model.units.force
        text = f" · N {num(res.N[mem.id])} {f_unit}"
        if mem.frame:
            prof = space_results.member_profile(self.model, res, mem.id, self.choice, 21)
            mx = {k: max(abs(x) for x in prof[k]) for k in ("My", "Mz")}
            text += (
                f" · max My {num(mx['My'])}, Mz {num(mx['Mz'])} {f_unit}·{self.model.units.length}"
            )
        ratio = design.utilisation(self.model, res).get(mem.id)
        if ratio is not None:
            text += f" · utilisation {ratio:.2f}"
        return text

    def _shown_nodes(self) -> set[int] | None:
        """The nodes of the storey chosen in the view bar, or None for all of them."""
        name = self.storey_var.get()
        if name == ALL_STOREYS:
            return None
        try:
            return storey_nodes(self.model, name)
        except KeyError:
            self.storey_var.set(ALL_STOREYS)  # the storey was removed from the model
            return None

    def _draw_model_grids(self, z: float, M: Any) -> None:
        """The model's grid lines at height z, each with its name in a bubble at one end."""
        c, h = self.view.center, self.view.half
        P = theme.P
        for g in self.model.grids:
            if g.axis == "x":
                a, b = (g.at, c[1] - h, z), (g.at, c[1] + h, z)
            else:
                a, b = (c[0] - h, g.at, z), (c[0] + h, g.at, z)
            self.view.line(a, b, M, fill=P["accent"], dash=(6, 4), width=1)
            x, y = self.view.px_of(b, M)
            self.view.create_oval(
                x - 9, y - 9, x + 9, y + 9, outline=P["accent"], fill=P["panel"], tags=("scene",)
            )
            self.view.create_text(
                x, y, text=g.name, fill=P["text"], font=("Segoe UI", 9, "bold"), tags=("scene",)
            )

    # ---- command line ----
    def _last_point_now(self) -> tuple[float, float, float] | None:
        if self.pending is not None:
            return self._pos(self.pending)
        return self.last_point

    def _command(self) -> None:
        """Type a command or a point: L (line), N (node), M (move), E (erase), CO (copy), or
        x,y,z / @dx,dy,dz for a point on the line or node tool."""
        text = self.cmd.get().strip()
        self.cmd.delete(0, "end")
        word = text.upper()
        if not word:
            return
        if word in ALIASES:
            self.mode.set(ALIASES[word])
            self._mode_changed()
        elif word.split()[0] in ("GRID", "STOREY"):
            self._add_level_line(text.split())
        elif word in ("E", "ERASE", "DEL"):
            self.delete_selected()
        elif word in ("CO", "COPY"):
            self.copy_level()
        elif word.split()[0] in ("AR", "ARRAY"):
            self._array_command(text.split()[1:])
        elif word.split()[0] in ("MG", "MERGE"):
            self.merge_duplicates()
        elif word.split()[0] in ("MI", "MIRROR"):
            self._status("Mirror comes in a later step.")
        else:
            try:
                p = parse_point(text, self._last_point_now())
            except ValueError as exc:
                self._status(str(exc))
                return
            self._point_typed(p)

    def _array_command(self, args: list[str]) -> None:
        """AR dx,dy,dz count (or AR dx dy dz count): copies of the selected nodes and members."""
        try:
            if len(args) == 2:
                delta = parse_point(args[0], None)
                count = int(args[1])
            elif len(args) == 4:
                delta = (_number(args[0]), _number(args[1]), _number(args[2]))
                count = int(args[3])
            else:
                raise ValueError("Type: AR dx,dy,dz count.")
        except ValueError as exc:
            self._status(str(exc) if str(exc) else "Type: AR dx,dy,dz count.")
            return
        if not self.sel_nodes:
            self._status("Select the nodes to array first.")
            return
        nodes = set(self.sel_nodes)
        if self._edit(
            lambda m: array_linear(m, nodes, delta, count)[0],
            f"Array: {count} copies, each {delta} further on.",
        ):
            self.draw()

    def merge_duplicates(self) -> None:
        """Join nodes at the same place, and drop the members that then repeat or join a node
        to itself (MG on the command line)."""
        try:
            model = space.parse(self.editor.get("1.0", "end"))
        except InputError as exc:
            self._show_text("Input error:\n" + "\n".join(exc.messages))
            return
        _, nodes, members = merge_nodes(model)
        if nodes == 0 and members == 0:
            self._status("No duplicate nodes or members.")
            return
        if self._edit(
            lambda m: merge_nodes(m)[0],
            f"Merged {nodes} node(s) and removed {members} member(s).",
        ):
            self._clear_selection(redraw=False)
            self.draw()

    def _add_level_line(self, words: list[str]) -> None:
        """GRID name x|y at, or STOREY name z: adds a grid line or a storey to the model."""
        head, args = words[0].upper(), words[1:]
        try:
            if head == "GRID" and len(args) == 3:
                name, axis, at = args[0], args[1].lower(), _number(args[2])
                op = lambda m: add_grid(m, name, axis, at)  # noqa: E731
                done = f"Grid {name} added."
            elif head == "STOREY" and len(args) == 2:
                name, z = args[0], _number(args[1])
                op = lambda m: add_storey(m, name, z)  # noqa: E731
                done = f"Storey {name} added."
            else:
                self._status("Type: GRID name x|y at, or STOREY name z.")
                return
        except ValueError as exc:
            self._status(str(exc))
            return
        if self._edit(op, done):
            self.draw()

    def _point_typed(self, p: tuple[float, float, float]) -> None:
        """A typed point: a node there (the line's next end, or the node tool's new node)."""
        mode = self.mode.get()
        if mode not in ("Member", "Node"):
            self._status("Choose the Line (L) or Node (N) tool first, then type the point.")
            return
        nid = self._last_node_id(p)
        if nid is None and not self._edit(lambda m: add_node(m, *p)[0], f"Node added at {p}."):
            return
        nid = self._last_node_id(p)
        if mode == "Member" and nid is not None:
            if self.pending is not None and self.pending != nid:
                first = self.pending
                if self._edit(
                    lambda m: add_member(m, first, nid)[0], f"Member {first}–{nid} added."
                ):
                    self.pending = nid
            else:
                self.pending = nid
        self.last_point = p
        self.draw()

    # ---- files ----
    def save_view(self) -> None:
        """Keep the current camera (direction, centre, zoom, projection) under a name."""
        name = simpledialog.askstring("Save view", "Name for this view:", parent=self)
        if not name:
            return
        v = self.view
        center = tuple(float(c) for c in v.center)
        self.saved_views[name] = (v.elev, v.azim, center, v.scale, v.perspective)
        self._refresh_views()
        self.view_name.set(name)
        self._status(f"View {name!r} saved.")

    def go_view(self) -> None:
        got = self.saved_views.get(self.view_name.get())
        if got is None:
            return
        elev, azim, center, scale, perspective = got
        v = self.view
        v.elev, v.azim, v.scale = elev, azim, scale
        v.center = np.array(center)
        v.perspective = perspective
        self.perspective.set(perspective)
        v.redraw()

    def export_report(self) -> None:
        """The 3D report as an Excel workbook (.xlsx) or a PDF (.pdf), from the current model."""
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Export 3D report",
            defaultextension=".xlsx",
            filetypes=[("Excel workbook", "*.xlsx"), ("PDF report", "*.pdf")],
        )
        if not path:
            return
        try:
            model = space.parse(self.editor.get("1.0", "end"))
        except InputError as exc:
            messagebox.showerror("Export 3D report", "\n".join(exc.messages), parent=self)
            return
        sheets = report_sheets(model, self.result)
        try:
            if path.lower().endswith(".pdf"):
                write_space_pdf(path, f"{model.name}: 3D report", sheets)
            else:
                write_xlsx(path, sheets)
        except OSError as exc:
            messagebox.showerror("Export 3D report", str(exc), parent=self)
            return
        self._status(f"Report written to {path}.")

    def open_file(self) -> None:
        path = filedialog.askopenfilename(
            parent=self,
            title="Open 3D model",
            filetypes=[("3D model", "*.truss3d.json *.json"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            model = project_file.load_space(path)
        except project_file.ProjectFileError as exc:
            messagebox.showerror("Open 3D model", str(exc), parent=self)
            return
        self.path = Path(path)
        self._set_text(space.to_text(model))
        self.undo_stack.clear()
        self.redo_stack.clear()
        self._clear_selection(redraw=False)
        self.solve()

    def save_file(self) -> None:
        path = filedialog.asksaveasfilename(
            parent=self,
            title="Save 3D model",
            defaultextension=".json",
            filetypes=[("3D model", "*.json")],
        )
        if not path:
            return
        try:
            model = space.parse(self.editor.get("1.0", "end"))
            project_file.save_space(model, path)
        except (InputError, OSError) as exc:
            messagebox.showerror("Save 3D model", str(exc), parent=self)
            return
        self.path = Path(path)

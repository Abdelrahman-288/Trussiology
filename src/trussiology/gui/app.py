"""Main window: owns the truss, the result, issues, selection, history, step, tool and file path.

Layout: title bar · tabs (Model, Results, Stiffness matrix, Report) · toolbar ·
[model tree | canvas | step panel or results summary] · status bar.
"""

from __future__ import annotations

import copy
import json
import logging
import os
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from types import TracebackType
from typing import Any

from .. import config
from ..core.design import auto_size as size_members
from ..core.dxf import from_dxf, to_dxf
from ..core.geometry import deformation_scale
from ..core.materials import material_in
from ..core.model import Member, Node, Support, Truss
from ..core.patterns import mirror, repeat
from ..core.results import InputError, Result, SolveError, UnstableStructure
from ..core.sections import section_in
from ..core.solver import solve
from ..core.units import factors, unit_system
from ..core.validation import Issue, Severity, validate
from ..persistence.project_file import ProjectFileError, load, save
from ..resources import resource_path
from . import theme
from .canvas_view import CanvasView
from .dialogs import TemplateDialog, show_shortcuts
from .drawer import Drawer
from .history import History
from .model_tree import ModelTree
from .results_panels import WIDE_PANELS, ResultsSummary
from .steps import STEP_PANELS, STEPS, StepPanel
from .widgets.number_field import NumberField
from .widgets.rows import IconButton

log = logging.getLogger(__name__)

TABS = ["Model", "Results", "Stiffness matrix", "Report"]
TAB_HINTS = {
    "Model": "Build the truss, then press Run analysis.",
    "Results": "Deformed shape, element forces and reactions.",
    "Stiffness matrix": "1 element [k]  →  2 global [K]  →  3 solve  →  4 displacements {U}.",
    "Report": "Export a PDF report, or copy the text and the CSV.",
}
TOOLS = [("select", "Select", "V"), ("node", "Node", "N"), ("member", "Element", "M"),
         ("support", "Support", "S"), ("load", "Load", "L"), ("delete", "Delete", "Del")]
ICONS = {"select": "➚", "node": "◉", "member": "⟋", "support": "▲", "load": "⇩",
         "delete": "✕", "Units": "⚙", "Nodes": "⁘", "Elements": "⧅", "Supports": "⏶",
         "Loads": "↧"}
TOOL_STEP = {"node": "Nodes", "member": "Elements", "support": "Supports", "load": "Loads"}
TYPING = (tk.Entry, ttk.Entry, tk.Text, ttk.Combobox, ttk.Spinbox)
MAX_ISSUES = 3
AUTOSAVE_MS = 60_000
NEW_NAME = "New project"  # shown until the project is saved under a file name
USER_NAME = "Wageed"  # default name in the welcome at start-up; More > Change name
FILETYPES = [("Trussiology project", "*.truss"), ("Older project (JSON)", "*.json"),
             ("All files", "*.*")]


class MainWindow(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.dpi = self.winfo_fpixels("1i") / 96
        start_theme = config.get_setting("theme", "dark")  # dark unless the user chose light
        theme.apply(self, "light" if start_theme == "light" else "dark")
        self.palette = theme.P
        self.truss = Truss()
        self.result: Result | None = None
        self.mechanism: UnstableStructure | None = None
        self.input_error = False
        self.issues: list[Issue] = []
        self.selection: tuple[str, int] | None = None
        self.clipboard: tuple[list[Node], list[Member]] | None = None
        self.history = History()
        self.tab = "Model"
        self.step = "Units"
        self.tool = "select"
        self.path: Path | None = None
        self.display_name = NEW_NAME
        self.dirty = False
        self.default_E = self.truss.units.default_E
        self.default_A = self.truss.units.default_A
        self.deform_scale = 1.0
        self.show_grid = tk.BooleanVar(value=True)
        self.snap = tk.BooleanVar(value=True)
        self.show_dims = tk.BooleanVar(value=True)
        self.show_labels = tk.BooleanVar(value=True)
        self.show_deformed = tk.BooleanVar(value=True)
        self.color_force = tk.BooleanVar(value=True)
        self.own_EA = tk.BooleanVar(value=False)
        self.theme_mode = tk.StringVar(value=theme.mode)
        self._toast_job: str | None = None
        self.panel: Any = None

        self.title("Trussiology")
        icon = resource_path("assets", "icon", "trussiology.png")
        if icon.exists():  # window and taskbar icon
            self.logo = tk.PhotoImage(file=str(icon))
            self.iconphoto(True, self.logo)
        self.geometry(f"{self.px(1150)}x{self.px(760)}")
        self.minsize(self.px(1024), self.px(680))
        self.columnconfigure(0, weight=1)
        self.rowconfigure(3, weight=1)
        self._build_title_bar()
        self._build_tabs()
        self._build_toolbars()
        self._build_body()
        self._build_status()
        self._bind_keys()
        self.protocol("WM_DELETE_WINDOW", self.quit_app)
        self.set_tab("Model")
        self.after(AUTOSAVE_MS, self._autosave)

    def px(self, n: float) -> int:
        return round(n * self.dpi)

    # ------------------------------------------------------------------ layout
    def change_name(self) -> None:
        """The name in the start-up welcome."""
        from tkinter import simpledialog

        old = config.get_setting("user_name", USER_NAME)
        name = simpledialog.askstring("Change name", "Name shown in the welcome:",
                                      initialvalue=old, parent=self)
        if name and name.strip():
            config.set_setting("user_name", name.strip())
            self.canvas.greet(name.strip())

    def _more_menu(self, parent: tk.Misc) -> tk.Menu:
        """Everything that is not needed every minute lives behind one "More" button."""
        m = tk.Menu(parent, tearoff=False)
        m.add_command(label="New truss", accelerator="Ctrl+N", command=self.new)
        m.add_command(label="New from template…", command=lambda: TemplateDialog(self))
        self.recent_menu = tk.Menu(m, tearoff=False, postcommand=self._fill_recent)
        m.add_cascade(label="Open recent", menu=self.recent_menu)
        m.add_command(label="Open example 1 (N·cm)", command=lambda: self.open_example(1))
        m.add_command(label="Open example 2 (lb·in)", command=lambda: self.open_example(2))
        m.add_command(label="Save as…", command=self.save_as)
        m.add_command(label="Export PDF report…", command=self.export_pdf)
        m.add_command(label="Change name…", command=self.change_name)
        m.add_separator()
        m.add_command(label="Mirror picked nodes", command=lambda: self.pattern("mirror"))
        m.add_command(label="Repeat picked nodes…", command=lambda: self.pattern("repeat"))
        m.add_command(label="Import DXF drawing…", command=self.import_dxf)
        m.add_command(label="Export DXF drawing…", command=self.export_dxf)
        m.add_separator()
        m.add_checkbutton(label="Dark mode", variable=self.theme_mode, onvalue="dark",
                          offvalue="light", command=self.apply_theme)
        m.add_checkbutton(label="Dimensions and rulers", variable=self.show_dims,
                          command=lambda: self.canvas.redraw())
        m.add_checkbutton(label="Grid", variable=self.show_grid,
                          command=lambda: self.canvas.redraw())
        m.add_checkbutton(label="Snap to grid", variable=self.snap)
        m.add_separator()
        m.add_command(label="Keyboard shortcuts", command=lambda: show_shortcuts(self))
        m.add_command(label="Exit", command=self.quit_app)
        return m

    def _bar(self, row: int, height: int) -> ttk.Frame:
        f = ttk.Frame(self, style="Chrome.TFrame", height=self.px(height), padding=(8, 0))
        f.grid(row=row, column=0, sticky="ew")
        f.grid_propagate(False)
        f.rowconfigure(0, weight=1)
        return f

    def _build_title_bar(self) -> None:
        f = self._bar(0, 48)
        word = ttk.Frame(f, style="Chrome.TFrame")  # the wordmark: Truss + green iology
        word.grid(row=0, column=0, padx=(4, 16))
        title = ttk.Label(word, text=" Truss", style="Title.TLabel", padding=0)
        small = resource_path("assets", "icon", "trussiology-28.png")
        if small.exists():  # the logo mark beside the name
            self.logo_small = tk.PhotoImage(file=str(small))
            title.configure(image=self.logo_small, compound="left")
        title.grid(row=0, column=0)
        ttk.Label(word, text="iology", style="TitleAccent.TLabel", padding=0).grid(row=0,
                                                                                 column=1)
        self.file_label = ttk.Label(f, text="", style="Chrome.TLabel")
        self.file_label.grid(row=0, column=1, sticky="w")
        f.columnconfigure(2, weight=1)
        for k, (text, cmd) in enumerate((("Open", self.open), ("Save", self.save),
                                         ("↶ Undo", self.undo), ("↷ Redo", self.redo))):
            ttk.Button(f, text=text, style="Ghost.TButton", command=cmd).grid(row=0, column=3 + k,
                                                                              padx=1)
        more = ttk.Menubutton(f, text="⋯ More", style="Ghost.TButton")
        more.configure(menu=self._more_menu(more))
        more.grid(row=0, column=7, padx=1)
        ttk.Button(f, text="⤓ Export PDF", style="Ghost.TButton",
                   command=self.export_pdf).grid(row=0, column=8, padx=(8, 1))
        ttk.Button(f, text="▶ Run analysis", style="Primary.TButton",
                   command=self.run_analysis).grid(row=0, column=9, padx=(12, 4))

    def _build_tabs(self) -> None:
        f = self._bar(1, 38)
        self.tab_buttons: dict[str, ttk.Button] = {}
        for k, tab in enumerate(TABS):
            b = ttk.Button(f, text=tab, style="Rail.TButton",
                           command=lambda t=tab: self.set_tab(t))
            b.grid(row=0, column=k, padx=(0, 4))
            self.tab_buttons[tab] = b
        f.columnconfigure(len(TABS), weight=1)
        self.tab_hint = ttk.Label(f, text="", style="ChromeSecondary.TLabel")
        self.tab_hint.grid(row=0, column=len(TABS) + 1, sticky="e", padx=4)

    def _build_toolbars(self) -> None:
        holder = self._bar(2, 70)
        holder.columnconfigure(0, weight=1)
        # Model toolbar: tools | steps | toggles
        m = ttk.Frame(holder, style="Chrome.TFrame")
        self.tool_buttons: dict[str, IconButton] = {}
        for k, (tool, label, _key) in enumerate(TOOLS):
            b = IconButton(m, ICONS[tool], label, lambda t=tool: self.set_tool(t))
            b.grid(row=0, column=k, padx=1, pady=4)
            self.tool_buttons[tool] = b
        ttk.Separator(m, orient="vertical").grid(row=0, column=6, sticky="ns", padx=8, pady=8)
        self.step_buttons: dict[str, IconButton] = {}
        for k, step in enumerate(STEPS):
            b = IconButton(m, ICONS[step], step, lambda s=step: self.set_step(s))
            b.grid(row=0, column=7 + k, padx=1, pady=4)
            self.step_buttons[step] = b
        m.columnconfigure(12, weight=1)
        self.fit_button = IconButton(m, "⛶", "Fit view", lambda: self.canvas.fit())
        self.fit_button.grid(row=0, column=15, pady=4)
        # Results toolbar
        r = ttk.Frame(holder, style="Chrome.TFrame")
        for k, (label, var) in enumerate((("Deformed shape", self.show_deformed),
                                          ("Element force labels", self.show_labels),
                                          ("Colour by force", self.color_force))):
            ttk.Checkbutton(r, text=label, variable=var, style="Chrome.TCheckbutton",
                            command=lambda: self.canvas.redraw()).grid(row=0, column=k, padx=6)
        ttk.Label(r, text="Scale ×", style="Chrome.TLabel").grid(row=0, column=5, padx=(16, 4))
        self.scale_field = NumberField(r, "", on_commit=self._set_scale, positive=True,
                                       width=9)
        self.scale_field.label.grid_remove()
        self.scale_field.unit.grid_remove()
        self.scale_field.grid(row=0, column=6)
        ttk.Button(r, text="Auto", style="Ghost.TButton", command=self.auto_scale).grid(
            row=0, column=7, padx=4)
        ttk.Button(r, text="Fit", style="Ghost.TButton",
                   command=lambda: self.canvas.fit()).grid(row=0, column=8)
        r.columnconfigure(9, weight=1)
        ttk.Button(r, text="‹ Back to the model", style="Ghost.TButton",
                   command=lambda: self.set_tab("Model")).grid(row=0, column=10)
        self.toolbars = {"Model": m, "Results": r}
        self.toolbar_holder = holder

    def _build_body(self) -> None:
        body = ttk.Frame(self, style="Gap.TFrame")
        body.grid(row=3, column=0, sticky="nsew", pady=(1, 1))
        body.rowconfigure(0, weight=1)
        body.columnconfigure(1, weight=1)
        self.body = body
        self.tree = ModelTree(body, self)
        self.tree.configure(width=self.px(240))
        self.tree.grid(row=0, column=0, sticky="nsew", padx=(0, 1))
        self.tree.grid_propagate(False)

        center = ttk.Frame(body, style="Canvas.TFrame")
        center.grid(row=0, column=1, sticky="nsew")
        center.rowconfigure(1, weight=1)
        center.columnconfigure(0, weight=1)
        self.center = center
        self.banner = ttk.Frame(center, style="Banner.TFrame", padding=(12, 6))
        self.banner_text = ttk.Label(self.banner, text="", style="Banner.TLabel",
                                     wraplength=self.px(560), justify="left")
        self.banner_text.grid(row=0, column=0, sticky="w")
        self.canvas = CanvasView(center, self)
        self.canvas.grid(row=1, column=0, sticky="nsew")
        self.legend = tk.Canvas(center, height=self.px(26), highlightthickness=0)
        self.legend.grid(row=2, column=0, sticky="ew")
        self.issue_strip = ttk.Frame(center, padding=(8, 4))
        self.issue_strip.columnconfigure(0, weight=1)
        self.drawer = Drawer(center, self)
        self.toast_label = ttk.Label(center, text="", style="Toast.TLabel")

        self.right = ttk.Frame(body, width=self.px(300))
        self.right.grid(row=0, column=2, sticky="nsew", padx=(1, 0))
        self.right.grid_propagate(False)
        self.right.rowconfigure(0, weight=1)
        self.right.columnconfigure(0, weight=1)
        self.wide = ttk.Frame(body)
        self.wide.rowconfigure(0, weight=1)
        self.wide.columnconfigure(0, weight=1)

    def _build_status(self) -> None:
        f = self._bar(4, 28)
        self.chip = ttk.Label(f, text="Ready", style="Ready.Chip.TLabel")
        self.chip.grid(row=0, column=0, padx=(0, 12))
        self.status_text = ttk.Label(f, text="", style="ChromeSecondary.TLabel")
        self.status_text.grid(row=0, column=1, padx=8)

    def _bind_keys(self) -> None:
        def guard(fn: Callable[[], object]) -> Callable[[tk.Event], str | None]:  # type: ignore[type-arg]
            def handler(e: tk.Event) -> str | None:  # type: ignore[type-arg]
                if isinstance(e.widget, TYPING):
                    return None
                fn()
                return "break"
            return handler

        for tool, _label, key in TOOLS:
            if key == "Del":  # with nodes picked on the canvas, Delete removes them
                self.bind_all("<Delete>", guard(lambda t=tool: self.delete_picked()
                                                if self.canvas.picked else self.set_tool(t)))
            else:
                for k in (key.lower(), key):
                    self.bind_all(f"<Key-{k}>", guard(lambda t=tool: self.set_tool(t)))
        for seq, fn in (("<Control-z>", self.undo), ("<Control-y>", self.redo),
                        ("<Control-r>", self.run_analysis), ("<F5>", self.run_analysis),
                        ("<Control-s>", self.save), ("<Control-o>", self.open),
                        ("<Control-n>", self.new)):
            self.bind_all(seq, lambda e, f=fn: (f(), "break")[1])
        for seq, fn in (("<Control-c>", self.copy_nodes), ("<Control-v>", self.paste_nodes),
                        ("<Control-a>", self.select_all)):  # canvas only: fields keep theirs
            self.bind_all(seq, guard(fn))
        self.bind_all("<Escape>", lambda e: self.canvas.cancel(), add="+")

    # ------------------------------------------------------------------ navigation
    def set_tab(self, tab: str) -> None:
        self.tab = tab
        for t, b in self.tab_buttons.items():
            b.configure(style="RailOn.TButton" if t == tab else "Rail.TButton")
        self.tab_hint.configure(text=TAB_HINTS[tab])
        if tab in self.toolbars:
            self.toolbar_holder.grid()
        else:  # matrix and report tabs have no toolbar: give the space to the content
            self.toolbar_holder.grid_remove()
        for name, bar in self.toolbars.items():
            if name == tab:
                bar.grid(row=0, column=0, sticky="nsew")
            else:
                bar.grid_remove()
        if tab in WIDE_PANELS:
            self.center.grid_remove()
            self.right.grid_remove()
            self.wide.grid(row=0, column=1, columnspan=2, sticky="nsew")
        else:
            self.wide.grid_remove()
            self.center.grid()
            self.right.grid()
        if tab == "Results":
            self.issue_strip.grid_remove()
            self.drawer.grid(row=4, column=0, sticky="ew")
        else:
            self.drawer.grid_remove()
        self._build_panel()
        self.refresh()

    def set_step(self, step: str) -> None:
        same = step == self.step and isinstance(self.panel, STEP_PANELS[step])
        self.step = step
        if self.tab != "Model":
            self.set_tab("Model")
        elif same:  # already showing it: no need to rebuild the panel
            self.refresh()
        else:
            self._build_panel()
            self.refresh()

    def _build_panel(self) -> None:
        if self.panel is not None:
            self.panel.destroy()
        if self.tab in WIDE_PANELS:
            self.panel = WIDE_PANELS[self.tab](self.wide, self)
        elif self.tab == "Results":
            self.panel = ResultsSummary(self.right, self)
        else:
            self.panel = STEP_PANELS[self.step](self.right, self)
        self.panel.grid(row=0, column=0, sticky="nsew")

    def show_item(self, step: str, sel: tuple[str, int] | None) -> None:
        """Open a step with an item selected (tree, canvas double-click, Go to)."""
        self.selection = sel
        self.set_step(step)
        if sel and isinstance(self.panel, StepPanel):
            self.panel.focus_key(sel[1])

    def focus_row(self, key: int) -> None:
        if isinstance(self.panel, StepPanel):
            self.panel.focus_key(key)

    def set_tool(self, tool: str) -> None:
        self.tool = tool
        self.canvas.chain = None
        if tool in TOOL_STEP and (self.tab != "Model" or self.step != TOOL_STEP[tool]):
            self.set_step(TOOL_STEP[tool])
        elif self.tab != "Model":
            self.set_tab("Model")
        for t, b in self.tool_buttons.items():
            b.set(on=t == tool)
        self.canvas.redraw()

    def go_to(self, issue: Issue) -> None:
        kind, ident = (("node", issue.node_id) if issue.node_id is not None
                       else ("member", issue.member_id) if issue.member_id is not None
                       else (None, None))
        exists = kind is not None and ident is not None and (
            self.truss.has_node(ident) if kind == "node"
            else any(m.id == ident for m in self.truss.members))
        step = issue.step
        if step == "Loads" and kind == "node" and ident is not None and exists and not (
                self.truss.node(ident).Fx or self.truss.node(ident).Fy):
            step = "Nodes"
        self.show_item(step, (kind, ident) if exists and kind and ident is not None else None)
        if not exists and isinstance(self.panel, StepPanel):
            self.panel.focus_first()

    def select(self, sel: tuple[str, int] | None, open_inspector: bool = False) -> None:
        self.selection = sel
        if open_inspector and sel:
            self.show_item("Nodes" if sel[0] == "node" else "Elements", sel)
            return
        self.refresh()

    # ------------------------------------------------------------------ editing
    def edit(self, fn: Callable[[Truss], object], label: str = "edit") -> bool:
        snapshot = copy.deepcopy(self.truss)
        try:
            fn(self.truss)
        except (ValueError, KeyError) as exc:
            self.truss = snapshot
            self.toast(str(exc).strip("'\""))
            return False
        self.history.record(label, snapshot)
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.dirty = True
        self.refresh()
        return True

    def undo(self) -> None:
        self._restore(self.history.undo(self.truss), "Undid")

    def redo(self) -> None:
        self._restore(self.history.redo(self.truss), "Redid")

    def _restore(self, entry: tuple[str, Truss] | None, verb: str) -> None:
        if entry is None:
            self.toast(f"Nothing to {verb[:-1].lower()}.")
            return
        label, self.truss = entry
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.dirty = True
        self.canvas.chain = None
        self.refresh()
        self.toast(f"{verb}: {label}")

    def add_node(self, x: float, y: float) -> None:
        nid = self.truss.next_node_id()
        if self.edit(lambda t: t.nodes.append(Node(nid, x, y)), "add node"):
            self.select(("node", nid))

    def set_support(self, nid: int, sup: Support) -> None:
        def change(t: Truss) -> None:
            n = t.node(nid)
            if n.support != sup:  # a settlement belongs to the support it was given for
                n.settle_u = n.settle_v = 0.0
            n.support = sup
        self.edit(change, "delete support" if sup == Support.FREE else "change support")

    def delete_all_supports(self) -> None:
        if not any(n.support != Support.FREE for n in self.truss.nodes):
            self.toast("There are no supports to delete.")
            return

        def clear(t: Truss) -> None:
            for n in t.nodes:
                n.support = Support.FREE
                n.settle_u = n.settle_v = 0.0
        self.edit(clear, "delete all supports")

    # ------------------------------------------------------------------ several nodes
    def select_all(self) -> None:
        self.canvas.picked = {n.id for n in self.truss.nodes}
        self.canvas.redraw()

    def delete_picked(self) -> None:
        ids = sorted(self.canvas.picked)
        self.canvas.picked = set()

        def remove(t: Truss) -> None:
            for k in ids:
                if t.has_node(k):
                    t.remove_node(k)
        self.edit(remove, "delete node" if len(ids) == 1 else f"delete {len(ids)} nodes")

    def copy_nodes(self) -> None:
        """Copy the picked nodes (or the selected one) with the elements between them."""
        ids = set(self.canvas.picked)
        if not ids and self.selection and self.selection[0] == "node":
            ids = {self.selection[1]}
        if not ids:
            self.toast("Select nodes first: drag a box around them.")
            return
        t = self.truss
        self.clipboard = (copy.deepcopy([n for n in t.nodes if n.id in ids]),
                          copy.deepcopy([m for m in t.members if m.i in ids and m.j in ids]))
        self.toast(f"Copied {len(ids)} node(s) and {len(self.clipboard[1])} element(s).")

    def paste_nodes(self) -> None:
        clip = self.clipboard
        if not clip:
            self.toast("Nothing copied yet. Select nodes and press Ctrl+C.")
            return
        nodes, members = clip
        g = 2 * self.truss.units.grid_major  # shifted, so the copy is easy to see and drag
        new_ids: list[int] = []

        def paste(t: Truss) -> None:
            ids: dict[int, int] = {}
            for n in nodes:
                c = copy.deepcopy(n)
                c.id = ids[n.id] = t.next_node_id()
                c.x += g
                t.nodes.append(c)
            for m in members:
                c = copy.deepcopy(m)
                c.id, c.i, c.j = t.next_member_id(), ids[m.i], ids[m.j]
                t.members.append(c)
            new_ids[:] = ids.values()
        self.edit(paste, "paste")
        self.canvas.picked = set(new_ids)
        self.canvas.redraw()

    def delete_node(self, nid: int) -> None:
        self.edit(lambda t: t.remove_node(nid), "delete node")

    def delete_element(self, mid: int) -> None:
        self.edit(lambda t: t.remove_member(mid), "delete element")

    def set_load(self, nid: int, fx: float, fy: float) -> None:
        def change(t: Truss) -> None:
            t.node(nid).Fx, t.node(nid).Fy = fx, fy
        self.edit(change, "edit load" if fx or fy else "delete load")

    def apply_EA_to_all(self, E: float, A: float) -> None:
        def change(t: Truss) -> None:
            for m in t.members:
                m.E, m.A = E, A
        self.default_E, self.default_A = E, A
        self.edit(change, "apply E and A to all elements")

    def set_material(self, name: str) -> None:
        """E (new and existing elements), allowable stress and unit weight from the library."""
        E, allow, gamma = material_in(name, self.truss.units)

        def change(t: Truss) -> None:
            t.material, t.allowable, t.unit_weight = name, allow, gamma
            for m in t.members:
                m.E = E
        self.default_E = E
        if self.edit(change, f"material {name}"):
            self.toast(f"{name}: E, allowable stress and unit weight set for every element.")

    def pattern(self, kind: str) -> None:
        """Mirror or repeat the nodes picked on the canvas (with their elements)."""
        ids = set(self.canvas.picked)
        copies = 1
        if kind == "repeat":
            from tkinter import simpledialog

            n = simpledialog.askinteger("Repeat", "How many copies to the right?", parent=self,
                                        initialvalue=1, minvalue=1, maxvalue=50)
            if n is None:
                return
            copies = n
        added = 0

        def change(t: Truss) -> None:
            nonlocal added
            added = mirror(t, ids) if kind == "mirror" else repeat(t, ids, copies)
        if self.edit(change, kind):
            self.canvas.fit()
            self.toast(f"Added {added} nodes. Check the supports and loads.")

    def auto_size(self) -> None:
        try:
            choice, failing = size_members(self.truss)
        except (ValueError, SolveError) as exc:
            messagebox.showerror("Auto-size", str(exc), parent=self)
            return

        def change(t: Truss) -> None:
            for m in t.members:
                m.A, m.I = section_in(choice[m.id], t.units)
        if self.edit(change, "auto-size members"):
            self.run_analysis()
            if failing:
                messagebox.showwarning(
                    "Auto-size", "No library section passes for element(s) "
                    + ", ".join(f"E{k}" for k in failing) + ". They got the largest section; "
                    "add a support or change the geometry.", parent=self)
            else:
                self.toast("Every element now has the lightest section that passes.")

    def import_dxf(self) -> None:
        if not self.confirm_discard():
            return
        path = filedialog.askopenfilename(parent=self, filetypes=[("DXF drawing", "*.dxf")])
        if not path:
            return
        try:
            t = from_dxf(Path(path).read_text(encoding="utf-8", errors="replace"),
                         self.default_E, self.default_A)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot import the drawing", str(exc), parent=self)
            return
        units = self.truss.units
        self.load_truss(Truss(units=units), None, NEW_NAME)
        def fill(tr: Truss) -> None:
            tr.nodes, tr.members = t.nodes, t.members
        self.edit(fill, "import DXF")
        self.canvas.fit()
        self.toast(f"Imported {len(t.nodes)} nodes and {len(t.members)} elements "
                   f"(1 drawing unit = 1 {units.length}). Add supports and loads next.")

    def export_dxf(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, defaultextension=".dxf",
                                            filetypes=[("DXF drawing", "*.dxf")])
        if path:
            try:
                Path(path).write_text(to_dxf(self.truss), encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Cannot save the drawing", str(exc), parent=self)
                return
            self.toast(f"Saved {path}")

    def set_units(self, key: str) -> None:
        new, old = unit_system(key), self.truss.units
        if new == old:
            return
        convert = False
        if self.truss.nodes:
            answer = messagebox.askyesnocancel(
                "Change units",
                f"Convert every value from {old.key} to {new.key}?\n\n"
                "Yes converts the numbers.\nNo keeps the numbers and only changes the units.",
                parent=self)
            if answer is None:
                self.refresh()
                return
            convert = answer
        if convert:
            ff, lf = factors(old, new)
            self.default_E *= ff / lf**2
            self.default_A *= lf**2
            self.edit(lambda t: t.convert_to(new), f"convert units to {new.key}")
        else:
            if not self.truss.nodes:
                self.default_E, self.default_A = new.default_E, new.default_A
            self.edit(lambda t: setattr(t, "units", new), f"change units to {new.key}")
        self.canvas.fit()

    # ------------------------------------------------------------------ analysis
    def run_analysis(self) -> None:
        self.canvas.focus_set()
        self.update()  # let a field being edited commit on focus-out first
        try:
            res = solve(self.truss)
        except InputError:
            self.result, self.mechanism, self.input_error = None, None, True
            self.refresh()
            errors = [i for i in self.issues if i.severity == Severity.ERROR]
            messagebox.showerror("Input errors", "Fix these before running the analysis:\n\n"
                                 + "\n".join(f"• {i.message}" for i in errors), parent=self)
            if errors:
                self.go_to(errors[0])
            return
        except UnstableStructure as exc:
            self.result, self.mechanism, self.input_error = None, exc, False
            if self.tab != "Model":
                self.set_tab("Model")
            self.refresh()
            self.toast("The truss is a mechanism. See the red banner.")
            return
        self.result, self.mechanism, self.input_error = res, None, False
        self.deform_scale = deformation_scale(self.truss, res.u)
        self.set_tab("Results")
        if self.drawer.expanded:  # the right panel has the summary; tables open on demand
            self.drawer.toggle()
        self.drawer.show_tab("Summary")
        self.toast("Analysis complete.")

    def auto_scale(self) -> None:
        if self.result:
            self.deform_scale = deformation_scale(self.truss, self.result.u)
            self.refresh()

    def _set_scale(self, v: float) -> None:
        self.deform_scale = v
        self.canvas.redraw()

    # ------------------------------------------------------------------ refresh
    def refresh(self) -> None:
        self.issues = validate(self.truss)
        sel = self.selection
        if sel and not ((sel[0] == "node" and self.truss.has_node(sel[1])) or
                        (sel[0] == "member" and any(m.id == sel[1] for m in self.truss.members))):
            self.selection = None
        self.canvas.redraw()
        if self.panel is not None:
            self.panel.refresh()
        self.tree.refresh()
        if self.tab == "Results":
            self.drawer.refresh()
            self.scale_field.set(self.deform_scale)
        self._refresh_chrome()
        self.status_refresh()

    def state_name(self) -> str:
        if self.mechanism:
            return "Mechanism"
        if self.input_error:
            return "Input error"
        if self.result:
            return "Solved"
        return "Edited" if self.dirty else "Ready"

    def _refresh_chrome(self) -> None:
        self.file_label.configure(text=self.display_name + ("  ● unsaved" if self.dirty else ""))
        self.title(f"{self.display_name}{' *' if self.dirty else ''} — Trussiology")
        for t, b in self.tool_buttons.items():
            b.set(on=t == self.tool)
        self.fit_button.set()
        t = self.truss
        counts = {"Nodes": len(t.nodes), "Elements": len(t.members),
                  "Supports": sum(n.support.value != "free" for n in t.nodes),
                  "Loads": sum(bool(n.Fx or n.Fy) for n in t.nodes)}
        bad = {i.step for i in self.issues if i.severity == Severity.ERROR and t.nodes}
        for step, b in self.step_buttons.items():
            text = step + (f" ({counts[step]})" if step in counts else "")
            b.set(text=text + (" ●" if step in bad else ""), on=step == self.step)
        if self.mechanism:
            dofs = ", ".join(self.mechanism.unstable_dofs)
            self.banner_text.configure(
                text="The truss can move without stretching any element. "
                     f"Free: {dofs}. Add a support or an element to stop this motion.")
            self.banner.grid(row=0, column=0, sticky="ew")
        else:
            self.banner.grid_remove()
        self._show_issues()
        self._draw_legend()

    def _show_issues(self) -> None:
        strip = self.issue_strip
        for w in strip.winfo_children():
            w.destroy()
        issues = [i for i in self.issues if not (self.mechanism and "move without" in i.message)]
        if self.tab != "Model" or not issues or not self.truss.nodes:
            strip.grid_remove()
            return
        strip.grid(row=3, column=0, sticky="ew")
        for k, issue in enumerate(issues[:MAX_ISSUES]):
            kind = "Error" if issue.severity == Severity.ERROR else "Warning"
            row = ttk.Frame(strip, style=f"{kind}.Issue.TFrame", padding=(8, 3))
            row.grid(row=k, column=0, sticky="ew", pady=1)
            row.columnconfigure(0, weight=1)
            ttk.Label(row, text=("✕  " if kind == "Error" else "!  ") + issue.message,
                      style=f"{kind}.Issue.TLabel").grid(row=0, column=0, sticky="w")
            ttk.Button(row, text="Go to", style=f"{kind}.Link.TButton",
                       command=lambda i=issue: self.go_to(i)).grid(row=0, column=1)
        if len(issues) > MAX_ISSUES:
            ttk.Label(strip, text=f"+ {len(issues) - MAX_ISSUES} more",
                      style="Secondary.TLabel").grid(row=MAX_ISSUES, column=0, sticky="w")

    def status_refresh(self) -> None:
        t = self.truss
        name = self.state_name()
        self.chip.configure(text=name, style=f"{name}.Chip.TLabel")
        self.status_text.configure(
            text=f"{len(t.nodes)} nodes · {len(t.members)} elements · units {t.units.key}")

    def _draw_legend(self) -> None:
        P, c = theme.P, self.legend
        c.delete("all")
        c.configure(background=P["panel"])
        y, x = self.px(13), self.px(12)
        f = theme.CAPTION

        def label(text: str) -> None:
            nonlocal x
            tid = c.create_text(x, y, text=text, anchor="w", fill=P["text2"], font=f)
            x = c.bbox(tid)[2] + self.px(18)

        c.create_line(x, y, x + 24, y, fill=P["initial"], width=4)
        x += 30
        label("Element")
        if self.tab == "Results":
            c.create_line(x, y, x + 24, y, fill=P["deformed"], width=2, dash=(6, 4))
            x += 30
            label("Deformed")
            for text, color, wash in (("Tension", P["tension"], P["tension_wash"]),
                                      ("Compression", P["compression"], P["danger_wash"])):
                tid = c.create_text(x + 6, y, text=text, anchor="w", fill=color, font=f)
                bb = c.bbox(tid)
                r = c.create_rectangle(bb[0] - 6, bb[1] - 1, bb[2] + 6, bb[3] + 1, fill=wash,
                                       outline=color)
                c.tag_raise(tid, r)
                x = bb[2] + self.px(22)
            if self.result and self.result.utilisation:
                for text, ratio in (("≤ 80 %", 0.5), ("≤ 100 %", 0.9), ("> 100 %", 2.0)):
                    c.create_line(x, y, x + 24, y, fill=theme.check_color(ratio), width=5)
                    x += 30
                    label(text)
        c.create_line(x, y, x + 24, y, fill=P["load"], width=3, arrow="last")
        x += 30
        label("Load")

    def toast(self, text: str) -> None:
        self.toast_label.configure(text=text)
        self.toast_label.place(in_=self.canvas, relx=0.5, rely=1.0, y=-self.px(52),
                               anchor="s")
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(4000, self.toast_label.place_forget)

    def apply_theme(self) -> None:
        theme.apply(self, self.theme_mode.get())
        config.set_setting("theme", self.theme_mode.get())
        self._build_panel()
        self.refresh()

    # ------------------------------------------------------------------ files
    def confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(
            "Unsaved changes", f"Save changes to {self.display_name}?", parent=self)
        if answer is None:
            return False
        return self.save() if answer else True

    def load_truss(self, truss: Truss, path: Path | None, name: str) -> None:
        self.truss = truss
        self.path = path
        self.display_name = name
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.selection = None
        self.dirty = False
        self.history.clear()
        if truss.members:
            self.default_E, self.default_A = truss.members[0].E, truss.members[0].A
        else:
            self.default_E, self.default_A = truss.units.default_E, truss.units.default_A
        self.canvas.chain = None
        self.canvas.picked = set()
        self.canvas.fit()
        if self.tab != "Model":
            self.set_tab("Model")
        else:
            self._build_panel()
            self.refresh()

    # ------------------------------------------------------------------ recovery, recent
    def _autosave(self) -> None:
        """Every minute, keep a copy of unsaved work in the app data folder."""
        if self.dirty and self.truss.nodes:
            try:
                rf = config.recovery_file()
                rf.parent.mkdir(parents=True, exist_ok=True)
                save(self.truss, rf)
                config.recovery_meta().write_text(json.dumps(
                    {"path": str(self.path) if self.path else None,
                     "name": self.display_name}), encoding="utf-8")
            except OSError:
                log.warning("Autosave failed", exc_info=True)
        self.after(AUTOSAVE_MS, self._autosave)

    def clear_recovery(self) -> None:
        for f in (config.recovery_file(), config.recovery_meta()):
            f.unlink(missing_ok=True)

    def offer_recovery(self) -> None:
        """At start-up: if the last session ended with unsaved work, offer it back."""
        rf = config.recovery_file()
        if not rf.is_file():
            return
        try:
            meta = json.loads(config.recovery_meta().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        name = meta.get("name") or NEW_NAME
        if messagebox.askyesno("Restore unsaved work?",
                               f"Trussiology closed before \"{name}\" was saved.\n\n"
                               "Restore the unsaved work?", parent=self):
            try:
                truss = load(rf)
            except ProjectFileError as exc:
                messagebox.showerror("Cannot restore", str(exc), parent=self)
            else:
                path = Path(meta["path"]) if meta.get("path") else None
                self.load_truss(truss, path, name)
                self.dirty = True
                self.refresh()
        self.clear_recovery()

    def _fill_recent(self) -> None:
        m = self.recent_menu
        m.delete(0, "end")
        items = config.recent_files()
        for p in items:
            m.add_command(label=p, command=lambda p=p: self.confirm_discard() and
                          self.open_path(Path(p)))
        if not items:
            m.add_command(label="No recent projects", state="disabled")

    def new(self) -> None:
        if self.confirm_discard():
            self.load_truss(Truss(), None, NEW_NAME)
            self.set_step("Units")

    def open(self) -> None:
        if not self.confirm_discard():
            return
        path = filedialog.askopenfilename(parent=self, filetypes=FILETYPES)
        if path:
            self.open_path(Path(path))

    def open_path(self, path: Path, example: bool = False) -> bool:
        try:
            truss = load(path)
        except ProjectFileError as exc:
            messagebox.showerror("Cannot open project", str(exc), parent=self)
            return False
        self.load_truss(truss, None if example else path,
                        path.name + (" (example)" if example else ""))
        if not example:
            config.add_recent(path)
        return True

    def open_example(self, n: int) -> None:
        if self.confirm_discard():
            self.open_path(resource_path("examples", f"example{n}.json"), example=True)

    def save(self) -> bool:
        if self.path is None:
            return self.save_as()
        try:
            save(self.truss, self.path)
        except OSError as exc:
            messagebox.showerror("Cannot save", f"{self.path}\n\n{exc}", parent=self)
            return False
        self.dirty = False
        self.display_name = self.path.name
        self.clear_recovery()
        config.add_recent(self.path)
        self._refresh_chrome()
        self.status_refresh()
        self.toast(f"Saved {self.path.name}")
        return True

    def save_as(self) -> bool:
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".truss", initialfile=f"{self.truss.name}.truss",
            filetypes=FILETYPES[:2])
        if not path:
            return False
        self.path = Path(path)
        return self.save()

    def save_plot(self) -> None:
        if not self.result:
            self.toast("Run the analysis first.")
            return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".png",
            filetypes=[("PNG image", "*.png"), ("SVG image", "*.svg"), ("PDF", "*.pdf")])
        if not path:
            return
        from ..plotting.truss_plot import figure  # matplotlib loads only when needed

        fig = figure(self.truss, self.result, self.deform_scale, self.show_labels.get(),
                     theme.LIGHT)
        fig.savefig(path, dpi=150)
        self.toast(f"Saved {Path(path).name}")

    def export_pdf(self) -> None:
        """Save the PDF report where the user picks, then open it in their PDF viewer."""
        if not self.result:
            self.run_analysis()  # export runs the analysis first if needed
            if not self.result:
                return
        path = filedialog.asksaveasfilename(
            parent=self, defaultextension=".pdf", initialfile=f"{self.truss.name} report.pdf",
            filetypes=[("PDF document", "*.pdf")])
        if not path:
            return
        from ..plotting.report_pdf import write_pdf  # matplotlib loads only when needed

        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            write_pdf(self.truss, self.result, path, self.deform_scale,
                      config.get_setting("user_name", USER_NAME))
        except OSError as exc:
            messagebox.showerror("Cannot save the PDF", f"{path}\n\n{exc}", parent=self)
            return
        finally:
            self.configure(cursor="")
        self.toast(f"Saved {Path(path).name}")
        try:
            os.startfile(path)  # type: ignore[attr-defined]  # Windows: open in the PDF viewer
        except (AttributeError, OSError):
            pass

    def quit_app(self) -> None:
        if self.confirm_discard():
            self.clear_recovery()  # a clean exit: nothing to restore next time
            self.destroy()

    def report_callback_exception(self, exc: type[BaseException], val: BaseException,
                                  tb: TracebackType | None) -> None:
        log.error("Unhandled error", exc_info=(exc, val, tb))
        messagebox.showerror("Trussiology",
                             "Something went wrong. Details were written to the log.",
                             parent=self)


def main(argv: list[str] | None = None) -> None:
    try:  # sharp text at 125% / 150% Windows scaling
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        pass
    app = MainWindow()
    if argv:
        app.open_path(Path(argv[0]))
    else:
        app.after(300, app.offer_recovery)
    app.after(600, lambda: app.canvas.greet(config.get_setting("user_name", USER_NAME)))
    app.mainloop()

"""Main window: owns the truss, the result, issues, selection, history, step, tool and file path.

Layout: title bar · tabs (Model, Results, Stiffness matrix, Report) · toolbar ·
[model tree | canvas | step panel or results summary] · status bar.
"""

from __future__ import annotations

import logging
import threading
import tkinter as tk
import webbrowser
from collections.abc import Callable
from pathlib import Path
from tkinter import messagebox, ttk
from types import TracebackType
from typing import Any

from .. import __version__, config, updates
from ..core.formatting import num
from ..core.geometry import deformation_scale
from ..core.model import Member, Node, Truss
from ..core.results import InputError, Result, UnstableStructure
from ..core.solver import solve
from ..core.stability import Mode
from ..core.validation import Issue, Severity, validate
from ..resources import resource_path
from . import theme
from .actions import ActionsMixin
from .buckling import BucklingWindow
from .canvas_view import DIAGRAMS, CanvasView
from .dialogs import ReportOptions, TemplateDialog, show_shortcuts
from .drawer import Drawer
from .files import AUTOSAVE_MS, NEW_NAME, USER_NAME, FilesMixin
from .history import History
from .model_tree import ModelTree
from .moving import MovingLoadWindow
from .quiz import QuizWindow
from .results_panels import WIDE_PANELS, ResultsSummary
from .sheet_tutor import SheetTutor
from .splash import Splash
from .steps import STEP_PANELS, STEPS, StepPanel
from .view3d import SpaceWindow
from .widgets.number_field import NumberField
from .widgets.rows import IconButton

log = logging.getLogger(__name__)

EXAMPLES = [  # file in examples/, menu label
    ("example1.json", "Lecture example 1 (N·cm)"),
    ("example2.json", "Lecture example 2 (lb·in)"),
    ("example3.truss", "Pratt footbridge: load cases, EN 1993 check, auto-sized"),
    ("example4.truss", "Fink roof with wind: envelope of three combinations"),
    ("example5.truss", "Braced panel on a spring: statically indeterminate"),
    ("example6.truss", "Heated chord and settlement: forces without loads"),
    ("example7.truss", "Portal frame: bending, loads along the beam, fixed bases"),
]
TABS = ["Model", "Results", "Stiffness matrix", "Report", "3D"]
TAB_HINTS = {
    "Model": "Build the truss, then press Run analysis.",
    "Results": "Deformed shape, element forces and reactions.",
    "Stiffness matrix": "1 element [k]  →  2 global [K]  →  3 solve  →  4 displacements {U}.",
    "Report": "Export a PDF report, or copy the text and the CSV.",
    "3D": "Draw a 3D model: nodes, members and supports; solve and read the 3D results.",
}
TOOLS = [
    ("select", "Select", "V"),
    ("node", "Node", "N"),
    ("member", "Element", "M"),
    ("support", "Support", "S"),
    ("load", "Load", "L"),
    ("delete", "Delete", "Del"),
]
ICONS = {
    "select": "➚",
    "node": "◉",
    "member": "⟋",
    "support": "▲",
    "load": "⇩",
    "delete": "✕",
    "Units": "⚙",
    "Nodes": "⁘",
    "Elements": "⧅",
    "Supports": "⏶",
    "Loads": "↧",
}
TOOL_STEP = {"node": "Nodes", "member": "Elements", "support": "Supports", "load": "Loads"}
TYPING = (tk.Entry, ttk.Entry, tk.Text, ttk.Combobox, ttk.Spinbox)
MAX_ISSUES = 3


class MainWindow(FilesMixin, ActionsMixin, tk.Tk):
    def __init__(self, splash: Callable[[], None] | None = None) -> None:
        """splash: if given, a start-up screen shows while the window is built, and this
        runs once the window appears."""
        super().__init__()
        self.dpi = self.winfo_fpixels("1i") / 96
        self.splash: Splash | None = None
        if splash:
            self.withdraw()
            self.splash = Splash(self, self.px, lambda: self._show_after_splash(splash))
        start_theme = config.get_setting("theme", "dark")  # dark unless the user chose light
        theme.apply(self, "light" if start_theme == "light" else "dark")
        self.palette = theme.P
        self.truss = Truss()
        self.result: Result | None = None
        self.mechanism: UnstableStructure | None = None
        self.input_error = False
        self.mode_u: dict[int, tuple[float, float]] | None = None  # buckling mode on the canvas
        self.anim_kind = tk.StringVar(value="Bounce")  # the Animate button plays this
        self.show_flow = tk.BooleanVar(value=True)  # flow marks along the elements
        self.mode_label = ""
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
        self.diagram = tk.StringVar(value="M")  # frame diagram on the Results canvas
        self.own_EA = tk.BooleanVar(value=False)
        self.theme_mode = tk.StringVar(value=theme.mode)
        self.update_check = tk.BooleanVar(value=config.get_setting("update_check", "off") == "on")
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
        if self.update_check.get():  # opt-in: only when the user turned it on
            self.after(3000, self.check_for_update)
        if self.splash:
            self.splash.start()

    def _show_after_splash(self, then: Callable[[], None]) -> None:
        self.splash = None
        self.deiconify()
        self.state("zoomed")  # open maximized; the taskbar stays visible
        self.lift()
        self.focus_force()
        then()

    def px(self, n: float) -> int:
        return round(n * self.dpi)

    # ------------------------------------------------------------------ layout
    def _more_menu(self, parent: tk.Misc) -> tk.Menu:
        """Everything that is not needed every minute lives behind one "More" button."""
        m = tk.Menu(parent, tearoff=False)
        m.add_command(label="New truss", accelerator="Ctrl+N", command=self.new)
        m.add_command(label="New from template…", command=lambda: TemplateDialog(self))
        m.add_command(label="New 3D model…", command=lambda: self.set_tab("3D"))
        self.recent_menu = tk.Menu(m, tearoff=False, postcommand=self._fill_recent)
        m.add_cascade(label="Open recent", menu=self.recent_menu)
        examples = tk.Menu(m, tearoff=False)
        for name, label in EXAMPLES:
            examples.add_command(label=label, command=lambda f=name: self.open_example(f))
        m.add_cascade(label="Examples", menu=examples)
        m.add_command(label="Save as…", command=self.save_as)
        m.add_command(label="Export PDF report…", command=self.export_pdf)
        m.add_command(label="Report options…", command=lambda: ReportOptions(self))
        m.add_command(label="Export Excel workbook…", command=self.export_xlsx)
        m.add_command(label="Change name…", command=self.change_name)
        m.add_separator()
        m.add_command(label="Mirror picked nodes", command=lambda: self.pattern("mirror"))
        m.add_command(label="Repeat picked nodes (one bay)", command=lambda: self.pattern("repeat"))
        m.add_command(
            label="Moving load and influence lines…", command=lambda: MovingLoadWindow(self)
        )
        m.add_command(label="Pre-camber for dead load", command=self.pre_camber)
        m.add_command(label="Quiz: element forces…", command=lambda: QuizWindow(self))
        m.add_command(label="Problem sheet tutor…", command=lambda: SheetTutor(self))
        m.add_command(label="Buckling modes…", command=lambda: BucklingWindow(self))
        m.add_command(label="Import DXF drawing…", command=self.import_dxf)
        m.add_command(label="Export DXF drawing…", command=self.export_dxf)
        m.add_separator()
        m.add_checkbutton(
            label="Dark mode",
            variable=self.theme_mode,
            onvalue="dark",
            offvalue="light",
            command=self.apply_theme,
        )
        m.add_checkbutton(
            label="Dimensions and rulers",
            variable=self.show_dims,
            command=lambda: self.canvas.redraw(),
        )
        m.add_checkbutton(
            label="Grid", variable=self.show_grid, command=lambda: self.canvas.redraw()
        )
        m.add_checkbutton(label="Snap to grid", variable=self.snap)
        m.add_separator()
        m.add_command(label="Keyboard shortcuts", command=lambda: show_shortcuts(self))
        m.add_command(label="Open log folder", command=config.open_log_folder)
        m.add_checkbutton(label="Check for updates (off by default)",
                          variable=self.update_check, command=self.set_update_check)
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
        ttk.Label(word, text="iology", style="TitleAccent.TLabel", padding=0).grid(row=0, column=1)
        self.file_label = ttk.Label(f, text="", style="Chrome.TLabel")
        self.file_label.grid(row=0, column=1, sticky="w")
        f.columnconfigure(2, weight=1)
        for k, (text, cmd) in enumerate(
            (("Open", self.open), ("Save", self.save), ("↶ Undo", self.undo), ("↷ Redo", self.redo))
        ):
            ttk.Button(f, text=text, style="Ghost.TButton", command=cmd).grid(
                row=0, column=3 + k, padx=1
            )
        more = ttk.Menubutton(f, text="⋯ More", style="Ghost.TButton")
        more.configure(menu=self._more_menu(more))
        more.grid(row=0, column=7, padx=1)
        ttk.Button(f, text="⤓ Export PDF", style="Ghost.TButton", command=self.export_pdf).grid(
            row=0, column=8, padx=(8, 1)
        )
        ttk.Button(
            f, text="▶ Run analysis", style="Primary.TButton", command=self.run_analysis
        ).grid(row=0, column=9, padx=(12, 4))

    def _build_tabs(self) -> None:
        f = self._bar(1, 38)
        self.tab_buttons: dict[str, ttk.Button] = {}
        for k, tab in enumerate(TABS):
            b = ttk.Button(f, text=tab, style="Rail.TButton", command=lambda t=tab: self.set_tab(t))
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
        for k, (label, var) in enumerate(
            (
                ("Deformed shape", self.show_deformed),
                ("Element force labels", self.show_labels),
                ("Colour by force", self.color_force),
            )
        ):
            ttk.Checkbutton(
                r,
                text=label,
                variable=var,
                style="Chrome.TCheckbutton",
                command=lambda: self.canvas.redraw(),
            ).grid(row=0, column=k, padx=6)
        ttk.Label(r, text="Diagram", style="Chrome.TLabel").grid(row=0, column=3, padx=(10, 4))
        diag = ttk.Combobox(
            r, textvariable=self.diagram, values=list(DIAGRAMS), width=4, state="readonly"
        )
        diag.grid(row=0, column=4)
        diag.bind("<<ComboboxSelected>>", lambda e: self.canvas.redraw())
        ttk.Label(r, text="Scale ×", style="Chrome.TLabel").grid(row=0, column=5, padx=(16, 4))
        self.scale_field = NumberField(r, "", on_commit=self._set_scale, positive=True, width=9)
        self.scale_field.label.grid_remove()
        self.scale_field.unit.grid_remove()
        self.scale_field.grid(row=0, column=6)
        ttk.Button(r, text="Auto", style="Ghost.TButton", command=self.auto_scale).grid(
            row=0, column=7, padx=4
        )
        ttk.Button(r, text="Fit", style="Ghost.TButton", command=lambda: self.canvas.fit()).grid(
            row=0, column=8
        )
        self.anim_button = ttk.Button(
            r, text="▶ Animate", style="Ghost.TButton", command=self.toggle_animation
        )
        self.anim_button.grid(row=0, column=9, padx=(12, 0))
        kind = ttk.Combobox(r, textvariable=self.anim_kind, state="readonly", width=11,
                            values=["Bounce", "Load ramp", "Moving load"])
        kind.grid(row=0, column=10, padx=(4, 0))
        kind.bind("<<ComboboxSelected>>", lambda e: self._restart_animation())
        ttk.Checkbutton(r, text="Force flow", variable=self.show_flow,
                        style="Chrome.TCheckbutton").grid(row=0, column=11, padx=6)
        r.columnconfigure(12, weight=1)
        ttk.Button(
            r,
            text="‹ Back to the model",
            style="Ghost.TButton",
            command=lambda: self.set_tab("Model"),
        ).grid(row=0, column=13)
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
        self.banner_text = ttk.Label(
            self.banner, text="", style="Banner.TLabel", wraplength=self.px(560), justify="left"
        )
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
        self.space_view: SpaceWindow | None = None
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
                self.bind_all(
                    "<Delete>",
                    guard(
                        lambda t=tool: (
                            self.delete_picked() if self.canvas.picked else self.set_tool(t)
                        )
                    ),
                )
            else:
                for k in (key.lower(), key):
                    self.bind_all(f"<Key-{k}>", guard(lambda t=tool: self.set_tool(t)))
        for seq, fn in (
            ("<Control-z>", self.undo),
            ("<Control-y>", self.redo),
            ("<Control-r>", self.run_analysis),
            ("<F5>", self.run_analysis),
            ("<Control-s>", self.save),
            ("<Control-o>", self.open),
            ("<Control-n>", self.new),
        ):
            self.bind_all(seq, lambda e, f=fn: (f(), "break")[1])
        for seq, fn in (
            ("<Control-c>", self.copy_nodes),
            ("<Control-v>", self.paste_nodes),
            ("<Control-a>", self.select_all),
        ):  # canvas only: fields keep theirs
            self.bind_all(seq, guard(fn))
        self.bind_all("<Escape>", lambda e: self.canvas.cancel(), add="+")

    # ------------------------------------------------------------------ navigation
    def toggle_animation(self) -> None:
        if not self.result:
            self.toast("Run the analysis first.")
            return
        if (
            not self.canvas.anim_job
            and not self.mode_u
            and not any(du or dv for du, dv in self.result.u.values())
        ):
            self.toast(
                "Nothing moves: there are no loads. Add loads in the Loads step, "
                "then run the analysis."
            )
            return
        if not self.canvas.anim_job and not self.show_deformed.get():
            self.show_deformed.set(True)
        on = self.canvas.toggle_animation()
        self.anim_button.configure(text="■ Stop" if on else "▶ Animate")

    def _restart_animation(self) -> None:
        """A new choice of animation plays at once if one was playing."""
        if self.canvas.anim_job:
            self.canvas.stop_animation()
            self.toggle_animation()

    def stop_animation(self) -> None:
        if self.canvas.anim_job:
            self.canvas.stop_animation()
            self.anim_button.configure(text="▶ Animate")

    def set_tab(self, tab: str) -> None:
        if tab != "Results":
            self.stop_animation()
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
        if tab == "3D":  # the 3D editor uses the whole width: no model tree beside it
            self.tree.grid_remove()
        else:
            self.tree.grid()
        if tab in WIDE_PANELS or tab == "3D":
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
        if self.tab == "3D":  # one editor, kept between visits so the model is not lost
            if self.space_view is None:
                self.space_view = SpaceWindow(self.wide)
            if self.panel is not None and self.panel is not self.space_view:
                self.panel.destroy()
            self.panel = self.space_view
            self.space_view.grid(row=0, column=0, sticky="nsew")
            return
        if self.panel is not None and self.panel is self.space_view:
            self.space_view.grid_remove()
        elif self.panel is not None:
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
        kind, ident = (
            ("node", issue.node_id)
            if issue.node_id is not None
            else ("member", issue.member_id)
            if issue.member_id is not None
            else (None, None)
        )
        exists = (
            kind is not None
            and ident is not None
            and (
                self.truss.has_node(ident)
                if kind == "node"
                else any(m.id == ident for m in self.truss.members)
            )
        )
        step = issue.step
        if (
            step == "Loads"
            and kind == "node"
            and ident is not None
            and exists
            and not (self.truss.node(ident).Fx or self.truss.node(ident).Fy)
        ):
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
    # ------------------------------------------------------------------ several nodes
    # ------------------------------------------------------------------ analysis
    def run_analysis(self) -> None:
        self.canvas.focus_set()
        self.update()  # let a field being edited commit on focus-out first
        self.mode_u = None
        try:
            res = solve(self.truss)
        except InputError:
            self.result, self.mechanism, self.input_error = None, None, True
            self.refresh()
            errors = [i for i in self.issues if i.severity == Severity.ERROR]
            messagebox.showerror(
                "Input errors",
                "Fix these before running the analysis:\n\n"
                + "\n".join(f"• {i.message}" for i in errors),
                parent=self,
            )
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

    def show_mode(self, mode: Mode, number: int) -> None:
        """Draw a buckling mode on the canvas, swinging. The tables keep the analysed loads."""
        if self.result is None:
            self.run_analysis()
        if self.result is None:
            return
        self.mode_u = mode.u
        self.mode_label = f"Buckling mode {number}: λ = {num(mode.load_factor)}"
        self.deform_scale = deformation_scale(self.truss, mode.u)
        self.show_deformed.set(True)
        self.set_tab("Results")
        self.canvas.stop_animation()
        self.canvas.toggle_animation()
        self.anim_button.configure(text="■ Stop")

    def auto_scale(self) -> None:
        if self.result:
            self.deform_scale = deformation_scale(self.truss, self.result.u)
            self.refresh()

    def _set_scale(self, v: float) -> None:
        self.deform_scale = v
        self.canvas.redraw()

    # ------------------------------------------------------------------ refresh
    def refresh(self) -> None:
        if not self.result:
            self.stop_animation()
        self.issues = validate(self.truss)
        sel = self.selection
        if sel and not (
            (sel[0] == "node" and self.truss.has_node(sel[1]))
            or (sel[0] == "member" and any(m.id == sel[1] for m in self.truss.members))
        ):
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
        counts = {
            "Nodes": len(t.nodes),
            "Elements": len(t.members),
            "Supports": sum(n.support.value != "free" for n in t.nodes),
            "Loads": sum(bool(n.Fx or n.Fy) for n in t.nodes),
        }
        bad = {i.step for i in self.issues if i.severity == Severity.ERROR and t.nodes}
        for step, b in self.step_buttons.items():
            text = step + (f" ({counts[step]})" if step in counts else "")
            b.set(text=text + (" ●" if step in bad else ""), on=step == self.step)
        if self.mechanism:
            dofs = ", ".join(self.mechanism.unstable_dofs)
            self.banner_text.configure(
                text="The truss can move without stretching any element. "
                f"Free: {dofs}. Add a support or an element to stop this motion."
            )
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
            ttk.Label(
                row,
                text=("✕  " if kind == "Error" else "!  ") + issue.message,
                style=f"{kind}.Issue.TLabel",
            ).grid(row=0, column=0, sticky="w")
            ttk.Button(
                row,
                text="Go to",
                style=f"{kind}.Link.TButton",
                command=lambda i=issue: self.go_to(i),
            ).grid(row=0, column=1)
        if len(issues) > MAX_ISSUES:
            ttk.Label(
                strip, text=f"+ {len(issues) - MAX_ISSUES} more", style="Secondary.TLabel"
            ).grid(row=MAX_ISSUES, column=0, sticky="w")

    def status_refresh(self) -> None:
        t = self.truss
        name = self.state_name()
        self.chip.configure(text=name, style=f"{name}.Chip.TLabel")
        self.status_text.configure(
            text=f"{len(t.nodes)} nodes · {len(t.members)} elements · units {t.units.key}"
        )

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
            for text, color, wash in (
                ("Tension", P["tension"], P["tension_wash"]),
                ("Compression", P["compression"], P["danger_wash"]),
            ):
                tid = c.create_text(x + 6, y, text=text, anchor="w", fill=color, font=f)
                bb = c.bbox(tid)
                r = c.create_rectangle(
                    bb[0] - 6, bb[1] - 1, bb[2] + 6, bb[3] + 1, fill=wash, outline=color
                )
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
        self.toast_label.place(in_=self.canvas, relx=0.5, rely=1.0, y=-self.px(52), anchor="s")
        if self._toast_job:
            self.after_cancel(self._toast_job)
        self._toast_job = self.after(4000, self.toast_label.place_forget)

    def set_update_check(self) -> None:
        on = self.update_check.get()
        config.set_setting("update_check", "on" if on else "off")
        if on:
            self.check_for_update()

    def check_for_update(self) -> None:
        """Opt-in: reads the release's version file in a thread, then offers the download
        page once if a newer version exists. Nothing is downloaded or installed."""
        found: list[str | None] = []
        worker = threading.Thread(target=lambda: found.append(updates.fetch_latest()),
                                  daemon=True)
        worker.start()

        def done() -> None:
            if worker.is_alive():
                self.after(200, done)
                return
            newer = updates.newer_version(found[0] if found else None, __version__)
            if newer and messagebox.askyesno(
                    "Update available",
                    f"Trussiology {newer} is available (you have {__version__}).\n\n"
                    "Open the download page?", parent=self):
                webbrowser.open(updates.RELEASES_PAGE)

        self.after(200, done)

    def apply_theme(self) -> None:
        theme.apply(self, self.theme_mode.get())
        config.set_setting("theme", self.theme_mode.get())
        self._build_panel()
        self.refresh()

    # ------------------------------------------------------------------ files
    # ------------------------------------------------------------------ recovery, recent
    def report_callback_exception(
        self, exc: type[BaseException], val: BaseException, tb: TracebackType | None
    ) -> None:
        log.error("Unhandled error", exc_info=(exc, val, tb))
        messagebox.showerror(
            "Trussiology", "Something went wrong. Details were written to the log.", parent=self
        )


def main(argv: list[str] | None = None) -> None:
    try:  # sharp text at 125% / 150% Windows scaling
        import ctypes

        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
    except (AttributeError, OSError):
        pass

    def ready() -> None:  # after the start-up screen
        if argv:
            app.open_path(Path(argv[0]))
        else:
            app.after(300, app.offer_recovery)
        app.after(400, lambda: app.canvas.greet(config.get_setting("user_name", USER_NAME)))

    app = MainWindow(splash=ready)
    app.mainloop()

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
import tkinter as tk
from collections.abc import Callable
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from typing import TYPE_CHECKING, Any

from matplotlib.backend_bases import MouseEvent
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from ..core import space, space_results, space_templates
from ..core import space_design as design
from ..core.formatting import num
from ..core.results import InputError, SolveError
from ..core.space import axes, buckling_factors
from ..core.space_draw import (
    WorkPlane,
    add_member,
    add_node,
    copy_to_level,
    delete,
    keep_comments,
    move,
    plane_point,
    project,
    set_design,
    set_field,
    set_second_order,
)
from ..persistence import project_file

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
DIAGRAMS = ("no diagram", "Mz (bending in x-y)", "My (bending in x-z)")
MEMBER_COLUMNS = ("id", "i", "j", "E", "A", "frame", "G", "J", "Iy", "Iz", "roll", "relI", "relJ")
TENSION, COMPRESSION, NEUTRAL = "#c0392b", "#2e86c1", "#7f8c8d"
SUPPORTS = ("pin", "fixed", "free")  # the presets of core.space (fix=...)
MODES = ("Turn", "Node", "Member", "Select", "Support")
ALL_CASES = "all cases"
PLANES = {"XY": 2, "XZ": 1, "YZ": 0}  # plane name → normal axis
PICK_NODE_PX, PICK_MEMBER_PX, CLICK_PX = 10.0, 6.0, 4.0


def _seg_dist(p: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    t = (
        0.0
        if dx == dy == 0
        else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)))
    )
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


class SpaceWindow(ttk.Frame):
    """The 3D editor. It lives in the main window's 3D tab (MainWindow.set_tab("3D"))."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.path: Path | None = None
        self.model: space.Space = space.Space()
        self.result: space.SpaceResult | None = None
        self.center = [0.0, 0.0, 0.0]
        self.half = 1.0
        self._drag: tuple[float, float] | None = None  # right-drag pan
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
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="Solve", command=self.solve).pack(side="left")
        ttk.Button(bar, text="Open…", command=self.open_file).pack(side="left", padx=4)
        ttk.Button(bar, text="Save as…", command=self.save_file).pack(side="left")
        ttk.Button(bar, text="Reset view", command=self.reset_view).pack(side="left", padx=4)
        ttk.Label(
            bar, style="Secondary.TLabel", text=("Left-drag: turn · wheel: zoom · right-drag: pan")
        ).pack(side="right")
        draw_bar = ttk.Frame(self, padding=(8, 0, 8, 6))
        draw_bar.pack(fill="x")
        for m in MODES:
            ttk.Radiobutton(
                draw_bar, text=m, value=m, variable=self.mode, command=self._mode_changed
            ).pack(side="left", padx=(0, 4))
        ttk.Label(draw_bar, text="  Support").pack(side="left")
        ttk.Combobox(
            draw_bar,
            width=7,
            state="readonly",
            values=list(SUPPORTS),
            textvariable=self.support_kind,
        ).pack(side="left", padx=2)
        ttk.Label(draw_bar, text="  Plane").pack(side="left")
        plane = ttk.Combobox(
            draw_bar, width=4, state="readonly", values=list(PLANES), textvariable=self.plane_name
        )
        plane.pack(side="left", padx=2)
        plane.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        for label, var, width in (("at", self.plane_at, 7), ("grid", self.grid_var, 6)):
            ttk.Label(draw_bar, text=f" {label}").pack(side="left")
            entry = ttk.Entry(draw_bar, width=width, textvariable=var)
            entry.pack(side="left")
            entry.bind("<Return>", lambda _e: self.draw())
            entry.bind("<FocusOut>", lambda _e: self.draw())
        ttk.Button(draw_bar, text="Undo", command=self.undo).pack(side="left", padx=(10, 2))
        ttk.Button(draw_bar, text="Redo", command=self.redo).pack(side="left")
        ttk.Button(draw_bar, text="Delete", command=self.delete_selected).pack(side="left", padx=2)
        ttk.Label(draw_bar, text=" copy by").pack(side="left")
        ttk.Entry(draw_bar, width=7, textvariable=self.copy_by).pack(side="left")
        ttk.Button(draw_bar, text="Copy selected to level", command=self.copy_level).pack(
            side="left", padx=2
        )

        result_bar = ttk.Frame(self, padding=(8, 0, 8, 6))
        result_bar.pack(fill="x")
        ttk.Label(result_bar, text="Solve for").pack(side="left")
        self.combo_box = ttk.Combobox(
            result_bar, width=12, state="readonly", textvariable=self.combo
        )
        self.combo_box.pack(side="left", padx=2)
        self.combo_box.bind("<<ComboboxSelected>>", lambda _e: self._run())
        diagram = ttk.Combobox(
            result_bar,
            width=20,
            state="readonly",
            values=list(DIAGRAMS),
            textvariable=self.diagram,
        )
        diagram.pack(side="left", padx=2)
        diagram.bind("<<ComboboxSelected>>", lambda _e: self.draw())
        ttk.Label(result_bar, text="  Allowable").pack(side="left")
        ttk.Entry(result_bar, width=9, textvariable=self.allow).pack(side="left", padx=2)
        code_box = ttk.Combobox(
            result_bar,
            width=14,
            state="readonly",
            values=["allowable", "EN 1993-1-1"],
            textvariable=self.design_code,
        )
        code_box.pack(side="left", padx=2)
        ttk.Button(result_bar, text="Auto-size bars", command=self.auto_size).pack(
            side="left", padx=4
        )
        ttk.Checkbutton(
            result_bar, text="P-Δ", variable=self.pdelta, command=self.toggle_pdelta
        ).pack(side="left", padx=4)
        ttk.Button(result_bar, text="Tower…", command=self.tower).pack(side="left", padx=4)
        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        left = ttk.Frame(panes)
        self.results = tk.Text(left, height=12, font=("Consolas", 9), wrap="word")
        self.results.pack(side="bottom", fill="x")
        tabs = self.tabs = ttk.Notebook(left)
        tabs.pack(fill="both", expand=True)
        text_tab = ttk.Frame(tabs)
        self.editor = tk.Text(text_tab, width=46, font=("Consolas", 10), undo=True, wrap="none")
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", EXAMPLE)
        tabs.add(text_tab, text="Input text")
        self.node_table = self._table(tabs, "Nodes", NODE_COLUMNS, "node")
        self.member_table = self._table(tabs, "Members", MEMBER_COLUMNS, "member")
        self.force_table = self._table(tabs, "Member forces", FORCE_COLUMNS, "", wide=104)
        panes.add(left, weight=1)
        right = ttk.Frame(panes)
        self.figure = Figure(figsize=(6, 5), dpi=100)
        self.ax: Any = self.figure.add_subplot(projection="3d")
        self.canvas = FigureCanvasTkAgg(self.figure, master=right)
        widget = self.canvas.get_tk_widget()
        widget.pack(fill="both", expand=True)
        for name, handler in (
            ("scroll_event", self._scroll),
            ("button_press_event", self._press),
            ("button_release_event", self._release),
            ("motion_notify_event", self._motion),
        ):
            self.canvas.mpl_connect(name, handler)
        for key, action in (
            ("<Delete>", self.delete_selected),
            ("<Control-z>", self.undo),
            ("<Control-y>", self.redo),
            ("<Escape>", self._clear_selection),
        ):
            widget.bind(key, lambda _e, f=action: f())
        panes.add(right, weight=2)
        self.status = ttk.Label(self, style="Secondary.TLabel", padding=(8, 0, 8, 6))
        self.status.pack(fill="x")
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
        self._run()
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
        sx, sy = project(M, p)
        x, y = self.ax.transData.transform((sx, sy))
        return float(x), float(y)

    def _on_plane(self, x: float, y: float) -> tuple[float, float, float] | None:
        """The snapped point on the work plane under screen position (x, y)."""
        plane = self._plane()
        if plane is None:
            return None
        sx, sy = self.ax.transData.inverted().transform((x, y))
        p = plane_point(self.ax.get_proj(), float(sx), float(sy), plane)
        if p is None:
            return None
        a, b = plane.axes
        return plane.point(*plane.snap(p[a], p[b]))

    def _node_at(self, x: float, y: float) -> int | None:
        M = self.ax.get_proj()
        best = (PICK_NODE_PX, None)
        for n in self.model.nodes:
            px, py = self._to_px((n.x, n.y, n.z), M)
            best = min(best, (math.hypot(px - x, py - y), n.id), key=lambda t: t[0])
        return best[1]

    def _member_at(self, x: float, y: float) -> int | None:
        M = self.ax.get_proj()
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

    def _press(self, event: MouseEvent) -> None:
        if event.button == 3 and event.x is not None and event.y is not None:
            self._drag = (float(event.x), float(event.y))
            return
        if event.button != 1 or event.inaxes is not self.ax or event.x is None:
            return
        mode = self.mode.get()
        if mode == "Turn":
            return
        self.canvas.get_tk_widget().focus_set()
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

    def _release(self, event: MouseEvent) -> None:
        self._drag = None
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
        if press is None or event.x is None or event.y is None:
            return
        if math.hypot(event.x - press[0], event.y - press[1]) > CLICK_PX:
            return
        if self.mode.get() == "Select":
            self._pick(float(event.x), float(event.y), add=bool(event.key == "control"))
        elif self.mode.get() == "Node":
            self._click_node(float(event.x), float(event.y))
        elif self.mode.get() == "Member":
            self._click_member(float(event.x), float(event.y))
        elif self.mode.get() == "Support":
            self._click_support(float(event.x), float(event.y))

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

    def _mode_changed(self) -> None:
        self.pending = None
        self.ax.mouse_init(rotate_btn=1 if self.mode.get() == "Turn" else [], pan_btn=2, zoom_btn=3)
        self._status(f"{self.mode.get()} mode.")
        self.draw()

    # ---- view ----
    def _fit(self) -> None:
        """Centre and size the view on the model."""
        pts = [(n.x, n.y, n.z) for n in self.model.nodes] or [(0.0, 0.0, 0.0)]
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        self.center = [(lo[k] + hi[k]) / 2 for k in range(3)]
        self.half = max(max(hi[k] - lo[k] for k in range(3)) / 2, 1.0) * 1.1

    def _fit_if_outside(self) -> None:
        """After a drawing edit: re-centre only when a node has left the view."""
        outside = any(
            abs(getattr(n, ax) - self.center[k]) > self.half
            for n in self.model.nodes
            for k, ax in enumerate(("x", "y", "z"))
        )
        if outside:
            self._fit()

    def reset_view(self) -> None:
        self._fit()
        self.ax.view_init(elev=25, azim=-60)
        self.draw()

    def _draw_grid(self, plane: WorkPlane) -> None:
        a, b = plane.axes
        lo = [self.center[k] - self.half for k in range(3)]
        hi = [self.center[k] + self.half for k in range(3)]
        step = plane.grid
        while 2 * self.half / step > 40:  # too many lines: coarser grid lines
            step *= 2
        for ua, ub in ((a, b), (b, a)):  # lines of constant ua, running along ub
            t = math.ceil(lo[ua] / step) * step
            while t <= hi[ua]:
                p0 = [0.0, 0.0, 0.0]
                p1 = [0.0, 0.0, 0.0]
                p0[plane.normal] = p1[plane.normal] = plane.offset
                p0[ua] = p1[ua] = t
                p0[ub], p1[ub] = lo[ub], hi[ub]
                self.ax.plot(*zip(p0, p1, strict=True), color="#b0b0b0", linewidth=0.5)
                t += step

    def draw(self) -> None:
        ax = self.ax
        ax.cla()
        m, r = self.model, self.result
        pos = {n.id: (n.x, n.y, n.z) for n in m.nodes}
        plane = self._plane()
        if plane is not None:
            self._draw_grid(plane)
        scale = 0.0
        if r is not None:
            peak = max((abs(v) for d in r.u.values() for v in d[:3]), default=0.0)
            scale = 0.1 * self.half / peak if peak > 0 else 0.0
        for mem in m.members:
            if mem.i not in pos or mem.j not in pos:
                continue
            a, b = pos[mem.i], pos[mem.j]
            color = NEUTRAL
            if r is not None:
                n_force = r.N[mem.id]
                color = TENSION if n_force > 1e-9 else COMPRESSION if n_force < -1e-9 else NEUTRAL
            ax.plot(
                [a[0], b[0]],
                [a[1], b[1]],
                [a[2], b[2]],
                color=color,
                linewidth=3 if mem.frame else 1.6,
            )
            if mem.id in self.sel_members:
                ax.plot(
                    [a[0], b[0]],
                    [a[1], b[1]],
                    [a[2], b[2]],
                    color="#f39c12",
                    linewidth=5,
                    alpha=0.5,
                )
            if r is not None and scale:
                da = [pos[mem.i][k] + scale * r.u[mem.i][k] for k in range(3)]
                db = [pos[mem.j][k] + scale * r.u[mem.j][k] for k in range(3)]
                ax.plot(
                    [da[0], db[0]],
                    [da[1], db[1]],
                    [da[2], db[2]],
                    color=color,
                    linestyle="--",
                    linewidth=0.9,
                )
        if pos:
            xs, ys, zs = zip(*pos.values(), strict=True)
            ax.scatter(xs, ys, zs, s=14, color="black")
            fixed = [n for n in m.nodes if any(n.fix)]
            if fixed:
                ax.scatter(
                    [n.x for n in fixed],
                    [n.y for n in fixed],
                    [n.z for n in fixed],
                    s=60,
                    marker="s",
                    facecolors="none",
                    edgecolors="black",
                )
            sel = [pos[i] for i in self.sel_nodes if i in pos]
            if sel:
                ax.scatter(*zip(*sel, strict=True), s=40, color="#f39c12")
        if self.pending in pos:
            ax.scatter(*pos[self.pending], s=90, color="#f39c12", marker="o", facecolors="none")
        if r is not None and self.diagram.get() != DIAGRAMS[0]:
            self._draw_diagram(pos)
        for k, setter in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
            setter(self.center[k] - self.half, self.center[k] + self.half)
        ax.set_xlabel(f"x ({m.units.length})")
        ax.set_ylabel(f"y ({m.units.length})")
        ax.set_zlabel(f"z ({m.units.length})")
        self.canvas.draw_idle()

    def _draw_diagram(self, pos: dict[int, tuple[float, float, float]]) -> None:
        """A bending-moment diagram drawn off each frame member, on the side of its local
        y (Mz) or local z (My), scaled so the largest value is 15 % of the view."""
        which = "Mz" if self.diagram.get() == DIAGRAMS[1] else "My"
        profiles = {}
        for mem in self.model.members:
            if mem.frame and mem.i in pos and mem.j in pos and self.result is not None:
                profiles[mem.id] = space_results.member_profile(
                    self.model, self.result, mem.id, self.choice, 21
                )[which]
        peak = max((abs(v) for vals in profiles.values() for v in vals), default=0.0)
        if peak == 0.0:
            return
        scale = 0.15 * self.half / peak
        for mem in self.model.members:
            if mem.id not in profiles:
                continue
            a, b = pos[mem.i], pos[mem.j]
            side = axes(self.model.node(mem.i), self.model.node(mem.j), mem.roll)
            d = side[1] if which == "Mz" else side[2]
            values = profiles[mem.id]
            n = len(values)
            pts = [
                [a[k] + (b[k] - a[k]) * t / (n - 1) + d[k] * scale * values[t] for k in range(3)]
                for t in range(n)
            ]
            self.ax.plot(*zip(*pts, strict=True), color="#8e44ad", linewidth=1.2)

    def _scroll(self, event: MouseEvent) -> None:
        self.half *= 0.9 if event.button == "up" else 1 / 0.9
        self.draw()

    def _motion(self, event: MouseEvent) -> None:
        if self._move is not None and event.x is not None and event.y is not None:
            # dragging the selected nodes: the delta from the press, snapped to the grid
            now = self._on_plane(event.x, event.y)
            if now is not None and self._move_start is not None:
                start = self._move_start
                delta = (now[0] - start[0], now[1] - start[1], now[2] - start[2])
                base, text, nodes, _ = self._move
                self._move = (base, text, nodes, delta)
                self.model = move(base, nodes, delta)
                self.draw()
            return
        if self._drag is None or event.x is None or event.y is None:
            return
        # pan: move the centre along world x and y (the default view's screen plane)
        px, py = event.x - self._drag[0], event.y - self._drag[1]
        self._drag = (float(event.x), float(event.y))
        step = 2 * self.half / max(self.canvas.get_tk_widget().winfo_width(), 1)
        self.center[0] -= px * step
        self.center[1] -= py * step
        self.draw()

    # ---- files ----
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

"""3D model window: a text input, the solve results, and a 3D view (matplotlib's 3D axes).

Left-drag turns the model (matplotlib), the wheel zooms, right-drag pans. Opened from
File > New 3D model. It keeps its own model and file; the 2D project is not touched.
"""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from typing import TYPE_CHECKING, Any

from matplotlib.backend_bases import MouseEvent
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib.figure import Figure

from ..core import space
from ..core.formatting import num
from ..core.results import InputError, SolveError
from ..persistence import project_file

if TYPE_CHECKING:
    from .app import MainWindow

EXAMPLE = """# Space truss (tripod): apex loaded down, three pinned legs. Units: N, cm.
node 1 0 0 300 load=0,0,-1000,0,0,0
node 2 200 0 0 fix=pin
node 3 -100 173.2 0 fix=pin
node 4 -100 -173.2 0 fix=pin
member 1 1 2 2e7 1.5
member 2 1 3 2e7 1.5
member 3 1 4 2e7 1.5
"""
TENSION, COMPRESSION, NEUTRAL = "#c0392b", "#2e86c1", "#7f8c8d"


class SpaceWindow(tk.Toplevel):
    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.title("3D model")
        self.geometry("1150x720")
        self.transient(app)
        self.path: Path | None = None
        self.model: space.Space = space.Space()
        self.result: space.SpaceResult | None = None
        self.center = [0.0, 0.0, 0.0]
        self.half = 1.0
        self._drag: tuple[float, float] | None = None
        bar = ttk.Frame(self, padding=(8, 6))
        bar.pack(fill="x")
        ttk.Button(bar, text="Solve", command=self.solve).pack(side="left")
        ttk.Button(bar, text="Open…", command=self.open_file).pack(side="left", padx=4)
        ttk.Button(bar, text="Save as…", command=self.save_file).pack(side="left")
        ttk.Button(bar, text="Reset view", command=self.reset_view).pack(side="left", padx=4)
        ttk.Label(bar, style="Secondary.TLabel", text=(
            "Left-drag: turn · wheel: zoom · right-drag: pan")).pack(side="right")
        panes = ttk.PanedWindow(self, orient="horizontal")
        panes.pack(fill="both", expand=True, padx=8, pady=(0, 8))
        left = ttk.Frame(panes)
        self.editor = tk.Text(left, width=46, font=("Consolas", 10), undo=True, wrap="none")
        self.editor.pack(fill="both", expand=True)
        self.editor.insert("1.0", EXAMPLE)
        self.results = tk.Text(left, height=12, font=("Consolas", 9), wrap="word")
        self.results.pack(fill="x")
        panes.add(left, weight=1)
        right = ttk.Frame(panes)
        self.figure = Figure(figsize=(6, 5), dpi=100)
        self.ax: Any = self.figure.add_subplot(projection="3d")
        self.canvas = FigureCanvasTkAgg(self.figure, master=right)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        for name, handler in (("scroll_event", self._scroll), ("button_press_event", self._press),
                              ("button_release_event", self._release),
                              ("motion_notify_event", self._motion)):
            self.canvas.mpl_connect(name, handler)
        panes.add(right, weight=2)
        self.solve()

    # ---- model and solve ----
    def solve(self) -> None:
        self.results.delete("1.0", "end")
        try:
            self.model = space.parse(self.editor.get("1.0", "end"))
        except InputError as exc:
            self._show_text("Input error:\n" + "\n".join(exc.messages))
            self.result = None
            self.draw()
            return
        try:
            self.result = space.solve(self.model)
            self._show_text(self._summary())
        except InputError as exc:
            self.result = None
            self._show_text("Input error:\n" + "\n".join(exc.messages))
        except SolveError as exc:
            self.result = None
            self._show_text(str(exc))
        self.reset_view()

    def _summary(self) -> str:
        assert self.result is not None
        r, m = self.result, self.model
        lines = [f"Reactions ({m.units.force}, {m.units.length}); "
                 "rows are node: Fx Fy Fz Mx My Mz"]
        for n in m.nodes:
            vals = r.reactions[n.id]
            if any(vals):
                lines.append(f"  node {n.id}: " + "  ".join(num(v) for v in vals))
        lines.append(f"Member forces ({m.units.force}), tension positive:")
        for mem in m.members:
            lines.append(f"  member {mem.id}: N = {num(r.N[mem.id])}, "
                         f"σ = {num(r.stress[mem.id])} {m.units.stress}")
        biggest = max((abs(v) for vals in r.u.values() for v in vals[:3]), default=0.0)
        lines.append(f"Largest translation: {num(biggest)} {m.units.length}")
        return "\n".join(lines)

    def _show_text(self, text: str) -> None:
        self.results.delete("1.0", "end")
        self.results.insert("1.0", text)
        self.draw()

    # ---- view ----
    def reset_view(self) -> None:
        pts = [(n.x, n.y, n.z) for n in self.model.nodes] or [(0.0, 0.0, 0.0)]
        lo = [min(p[k] for p in pts) for k in range(3)]
        hi = [max(p[k] for p in pts) for k in range(3)]
        self.center = [(lo[k] + hi[k]) / 2 for k in range(3)]
        self.half = max(max(hi[k] - lo[k] for k in range(3)) / 2, 1.0) * 1.1
        self.ax.view_init(elev=25, azim=-60)
        self.draw()

    def draw(self) -> None:
        ax = self.ax
        ax.cla()
        m, r = self.model, self.result
        pos = {n.id: (n.x, n.y, n.z) for n in m.nodes}
        scale = 0.0
        if r is not None:
            peak = max((abs(v) for d in r.u.values() for v in d[:3]), default=0.0)
            size = self.half
            scale = 0.1 * size / peak if peak > 0 else 0.0
        for mem in m.members:
            if mem.i not in pos or mem.j not in pos:
                continue
            a, b = pos[mem.i], pos[mem.j]
            color = NEUTRAL
            if r is not None:
                n_force = r.N[mem.id]
                color = TENSION if n_force > 1e-9 else COMPRESSION if n_force < -1e-9 else NEUTRAL
            ax.plot([a[0], b[0]], [a[1], b[1]], [a[2], b[2]], color=color,
                    linewidth=3 if mem.frame else 1.6)
            if r is not None and scale:
                da = [pos[mem.i][k] + scale * r.u[mem.i][k] for k in range(3)]
                db = [pos[mem.j][k] + scale * r.u[mem.j][k] for k in range(3)]
                ax.plot([da[0], db[0]], [da[1], db[1]], [da[2], db[2]], color=color,
                        linestyle="--", linewidth=0.9)
        if pos:
            xs, ys, zs = zip(*pos.values(), strict=True)
            ax.scatter(xs, ys, zs, s=14, color="black")
            fixed = [n for n in m.nodes if any(n.fix)]
            if fixed:
                ax.scatter([n.x for n in fixed], [n.y for n in fixed], [n.z for n in fixed],
                           s=60, marker="s", facecolors="none", edgecolors="black")
        for k, setter in enumerate((ax.set_xlim, ax.set_ylim, ax.set_zlim)):
            setter(self.center[k] - self.half, self.center[k] + self.half)
        ax.set_xlabel(f"x ({m.units.length})")
        ax.set_ylabel(f"y ({m.units.length})")
        ax.set_zlabel(f"z ({m.units.length})")
        self.canvas.draw_idle()

    def _scroll(self, event: MouseEvent) -> None:
        self.half *= 0.9 if event.button == "up" else 1 / 0.9
        self.draw()

    def _press(self, event: MouseEvent) -> None:
        if event.button == 3 and event.x is not None and event.y is not None:
            self._drag = (float(event.x), float(event.y))

    def _release(self, _event: MouseEvent) -> None:
        self._drag = None

    def _motion(self, event: MouseEvent) -> None:
        # pan: move the centre along world x and y (the default view's screen plane)
        if self._drag is None or event.x is None or event.y is None:
            return
        px, py = event.x - self._drag[0], event.y - self._drag[1]
        self._drag = (float(event.x), float(event.y))
        step = 2 * self.half / max(self.canvas.get_tk_widget().winfo_width(), 1)
        self.center[0] -= px * step
        self.center[1] -= py * step
        self.draw()

    # ---- files ----
    def open_file(self) -> None:
        path = filedialog.askopenfilename(parent=self, title="Open 3D model", filetypes=[
            ("3D model", "*.truss3d.json *.json"), ("All files", "*.*")])
        if not path:
            return
        try:
            model = project_file.load_space(path)
        except project_file.ProjectFileError as exc:
            messagebox.showerror("Open 3D model", str(exc), parent=self)
            return
        self.path = Path(path)
        self.editor.delete("1.0", "end")
        self.editor.insert("1.0", space.to_text(model))
        self.solve()

    def save_file(self) -> None:
        path = filedialog.asksaveasfilename(parent=self, title="Save 3D model",
                                            defaultextension=".json",
                                            filetypes=[("3D model", "*.json")])
        if not path:
            return
        try:
            model = space.parse(self.editor.get("1.0", "end"))
            project_file.save_space(model, path)
        except (InputError, OSError) as exc:
            messagebox.showerror("Save 3D model", str(exc), parent=self)
            return
        self.path = Path(path)

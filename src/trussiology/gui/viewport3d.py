"""The 3D viewport: an orbit camera drawn on a Tk canvas, with no matplotlib.

The camera looks along v (from the centre towards the viewer); r is screen right and u is
screen up, all unit world vectors. Orthographic by default; perspective is optional.
`get_proj` gives the 4 × 4 matrix that core.space_draw uses to map a world point to the
screen and back, so picking and the work plane work the same in both modes.
Colours are read from the live theme palette (theme.P), so the view follows dark or light.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from typing import Any

import numpy as np
import numpy.typing as npt

from ..core.space_draw import project
from . import theme

Vec = npt.NDArray[np.float64]
# named views: (elevation, azimuth) in degrees; Iso is the default orbit
VIEWS: dict[str, tuple[float, float]] = {
    "Top": (90.0, -90.0),
    "Front": (0.0, -90.0),
    "Right": (0.0, 0.0),
    "Iso": (25.0, -60.0),
}
CUBE_FACES: dict[str, tuple[float, float, float]] = {
    "Top": (0, 0, 1),
    "Front": (0, -1, 0),
    "Right": (1, 0, 0),
    "Back": (0, 1, 0),
    "Left": (-1, 0, 0),
    "Bottom": (0, 0, -1),
}
AXIS_COLOURS = {"X": "#E24B4A", "Y": "#1D9E75", "Z": "#378ADD"}
ZOOM_STEP = 1.1  # one wheel notch
ORBIT_DEG_PER_PX = 0.4
PERSPECTIVE_DISTANCE = 6.0  # camera distance in radii of the model, for perspective


class Viewport(tk.Canvas):
    def __init__(self, parent: tk.Misc, on_draw: Callable[[], None]) -> None:
        super().__init__(parent, highlightthickness=0, borderwidth=0)
        self.on_draw = on_draw  # the owner redraws the scene, then calls draw_overlay
        self.elev, self.azim = VIEWS["Iso"]
        self.center: Vec = np.zeros(3)
        self.scale = 1.0  # screen pixels per world unit (at the centre)
        self.distance = 1.0  # perspective: camera distance in world units
        self.perspective = False
        self.on_hover: Callable[[int, int], None] = lambda x, y: None
        self.on_left: tuple[Callable[..., None], Callable[..., None], Callable[..., None]] = (
            lambda e: None,
            lambda e: None,
            lambda e: None,
        )
        self._last: tuple[int, int] | None = None
        self._orbit = False  # the drag in progress orbits (Shift + middle) rather than pans
        self._cube: dict[str, tuple[int, int]] = {}
        self._fit_points: list[tuple[float, float, float]] | None = None  # fit once sized
        self._pressed: tuple[int, int, int] | None = None  # button, x, y of a pan/menu press
        self.on_menu: Callable[[tk.Event], None] = lambda e: None  # right click, no drag
        self.bind("<ButtonPress-1>", self._left_press)
        self.bind("<B1-Motion>", lambda e: self.on_left[2](e))
        self.bind("<ButtonRelease-1>", lambda e: self.on_left[1](e))
        self.bind("<ButtonPress-2>", self._pan_press)
        self.bind("<B2-Motion>", self._pan_drag)
        self.bind("<ButtonRelease-2>", self._pan_release)
        self.bind("<ButtonPress-3>", self._pan_press)
        self.bind("<B3-Motion>", self._pan_drag)
        self.bind("<ButtonRelease-3>", self._pan_release)
        self.bind("<MouseWheel>", self._wheel)
        self.bind("<Motion>", lambda e: self.on_hover(e.x, e.y))
        self.bind("<Configure>", self._configured)

    # ---- camera ----
    def basis(self) -> tuple[Vec, Vec, Vec]:
        """(r, u, v): screen right, screen up and the direction towards the viewer."""
        e, a = math.radians(self.elev), math.radians(self.azim)
        v = np.array([math.cos(e) * math.cos(a), math.cos(e) * math.sin(a), math.sin(e)])
        r = np.array([-math.sin(a), math.cos(a), 0.0])  # horizontal, so it is never degenerate
        u = np.cross(v, r)
        return r, u, v

    def get_proj(self) -> npt.NDArray[np.float64]:
        r, u, v = self.basis()
        c = self.center
        M = np.eye(4)
        M[0, :3], M[0, 3] = r, -r @ c
        M[1, :3], M[1, 3] = u, -u @ c
        if self.perspective:
            M[3, :3], M[3, 3] = -v, self.distance + v @ c  # w = d − v·(p − c)
        else:
            M[2, :3], M[2, 3] = v, -v @ c
        return M

    def _k(self) -> float:
        """Pixels per unit of projected coordinates (perspective divides by distance)."""
        return self.scale * (self.distance if self.perspective else 1.0)

    def width_px(self) -> int:
        return max(self.winfo_width(), 2)

    def height_px(self) -> int:
        return max(self.winfo_height(), 2)

    @property
    def half(self) -> float:
        """Half the smaller side of the view, in world units at the centre."""
        return min(self.width_px(), self.height_px()) / 2 / self.scale

    def px_of(self, p: tuple[float, float, float], M: Any) -> tuple[float, float]:
        sx, sy = project(M, p)
        k = self._k()
        return self.width_px() / 2 + k * sx, self.height_px() / 2 - k * sy

    def from_px(self, x: float, y: float, M: Any) -> tuple[float, float]:
        """Projected coordinates of a screen point (the inverse of px_of's mapping)."""
        k = self._k()
        return (x - self.width_px() / 2) / k, -(y - self.height_px() / 2) / k

    def world_at(self, x: float, y: float) -> Vec:
        """The world point under a screen point, on the plane through the centre."""
        r, u, _v = self.basis()
        sx, sy = (x - self.width_px() / 2) / self.scale, -(y - self.height_px() / 2) / self.scale
        return self.center + r * sx + u * sy

    def fit(self, points: list[tuple[float, float, float]]) -> None:
        """Centre on the points and size the view to contain them. Before the canvas has its
        real size (it is not on screen yet) the fit waits for the first resize."""
        self._fit_points = list(points)
        if self.winfo_width() > 2 and self.winfo_height() > 2:
            self._fit_now()

    def _configured(self, _event: tk.Event) -> None:
        if self._fit_points is not None and self.winfo_width() > 2 and self.winfo_height() > 2:
            self._fit_now()
        self.redraw()

    def _fit_now(self) -> None:
        points = self._fit_points or []
        self._fit_points = None
        pts = np.array(points, dtype=float) if points else np.zeros((1, 3))
        self.center = (pts.min(axis=0) + pts.max(axis=0)) / 2
        radius = max(float(np.linalg.norm(pts - self.center, axis=1).max()), 1.0)
        self.scale = min(self.width_px(), self.height_px()) / 2 / (1.1 * radius)
        self.distance = PERSPECTIVE_DISTANCE * radius

    def set_view(self, name: str) -> None:
        self.elev, self.azim = VIEWS[name]
        self.redraw()

    def view_from(self, normal: tuple[float, float, float]) -> None:
        """Look at a face from its outward normal (the ViewCube)."""
        nx, ny, nz = normal
        self.elev = math.degrees(math.asin(max(-1.0, min(1.0, nz))))
        if abs(nz) < 1 - 1e-9:
            self.azim = math.degrees(math.atan2(ny, nx))
        self.redraw()

    def zoom(self, factor: float, x: float, y: float) -> None:
        """Zoom about the screen point (x, y): the world point under it stays under it."""
        p0 = self.world_at(x, y)
        self.scale *= factor
        r, u, _v = self.basis()
        sx, sy = (x - self.width_px() / 2) / self.scale, -(y - self.height_px() / 2) / self.scale
        self.center = p0 - r * sx - u * sy
        self.redraw()

    def orbit(self, dx: float, dy: float) -> None:
        self.azim += dx * ORBIT_DEG_PER_PX
        self.elev = max(-89.0, min(89.0, self.elev - dy * ORBIT_DEG_PER_PX))
        self.redraw()

    def pan(self, dx: float, dy: float) -> None:
        r, u, _v = self.basis()
        self.center = self.center - r * (dx / self.scale) + u * (dy / self.scale)
        self.redraw()

    # ---- mouse ----
    def _left_press(self, event: tk.Event) -> None:
        if self._cube_hit(event.x, event.y):
            return
        self.on_left[0](event)

    def _cube_hit(self, x: int, y: int) -> bool:
        for name, (cx, cy) in self._cube.items():
            if math.hypot(cx - x, cy - y) <= 9:
                self.view_from(CUBE_FACES[name])
                return True
        return False

    def _pan_press(self, event: tk.Event) -> None:
        self._last = (event.x, event.y)
        self._pressed = (event.num, event.x, event.y)
        self._orbit = event.num == 2 and bool(event.state & 0x0001)  # Shift + middle

    def _pan_drag(self, event: tk.Event) -> None:
        if self._last is None:
            return
        dx, dy = event.x - self._last[0], event.y - self._last[1]
        self._last = (event.x, event.y)
        if self._orbit:
            self.orbit(dx, dy)
        else:
            self.pan(dx, dy)

    def _pan_release(self, event: tk.Event) -> None:
        if self._pressed is not None and self._pressed[0] == 3:
            if math.hypot(event.x - self._pressed[1], event.y - self._pressed[2]) <= 4:
                self.on_menu(event)  # a right click, not a right drag (which pans)
        self._last = None

    def _wheel(self, event: tk.Event) -> None:
        steps = event.delta / 120.0  # Windows reports multiples of 120 per notch
        self.zoom(ZOOM_STEP**steps, event.x, event.y)

    # ---- drawing helpers (the owner adds the scene; these map world points) ----
    def line(self, p0: Any, p1: Any, M: Any, **kw: Any) -> int:
        (x0, y0), (x1, y1) = self.px_of(p0, M), self.px_of(p1, M)
        return self.create_line(x0, y0, x1, y1, tags=("scene",), **kw)

    def dot(self, p: Any, M: Any, radius: float, **kw: Any) -> int:
        x, y = self.px_of(p, M)
        return self.create_oval(
            x - radius, y - radius, x + radius, y + radius, tags=("scene",), **kw
        )

    def redraw(self) -> None:
        self.on_draw()
        self.draw_overlay()

    def clear_scene(self) -> None:
        self.delete("scene")

    def draw_overlay(self) -> None:
        """The axes marker (bottom left) and the ViewCube (top right)."""
        self.delete("overlay")
        P = theme.P
        r, u, _v = self.basis()
        ox, oy, arm = 46.0, self.height_px() - 46.0, 30.0
        for name, e in (("X", (1, 0, 0)), ("Y", (0, 1, 0)), ("Z", (0, 0, 1))):
            sx, sy = float(r @ np.array(e)), float(u @ np.array(e))
            self.create_line(
                ox,
                oy,
                ox + arm * sx,
                oy - arm * sy,
                width=2,
                fill=AXIS_COLOURS[name],
                tags=("overlay",),
            )
            self.create_text(
                ox + (arm + 9) * sx,
                oy - (arm + 9) * sy,
                text=name,
                fill=AXIS_COLOURS[name],
                font=("Segoe UI", 9, "bold"),
                tags=("overlay",),
            )
        cx, cy, half = self.width_px() - 50.0, 50.0, 24.0
        self._cube = {}
        for name, n in CUBE_FACES.items():
            nv = np.array(n, dtype=float)
            if float(nv @ _v) <= 0:  # only the faces that look at the viewer
                continue
            sx, sy = float(r @ nv), float(u @ nv)
            x, y = cx + half * sx, cy - half * sy
            self._cube[name] = (int(x), int(y))
            self.create_rectangle(
                x - 9, y - 9, x + 9, y + 9, fill=P["panel"], outline=P["border"], tags=("overlay",)
            )
            self.create_text(
                x, y, text=name[0], fill=P["text"], font=("Segoe UI", 8, "bold"), tags=("overlay",)
            )
        label = "Perspective" if self.perspective else "Parallel"
        self.create_text(
            cx, cy + half + 14, text=label, fill=P["text2"], font=("Segoe UI", 8), tags=("overlay",)
        )

    def show_tip(self, text: str, x: int, y: int) -> None:
        self.delete("tip")
        P = theme.P
        t = self.create_text(
            x + 12,
            y + 12,
            text=text,
            anchor="nw",
            fill=P["text"],
            font=("Segoe UI", 9),
            tags=("tip",),
        )
        bx0, by0, bx1, by1 = self.bbox(t)
        self.create_rectangle(
            bx0 - 4, by0 - 3, bx1 + 4, by1 + 3, fill=P["panel"], outline=P["border"], tags=("tip",)
        )
        self.tag_raise(t)

    def hide_tip(self) -> None:
        self.delete("tip")

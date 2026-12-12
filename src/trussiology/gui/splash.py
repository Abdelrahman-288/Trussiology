"""Start-up screen: the truss mark draws itself, the name and a progress line fade in."""

from __future__ import annotations

import math
import time
import tkinter as tk
import tkinter.font
from collections.abc import Callable

from .. import __version__
from . import theme

BG, EDGE, GREEN, WHITE, GREY = "#141618", "#26292c", "#13855F", "#f2f4f5", "#8b9196"
SECONDS = 2.4  # whole animation; then a short fade-out
# the mark's strokes in a 512-unit box (assets/logo/wordmark.svg), drawn in this order
STROKES = [((88, 376), (256, 120)), ((256, 120), (424, 376)), ((424, 376), (88, 376)),
           ((256, 120), (256, 376)), ((172, 248), (256, 376)), ((256, 376), (340, 248))]


def ease(t: float) -> float:
    """Ease-in-out, clamped to 0..1."""
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def window(t: float, start: float, end: float) -> float:
    return ease((t - start) / (end - start))


class Splash(tk.Toplevel):
    def __init__(self, root: tk.Tk, px: Callable[[float], int], done: Callable[[], None]) -> None:
        super().__init__(root, background=BG)
        self.overrideredirect(True)
        self.px, self.done = px, done
        w, h = px(520), px(320)
        x = (self.winfo_screenwidth() - w) // 2
        y = (self.winfo_screenheight() - h) // 2
        self.geometry(f"{w}x{h}+{x}+{y}")
        self.attributes("-topmost", True)
        self.c = tk.Canvas(self, width=w, height=h, background=BG, highlightthickness=1,
                           highlightbackground=EDGE)
        self.c.pack(fill="both", expand=True)
        self.w, self.h = w, h
        self.t0: float | None = None
        self.closed = False
        self.bind("<Button-1>", lambda e: self.finish())  # click to skip
        self.draw(0.0)
        self.update()

    def start(self) -> None:
        """Called once the main window is built: the animation runs from here."""
        self.t0 = time.perf_counter()
        self.tick()

    def tick(self) -> None:
        if self.t0 is None:
            return
        t = time.perf_counter() - self.t0
        if t >= SECONDS + 0.3:
            self.finish()
            return
        self.draw(t)
        if t > SECONDS:  # fade out
            self.attributes("-alpha", max(0.0, 1 - (t - SECONDS) / 0.3))
        self.after(16, self.tick)

    def draw(self, t: float) -> None:
        c, px, w = self.c, self.px, self.w
        c.delete("all")
        size, cx, top = px(92), w / 2, px(46)
        x0, y0 = cx - size / 2, top
        grow = 0.92 + 0.08 * window(t, 0.0, 0.5)  # the green tile settles into place
        s = size * grow
        self.rounded(cx - s / 2, y0 + (size - s) / 2, cx + s / 2, y0 + (size + s) / 2, s * 0.22,
                     theme.mix(BG, GREEN, window(t, 0.0, 0.35)))
        k = size / 512
        for n, ((ax, ay), (bx, by)) in enumerate(STROKES):  # each stroke draws in turn
            f = window(t, 0.25 + n * 0.11, 0.45 + n * 0.11)
            if f <= 0:
                continue
            xa, ya = x0 + ax * k, y0 + ay * k
            c.create_line(xa, ya, xa + (bx - ax) * k * f, ya + (by - ay) * k * f, fill=WHITE,
                          width=max(2, px(4.2)), capstyle="round")
        a = window(t, 0.95, 1.5)  # the name rises a little as it fades in
        rise = (1 - a) * px(8)
        name_y = top + size + px(48) + rise
        font = ("Segoe UI Semibold", -px(36))
        f1 = tk.font.Font(font=font)
        wa, wb = f1.measure("Truss"), f1.measure("iology")
        left = cx - (wa + wb) / 2
        c.create_text(left, name_y, text="Truss", anchor="w", font=font,
                      fill=theme.mix(BG, WHITE, a))
        c.create_text(left + wa, name_y, text="iology", anchor="w", font=font,
                      fill=theme.mix(BG, GREEN, a))
        b = window(t, 1.35, 1.85)
        c.create_text(cx, name_y + px(34), font=("Segoe UI", -px(13)),
                      fill=theme.mix(BG, GREY, b),
                      text="2D truss analysis  ·  direct stiffness method")
        # progress line along the bottom, with the version beside "Loading"
        line_y, margin = self.h - px(34), px(40)
        c.create_line(margin, line_y, w - margin, line_y, fill=EDGE, width=px(2))
        p = ease(t / SECONDS)
        c.create_line(margin, line_y, margin + (w - 2 * margin) * p, line_y, fill=GREEN,
                      width=px(2))
        small = ("Segoe UI", -px(11))
        c.create_text(margin, line_y + px(14), anchor="w", font=small, fill=GREY,
                      text="Loading" + "." * (1 + int(t * 3) % 3) if p < 1 else "Ready")
        c.create_text(w - margin, line_y + px(14), anchor="e", font=small, fill=GREY,
                      text=f"Version {__version__}")

    def rounded(self, x0: float, y0: float, x1: float, y1: float, r: float, fill: str) -> None:
        pts = []
        for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0), (x0 + r, y1 - r, 90),
                           (x0 + r, y0 + r, 180)):
            for k in range(7):
                a = math.radians(a0 + k * 15)
                pts += [cx + r * math.cos(a), cy + r * math.sin(a)]
        self.c.create_polygon(pts, fill=fill, outline="")

    def finish(self) -> None:
        if self.closed:  # a click and the timer can both end it
            return
        self.closed = True
        self.t0 = None
        self.destroy()
        self.done()

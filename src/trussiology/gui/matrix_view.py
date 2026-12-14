"""Stiffness matrix tab: the method's matrices drawn as bracketed, colour-coded grids.

Card 1 element [k], card 2 global [K] / reduced [K_ff], card 3 the solve, card 4 {U}.
Blue cells are positive, orange negative, a dot is zero, grey rows/columns are restrained.
"""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Sequence
from tkinter import font as tkfont
from tkinter import ttk
from typing import TYPE_CHECKING

from ..core.formatting import SUPERSCRIPT, num
from . import theme
from .widgets.rows import ScrollFrame

if TYPE_CHECKING:
    from .app import MainWindow


def common_factor(values: Sequence[float]) -> tuple[int, float]:
    """(exponent, divisor): pull 10ⁿ out of a matrix whose numbers are very large or small."""
    big = max((abs(v) for v in values), default=0.0)
    if big == 0:
        return 0, 1.0
    e = math.floor(math.log10(big))
    return (0, 1.0) if -2 <= e <= 3 else (e, 10.0**e)


def cell_text(v: float, ref: float) -> str:
    if abs(v) <= 1e-9 * ref:
        return "·"
    return num(float(f"{v:.4g}"))


def power(e: int) -> str:
    return f"10{str(e).translate(SUPERSCRIPT)} ×" if e else ""


MAX_SHOWN = 60  # rows and columns of [K] drawn on screen


class Grid:
    """Draws matrices and vectors on one canvas, left to right."""

    def __init__(self, c: tk.Canvas, app: MainWindow) -> None:
        self.c, self.px = c, app.px
        self.f = tkfont.Font(font=theme.NUM)
        self.lab = tkfont.Font(font=theme.CAPTION)
        self.x = self.px(8)
        self.h = 0.0
        self.top = self.px(8)

    def text(self, s: str, font: tuple[str, int] | tuple[str, int, str] = theme.HEADING,
             color: str | None = None) -> None:
        tid = self.c.create_text(self.x, self.top + self.h_mid(), text=s, anchor="w",
                                 font=font, fill=color or theme.P["text"])
        self.x = self.c.bbox(tid)[2] + self.px(8)

    def h_mid(self) -> float:
        return self.mid if hasattr(self, "mid") else self.px(40)

    def set_rows(self, n: int) -> None:
        """Vertical size, shared by everything on this line."""
        self.ch = self.px(26)
        self.mid = self.px(20) + n * self.ch / 2
        self.h = max(self.h, self.px(24) + n * self.ch)

    def matrix(self, rows: Sequence[Sequence[float]], row_labels: Sequence[str],
               col_labels: Sequence[str], grey: set[int] = frozenset(),  # type: ignore[assignment]
               colour: bool = True, hot: set[tuple[int, int]] | None = None) -> None:
        """hot: cells to ring in the accent colour (the element just added)."""
        P, c, px = theme.P, self.c, self.px
        flat = [v for r in rows for v in r]
        ref = max((abs(v) for v in flat), default=1.0) or 1.0
        texts = [[cell_text(v, ref) for v in r] for r in rows]
        cw = max([self.f.measure(t) for r in texts for t in r] + [px(20)]) + px(16)
        ch = self.ch
        lw = max([self.lab.measure(t) for t in row_labels] + [0]) + px(10)
        x0 = self.x + lw + px(6)
        y0 = self.top + px(20)
        for k, t in enumerate(col_labels):
            c.create_text(x0 + (k + 0.5) * cw, y0 - px(9), text=t, font=theme.CAPTION,
                          fill=P["text2"] if k in grey else P["accent"])
        for i, r in enumerate(rows):
            y = y0 + i * ch
            c.create_text(self.x + lw - px(6), y + ch / 2, text=row_labels[i], anchor="e",
                          font=theme.CAPTION, fill=P["text2"] if i in grey else P["accent"])
            for j, v in enumerate(r):
                x = x0 + j * cw
                t = texts[i][j]
                dim = i in grey or j in grey
                if dim:
                    c.create_rectangle(x + 1, y + 1, x + cw - 1, y + ch - 1, fill=P["hover"],
                                       outline="")
                elif colour and t != "·":
                    pos = v > 0
                    c.create_rectangle(x + 3, y + 3, x + cw - 3, y + ch - 3,
                                       fill=P["tension_wash"] if pos else P["warning_wash"],
                                       outline=P["tension"] if pos else P["deformed"])
                if hot and (i, j) in hot:  # filled, then faded out by the panel: it lights up
                    c.create_rectangle(x + 1, y + 1, x + cw - 1, y + ch - 1, fill=P["accent"],
                                       outline=P["accent"], width=2, tags="hot")
                c.create_text(x + cw - px(8), y + ch / 2, text=t, anchor="e", font=theme.NUM,
                              fill=P["text2"] if dim or t == "·" else P["text"])
        self._brackets(x0 - px(4), y0 - px(2), x0 + len(col_labels) * cw + px(4),
                       y0 + len(rows) * ch + px(2))
        self.x = x0 + len(col_labels) * cw + px(16)

    def vector(self, values: Sequence[float], labels: Sequence[str],
               grey: set[int] = frozenset()) -> None:  # type: ignore[assignment]
        self.matrix([[v] for v in values], labels, [""], grey, colour=False)

    def _brackets(self, x0: float, y0: float, x1: float, y1: float) -> None:
        s, fg, w = self.px(6), theme.P["text"], 1.5
        self.c.create_line(x0 + s, y0, x0, y0, x0, y1, x0 + s, y1, fill=fg, width=w)
        self.c.create_line(x1 - s, y0, x1, y0, x1, y1, x1 - s, y1, fill=fg, width=w)

    def finish(self) -> None:
        self.c.configure(height=self.h + self.px(12),
                         scrollregion=(0, 0, self.x + self.px(8), self.h + self.px(12)))


class Card(tk.Frame):
    def __init__(self, parent: tk.Misc, app: MainWindow, n: int, title: str,
                 subtitle: str) -> None:
        P = theme.P
        super().__init__(parent, background=P["panel"], highlightthickness=1,
                         highlightbackground=P["border"])
        self.app = app
        self.columnconfigure(1, weight=1)
        badge = tk.Label(self, text=str(n), bg=P["accent"], fg=P["accent_text"],
                         font=theme.UI_BOLD, width=2)
        badge.grid(row=0, column=0, padx=(14, 8), pady=(12, 0), sticky="w")
        ttk.Label(self, text=title, font=theme.HEADING).grid(row=0, column=1, sticky="w",
                                                             pady=(12, 0))
        self.sub = ttk.Label(self, text=subtitle, style="Secondary.TLabel")
        self.sub.grid(row=1, column=1, columnspan=2, sticky="w")
        self.tools = ttk.Frame(self)
        self.tools.grid(row=0, column=2, sticky="e", padx=14, pady=(12, 0))
        self.canvas = tk.Canvas(self, highlightthickness=0, background=P["panel"], height=10)
        self.canvas.grid(row=2, column=0, columnspan=3, sticky="ew", padx=14, pady=(8, 0))
        self.xbar = ttk.Scrollbar(self, orient="horizontal", command=self.canvas.xview)
        self.canvas.configure(xscrollcommand=self.xbar.set)
        self.xbar.grid(row=3, column=0, columnspan=3, sticky="ew", padx=14)
        self.legend = ttk.Label(self, text="", style="Secondary.TLabel")
        self.legend.grid(row=4, column=0, columnspan=3, sticky="w", padx=14, pady=(4, 12))

    def grid_(self) -> Grid:
        self.canvas.delete("all")
        return Grid(self.canvas, self.app)

    def done(self, g: Grid) -> None:
        g.finish()
        self.update_idletasks()
        if g.x + self.app.px(8) > self.canvas.winfo_width() > 1:
            self.xbar.grid()
        else:
            self.xbar.grid_remove()


class StiffnessPanel(ttk.Frame):
    """Replaces the text listing of the method steps with four readable cards."""

    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=12)
        self.app = app
        self.reduced = False
        self.build: int | None = None  # step-by-step assembly: elements added so far
        self.playing = False  # the assembly steps on by itself
        self.play_job: str | None = None
        self.element: int | None = None
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="Stiffness matrix", style="Heading.TLabel").grid(row=0, column=0,
                                                                              sticky="w")
        self.scroll = ScrollFrame(self)
        self.scroll.grid(row=1, column=0, sticky="nsew", pady=(6, 0))
        self.empty = ttk.Label(self.scroll.inner, text="", wraplength=app.px(500))
        self.cards: list[Card] = []

    def focus_key(self, key: object) -> None:
        pass

    def focus_first(self) -> None:
        pass

    def refresh(self) -> None:
        for card in self.cards:
            card.destroy()
        self.cards = []
        res = self.app.result
        mx = res.matrices if res else None
        if mx is None:
            self.empty.configure(text="Run the analysis to see the stiffness matrices, step by "
                                      "step.")
            self.empty.grid(row=0, column=0, sticky="w")
            return
        self.empty.grid_remove()
        self.mx = mx
        if self.element not in mx.elements:
            self.element = next(iter(mx.elements))
        u = self.app.truss.units
        specs = [
            ("Element stiffness matrix [k]⁽ᵉ⁾",
             "Each element in global coordinates: k = EA/L times the direction matrix "
             "(a frame: Tᵀ k' T)."),
            ("Global stiffness matrix [K]",
             f"Every element added together, {len(mx.K)} × {len(mx.K)}, in "
             f"{u.force}/{u.length}. Grey rows and columns are restrained DOFs."),
            ("Solve [K_ff]{U_f} = {F_f}",
             f"Loads on the free DOFs ({u.force}) give the free displacements ({u.length}). "
             "Then {R} = [K]{U} − {F}."),
            ("Displacement vector {U}",
             f"All {len(mx.U)} nodal DOFs in {u.length}. Restrained DOFs are 0."),
        ]
        for k, (title, sub) in enumerate(specs, start=1):
            card = Card(self.scroll.inner, self.app, k, title, sub)
            card.grid(row=k, column=0, sticky="ew", pady=(0, 10))
            self.cards.append(card)
        self.update_idletasks()
        self._element_card(self.cards[0])
        self._global_card(self.cards[1])
        self._solve_card(self.cards[2])
        self._u_card(self.cards[3])

    # ---------------------------------------------------------------- cards
    def _element_card(self, card: Card) -> None:
        mx, u = self.mx, self.app.truss.units
        names = [f"E{k}: {self.app.truss.member(k).i} → {self.app.truss.member(k).j}"
                 for k in mx.elements]
        pick = ttk.Combobox(card.tools, values=names, state="readonly", width=14)
        pick.set(names[list(mx.elements).index(self.element)])  # type: ignore[arg-type]
        pick.grid()
        pick.bind("<<ComboboxSelected>>", lambda e: self._pick(list(mx.elements)[pick.current()]))
        el = mx.elements[self.element]  # type: ignore[index]
        labels = [mx.dof_names[d] for d in el.dofs]
        g = card.grid_()
        if el.local:  # frame: local 6 × 6 (hinges condensed), then Tᵀ k' T
            mem = self.app.truss.member(self.element)  # type: ignore[arg-type]
            pins = [e for e, h in (("i", mem.hinge_i), ("j", mem.hinge_j)) if h]
            card.sub.configure(
                text=f"Frame: EA/L = {num(el.k)} {u.force}/{u.length} · EI = {num(el.EI)} "
                     f"{u.force}·{u.length}² · L = {num(el.L)} {u.length} · θ = "
                     f"{num(el.angle)}°" + (f" · pinned at {' and '.join(pins)}: its "
                                            "rotation is condensed out" if pins else ""))
            local = ["u'i", "v'i", "θi", "u'j", "v'j", "θj"]
            g.set_rows(6)
            e, div = common_factor([v for r in el.local for v in r])
            g.text("[k'] =" + (f" {power(e)}" if e else ""))
            g.matrix([[v / div for v in r] for r in el.local], local, local)
            g.text("→ [k] = [T]ᵀ[k'][T] =")
            e, div = common_factor([v for r in el.ke for v in r])
            if e:
                g.text(power(e))
            g.matrix([[v / div for v in r] for r in el.ke], labels, labels)
            card.done(g)
            card.legend.configure(text="Left: local axes (u' along the element, v' across, "
                                       "θ rotation), with 12EI/L³, 6EI/L², 4EI/L, 2EI/L. "
                                       "Right: global, on the element's DOFs (" +
                                       ", ".join(labels) + ").")
            return
        card.sub.configure(text=f"k = EA/L = {num(el.k)} {u.force}/{u.length} · L = "
                                f"{num(el.L)} {u.length} · l = cos θ = {num(el.l)} · "
                                f"m = sin θ = {num(el.m)} · θ = {num(el.angle)}°")
        g.set_rows(4)
        g.text(f"[k]⁽ᴱ{str(self.element).translate(SUPERSCRIPT)}⁾ = {num(el.k)} ×")
        unit = [[v / el.k for v in r] for r in el.ke]
        g.matrix(unit, labels, labels)
        g.text("=")
        e, div = common_factor([v for r in el.ke for v in r])
        if e:
            g.text(power(e))
        g.matrix([[v / div for v in r] for r in el.ke], labels, labels)
        card.done(g)
        card.legend.configure(text="Blue = positive   ·   orange = negative   ·   "
                                   "· = zero   ·   rows and columns are (u_i, v_i, u_j, v_j)")

    def _pick(self, mid: int) -> None:
        self.element = mid
        self.refresh()

    def _global_card(self, card: Card) -> None:
        mx = self.mx
        for k, (label, red) in enumerate((("[K] global", False), ("[K_ff] reduced", True))):
            ttk.Button(card.tools, text=label,
                       style="SegOn.TButton" if red == self.reduced and self.build is None
                       else "Seg.TButton",
                       command=lambda r=red: self._toggle(r)).grid(row=0, column=k, padx=2)
        ttk.Button(card.tools, text="Build step by step",
                   style="Seg.TButton" if self.build is None else "SegOn.TButton",
                   command=lambda: self._step(1 if self.build is None else self.build)
                   ).grid(row=0, column=2, padx=2)
        if self.build is not None:
            self._build_card(card)
            return
        free = mx.free
        if self.reduced:  # in node axes: rotated (t, n) at inclined rollers
            rows = [[mx.K_local[i][j] for j in free] for i in free]
            labels = [mx.local_names[i] for i in free]
            grey: set[int] = set()
        else:
            rows, labels = mx.K, mx.dof_names
            grey = {i for i in range(len(labels)) if i not in free}
        full = len(rows)
        if full > MAX_SHOWN:  # drawing every cell of a big matrix takes minutes
            rows = [r[:MAX_SHOWN] for r in rows[:MAX_SHOWN]]
            labels = labels[:MAX_SHOWN]
        e, div = common_factor([v for r in rows for v in r])
        g = card.grid_()
        g.set_rows(len(rows))
        g.text(("[K_ff] =" if self.reduced else "[K] =") + (f" {power(e)}" if e else ""))
        g.matrix([[v / div for v in r] for r in rows], labels, labels, grey)
        card.done(g)
        res = self.app.result
        card.legend.configure(text=(f"Showing the first {MAX_SHOWN} of {full} rows and columns "
                                    "(the PDF report has all).   ·   " if full > MAX_SHOWN
                                    else "")
                              + "Blue = positive   ·   orange = negative   ·   symmetric   ·   "
                              f"cond(K_ff) = {num(res.cond) if res else '—'}")

    def _toggle(self, reduced: bool) -> None:
        self._stop_play()
        self.reduced = reduced
        self.build = None
        self.refresh()

    def _step(self, n: int, playing: bool = False) -> None:
        if not playing:
            self._stop_play()
        self.build = max(1, min(n, len(self.mx.elements)))
        self.refresh()

    PLAY_MS = 1400  # one element every 1.4 s
    FLASH_STEPS = 14

    def _play(self) -> None:
        """Play the assembly: each element's cells light up as they are added."""
        if self.playing:
            self._stop_play()
            self.refresh()
            return
        self.playing = True
        n = self.build or 1
        self._step(1 if n >= len(self.mx.elements) else n, playing=True)
        self.play_job = self.after(self.PLAY_MS, self._play_next)

    def _play_next(self) -> None:
        n = (self.build or 1) + 1
        if n > len(self.mx.elements):
            self._stop_play()
            self.refresh()
            return
        self._step(n, playing=True)
        self.play_job = self.after(self.PLAY_MS, self._play_next)

    def _stop_play(self) -> None:
        if self.play_job:
            self.after_cancel(self.play_job)
        self.play_job, self.playing = None, False

    def _flash(self, c: tk.Canvas, k: int = 0) -> None:
        """Fade the just-added cells from the accent colour to none."""
        if not c.winfo_exists():
            return
        P = theme.P
        if k >= self.FLASH_STEPS:
            c.itemconfigure("hot", fill="")
            return
        c.itemconfigure("hot", fill=theme.mix(P["accent"], P["panel"], k / self.FLASH_STEPS))
        c.after(40, self._flash, c, k + 1)

    def _build_card(self, card: Card) -> None:
        """[K] after adding the first n elements; the last one's 16 cells ringed."""
        mx, n = self.mx, self.build or 1
        size = len(mx.dof_names)
        K = [[0.0] * size for _ in range(size)]
        ids = list(mx.elements)
        for mid in ids[:n]:
            em = mx.elements[mid]
            for a, da in enumerate(em.dofs):
                for b, db in enumerate(em.dofs):
                    K[da][db] += em.ke[a][b]
        last = mx.elements[ids[n - 1]]
        hot = {(a, b) for a in last.dofs for b in last.dofs}
        labels = mx.dof_names
        if size > MAX_SHOWN:
            K, labels = [r[:MAX_SHOWN] for r in K[:MAX_SHOWN]], labels[:MAX_SHOWN]
        nav = ttk.Frame(card.tools)
        nav.grid(row=0, column=3, padx=(12, 0))
        ttk.Button(nav, text="‹ Back", style="Seg.TButton", state="normal" if n > 1
                   else "disabled", command=lambda: self._step(n - 1)).grid(row=0, column=0)
        ttk.Label(nav, text=f"  {n} of {len(ids)}  ").grid(row=0, column=1)
        ttk.Button(nav, text="Next element ›", style="Seg.TButton",
                   state="normal" if n < len(ids) else "disabled",
                   command=lambda: self._step(n + 1)).grid(row=0, column=2)
        ttk.Button(nav, text="■ Pause" if self.playing else "▶ Play", style="Seg.TButton",
                   command=self._play).grid(row=0, column=3, padx=(8, 0))
        e, div = common_factor([v for r in K for v in r])
        g = card.grid_()
        g.set_rows(len(K))
        g.text("[K] =" + (f" {power(e)}" if e else ""))
        g.matrix([[v / div for v in r] for r in K], labels, labels, hot=hot)
        card.done(g)
        self._flash(card.canvas)
        names = ", ".join(mx.dof_names[d] for d in last.dofs)
        springs = (" Spring supports are added to the diagonal after the last element."
                   if n == len(ids) and any(nd.kx or nd.ky for nd in self.app.truss.nodes)
                   else "")
        size_e = len(last.dofs)
        card.legend.configure(text=f"Added E{ids[n - 1]}: its {size_e} × {size_e} [k] goes into "
                                   "the rows and "
                                   f"columns {names} (ringed); where elements share a node "
                                   f"their terms add up.{springs}")

    def _solve_card(self, card: Card) -> None:
        mx = self.mx
        free = mx.free
        fixed = [i for i in range(len(mx.U)) if i not in free]
        names, local = mx.dof_names, [mx.local_names[i] for i in free]
        g = card.grid_()
        g.set_rows(max(len(free), 1))
        g.text("{U_f} =")
        g.vector([mx.U_local[i] for i in free], local)
        g.text("= [K_ff]⁻¹ ×")
        g.vector(mx.F_free, local)
        card.done(g)
        res = self.app.result
        reactions = []
        for i in fixed:
            nid, d = mx.dof_of[i]
            if res and d == 2 and nid in res.Rm:
                reactions.append(f"M{nid} = {num(res.Rm[nid])}")
            elif res and d < 2 and nid in res.R:
                reactions.append(f"{names[i]} = {num(res.R[nid][d])}")
        card.legend.configure(text="Left: free displacements. Right: loads on the free DOFs."
                                   + ("   Reactions: " + ",  ".join(reactions)
                                      if reactions else ""))

    def _u_card(self, card: Card) -> None:
        mx, P, px = self.mx, theme.P, self.app.px
        free = set(mx.free)
        g = card.grid_()
        n = len(mx.U)
        g.set_rows(n)
        g.text("{U} =")
        g.vector(mx.U, mx.dof_names, {i for i in range(n) if i not in free and not mx.U[i]})
        big = max((abs(v) for v in mx.U), default=0.0) or 1.0
        x0, bw = g.x + px(10), px(220)
        for i, v in enumerate(mx.U):
            y = g.top + px(20) + i * g.ch + g.ch / 2
            g.c.create_rectangle(x0, y - px(5), x0 + bw, y + px(5), fill=P["hover"], outline="")
            w = bw * abs(v) / big
            if w:
                g.c.create_rectangle(x0, y - px(5), x0 + w, y + px(5),
                                     fill=P["tension"] if v > 0 else P["deformed"], outline="")
        g.x = x0 + bw + px(8)
        card.done(g)
        card.legend.configure(text="Bars show each DOF's size against the largest. Blue = "
                                   "positive, orange = negative. Grey rows are supports.")


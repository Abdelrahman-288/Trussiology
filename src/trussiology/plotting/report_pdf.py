"""Professional PDF report (A4): summary and drawing, input, results, and the method's matrices.

Built with matplotlib's PDF backend, so it needs nothing beyond what the app already ships.
"""

from __future__ import annotations

import datetime
import itertools
import logging
import math
from collections.abc import Callable, Sequence
from pathlib import Path

import matplotlib.image as mpimg
from matplotlib.axes import Axes
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from .. import __version__
from ..core.formatting import SUPERSCRIPT, num
from ..core.geometry import angle_deg, length
from ..core.loads import analysed as loads_analysed
from ..core.model import Support, Truss
from ..core.reporting import (
    connections,
    element_type,
    frame_rows,
    joint_check,
    joint_node,
    member_list,
    state,
)
from ..core.results import Result
from .truss_plot import figure

log = logging.getLogger(__name__)

W, H = 8.27, 11.69  # A4 portrait, inches
LEFT, RIGHT, TOP, BOTTOM = 0.07, 0.93, 0.93, 0.07  # figure fractions
ROW = 0.0175  # table row height
INK, GREY, LINE = "#1f2328", "#6b7280", "#d9dce1"
ACCENT, ACCENT_WASH = "#13855F", "#e6f4ee"
BLUE, BLUE_WASH, ORANGE, ORANGE_WASH, RED = "#185FA5", "#e3eefa", "#BA7517", "#fbf0dc", "#A32D2D"


class Report:
    """A tiny page-layout engine: text and tables flow down the page and onto the next."""

    def __init__(self, pdf: PdfPages, title: str) -> None:
        self.pdf, self.title = pdf, title
        self.pages: list[Figure] = []
        self.fig: Figure
        self.y = TOP
        self.new_page()

    def new_page(self) -> None:
        self.fig = Figure(figsize=(W, H), facecolor="white")
        self.pages.append(self.fig)
        self.y = TOP

    def need(self, h: float) -> None:
        if self.y - h < BOTTOM:
            self.new_page()

    def text(self, s: str, size: float = 9, color: str = INK, weight: str = "normal",
             gap: float = 0.006, x: float = LEFT) -> None:
        lines = s.count("\n") + 1
        h = lines * size / 72 / H * 1.45
        self.need(h)
        self.fig.text(x, self.y, s, fontsize=size, color=color, fontweight=weight, va="top")
        self.y -= h + gap

    def heading(self, s: str) -> None:
        self.need(0.06)
        self.y -= 0.012
        self.fig.text(LEFT, self.y, s, fontsize=13, fontweight="bold", color=INK, va="top")
        self.y -= 0.024
        self.fig.add_artist(_hline(self.y, ACCENT, 1.2))
        self.y -= 0.012

    def table(self, headers: Sequence[str], rows: Sequence[Sequence[str]],
              widths: Sequence[float] | None = None,
              colors: Callable[[int, int], tuple[str, str | None]] | None = None,
              size: float = 8.5) -> None:
        """Rows flow onto new pages, repeating the header. colors(r, c) -> (ink, wash)."""
        n = len(headers)
        widths = list(widths or [1.0] * n)
        total = sum(widths)
        xs = [LEFT]
        for w in widths:
            xs.append(xs[-1] + w / total * (RIGHT - LEFT))

        def header() -> None:
            self.fig.add_artist(Rectangle((LEFT, self.y - ROW), RIGHT - LEFT, ROW,
                                          transform=self.fig.transFigure, fc=ACCENT_WASH,
                                          ec="none"))
            for c, h in enumerate(headers):
                self._cell(xs, c, h, size, ACCENT, "bold")
            self.y -= ROW

        self.need(2 * ROW)
        header()
        for r, row in enumerate(rows):
            if self.y - ROW < BOTTOM:
                self.new_page()
                header()
            for c, cell in enumerate(row):
                ink, wash = colors(r, c) if colors else (INK, None)
                if wash:
                    self.fig.add_artist(Rectangle(
                        (xs[c] + 0.002, self.y - ROW + 0.002), xs[c + 1] - xs[c] - 0.004,
                        ROW - 0.004, transform=self.fig.transFigure, fc=wash, ec="none"))
                self._cell(xs, c, cell, size, ink)
            self.fig.add_artist(_hline(self.y - ROW, LINE, 0.5))
            self.y -= ROW
        self.y -= 0.012

    def _cell(self, xs: list[float], c: int, s: str, size: float, color: str,
              weight: str = "normal") -> None:
        right = c > 0  # numbers right-aligned, the first column left-aligned
        self.fig.text(xs[c + 1] - 0.006 if right else xs[c] + 0.006, self.y - ROW / 2, s,
                      fontsize=size, color=color, fontweight=weight, va="center",
                      ha="right" if right else "left")

    def drawing(self, h: float, draw: Callable[[Axes], None]) -> None:
        self.need(h)
        ax = self.fig.add_axes((LEFT, self.y - h, RIGHT - LEFT, h))
        draw(ax)
        self.y -= h + 0.01

    def matrix(self, name: str, rows: Sequence[Sequence[float]], labels: Sequence[str],
               restrained: set[int] = frozenset(), unit: str = "",  # type: ignore[assignment]
               max_cols: int = 10) -> None:
        """Colour-coded matrix table; wide matrices are split into column blocks."""
        flat = [abs(v) for r in rows for v in r]
        ref = max(flat, default=0.0) or 1.0
        e = math.floor(math.log10(ref))
        e = 0 if -2 <= e <= 3 else e
        div = 10.0**e
        factor = f"10{str(e).translate(SUPERSCRIPT)} × " if e else ""
        n = len(labels)
        for start in range(0, n, max_cols):
            cols = list(range(start, min(n, start + max_cols)))
            part = "" if n <= max_cols else f"  (columns {labels[cols[0]]} – {labels[cols[-1]]})"
            self.text(f"{name} = {factor}[ … ]{(' ' + unit) if unit else ''}{part}", size=9,
                      weight="bold", gap=0.004)

            def colors(r: int, c: int, cols: list[int] = cols) -> tuple[str, str | None]:
                if c == 0:
                    return (GREY if r in restrained else ACCENT), None
                j = cols[c - 1]
                v = rows[r][j]
                if r in restrained or j in restrained:
                    return GREY, "#f1f2f4"
                if abs(v) <= 1e-9 * ref:
                    return GREY, None
                return INK, (BLUE_WASH if v > 0 else ORANGE_WASH)

            body = [[labels[r]] + [_entry(rows[r][j] / div, ref / div) for j in cols]
                    for r in range(len(rows))]
            self.table([""] + [labels[j] for j in cols], body, [0.6] + [1.0] * len(cols),
                       colors, size=7.5 if len(cols) > 8 else 8.5)

    def finish(self) -> None:
        today = datetime.date.today().isoformat()
        for k, fig in enumerate(self.pages, start=1):
            fig.add_artist(_hline(0.045, LINE, 0.6))
            fig.text(LEFT, 0.032, f"Trussiology {__version__}  ·  {self.title}  ·  {today}",
                     fontsize=7.5, color=GREY)
            fig.text(RIGHT, 0.032, f"Page {k} of {len(self.pages)}", fontsize=7.5,
                     color=GREY, ha="right")
            self.pdf.savefig(fig)


def _hline(y: float, color: str, lw: float) -> Rectangle:
    # no transform given: Figure.add_artist puts it in figure fractions
    return Rectangle((LEFT, y), RIGHT - LEFT, 0, ec=color, lw=lw, fill=False)


def _entry(v: float, ref: float) -> str:
    return "0" if abs(v) <= 1e-9 * ref else num(float(f"{v:.4g}"))


MAX_ELEMENT_MATRICES = 30  # more elements: print the first 10 and a note
MAX_PRINTED_DOFS = 60  # larger [K] / [K_ff] are described, not printed


PARTS = {"input": "Input", "results": "Results", "members": "Member list and hand check",
         "method": "Direct stiffness method"}


def write_pdf(truss: Truss, result: Result, path: Path | str, scale: float | None = None,
              prepared_by: str = "", parts: set[str] | None = None,
              logo: str = "") -> None:
    """parts: which sections after the summary (all by default); logo: an image file
    (PNG or JPG) for the title block."""
    parts = set(PARTS) if parts is None else parts
    number = itertools.count(2)
    u = truss.units
    mx = result.matrices
    with PdfPages(path) as pdf:
        info = pdf.infodict()
        info["Title"] = f"Truss analysis report: {truss.name}"
        info["Creator"] = f"Trussiology {__version__}"
        rep = Report(pdf, truss.name)
        _title_block(rep, truss, prepared_by, logo)
        analysed = loads_analysed(truss, result.governing)  # combination and self-weight

        # ---- summary
        rep.heading("1  Summary")
        disp = {k: math.hypot(*v) for k, v in result.u.items()}
        dmax = max(disp, key=lambda k: disp[k]) if disp else None
        tens = max(result.P, key=lambda k: result.P[k], default=None)
        comp = min(result.P, key=lambda k: result.P[k], default=None)
        restr = sum(sum(n.support.restrained) for n in truss.nodes) + len(result.Rm)
        summary = [
            ["Model", f"{len(truss.nodes)} nodes, {len(truss.members)} elements, "
                      f"{restr} restraints"],
            ["Structure", result.determinacy],
            ["Loads analysed", result.load_title],
            ["Largest displacement",
             f"{num(disp[dmax])} {u.length} at node {dmax}" if dmax is not None else "—"],
            ["Largest tension",
             f"{num(result.P[tens])} {u.force} in element {tens}"
             if tens is not None and result.P[tens] > 0 else "none"],
            ["Largest compression",
             f"{num(result.P[comp])} {u.force} in element {comp}"
             if comp is not None and result.P[comp] < 0 else "none"],
            *([["Highest utilisation", f"{r:.0%} in element {k}"
                + (" — FAILS" if r > 1 else "")]
               for what, k, r in result.key_results() if what == "Highest utilisation"]),
            ["Equilibrium residual", f"{num(result.residual)} {u.force}"],
            ["cond(K_ff)", num(result.cond)],
        ]
        rep.table(["Item", "Value"], summary, [1, 2.2])
        rep.drawing(0.38, lambda ax: figure(truss, result, scale, True, None, ax))
        rep.text("Grey: the truss as built. Dashed amber: deformed shape (exaggerated). "
                 "Blue labels: tension. Red labels: compression. Purple arrows: loads.",
                 size=7.5, color=GREY)

        # ---- input
        if "input" in parts:
            rep.new_page()
            rep.heading(f"{next(number)}  Input")
            rep.text(f"Units: force {u.force}, length {u.length}, stress {u.stress}, "
                     f"area {u.area}.", color=GREY)
            rep.text("Nodes", weight="bold")
            rep.table(["Node", f"x [{u.length}]", f"y [{u.length}]"],
                      [[str(n.id), num(n.x), num(n.y)] for n in truss.nodes])
            rep.text("Elements", weight="bold")
            rep.table(["Element", "Start", "End", f"E [{u.stress}]", f"A [{u.area}]",
                       f"L [{u.length}]", "θ [°]", "Type"],
                      [[f"E{m.id}", str(m.i), str(m.j), num(m.E), num(m.A),
                        num(length(truss, m)), num(angle_deg(truss, m)), element_type(m)]
                       for m in truss.members], [0.7, 0.6, 0.6, 1, 1, 1, 0.8, 1.6])
            extra = [m for m in truss.members if m.I is not None or (m.alpha and m.dT)]
            if extra:
                rep.text("Element extras", weight="bold")
                rep.table(["Element", f"I [{u.length}⁴]", "α [1/°]", "ΔT [°]"],
                          [[f"E{m.id}", num(m.I) if m.I is not None else "round bar",
                            num(m.alpha), num(m.dT)] for m in extra])
            rep.text("Supports", weight="bold")
            rep.table(["Node", "Type", "Blocks", f"Settlement u, v [{u.length}]",
                       f"Springs kx, ky [{u.force}/{u.length}]"],
                      [[str(n.id), n.support.label + (f" {num(n.support_angle)}°"
                                                      if n.support == Support.INCLINED else ""),
                        _blocks(n.support), f"{num(n.settle_u)}, {num(n.settle_v)}",
                        f"{num(n.kx)}, {num(n.ky)}" if n.kx or n.ky else "—"]
                       for n in truss.nodes if n.support != Support.FREE or n.kx or n.ky],
                      [0.6, 1.4, 1.3, 1.3, 1.3])
            loaded = [n for n in analysed.nodes if n.Fx or n.Fy]
            if analysed.member_loads:
                rep.text("Loads along frame elements (factored, as analysed; w per unit "
                         "length of the element, from node i to node j)", weight="bold")
                rep.table(["Element", f"w at i [{u.force}/{u.length}]",
                           f"w at j [{u.force}/{u.length}]", "Direction [°]"],
                          [[f"E{w.member}", num(w.w1), num(w.w2), num(w.angle)
                            + (" from the axis" if w.local else "")]
                           for w in analysed.member_loads])
            rep.text(f"Loads analysed: {result.load_title}", weight="bold")
            if truss.allowable or truss.unit_weight:
                if truss.design_code:
                    rep.text(f"Member checks to {truss.design_code}: tension N/(A·fy), "
                             "compression N/(χ·A·fy) with buckling curves a (tubes, boxes), "
                             "b (angles), c (bars, custom); γM0 = γM1 = 1.0; fy = the allowable "
                             "stress.", color=GREY)
                rep.text("Design data: " + ", ".join(
                    s for s in (f"allowable stress {num(truss.allowable)} {u.stress}"
                                if truss.allowable else "",
                                f"unit weight γ {num(truss.unit_weight)} {u.force}/{u.length}³ "
                                "(half of each element's weight γAL at each end node)"
                                if truss.unit_weight else "") if s) + ".", color=GREY)
            rep.table(["Node", f"Fx [{u.force}]", f"Fy [{u.force}]", f"Size [{u.force}]",
                       "Angle [°]"],
                      [[str(n.id), num(n.Fx), num(n.Fy), num(math.hypot(n.Fx, n.Fy)),
                        num(math.degrees(math.atan2(n.Fy, n.Fx)))] for n in loaded]
                      or [["—", "", "", "", ""]])

        # ---- results
        if "results" in parts:
            rep.heading(f"{next(number)}  Results")
            rep.text("Nodal displacements", weight="bold")
            rep.table(["Node", f"u [{u.length}]", f"v [{u.length}]", f"|δ| [{u.length}]"],
                      [[str(k), num(a), num(b), num(math.hypot(a, b))]
                       for k, (a, b) in result.u.items()])
            rep.text("Element forces (positive = tension)", weight="bold")
            util = bool(result.utilisation)
            forces = [[f"E{k}", num(p), num(result.sigma[k]), state(p)]
                      + ([f"{result.check_ratio(k) or 0.0:.0%}"] if util else [])
                      for k, p in result.P.items()]

            def force_colors(r: int, c: int) -> tuple[str, str | None]:
                k, p = list(result.P.items())[r]
                if c == 3 and p:
                    return (BLUE, BLUE_WASH) if p > 0 else (RED, "#fbe6e6")
                if c == 4:
                    ratio = result.check_ratio(k) or 0.0
                    return ((ACCENT, ACCENT_WASH) if ratio <= 0.8 else (ORANGE, ORANGE_WASH)
                            if ratio <= 1 else (RED, "#fbe6e6"))
                return INK, None

            rep.table(["Element", f"P [{u.force}]", f"σ [{u.stress}]", "State"]
                      + (["Utilisation"] if util else []), forces, colors=force_colors)
            if result.buckling:
                rep.text("Buckling of compression elements (P_cr = π²EI/L²)", weight="bold")
                rep.table(["Element", f"P_cr [{u.force}]", "|P| / P_cr", "Check"],
                          [[f"E{k}", num(pcr), num(ratio), "BUCKLES" if ratio >= 1 else "OK"]
                           for k, (pcr, ratio) in result.buckling.items()],
                          colors=lambda r, c: ((RED, "#fbe6e6") if c == 3 and list(
                              result.buckling.values())[r][1] >= 1 else (INK, None)))
            if result.diagrams:
                mu = f"{u.force}·{u.length}"
                rep.text("Frame elements: internal forces at the ends (N > 0 tension, "
                         "M > 0 sagging, V = dM/dx)", weight="bold")
                rep.table(["Element", f"N_i [{u.force}]", f"V_i [{u.force}]", f"M_i [{mu}]",
                           f"N_j [{u.force}]", f"V_j [{u.force}]", f"M_j [{mu}]",
                           f"max |M| [{mu}]", f"at x [{u.length}]"], frame_rows(result))
                for kind, what in (("N", "Axial force N"), ("V", "Shear force V"),
                                   ("M", "Bending moment M, drawn on the tension side")):
                    rep.text(f"{what} [{u.force}" + (f"·{u.length}]" if kind == "M" else "]"),
                             weight="bold")
                    rep.drawing(0.24, lambda ax, k=kind: figure(truss, result, scale, False,
                                                                None, ax, diagram=k))
            rep.text("Support reactions", weight="bold")
            moments = bool(result.Rm)
            rep.table(["Node", "Support", f"Rx [{u.force}]", f"Ry [{u.force}]"]
                      + ([f"M [{u.force}·{u.length}]"] if moments else []),
                      [[str(k), truss.node(k).support.label, num(a), num(b)]
                       + ([num(result.Rm[k]) if k in result.Rm else "—"] if moments else [])
                       for k, (a, b) in result.R.items()],
                      [1, 1.4, 1, 1] + ([1] if moments else []))

            if result.envelope:
                rep.text(f"Envelope of the combinations ({truss.combo})", weight="bold")
                rep.table(["Element", f"max P [{u.force}]", "by", f"min P [{u.force}]", "by",
                           "Worst check", "by"],
                          [[f"E{k}", num(e.p_max), e.by_max, num(e.p_min), e.by_min,
                            f"{e.ratio:.0%}" if result.utilisation else "—", e.by_ratio]
                           for k, e in result.envelope.items()], [0.7, 1, 1.2, 1, 1.2, 0.9, 1.2])
            rep.text("Slenderness KL/r (limit 200 in compression, 300 otherwise)", weight="bold")
            rep.table(["Element", "K", "KL/r", "Limit", "Check"],
                      [[f"E{k}", num(truss.member(k).K), num(lam), num(lim),
                        "OK" if lam <= lim else "TOO SLENDER"]
                       for k, (lam, lim) in result.slenderness.items()],
                      colors=lambda r, c: ((RED, "#fbe6e6") if c == 4 and list(
                          result.slenderness.values())[r][0] > list(
                          result.slenderness.values())[r][1] else (INK, None)))
            if (d := result.deflection):
                ok = d[0] <= d[1]
                rep.text(f"Deflection: largest |v| = {num(d[0])} {u.length} at node {d[2]}; "
                         f"allowed span/{num(truss.defl_limit or 0)} = {num(d[1])} {u.length}: "
                         + ("OK" if ok else "TOO LARGE"), weight="bold", color=INK if ok else RED)
        if "members" in parts:
            rep.heading(f"{next(number)}  Member list and hand check")
            rows, total_L, total_W = member_list(truss)
            rep.text(f"Member list{f' ({truss.material})' if truss.material else ''}",
                     weight="bold")
            rep.table(["Element", "Section", f"L [{u.length}]", f"A [{u.area}]",
                       f"Weight [{u.force}]"], rows, [0.8, 1.8, 1, 1, 1])
            rep.text(f"Total length {num(total_L)} {u.length}"
                     + (f", total weight {num(total_W)} {u.force}." if total_W is not None
                        else ". Set the unit weight γ for the weight."), color=GREY)
            rep.text("Connection forces (each element's force is what its connection carries)",
                     weight="bold")
            rep.table(["Node", f"Element forces [{u.force}]", f"Largest [{u.force}]",
                       f"Reaction [{u.force}]"], connections(analysed, result), [0.6, 3, 1, 1])
            jn = joint_node(analysed)
            jrows, sx, sy = joint_check(analysed, result, jn)
            rep.text(f"Hand check: method of joints at node {jn}", weight="bold")
            rep.text("A member in tension pulls the node towards its other end, so its x and y "
                     "parts are P·cos and P·sin of the direction from this node.\nWith the load "
                     "and any reaction, they must add up to zero.", size=8, color=GREY)
            rep.table(["Force", f"P [{u.force}]", "cos", "sin", f"x part [{u.force}]",
                       f"y part [{u.force}]"], jrows, [1.6, 1, 0.8, 0.8, 1, 1])
            rep.text(f"ΣFx = {num(sx)} {u.force},  ΣFy = {num(sy)} {u.force}: zero up to "
                     "round-off, so the forces at this joint are in equilibrium.", color=GREY)

        # ---- method
        if mx is not None and "method" in parts:
            rep.new_page()
            rep.heading(f"{next(number)}  Direct stiffness method")
            rep.text("Each element's stiffness in global coordinates is k = EA/L times the "
                     "direction matrix built from l = cos θ and m = sin θ.\n"
                     "The element matrices are added into the global matrix [K]. Removing the "
                     "rows and columns\nof restrained DOFs gives [K_ff]. Solving "
                     "[K_ff]{U_f} = {F_f} gives the free displacements,\nand the reactions "
                     "are {R} = [K]{U} − {F}. Blue cells are positive, orange negative.",
                     size=8.5, color=GREY, gap=0.012)
            shown = list(mx.elements.items())
            if len(shown) > MAX_ELEMENT_MATRICES:
                shown = shown[:10]
            for mid, el in shown:
                labels = [mx.dof_names[d] for d in el.dofs]
                if el.local:  # frame: local matrix with hinges condensed, then Tᵀ k' T
                    rep.text(f"Element E{mid} (frame): EA/L = {num(el.k)} {u.force}/{u.length}"
                             f",  EI = {num(el.EI)} {u.force}·{u.length}²,  L = {num(el.L)} "
                             f"{u.length},  θ = {num(el.angle)}°", size=8.5, weight="bold")
                    rep.matrix("[k'] local", el.local,
                               ["u'i", "v'i", "θi", "u'j", "v'j", "θj"])
                    rep.matrix(f"[k]⁽ᴱ{str(mid).translate(SUPERSCRIPT)}⁾ = [T]ᵀ[k'][T]",
                               el.ke, labels)
                    continue
                rep.text(f"Element E{mid}: k = EA/L = {num(el.k)} {u.force}/{u.length},  "
                         f"L = {num(el.L)} {u.length},  θ = {num(el.angle)}°,  "
                         f"l = {num(el.l)},  m = {num(el.m)}", size=8.5, weight="bold")
                rep.matrix(f"[k]⁽ᴱ{str(mid).translate(SUPERSCRIPT)}⁾", el.ke, labels,
                           unit=f"{u.force}/{u.length}")
            if len(shown) < len(mx.elements):
                rep.text(f"The other {len(mx.elements) - len(shown)} element matrices follow "
                         "the same pattern and are not printed.", size=8.5, color=GREY)
            fixed = {i for i in range(len(mx.U)) if i not in mx.free}
            rep.heading("Global stiffness matrix")
            if len(mx.U) > MAX_PRINTED_DOFS:
                rep.text(f"[K] is {len(mx.U)} × {len(mx.U)} and [K_ff] is {len(mx.free)} × "
                         f"{len(mx.free)}: too large to print usefully. The Stiffness matrix "
                         "tab in the app shows their top-left blocks.", size=8.5, color=GREY)
            rep.text("Grey rows and columns belong to restrained DOFs.", size=8.5,
                     color=GREY)
            if len(mx.U) <= MAX_PRINTED_DOFS:
                rep.matrix("[K]", mx.K, mx.dof_names, fixed, f"{u.force}/{u.length}")
            free = mx.free
            if mx.local_names != mx.dof_names:
                rep.text("Inclined rollers: their nodes use axes t (along the surface) and n "
                         "(normal to it); [K_ff] is taken from T[K]Tᵀ.", size=8.5, color=GREY)
            if len(mx.U) <= MAX_PRINTED_DOFS:
                rep.matrix("[K_ff]", [[mx.K_local[i][j] for j in free] for i in free],
                           [mx.local_names[i] for i in free], unit=f"{u.force}/{u.length}")
            rep.heading("Solution")
            rep.table(["Free DOF", f"F_f [{u.force}]", f"U_f [{u.length}]"],
                      [[mx.local_names[i], num(f), num(mx.U_local[i])]
                       for i, f in zip(free, mx.F_free, strict=True)])
            if result.buckling_notes:
                rep.heading("Buckling check (Euler, pinned ends)")
                rep.text("\n".join(result.buckling_notes), size=8.5)
        rep.finish()


def _title_block(rep: Report, truss: Truss, prepared_by: str, logo: str = "") -> None:
    fig = rep.fig
    fig.add_artist(Rectangle((0, 0.9), 1, 0.1, transform=fig.transFigure, fc=ACCENT,
                             ec="none"))
    if logo:
        try:
            img = mpimg.imread(logo)
        except (OSError, ValueError, SyntaxError):
            log.warning("Cannot read the report logo %s", logo, exc_info=True)
        else:  # on a white card, between the title and the project lines
            card = fig.add_axes((0.50, 0.907, 0.17, 0.086), zorder=3)
            card.imshow(img)
            card.set_xticks([])
            card.set_yticks([])
            for spine in card.spines.values():
                spine.set_visible(False)
    fig.text(LEFT, 0.962, "TRUSS ANALYSIS REPORT", fontsize=9, color="#cfeee2",
             fontweight="bold")
    fig.text(LEFT, 0.925, truss.name, fontsize=20, color="white", fontweight="bold")
    lines = [f"Date  {datetime.date.today():%d %B %Y}", f"Units  {truss.units.key}"]
    if truss.project_no:
        lines.insert(0, f"Project no.  {truss.project_no}")
    if prepared_by:
        lines.append(f"Prepared by  {prepared_by}")
    fig.text(RIGHT, 0.975, "\n".join(lines), fontsize=8.5, color="white", ha="right",
             va="top", linespacing=1.5)
    rep.y = 0.875
    rep.text("2D pin-jointed truss, linear elastic, solved by the direct stiffness method.",
             color=GREY)


def _blocks(s: Support) -> str:
    ru, rv = s.restrained
    return ", ".join(x for x, on in (("x (u = 0)", ru), ("y (v = 0)", rv),
                                     ("rotation (θ = 0)", s == Support.FIXED)) if on) or "—"

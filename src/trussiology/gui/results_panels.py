"""Right-hand and wide panels of the Results, Stiffness matrix and Report tabs."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable
from tkinter import ttk
from typing import TYPE_CHECKING, Any

from ..core.formatting import num
from ..core.reporting import member_list, state
from . import theme
from .matrix_view import StiffnessPanel
from .steps import StepPanel
from .widgets.rows import ScrollFrame

if TYPE_CHECKING:
    from .app import MainWindow


class ResultsSummary(ttk.Frame):
    """Right panel of the Results tab."""

    def __init__(self, parent: tk.Misc, app: MainWindow) -> None:
        super().__init__(parent, padding=12)
        self.app = app
        self.columnconfigure(0, weight=1)
        self.rowconfigure(1, weight=1)
        ttk.Label(self, text="Results summary", style="Heading.TLabel").grid(row=0, column=0,
                                                                             sticky="w")
        self.scroll = ScrollFrame(self)
        self.scroll.grid(row=1, column=0, sticky="nsew", pady=(6, 0))

    def focus_key(self, key: Any) -> None:
        pass

    def focus_first(self) -> None:
        pass

    def refresh(self) -> None:
        P, app, inner = theme.P, self.app, self.scroll.inner
        for w in inner.winfo_children():
            w.destroy()
        t, res, u = app.truss, app.result, app.truss.units
        row = 0

        def section(title: str, lines: list[tuple[str, str, str]]) -> None:
            nonlocal row
            box = ttk.Frame(inner, padding=8, relief="solid", borderwidth=1)
            box.grid(row=row, column=0, sticky="ew", pady=(0, 8))
            box.columnconfigure(1, weight=1)
            ttk.Label(box, text=title, style="Secondary.TLabel").grid(row=0, column=0,
                                                                      columnspan=2, sticky="w")
            if len(lines) > 30:  # long lists: one scrolling text box, not a widget per value
                txt = tk.Text(box, height=12, width=34, font=theme.NUM, wrap="none",
                              relief="flat", background=P["panel"], foreground=P["text"])
                txt.grid(row=1, column=0, columnspan=2, sticky="ew")
                for left, right, color in lines:
                    tag = color or "plain"
                    txt.tag_configure(tag, foreground=color or P["text"])
                    txt.insert("end", f"{left:<16}{right:>20}\n", tag)
                txt.configure(state="disabled")
            else:
                r = 1
                for left, right, color in lines:
                    ttk.Label(box, text=left).grid(row=r, column=0, sticky="w")
                    wide = len(left) + len(right) > 30  # too wide: value on its own line
                    r += wide
                    ttk.Label(box, text=right, font=theme.NUM, anchor="e",
                              foreground=color or P["text"]).grid(
                        row=r, column=0 if wide else 1, columnspan=2 if wide else 1,
                        sticky="e")
                    r += 1
            row += 1

        def button(text: str, cmd: Callable[[], None]) -> None:
            nonlocal row
            ttk.Button(inner, text=text, command=cmd).grid(row=row, column=0, sticky="ew",
                                                           pady=(0, 6))
            row += 1

        if app.mechanism:
            ttk.Label(inner, text="Unstable structure", foreground=P["danger"],
                      font=theme.UI_BOLD).grid(row=row, column=0, sticky="w")
            ttk.Label(inner, text="The truss can move without stretching any element:\n"
                      + "\n".join(app.mechanism.unstable_dofs)
                      + "\nAdd an element or a support.", wraplength=app.px(250),
                      justify="left").grid(row=row + 1, column=0, sticky="w", pady=(2, 8))
            row += 2
            button("Back to the model", lambda: app.set_tab("Model"))
            return
        if not res:
            ttk.Label(inner, text="No results yet. Finish the model and press Run analysis.",
                      wraplength=app.px(250), justify="left").grid(row=row, column=0,
                                                                   sticky="w")
            row += 1
            button("Back to the model", lambda: app.set_tab("Model"))
            return
        units = {"Largest tension": u.force, "Largest compression": u.force,
                 "Largest displacement": u.length, "Highest utilisation": ""}
        section(f"Key results · {res.load_title}", [
            (f"{what}, {'N' if 'displacement' in what else 'E'}{k}",
             f"{v:.0%}" if what == "Highest utilisation" else f"{num(v)} {units[what]}",
             theme.check_color(v) if what == "Highest utilisation" else
             P["tension"] if "tension" in what else
             P["compression"] if "compression" in what else "")
            for what, k, v in res.key_results()])
        if res.utilisation:
            section(f"Utilisation to {t.design_code}: N/(χ·A·fy), Euler, KL/r"
                    if t.design_code else "Utilisation: worst of |σ|/σ_allow and |P|/P_cr",
                    [(f"E{k} {'FAILS' if (r := res.check_ratio(k) or 0.0) > 1 else 'ok'}",
                      f"{r:.0%}", theme.check_color(r)) for k in res.utilisation])
        if res.envelope:
            section(f"Envelope: max / min P [{u.force}]",
                    [(f"E{k}", f"{num(e.p_max)} / {num(e.p_min)}",
                      theme.check_color(e.ratio) if res.utilisation else "")
                     for k, e in res.envelope.items()])
        too = [(k, lam, lim) for k, (lam, lim) in res.slenderness.items() if lam > lim]
        section("Slenderness KL/r (200 compression, 300 tension)",
                [(f"E{k} too slender", f"{num(lam)} > {num(lim)}", P["danger"])
                 for k, lam, lim in too]
                or [("All elements", f"≤ limit (max {num(max(
                    (v[0] for v in res.slenderness.values()), default=0))})", "")])
        if (d := res.deflection):
            section(f"Deflection [{u.length}]",
                    [(f"Largest |v|, N{d[2]}", num(d[0]), theme.check_color(d[0] / d[1])),
                     (f"Allowed span/{num(t.defl_limit or 0)}", num(d[1]), "")])
        _rows, total_L, total_W = member_list(t)
        section("Member list", [("Total length", f"{num(total_L)} {u.length}", ""),
                                ("Total weight", f"{num(total_W)} {u.force}"
                                 if total_W is not None else "set γ", "")])
        if t.allowable:
            ttk.Button(inner, text="Auto-size members", style="Primary.TButton",
                       command=app.auto_size).grid(row=row, column=0, sticky="ew",
                                                   pady=(0, 8))
            row += 1
        section(f"Nodal displacements (u, v) [{u.length}]",
                [(f"Node {k}", f"{num(a)}, {num(b)}", "") for k, (a, b) in res.u.items()])
        section(f"Element force P [{u.force}] and stress σ [{u.stress}]",
                [(f"E{k} {state(p).lower()}", f"{num(p)} · {num(res.sigma[k])}",
                  P["tension"] if p > 0 else P["compression"] if p < 0 else P["text2"])
                 for k, p in res.P.items()])
        if res.buckling:
            section(f"Buckling: P_cr [{u.force}] · |P| / P_cr",
                    [(f"E{k} {'BUCKLES' if ratio >= 1 else 'ok'}",
                      f"{num(pcr)} · {ratio:.0%}",
                      P["danger"] if ratio >= 1 else "")
                     for k, (pcr, ratio) in res.buckling.items()])
        section(f"Support reactions (Rx, Ry) [{u.force}]",
                [(f"Node {k} · {t.node(k).support.label.lower()}", f"{num(a)}, {num(b)}", "")
                 for k, (a, b) in res.R.items()])
        section("Checks", [("Equilibrium residual", num(res.residual), ""),
                           ("Structure", res.determinacy.replace("Statically ", ""), ""),
                           ("cond(K_ff)", num(res.cond), "")])
        button("Open the stiffness matrix", lambda: app.set_tab("Stiffness matrix"))
        button("Open the report", lambda: app.set_tab("Report"))
        ttk.Button(inner, text="⤓  Export PDF report…", style="Primary.TButton",
                   command=app.export_pdf).grid(row=row, column=0, sticky="ew")


class _TextPanel(StepPanel):
    def build(self) -> None:
        self.text = tk.Text(self.body, wrap="none", height=10)
        ys = ttk.Scrollbar(self.body, orient="vertical", command=self.text.yview)
        xs = ttk.Scrollbar(self.body, orient="horizontal", command=self.text.xview)
        self.text.configure(yscrollcommand=ys.set, xscrollcommand=xs.set)
        self.text.grid(row=0, column=0, sticky="nsew")
        ys.grid(row=0, column=1, sticky="ns")
        xs.grid(row=1, column=0, sticky="ew")

    def show(self, content: str) -> None:
        theme.style_text(self.text)
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", content)
        self.text.configure(state="disabled")


class ReportPanel(_TextPanel):
    title = "Report"
    subtitle = ("Export a PDF report for printing or handing in. Below is a plain-text "
                "preview; the CSV holds every table for a spreadsheet.")

    def build(self) -> None:
        top = ttk.Frame(self.body)
        top.grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 8))
        ttk.Button(top, text="⤓  Export PDF report…", style="Primary.TButton",
                   command=self.app.export_pdf).grid(row=0, column=0)
        ttk.Label(top, text="Summary, drawing, input, results and every stiffness matrix, "
                            "on A4 pages.", style="Secondary.TLabel").grid(row=0, column=1,
                                                                          padx=10)
        holder = ttk.Frame(self.body)
        holder.grid(row=1, column=0, columnspan=2, sticky="nsew")
        holder.columnconfigure(0, weight=1)
        holder.rowconfigure(0, weight=1)
        self.body.rowconfigure(0, weight=0)
        self.body.rowconfigure(1, weight=1)
        body, self.body = self.body, holder
        super().build()
        self.body = body
        f = ttk.Frame(self.body)
        f.grid(row=2, column=0, columnspan=2, sticky="w", pady=(8, 0))
        for k, (label, cmd) in enumerate((
            ("Copy report", lambda: self.copy("report")),
            ("Copy CSV", lambda: self.copy("csv")),
            ("Save report…", lambda: self.save("report")),
            ("Save CSV…", lambda: self.save("csv")),
            ("Export Excel…", self.app.export_xlsx),
            ("Save plot…", self.app.save_plot),
            ("Save project…", self.app.save_as),
        )):
            ttk.Button(f, text=label, command=cmd).grid(row=0, column=k, padx=(0, 6))

    def refresh(self) -> None:
        res = self.app.result
        self.show(res.report if res else "Run the analysis to build the report.")

    def copy(self, what: str) -> None:
        res = self.app.result
        if not res:
            self.app.toast("Run the analysis first.")
            return
        self.clipboard_clear()
        self.clipboard_append(res.report if what == "report" else res.csv)
        self.app.toast("Copied the report." if what == "report" else "Copied the CSV.")

    def save(self, what: str) -> None:
        res = self.app.result
        if not res:
            self.app.toast("Run the analysis first.")
            return
        ext = ".txt" if what == "report" else ".csv"
        from .files import ask_save, export_name
        path = ask_save(self, ext,
                        [("Text", "*.txt")] if what == "report" else [("CSV", "*.csv")],
                        export_name(self.app.truss.name, ext,
                                    "report" if what == "report" else "tables"))
        if path:
            with open(path, "w", encoding="utf-8", newline="") as f:
                f.write(res.report if what == "report" else res.csv)
            self.app.toast(f"Saved {path}")


WIDE_PANELS: dict[str, type[Any]] = {"Stiffness matrix": StiffnessPanel,
                                     "Report": ReportPanel}

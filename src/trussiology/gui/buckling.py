"""Buckling modes: the lowest load factors of the analysed loads. A mode is drawn on the
canvas and swings there (the results tables keep the analysed loads)."""

from __future__ import annotations

import tkinter as tk
from tkinter import messagebox, ttk
from typing import TYPE_CHECKING

from ..core.formatting import num
from ..core.results import SolveError
from ..core.stability import Mode, buckling_modes

if TYPE_CHECKING:
    from .app import MainWindow


class BucklingWindow(tk.Toplevel):
    def __init__(self, app: MainWindow) -> None:
        super().__init__(app)
        self.app = app
        self.title("Buckling modes")
        self.transient(app)
        try:
            self.modes = buckling_modes(app.truss, 3)
        except SolveError as exc:
            messagebox.showerror("Buckling modes", str(exc), parent=app)
            self.destroy()
            return
        body = ttk.Frame(self, padding=12)
        body.pack(fill="both", expand=True)
        ttk.Label(body, style="Secondary.TLabel", wraplength=420, text=(
            "The structure buckles when the analysed loads are multiplied by λ. Mode shapes "
            "are drawn on the canvas and swing there; the tables keep the analysed loads.")
        ).pack(anchor="w")
        if not self.modes:
            ttk.Label(body, text="No buckling: no element is in compression under these "
                                  "loads.").pack(anchor="w", pady=8)
        for k, mode in enumerate(self.modes, 1):
            row = ttk.Frame(body)
            row.pack(fill="x", pady=2)
            ttk.Label(row, text=f"Mode {k}     λ = {num(mode.load_factor)}").pack(side="left")
            ttk.Button(row, text="Show mode", command=lambda m=mode, n=k: self._show(m, n)
                       ).pack(side="right")
        ttk.Button(body, text="Close", command=self.destroy).pack(anchor="e", pady=(12, 0))

    def _show(self, mode: Mode, number: int) -> None:
        self.app.show_mode(mode, number)

"""Right-aligned monospace number entry with a unit suffix and an inline error message."""

from __future__ import annotations

import math
import tkinter as tk
from collections.abc import Callable
from tkinter import ttk

from ...core.formatting import num, parse_num
from .. import theme


class NumberField(ttk.Frame):
    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        unit: str = "",
        on_commit: Callable[[float], None] | None = None,
        positive: bool = False,
        width: int = 14,
    ) -> None:
        super().__init__(parent)
        self.on_commit = on_commit
        self.positive = positive
        self._shown = ""
        self.columnconfigure(1, weight=1)
        self.label = ttk.Label(self, text=label, width=6)
        self.label.grid(row=0, column=0, sticky="w")
        self.var = tk.StringVar()
        self.entry = ttk.Entry(self, textvariable=self.var, justify="right", width=width,
                               font=theme.NUM)
        self.entry.grid(row=0, column=1, sticky="ew")
        self.unit = ttk.Label(self, text=unit, style="Secondary.TLabel", width=6)
        self.unit.grid(row=0, column=2, sticky="w", padx=(4, 0))
        self.line = tk.Frame(self, height=1, background=theme.P["panel"])
        self.line.grid(row=1, column=1, sticky="ew")
        self.msg = ttk.Label(self, text="", style="Error.TLabel")
        self.entry.bind("<Return>", lambda e: self.commit())
        self.entry.bind("<FocusOut>", lambda e: self.commit())
        self.entry.bind("<Escape>", lambda e: self.set(self._value))
        self._value: float | None = None
        # accessible name: tooltip-like description through the label text
        self.entry.configure(takefocus=True)

    def set(self, value: float | None, unit: str | None = None) -> None:
        self._value = value
        self._shown = "" if value is None else num(value)
        self.var.set(self._shown)
        if unit is not None:
            self.unit.configure(text=unit)
        self._error(None)

    def get(self) -> float | None:
        """The parsed value, or None (and the error shown) if the text is invalid."""
        try:
            v = parse_num(self.var.get())
        except ValueError:
            self._error("Enter a number, for example 12.5 or 3e7.")
            return None
        if self.positive and v <= 0:
            self._error("Must be greater than 0.")
            return None
        if not math.isfinite(v):
            self._error("Enter a finite number.")
            return None
        self._error(None)
        return v

    def changed(self) -> bool:
        return self.var.get().strip() != self._shown

    def commit(self) -> None:
        if not self.changed():
            self._error(None)
            return
        v = self.get()
        if v is not None and self.on_commit is not None:
            self._shown = self.var.get().strip()
            self.on_commit(v)

    def _error(self, text: str | None) -> None:
        if text:
            self.line.configure(background=theme.P["danger"], height=2)
            self.msg.configure(text=text)
            self.msg.grid(row=2, column=0, columnspan=3, sticky="w")
        else:
            self.line.configure(background=theme.P["panel"], height=1)
            self.msg.grid_remove()

    def focus_field(self) -> None:
        self.entry.focus_set()
        self.entry.select_range(0, "end")

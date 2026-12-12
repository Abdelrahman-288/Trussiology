"""Small editing widgets for the step tables: number cells, node pickers, row lists, scrolling."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Hashable, Sequence
from tkinter import ttk
from typing import Any

from ...core.formatting import num, parse_num
from .. import theme


def _has_focus(w: tk.Misc) -> bool:
    try:
        return w.focus_get() is w
    except (KeyError, tk.TclError):  # focus inside a combobox popdown
        return False


class Cell(ttk.Entry):
    """Right-aligned number entry. Commits on Enter or leaving the field, only if changed."""

    def __init__(self, parent: tk.Misc, on_commit: Callable[[Any], None], width: int = 8,
                 positive: bool = False, blank: bool = False) -> None:
        self.var = tk.StringVar()
        super().__init__(parent, textvariable=self.var, width=width, justify="right",
                         font=theme.NUM)
        self.on_commit = on_commit
        self.positive = positive
        self.blank = blank  # an empty field commits None
        self.shown = ""
        self.bind("<Return>", lambda e: self.commit())
        self.bind("<FocusOut>", lambda e: self.commit())
        self.bind("<Escape>", lambda e: self.var.set(self.shown))

    def set(self, value: float | None) -> None:
        if _has_focus(self):
            return
        self.shown = "" if value is None else num(value)
        self.var.set(self.shown)
        self.configure(style="TEntry")

    def commit(self) -> None:
        text = self.var.get().strip()
        if text == self.shown:
            return
        if self.blank and not text:
            self.configure(style="TEntry")
            self.shown = ""
            self.on_commit(None)
            return
        try:
            value = parse_num(text)
            if self.positive and value <= 0:
                raise ValueError
        except ValueError:
            self.configure(style="Bad.TEntry")
            return
        self.configure(style="TEntry")
        self.shown = text
        self.on_commit(value)


class NodeCombo(ttk.Combobox):
    def __init__(self, parent: tk.Misc, on_pick: Callable[[int], None], width: int = 5) -> None:
        super().__init__(parent, width=width, state="readonly", font=theme.UI)
        self.bind("<<ComboboxSelected>>", lambda e: on_pick(int(self.get())))

    def show(self, ids: Sequence[int], current: int | None) -> None:
        self.configure(values=[str(i) for i in ids])
        self.set("" if current is None else str(current))


class Rows(ttk.Frame):
    """A list of row widgets, rebuilt only when the set of keys changes (keeps focus)."""

    def __init__(self, parent: tk.Misc, build: Callable[[ttk.Frame, Any], Any],
                 update: Callable[[Any, Any], None]) -> None:
        super().__init__(parent)
        self.build = build
        self.update_row = update
        self.columnconfigure(0, weight=1)
        self.rows: dict[Hashable, Any] = {}

    def sync(self, keys: Sequence[Hashable]) -> None:
        if list(keys) != list(self.rows):
            for w in self.winfo_children():
                w.destroy()
            self.rows = {}
            for k, key in enumerate(keys):
                f = ttk.Frame(self, padding=(0, 3))
                f.grid(row=k, column=0, sticky="ew")
                self.rows[key] = self.build(f, key)
        for key in keys:
            self.update_row(self.rows[key], key)


class ScrollFrame(ttk.Frame):
    """Vertical scrolling container: put children in .inner."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent)
        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.bar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.inner = ttk.Frame(self.canvas)
        self.inner.columnconfigure(0, weight=1)
        self._win = self.canvas.create_window(0, 0, window=self.inner, anchor="nw")
        self.canvas.configure(yscrollcommand=self.bar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.bar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.inner.bind("<Configure>", lambda e: self._resize())
        self.canvas.bind("<Configure>", lambda e: self._resize())
        self.bind("<Enter>", lambda e: self.bind_all("<MouseWheel>", self._wheel))
        self.bind("<Leave>", lambda e: self.unbind_all("<MouseWheel>"))

    def _resize(self) -> None:
        self.canvas.configure(background=theme.P["panel"],
                              scrollregion=(0, 0, self.inner.winfo_reqwidth(),
                                            self.inner.winfo_reqheight()))
        self.canvas.itemconfigure(self._win, width=self.canvas.winfo_width())
        if self.inner.winfo_reqheight() > self.canvas.winfo_height() > 1:
            self.bar.grid()
        else:
            self.bar.grid_remove()

    def _wheel(self, e: tk.Event) -> None:  # type: ignore[type-arg]
        if self.inner.winfo_reqheight() > self.canvas.winfo_height():
            self.canvas.yview_scroll(-1 if e.delta > 0 else 1, "units")


class IconButton(tk.Frame):
    """Toolbar button: a large icon above a short label. Click or Enter/Space activates it."""

    def __init__(self, parent: tk.Misc, icon: str, text: str,
                 command: Callable[[], object]) -> None:
        super().__init__(parent, highlightthickness=1, takefocus=True, cursor="hand2")
        self.command = command
        self.on = False
        self.icon = tk.Label(self, text=icon, font=theme.ICON)
        self.text = tk.Label(self, text=text, font=theme.CAPTION)
        self.icon.pack(padx=10, pady=(3, 0))
        self.text.pack(padx=10, pady=(0, 3))
        for w in (self, self.icon, self.text):
            w.bind("<Button-1>", lambda e: self.command())
            w.bind("<Enter>", lambda e: self._paint(hover=True))
            w.bind("<Leave>", lambda e: self._paint())
        self.bind("<Return>", lambda e: self.command())
        self.bind("<space>", lambda e: self.command())
        self._paint()

    def set(self, text: str | None = None, on: bool | None = None) -> None:
        if text is not None:
            self.text.configure(text=text)
        if on is not None:
            self.on = on
        self._paint()

    def _paint(self, hover: bool = False) -> None:
        P = theme.P
        bg = P["accent_wash"] if self.on else P["hover"] if hover else P["chrome"]
        fg = P["accent"] if self.on else P["text"]
        self.configure(background=bg, highlightbackground=P["accent"] if self.on else bg,
                       highlightcolor=P["accent"])
        for w in (self.icon, self.text):
            w.configure(background=bg, foreground=fg)

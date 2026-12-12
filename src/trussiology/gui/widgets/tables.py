"""Sortable tables and the issue list."""

from __future__ import annotations

import tkinter as tk
from collections.abc import Callable, Sequence
from tkinter import ttk

from ...core.validation import Issue, Severity
from .. import theme


class Table(ttk.Frame):
    """Treeview with sortable headers. Numeric columns are right-aligned."""

    def __init__(self, parent: tk.Misc, columns: Sequence[tuple[str, int, bool]],
                 height: int = 6) -> None:
        super().__init__(parent)
        names = [c[0] for c in columns]
        self.tree = ttk.Treeview(self, columns=names, show="headings", height=height,
                                 selectmode="browse")
        for name, width, numeric in columns:
            self.tree.heading(name, text=name, command=lambda n=name: self.sort(n))
            self.tree.column(name, width=width, minwidth=30, stretch=True,
                             anchor="e" if numeric else "w")
        bar = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=bar.set)
        self.tree.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.raw: dict[str, tuple[object, ...]] = {}
        self._sort: tuple[str, bool] | None = None
        self.tree.tag_configure("hover", background=theme.P["hover"])
        self.tree.bind("<Motion>", self._hover)
        self.tree.bind("<Leave>", lambda e: self._hover(None))
        self._hovered = ""

    def fill(self, rows: Sequence[tuple[str, Sequence[str], Sequence[object], str]]) -> None:
        """rows: (iid, shown values, raw values for sorting, tag)."""
        keep = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.raw.clear()
        for iid, shown, raw, tag in rows:
            self.tree.insert("", "end", iid=iid, values=list(shown), tags=(tag,) if tag else ())
            self.raw[iid] = tuple(raw)
        for t, color in (("Tension", theme.P["tension"]), ("Compression", theme.P["danger"]),
                         ("error", theme.P["danger"])):
            self.tree.tag_configure(t, foreground=color)
        self.tree.tag_configure("hover", background=theme.P["hover"])
        if self._sort:
            col, rev = self._sort
            self._apply_sort(col, rev)
        sel = [i for i in keep if self.tree.exists(i)]
        if sel:
            self.tree.selection_set(sel)

    def sort(self, col: str) -> None:
        rev = bool(self._sort and self._sort[0] == col and not self._sort[1])
        self._sort = (col, rev)
        self._apply_sort(col, rev)

    def _apply_sort(self, col: str, rev: bool) -> None:
        k = list(self.tree["columns"]).index(col)
        items = sorted(self.raw, key=lambda i: (str(type(self.raw[i][k])), self.raw[i][k]),
                       reverse=rev)
        for pos, iid in enumerate(items):
            self.tree.move(iid, "", pos)

    def _hover(self, event: tk.Event | None) -> None:  # type: ignore[type-arg]
        row = self.tree.identify_row(event.y) if event else ""
        if row == self._hovered:
            return
        if self._hovered and self.tree.exists(self._hovered):
            tags = [t for t in self.tree.item(self._hovered, "tags") if t != "hover"]
            self.tree.item(self._hovered, tags=tags)
        if row:
            self.tree.item(row, tags=[*self.tree.item(row, "tags"), "hover"])
        self._hovered = row

    def select(self, iid: str | None) -> None:
        if iid and self.tree.exists(iid):
            self.tree.selection_set(iid)
            self.tree.see(iid)
        else:
            self.tree.selection_remove(self.tree.selection())

    def selected(self) -> str | None:
        sel = self.tree.selection()
        return sel[0] if sel else None


class IssueList(ttk.Frame):
    """Rows of icon, message and a 'Go to' link."""

    def __init__(self, parent: tk.Misc, go_to: Callable[[Issue], None], wrap: int = 200) -> None:
        super().__init__(parent)
        self.go_to = go_to
        self.wrap = wrap
        self.columnconfigure(1, weight=1)

    def show(self, issues: Sequence[Issue]) -> None:
        for w in self.winfo_children():
            w.destroy()
        if not issues:
            ttk.Label(self, text="No issues.", style="Secondary.TLabel").grid(row=0, column=0,
                                                                              sticky="w")
            return
        for k, issue in enumerate(issues):
            err = issue.severity == Severity.ERROR
            icon = ttk.Label(self, text="✕" if err else "!", width=2,
                             foreground=theme.P["danger"] if err else theme.P["warning"],
                             font=theme.UI_BOLD)
            icon.grid(row=k, column=0, sticky="nw", pady=2)
            ttk.Label(self, text=issue.message, wraplength=self.wrap).grid(
                row=k, column=1, sticky="w", pady=2)
            ttk.Button(self, text="Go to", style="Link.TButton",
                       command=lambda i=issue: self.go_to(i)).grid(row=k, column=2, sticky="ne")

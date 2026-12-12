"""Import nodes or elements from cells copied in Excel, or from a CSV file."""

from __future__ import annotations

import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import TYPE_CHECKING

from ..core.model import Truss
from ..core.table_import import ImportProblem, members_from_text, nodes_from_text
from . import theme

if TYPE_CHECKING:
    from .app import MainWindow

HELP = {
    "nodes": "One node per row: x, y   or   id, x, y",
    "elements": "One element per row: i, j   or   id, i, j   (E, A may follow; "
                "otherwise the defaults are used)",
}


class ImportDialog(tk.Toplevel):
    def __init__(self, app: MainWindow, kind: str) -> None:
        super().__init__(app)
        self.app, self.kind = app, kind
        self.title(f"Import {kind}")
        self.transient(app)
        self.configure(background=theme.P["panel"])
        f = ttk.Frame(self, padding=14)
        f.grid(sticky="nsew")
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)
        f.columnconfigure(0, weight=1)
        f.rowconfigure(2, weight=1)
        ttk.Label(f, text=f"Paste {kind} copied from Excel, or open a CSV file.",
                  style="Heading.TLabel").grid(row=0, column=0, columnspan=3, sticky="w")
        ttk.Label(f, text=HELP[kind] + ". Header rows are skipped.",
                  style="Secondary.TLabel").grid(row=1, column=0, columnspan=3, sticky="w",
                                                 pady=(2, 6))
        self.text = tk.Text(f, width=60, height=14, font=theme.NUM, undo=True,
                            background=theme.P["field"], foreground=theme.P["text"],
                            insertbackground=theme.P["text"], relief="solid", borderwidth=1)
        self.text.grid(row=2, column=0, columnspan=3, sticky="nsew")
        try:
            clip = app.clipboard_get()
            if any(ch.isdigit() for ch in clip) and len(clip) < 200_000:
                self.text.insert("1.0", clip)
        except tk.TclError:
            pass  # empty or non-text clipboard
        self.problem = ttk.Label(f, text="", foreground=theme.P["danger"], wraplength=520)
        self.problem.grid(row=3, column=0, columnspan=3, sticky="w", pady=(6, 0))
        ttk.Button(f, text="Open CSV file…", style="PanelGhost.TButton",
                   command=self.open_file).grid(row=4, column=0, sticky="w", pady=(8, 0))
        ttk.Button(f, text="Cancel", command=self.destroy).grid(row=4, column=1, sticky="e",
                                                               padx=6, pady=(8, 0))
        ttk.Button(f, text="Import", style="Primary.TButton",
                   command=self.do_import).grid(row=4, column=2, sticky="e", pady=(8, 0))
        self.bind("<Escape>", lambda e: self.destroy())
        self.text.focus_set()

    def open_file(self) -> None:
        path = filedialog.askopenfilename(parent=self, filetypes=[
            ("CSV or text", "*.csv *.txt *.tsv"), ("All files", "*.*")])
        if path:
            try:
                data = Path(path).read_text(encoding="utf-8-sig")
            except (OSError, UnicodeDecodeError) as exc:
                self.problem.configure(text=f"Cannot read the file: {exc}")
                return
            self.text.delete("1.0", "end")
            self.text.insert("1.0", data)

    def do_import(self) -> None:
        text = self.text.get("1.0", "end")
        app = self.app
        try:
            if self.kind == "nodes":
                items = nodes_from_text(app.truss, text)
            else:
                items = members_from_text(app.truss, text, app.default_E, app.default_A)
        except ImportProblem as exc:
            self.problem.configure(text=str(exc) + " Nothing was imported.")
            return

        def add(t: Truss) -> None:
            (t.nodes if self.kind == "nodes" else t.members).extend(items)  # type: ignore[arg-type]
        app.edit(add, f"import {len(items)} {self.kind}")
        app.toast(f"Imported {len(items)} {self.kind}.")
        self.destroy()

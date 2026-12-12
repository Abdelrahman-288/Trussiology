"""File work of the main window: new, open, save, recovery, recent files, PDF, DXF."""

from __future__ import annotations

import datetime
import json
import logging
import os
import re
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

from .. import config
from ..core.dxf import from_dxf, to_dxf
from ..core.model import Truss
from ..core.xlsx import sheets as xlsx_sheets
from ..core.xlsx import write_xlsx
from ..persistence.project_file import ProjectFileError, load, save
from ..resources import resource_path
from . import theme

log = logging.getLogger(__name__)
PDF_PARTS = ("input", "results", "members", "method")  # keys of report_pdf.PARTS

AUTOSAVE_MS = 60_000
NEW_NAME = "New project"  # shown until the project is saved under a file name
USER_NAME = "Wageed"  # default name in the welcome at start-up; More > Change name
FILETYPES = [("Trussiology project", "*.truss"), ("Older project (JSON)", "*.json"),
             ("All files", "*.*")]


def export_name(truss_name: str, ext: str, what: str = "") -> str:
    """'Pratt footbridge – report – 2026-12-12.pdf': name, what, today; safe for Windows."""
    base = re.sub(r'[<>:"/\\|?*]', "", truss_name).strip() or "Truss"
    parts = [base, what, f"{datetime.date.today():%Y-%m-%d}"]
    return " – ".join(p for p in parts if p) + ext


def ask_save(parent: tk.Misc, ext: str, filetypes: list[tuple[str, str]],
             initialfile: str) -> str:
    """Save dialog that starts in the folder used last (kept in settings.json)."""
    path = filedialog.asksaveasfilename(
        parent=parent, defaultextension=ext, initialfile=initialfile, filetypes=filetypes,
        initialdir=config.get_setting("last_dir", "") or None)
    if path:
        config.set_setting("last_dir", str(Path(path).parent))
    return path


def ask_open(parent: tk.Misc, filetypes: list[tuple[str, str]]) -> str:
    path = filedialog.askopenfilename(parent=parent, filetypes=filetypes,
                                      initialdir=config.get_setting("last_dir", "") or None)
    if path:
        config.set_setting("last_dir", str(Path(path).parent))
    return path


class FilesMixin:
    """Mixed into MainWindow; uses its state (truss, path, dirty, canvas…)."""

    def confirm_discard(self) -> bool:
        if not self.dirty:
            return True
        answer = messagebox.askyesnocancel(
            "Unsaved changes", f"Save changes to {self.display_name}?", parent=self)
        if answer is None:
            return False
        return self.save() if answer else True

    def load_truss(self, truss: Truss, path: Path | None, name: str) -> None:
        self.truss = truss
        self.path = path
        self.display_name = name
        self.result = None
        self.mechanism = None
        self.input_error = False
        self.selection = None
        self.dirty = False
        self.history.clear()
        if truss.members:
            self.default_E, self.default_A = truss.members[0].E, truss.members[0].A
        else:
            self.default_E, self.default_A = truss.units.default_E, truss.units.default_A
        self.canvas.chain = None
        self.canvas.picked = set()
        self.canvas.fit()
        if self.tab != "Model":
            self.set_tab("Model")
        else:
            self._build_panel()
            self.refresh()

    def _autosave(self) -> None:
        """Every minute, keep a copy of unsaved work in the app data folder."""
        if self.dirty and self.truss.nodes:
            try:
                rf = config.recovery_file()
                rf.parent.mkdir(parents=True, exist_ok=True)
                save(self.truss, rf)
                config.recovery_meta().write_text(json.dumps(
                    {"path": str(self.path) if self.path else None,
                     "name": self.display_name}), encoding="utf-8")
            except OSError:
                log.warning("Autosave failed", exc_info=True)
        self.after(AUTOSAVE_MS, self._autosave)

    def clear_recovery(self) -> None:
        for f in (config.recovery_file(), config.recovery_meta()):
            f.unlink(missing_ok=True)

    def offer_recovery(self) -> None:
        """At start-up: if the last session ended with unsaved work, offer it back."""
        rf = config.recovery_file()
        if not rf.is_file():
            return
        try:
            meta = json.loads(config.recovery_meta().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
        name = meta.get("name") or NEW_NAME
        if messagebox.askyesno("Restore unsaved work?",
                               f"Trussiology closed before \"{name}\" was saved.\n\n"
                               "Restore the unsaved work?", parent=self):
            try:
                truss = load(rf)
            except ProjectFileError as exc:
                messagebox.showerror("Cannot restore", str(exc), parent=self)
            else:
                path = Path(meta["path"]) if meta.get("path") else None
                self.load_truss(truss, path, name)
                self.dirty = True
                self.refresh()
        self.clear_recovery()

    def _fill_recent(self) -> None:
        m = self.recent_menu
        m.delete(0, "end")
        items = config.recent_files()
        for p in items:
            m.add_command(label=p, command=lambda p=p: self.confirm_discard() and
                          self.open_path(Path(p)))
        if not items:
            m.add_command(label="No recent projects", state="disabled")

    def new(self) -> None:
        if self.confirm_discard():
            self.load_truss(Truss(), None, NEW_NAME)
            self.set_step("Units")

    def open(self) -> None:
        if not self.confirm_discard():
            return
        path = ask_open(self, FILETYPES)
        if path:
            self.open_path(Path(path))

    def open_path(self, path: Path, example: bool = False) -> bool:
        try:
            truss = load(path)
        except ProjectFileError as exc:
            messagebox.showerror("Cannot open project", str(exc), parent=self)
            return False
        self.load_truss(truss, None if example else path,
                        path.name + (" (example)" if example else ""))
        if not example:
            config.add_recent(path)
        return True

    def open_example(self, name: str) -> None:
        if self.confirm_discard():
            self.open_path(resource_path("examples", name), example=True)

    def save(self) -> bool:
        if self.path is None:
            return self.save_as()
        try:
            save(self.truss, self.path)
        except OSError as exc:
            messagebox.showerror("Cannot save", f"{self.path}\n\n{exc}", parent=self)
            return False
        self.dirty = False
        self.display_name = self.path.name
        self.clear_recovery()
        config.add_recent(self.path)
        self._refresh_chrome()
        self.status_refresh()
        self.toast(f"Saved {self.path.name}")
        return True

    def save_as(self) -> bool:
        path = ask_save(self, ".truss", FILETYPES[:2],
                        re.sub(r'[<>:"/\\|?*]', "", self.truss.name) + ".truss")
        if not path:
            return False
        self.path = Path(path)
        return self.save()

    def save_plot(self) -> None:
        if not self.result:
            self.toast("Run the analysis first.")
            return
        path = ask_save(self, ".png", [("PNG image", "*.png"), ("SVG image", "*.svg"),
                                       ("PDF", "*.pdf")],
                        export_name(self.truss.name, ".png", "drawing"))
        if not path:
            return
        from ..plotting.truss_plot import figure  # matplotlib loads only when needed

        diagram = self.diagram.get() if self.result.diagrams else ""
        fig = figure(self.truss, self.result, self.deform_scale, self.show_labels.get(),
                     theme.LIGHT, diagram=diagram if diagram != "None" else "")
        fig.savefig(path, dpi=150)
        self.toast(f"Saved {Path(path).name}")

    def export_pdf(self) -> None:
        """Save the PDF report where the user picks, then open it in their PDF viewer."""
        if not self.result:
            self.run_analysis()  # export runs the analysis first if needed
            if not self.result:
                return
        path = ask_save(self, ".pdf", [("PDF document", "*.pdf")],
                        export_name(self.truss.name, ".pdf", "report"))
        if not path:
            return
        from ..plotting.report_pdf import write_pdf  # matplotlib loads only when needed

        self.configure(cursor="watch")
        self.update_idletasks()
        try:
            parts = {p for p in config.get_setting("report_parts", ",".join(PDF_PARTS)
                                                    ).split(",") if p in PDF_PARTS}
            write_pdf(self.truss, self.result, path, self.deform_scale,
                      config.get_setting("user_name", USER_NAME), parts,
                      config.get_setting("report_logo", ""))
        except OSError as exc:
            messagebox.showerror("Cannot save the PDF", f"{path}\n\n{exc}", parent=self)
            return
        finally:
            self.configure(cursor="")
        self.toast(f"Saved {Path(path).name}")
        try:
            os.startfile(path)  # type: ignore[attr-defined]  # Windows: open in the PDF viewer
        except (AttributeError, OSError):
            pass

    def export_xlsx(self) -> None:
        """One sheet per table, numbers as numbers."""
        if not self.result:
            self.run_analysis()
            if not self.result:
                return
        path = ask_save(self, ".xlsx", [("Excel workbook", "*.xlsx")],
                        export_name(self.truss.name, ".xlsx", "results"))
        if not path:
            return
        try:
            write_xlsx(path, xlsx_sheets(self.truss, self.result))
        except OSError as exc:
            messagebox.showerror("Cannot save the workbook", f"{path}\n\n{exc}", parent=self)
            return
        self.toast(f"Saved {Path(path).name}")
        try:
            os.startfile(path)  # type: ignore[attr-defined]
        except (AttributeError, OSError):
            pass

    def import_dxf(self) -> None:
        if not self.confirm_discard():
            return
        path = ask_open(self, [("DXF drawing", "*.dxf")])
        if not path:
            return
        try:
            t = from_dxf(Path(path).read_text(encoding="utf-8", errors="replace"),
                         self.default_E, self.default_A)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Cannot import the drawing", str(exc), parent=self)
            return
        units = self.truss.units
        self.load_truss(Truss(units=units), None, NEW_NAME)
        def fill(tr: Truss) -> None:
            tr.nodes, tr.members = t.nodes, t.members
        self.edit(fill, "import DXF")
        self.canvas.fit()
        self.toast(f"Imported {len(t.nodes)} nodes and {len(t.members)} elements "
                   f"(1 drawing unit = 1 {units.length}). Add supports and loads next.")

    def export_dxf(self) -> None:
        path = ask_save(self, ".dxf", [("DXF drawing", "*.dxf")],
                        export_name(self.truss.name, ".dxf"))
        if path:
            try:
                Path(path).write_text(to_dxf(self.truss), encoding="utf-8")
            except OSError as exc:
                messagebox.showerror("Cannot save the drawing", str(exc), parent=self)
                return
            self.toast(f"Saved {path}")

    def quit_app(self) -> None:
        if self.confirm_discard():
            self.clear_recovery()  # a clean exit: nothing to restore next time
            self.destroy()

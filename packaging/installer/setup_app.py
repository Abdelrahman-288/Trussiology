"""Trussiology-setup.exe: a one-file installer window (built by PyInstaller).

It carries Trussiology-windows.zip inside, unpacks it to a temporary folder and runs the
per-user install.ps1 from it: no administrator rights, nothing written outside the user's
own folders and registry hive.
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import threading
import tkinter as tk
import zipfile
from pathlib import Path
from tkinter import ttk

VERSION = "@VERSION@"  # filled in by build.ps1
DEST = Path(os.environ.get("LOCALAPPDATA", str(Path.home()))) / "Programs" / "Trussiology"
BG, FG, ACCENT, DIM = "#1e1e1e", "#e8e8e8", "#13855F", "#a0a0a0"


def bundled_zip() -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
    return base / "Trussiology-windows.zip"


def install() -> str | None:
    """Returns None on success, else the error text."""
    with tempfile.TemporaryDirectory(prefix="TrussiologySetup-") as work:
        with zipfile.ZipFile(bundled_zip()) as z:
            z.extractall(work)
        script = Path(work) / "Trussiology" / "install.ps1"
        run = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)],
            capture_output=True, text=True, creationflags=subprocess.CREATE_NO_WINDOW)
        if run.returncode:
            return (run.stderr or run.stdout).strip().splitlines()[0] if (
                run.stderr or run.stdout).strip() else f"install.ps1 exited with {run.returncode}"
    return None


class Setup(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("Trussiology setup")
        icon = Path(getattr(sys, "_MEIPASS", ".")) / "trussiology.png"
        if icon.exists():
            self.logo = tk.PhotoImage(file=str(icon))
            self.iconphoto(True, self.logo)
        self.configure(background=BG, padx=28, pady=24)
        self.resizable(False, False)
        s = ttk.Style(self)
        s.theme_use("clam")
        s.configure("TLabel", background=BG, foreground=FG, font=("Segoe UI", 10))
        s.configure("Head.TLabel", font=("Segoe UI", 18, "bold"))
        s.configure("Dim.TLabel", foreground=DIM, font=("Segoe UI", 9))
        s.configure("Go.TButton", background=ACCENT, foreground="white", borderwidth=0,
                    font=("Segoe UI", 10, "bold"), padding=(18, 7))
        s.map("Go.TButton", background=[("active", "#0f6b4c"), ("disabled", "#3a3a3a")])
        s.configure("TButton", background="#2d2d2d", foreground=FG, borderwidth=0,
                    font=("Segoe UI", 10), padding=(14, 7))
        s.map("TButton", background=[("active", "#3a3a3a")])
        s.configure("Horizontal.TProgressbar", background=ACCENT, troughcolor="#2d2d2d")
        ttk.Label(self, text="Trussiology", style="Head.TLabel").grid(sticky="w")
        ttk.Label(self, text=f"2D truss analysis · version {VERSION}",
                  style="Dim.TLabel").grid(sticky="w", pady=(0, 14))
        self.msg = ttk.Label(self, wraplength=420, justify="left", text=(
            "This installs Trussiology for your Windows user. No administrator rights and no "
            "Python are needed.\n\nIt adds a Start-menu shortcut, opens .truss projects with "
            "Trussiology, and can be removed from Settings > Apps > Installed apps."))
        self.msg.grid(sticky="w")
        ttk.Label(self, text=f"Installs to {DEST}", style="Dim.TLabel",
                  wraplength=420).grid(sticky="w", pady=(10, 0))
        self.bar = ttk.Progressbar(self, mode="indeterminate", length=420)
        self.bar.grid(pady=(16, 0))
        self.bar.grid_remove()
        row = ttk.Frame(self, style="TLabel")
        row.grid(sticky="e", pady=(18, 0))
        s.configure("TFrame", background=BG)
        row.configure(style="TFrame")
        self.cancel = ttk.Button(row, text="Cancel", command=self.destroy)
        self.cancel.grid(row=0, column=0, padx=(0, 8))
        self.go = ttk.Button(row, text="Install", style="Go.TButton", command=self.start)
        self.go.grid(row=0, column=1)
        self.go.focus_set()
        self.bind("<Return>", lambda e: self.go.invoke())

    def start(self) -> None:
        self.go.configure(state="disabled")
        self.cancel.configure(state="disabled")
        self.msg.configure(text="Installing…")
        self.bar.grid()
        self.bar.start(12)
        result: list[str | None] = []
        worker = threading.Thread(target=lambda: result.append(self._safe_install()),
                                  daemon=True)
        worker.start()
        self._wait(worker, result)

    @staticmethod
    def _safe_install() -> str | None:
        try:
            return install()
        except Exception as exc:  # noqa: BLE001  shown to the user, never swallowed
            return str(exc)

    def _wait(self, worker: threading.Thread, result: list[str | None]) -> None:
        if worker.is_alive():
            self.after(150, self._wait, worker, result)
            return
        self.bar.stop()
        self.bar.grid_remove()
        error = result[0] if result else "unknown error"
        self.cancel.configure(state="normal", text="Close")
        if error:
            self.msg.configure(text=f"Setup could not finish:\n\n{error}")
            self.go.configure(state="normal", text="Try again")
        else:
            self.msg.configure(text="Trussiology is installed. Find it in the Start menu, or "
                                    "start it now.")
            self.go.configure(state="normal", text="Start Trussiology", command=self.launch)

    def launch(self) -> None:
        subprocess.Popen([str(DEST / "Trussiology.exe")], cwd=str(DEST))
        self.destroy()


if __name__ == "__main__":
    Setup().mainloop()

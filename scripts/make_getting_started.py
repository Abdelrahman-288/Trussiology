"""Write docs/getting-started.pdf: one A4 page with a screenshot of the app.

Run from the repository: .venv\\Scripts\\python scripts\\make_getting_started.py
It opens the app for a moment to take the screenshot, so do not cover the window.
"""

from __future__ import annotations

import ctypes
import os
import tempfile
import textwrap
import time
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.image as mpimg  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from PIL import ImageGrab  # noqa: E402

from trussiology import __version__  # noqa: E402
from trussiology.resources import resource_path  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
GREEN, GREY = "#13855F", "#555555"

STEPS = [
    ("Units", "Name the truss, pick the units, and set E and A for new elements. "
              "Choose a material and a check (allowable stress or EN 1993-1-1) if you want them."),
    ("Nodes", "Press N and click on the drawing, or type x and y in the panel."),
    ("Elements", "Press M and click two nodes. Length and angle are worked out for you."),
    ("Supports", "Press S and click a node: pin, roller, inclined roller or spring. "
                 "A truss needs at least three restraints."),
    ("Loads", "Press L and click a node, then type the force and direction. Add load cases "
              "and a combination such as 1.35D + 1.5L."),
]
TIPS = [
    ("Fastest start", "⋯ More → Examples, or ⋯ More → New from template (Pratt, Howe, "
                      "Warren, Fink…)."),
    ("Run", "Run analysis (Ctrl+R). Problems are listed with the step that fixes them; "
            "nothing is ever changed for you."),
    ("Results", "Blue = tension, red = compression. ▶ Animate shows the load going on. "
                "The Stiffness matrix tab shows every step of the method."),
    ("Share", "Export PDF (choose sections in ⋯ More → Report options), Excel workbook or "
              "DXF. Files are named like “Pratt footbridge – report – 2026-12-12.pdf”."),
    ("Undo", "Ctrl+Z undoes any change, including Mirror, Repeat and Pre-camber."),
]
KEYS = [("Ctrl+N / O / S", "New, open, save"), ("Ctrl+Z / Ctrl+Y", "Undo, redo"),
        ("Ctrl+R or F5", "Run analysis"), ("V N M S L", "Select, Node, Element, Support, Load"),
        ("Wheel / right drag", "Zoom / pan"), ("Double-click", "Edit a node or element")]


def screenshot(path: Path) -> None:
    os.environ["APPDATA"] = tempfile.mkdtemp()  # a clean first run: no recent files
    ctypes.windll.shcore.SetProcessDpiAwareness(1)
    from trussiology.gui.app import MainWindow

    app = MainWindow()
    app.geometry("1366x728+0+0")
    app.attributes("-topmost", True)
    app.open_path(resource_path("examples", "example3.truss"), example=True)
    app.run_analysis()
    for _ in range(40):  # let the toast fade and the drawing settle
        app.update()
        time.sleep(0.1)
    x, y = app.winfo_rootx(), app.winfo_rooty()
    ImageGrab.grab((x, y, x + app.winfo_width(), y + app.winfo_height()),
                   all_screens=True).save(path)
    app.destroy()


def text_block(fig, top: float, title: str, rows: list[tuple[str, str]], numbered: bool,
               x0: float = 0.07, label_w: float = 0.17) -> float:
    fig.text(x0, top, title, fontsize=12, weight="bold", color=GREEN, va="top")
    y = top - 0.03
    for k, (head, body) in enumerate(rows, 1):
        lines = textwrap.wrap(body, 84)
        fig.text(x0, y, f"{k}. {head}" if numbered else head, fontsize=9, weight="bold",
                 va="top")
        fig.text(x0 + label_w, y, "\n".join(lines), fontsize=9, color="#222222", va="top",
                 linespacing=1.35)
        y -= 0.015 * len(lines) + 0.0065
    return y


def main() -> None:
    shot = Path(tempfile.mkdtemp()) / "app.png"
    screenshot(shot)
    fig = plt.figure(figsize=(8.27, 11.69))  # A4
    fig.text(0.07, 0.955, "Trussiology", fontsize=24, weight="bold", color=GREEN)
    fig.text(0.07, 0.932, f"Getting started  ·  version {__version__}", fontsize=11,
             color=GREY)
    fig.text(0.93, 0.955, "2D trusses by the direct stiffness method\nWorks offline · "
             "no licence key", fontsize=8.5, color=GREY, ha="right", va="top")
    ax = fig.add_axes((0.07, 0.615, 0.86, 0.305))
    ax.imshow(mpimg.imread(shot))
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_color("#cccccc")
    fig.text(0.5, 0.602, "The footbridge example after Run analysis: forces, utilisation "
             "to EN 1993-1-1 and the deformed shape.", fontsize=8, color=GREY, ha="center")
    y = text_block(fig, 0.575, "Build a truss in five steps", STEPS, numbered=True)
    y = text_block(fig, y - 0.012, "Then", TIPS, numbered=False)
    fig.text(0.07, y - 0.012, "Keyboard", fontsize=12, weight="bold", color=GREEN, va="top")
    y -= 0.042
    for k, (keys, what) in enumerate(KEYS):
        col, row = k % 2, k // 2
        fig.text(0.07 + col * 0.43, y - row * 0.021, keys, fontsize=8.5, family="monospace",
                 va="top")
        fig.text(0.25 + col * 0.40, y - row * 0.021, what, fontsize=8.5, va="top")
    fig.text(0.5, 0.03, "Full guide: docs/user-guide.md  ·  Every feature and how it was "
             "checked: docs/verification.md", fontsize=8, color=GREY, ha="center")
    out = ROOT / "docs" / "getting-started.pdf"
    fig.savefig(out)
    fig.savefig(out.with_suffix(".png"), dpi=110)
    print(f"Wrote {out}")


if __name__ == "__main__":
    main()

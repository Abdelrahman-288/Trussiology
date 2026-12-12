"""Palettes (dark/light) and ttk styles. Switching re-applies styles without a restart."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

DARK = {
    "canvas": "#1e1e1e", "panel": "#262626", "chrome": "#191919",
    "text": "#e8e8e8", "text2": "#a0a0a0",
    "accent": "#1D9E75", "tension": "#378ADD", "compression": "#E24B4A",
    "deformed": "#EF9F27", "load": "#7F77DD", "initial": "#878787",
    "success": "#639922", "warning": "#BA7517", "danger": "#E24B4A",
    # derived tones
    "border": "#3a3a3a", "hover": "#303030", "field": "#1e1e1e",
    "grid_minor": "#262626", "grid_major": "#333333",
    "tension_wash": "#0f1d2c", "danger_wash": "#2a1212", "zero_wash": "#2e2e2e",
    "accent_text": "#ffffff", "ring": "#ffffff",
    "accent_wash": "#13281f", "warning_wash": "#2b2110", "hint": "#2e2e2e",
    "metal": "#5d636b", "metal_edge": "#9aa1a9", "ground": "#2c2f33",
}
LIGHT = {  # the default: white panels around a soft grey drawing area
    "canvas": "#f7f8fa", "panel": "#ffffff", "chrome": "#ffffff",
    "text": "#1f2328", "text2": "#6b7280",
    "accent": "#13855F", "tension": "#185FA5", "compression": "#A32D2D",
    "deformed": "#BA7517", "load": "#534AB7", "initial": "#5E5E5E",
    "success": "#3B6D11", "warning": "#854F0B", "danger": "#A32D2D",
    "border": "#e3e5e8", "hover": "#eef1f4", "field": "#ffffff",
    "grid_minor": "#eceef1", "grid_major": "#d9dce1",
    "tension_wash": "#e3eefa", "danger_wash": "#fbe6e6", "zero_wash": "#ececec",
    "accent_text": "#ffffff", "ring": "#1f1f1f",
    "accent_wash": "#e6f4ee", "warning_wash": "#fbf0dc", "hint": "#2b2b2b",
    "metal": "#c5cad1", "metal_edge": "#7b838d", "ground": "#e8eaed",
}

P: dict[str, str] = dict(LIGHT)  # the live palette; widgets read it when drawing
mode = "light"

UI = ("Segoe UI", 10)
UI_BOLD = ("Segoe UI", 10, "bold")
HEADING = ("Segoe UI", 11, "bold")
TITLE = ("Segoe UI", 14, "bold")
ICON = ("Segoe UI Symbol", 16)
CAPTION = ("Segoe UI", 9)
NUM = ("Consolas", 10)
METRIC = ("Consolas", -18)  # negative size = pixels (16–18 px)


def apply(root: tk.Misc, new_mode: str) -> None:
    global mode
    mode = new_mode
    P.clear()
    P.update(DARK if new_mode == "dark" else LIGHT)
    tkfont.nametofont("TkDefaultFont").configure(family="Segoe UI", size=10)
    tkfont.nametofont("TkTextFont").configure(family="Segoe UI", size=10)
    s = ttk.Style(root)
    s.theme_use("clam")
    bg, fg = P["panel"], P["text"]
    s.configure(".", background=bg, foreground=fg, font=UI, bordercolor=P["border"],
                lightcolor=bg, darkcolor=bg, troughcolor=P["chrome"], focuscolor=P["accent"],
                fieldbackground=P["field"], insertcolor=fg, selectbackground=P["accent"],
                selectforeground=P["accent_text"])
    s.configure("TFrame", background=bg)
    s.configure("Chrome.TFrame", background=P["chrome"])
    s.configure("Canvas.TFrame", background=P["canvas"])
    s.configure("TLabel", background=bg, foreground=fg)
    s.configure("Chrome.TLabel", background=P["chrome"])
    s.configure("Title.TLabel", background=P["chrome"], font=TITLE)
    s.configure("TitleAccent.TLabel", background=P["chrome"], foreground=P["accent"],
                font=TITLE)
    s.configure("Heading.TLabel", font=HEADING)
    s.configure("Secondary.TLabel", foreground=P["text2"], font=CAPTION)
    s.configure("ChromeSecondary.TLabel", background=P["chrome"], foreground=P["text2"],
                font=CAPTION)
    s.configure("Num.TLabel", font=NUM, anchor="e")
    s.configure("Metric.TLabel", font=METRIC, anchor="e")
    s.configure("Error.TLabel", foreground=P["danger"], font=CAPTION)
    s.configure("Link.TLabel", foreground=P["accent"], font=UI_BOLD)
    s.configure("Banner.TFrame", background=P["danger_wash"])
    s.configure("Banner.TLabel", background=P["danger_wash"], foreground=P["danger"])
    s.configure("Toast.TLabel", background=P["text"], foreground=P["canvas"], padding=(12, 6))
    for name, color, wash in (("Tension", P["tension"], P["tension_wash"]),
                              ("Compression", P["danger"], P["danger_wash"]),
                              ("Zero", P["text2"], P["zero_wash"])):
        s.configure(f"{name}.Badge.TLabel", background=wash, foreground=color, padding=(6, 1))
    for name, color in (("Ready", P["text2"]), ("Edited", P["text"]),
                        ("Solved", P["success"]), ("Mechanism", P["danger"]),
                        ("Input error", P["danger"])):
        s.configure(f"{name}.Chip.TLabel", background=P["chrome"], foreground=color,
                    font=UI_BOLD, padding=(8, 2), relief="solid", borderwidth=1)

    s.configure("TButton", background=P["hover"], foreground=fg, padding=(10, 4),
                borderwidth=1, relief="flat", focusthickness=1)
    s.map("TButton", background=[("active", P["border"]), ("pressed", P["border"])])
    s.configure("Primary.TButton", background=P["accent"], foreground=P["accent_text"],
                font=UI_BOLD, bordercolor=P["accent"])
    s.map("Primary.TButton", background=[("active", P["accent"]), ("pressed", P["accent"])])
    for style, base in (("Ghost.TButton", P["chrome"]), ("PanelGhost.TButton", bg)):
        s.configure(style, background=base, foreground=fg, borderwidth=0, padding=(8, 4))
        s.map(style, background=[("active", P["hover"]), ("pressed", P["hover"])])
    s.configure("ToolActive.TButton", background=P["hover"], foreground=P["accent"],
                bordercolor=P["accent"], borderwidth=1, padding=(8, 4), font=UI_BOLD)
    s.map("ToolActive.TButton", background=[("active", P["hover"])])
    s.configure("Seg.TButton", background=P["chrome"], foreground=P["text2"], padding=(5, 3))
    s.configure("SegOn.TButton", background=P["hover"], foreground=P["accent"],
                bordercolor=P["accent"], padding=(4, 3), font=UI_BOLD)
    s.configure("Rail.TButton", background=P["chrome"], foreground=P["text2"], borderwidth=0,
                padding=(8, 4))
    s.map("Rail.TButton", background=[("active", P["hover"])])
    s.configure("RailOn.TButton", background=P["hover"], foreground=P["accent"], borderwidth=0,
                padding=(8, 4), font=UI_BOLD)
    s.configure("Link.TButton", background=bg, foreground=P["accent"], borderwidth=0,
                padding=(4, 0), font=UI_BOLD)
    s.map("Link.TButton", background=[("active", P["hover"])])

    s.configure("TEntry", fieldbackground=P["field"], foreground=fg, padding=(4, 3))
    s.configure("Bad.TEntry", fieldbackground=P["danger_wash"], foreground=fg,
                bordercolor=P["danger"], padding=(4, 3))
    s.configure("Info.TFrame", background=P["accent_wash"])
    s.configure("Info.TLabel", background=P["accent_wash"], foreground=fg)
    s.configure("Error.Issue.TFrame", background=P["danger_wash"])
    s.configure("Error.Issue.TLabel", background=P["danger_wash"], foreground=P["danger"])
    s.configure("Warning.Issue.TFrame", background=P["warning_wash"])
    s.configure("Warning.Issue.TLabel", background=P["warning_wash"], foreground=fg)
    for wash in ("Error", "Warning"):
        s.configure(f"{wash}.Link.TButton", background=P["danger_wash" if wash == "Error"
                                                          else "warning_wash"],
                    foreground=P["accent"], borderwidth=0, padding=(4, 0), font=UI_BOLD)
    s.configure("Next.TButton", background=P["accent_wash"], foreground=P["accent"],
                bordercolor=P["accent"], font=UI_BOLD, padding=(10, 4))
    s.map("Next.TButton", background=[("active", P["hover"])])
    s.configure("RowX.TButton", background=bg, foreground=P["text2"], borderwidth=0,
                padding=(4, 0))
    s.map("RowX.TButton", foreground=[("active", P["danger"])], background=[("active", bg)])
    for style in ("Ghost.TButton", "Rail.TButton", "RailOn.TButton", "ToolActive.TButton",
                  "Seg.TButton", "SegOn.TButton", "PanelGhost.TButton"):
        s.configure(style, width=0)  # size to the text, not clam's 11-character default
    s.configure("Gap.TFrame", background=P["border"])
    s.configure("Tree.Treeview", background=bg, fieldbackground=bg, rowheight=26,
                font=UI)
    s.configure("Step.TLabel", foreground=P["text2"], font=CAPTION)
    s.configure("TCombobox", fieldbackground=P["field"], foreground=fg, background=P["hover"],
                arrowcolor=fg, padding=(4, 3))
    s.map("TCombobox", fieldbackground=[("readonly", P["field"])],
          foreground=[("readonly", fg)])
    s.configure("TCheckbutton", background=bg, foreground=fg)
    s.map("TCheckbutton", background=[("active", bg)])
    s.configure("Chrome.TCheckbutton", background=P["chrome"], foreground=fg)
    s.map("Chrome.TCheckbutton", background=[("active", P["chrome"])])
    s.configure("Treeview", background=P["field"], fieldbackground=P["field"], foreground=fg,
                rowheight=28, font=UI, borderwidth=0)
    s.map("Treeview", background=[("selected", P["accent"])],
          foreground=[("selected", P["accent_text"])])
    s.configure("Treeview.Heading", background=P["panel"], foreground=P["text2"],
                font=CAPTION, relief="flat")
    s.map("Treeview.Heading", background=[("active", P["hover"])])
    s.configure("TNotebook", background=bg, borderwidth=0, tabmargins=(0, 0, 0, 0))
    s.configure("TNotebook.Tab", background=bg, foreground=P["text2"], padding=(10, 4),
                borderwidth=0)
    s.map("TNotebook.Tab", background=[("selected", P["hover"])],
          foreground=[("selected", P["accent"])])
    s.configure("Vertical.TScrollbar", background=P["hover"], arrowcolor=P["text2"])
    s.configure("TSeparator", background=P["border"])

    root.option_add("*TCombobox*Listbox.background", P["field"])
    root.option_add("*TCombobox*Listbox.foreground", fg)
    root.option_add("*TCombobox*Listbox.selectBackground", P["accent"])
    root.option_add("*TCombobox*Listbox.font", UI)
    if isinstance(root, tk.Tk):
        root.configure(background=P["chrome"])


def style_text(widget: tk.Text) -> None:
    widget.configure(background=P["field"], foreground=P["text"], insertbackground=P["text"],
                     selectbackground=P["accent"], font=NUM, relief="flat",
                     highlightthickness=1, highlightbackground=P["border"],
                     highlightcolor=P["accent"])


def check_color(ratio: float) -> str:
    """Utilisation colour: green up to 80 %, amber up to 100 %, red above."""
    return "#2E9E5B" if ratio <= 0.8 else "#E0A030" if ratio <= 1.0 else P["danger"]


def mix(c1: str, c2: str, t: float) -> str:
    """Blend two #rrggbb colours: t = 0 gives c1, t = 1 gives c2."""
    a = [int(c1[k:k + 2], 16) for k in (1, 3, 5)]
    b = [int(c2[k:k + 2], 16) for k in (1, 3, 5)]
    return "#" + "".join(f"{round(x + (y - x) * t):02x}" for x, y in zip(a, b, strict=True))

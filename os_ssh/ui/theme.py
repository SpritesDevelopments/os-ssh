"""
Theme engine for OS SSH.

Provides a colour palette and a function to apply it to ttk styles.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

# ------------------------------------------------------------------
# Colour palettes
# ------------------------------------------------------------------

DARK = {
    "bg":            "#1e1e2e",
    "bg_secondary":  "#282840",
    "bg_input":      "#313150",
    "fg":            "#cdd6f4",
    "fg_dim":        "#6c7086",
    "accent":        "#89b4fa",
    "accent_hover":  "#74c7ec",
    "green":         "#a6e3a1",
    "red":           "#f38ba8",
    "yellow":        "#f9e2af",
    "orange":        "#fab387",
    "border":        "#45475a",
    "selection":     "#45475a",
    "terminal_bg":   "#11111b",
    "terminal_fg":   "#cdd6f4",
}

LIGHT = {
    "bg":            "#eff1f5",
    "bg_secondary":  "#e6e9ef",
    "bg_input":      "#dce0e8",
    "fg":            "#4c4f69",
    "fg_dim":        "#9ca0b0",
    "accent":        "#1e66f5",
    "accent_hover":  "#2a6ef5",
    "green":         "#40a02b",
    "red":           "#d20f39",
    "yellow":        "#df8e1d",
    "orange":        "#fe640b",
    "border":        "#bcc0cc",
    "selection":     "#bcc0cc",
    "terminal_bg":   "#dce0e8",
    "terminal_fg":   "#4c4f69",
}

THEMES = {"dark": DARK, "light": LIGHT}


def get_palette(name: str = "dark") -> dict[str, str]:
    return THEMES.get(name, DARK)


# ------------------------------------------------------------------
# Apply theme to ttk + Tk widgets
# ------------------------------------------------------------------

def apply_theme(root: tk.Tk, palette: dict[str, str]) -> None:
    """Configure all ttk styles to match *palette*."""
    style = ttk.Style(root)
    style.theme_use("clam")

    c = palette  # shorthand

    style.configure(".", background=c["bg"], foreground=c["fg"],
                     borderwidth=0, focuscolor=c["accent"])

    style.configure("TFrame", background=c["bg"])
    style.configure("TLabel", background=c["bg"], foreground=c["fg"])

    style.configure("TEntry",
                     fieldbackground=c["bg_input"], foreground=c["fg"],
                     insertcolor=c["fg"])

    style.configure("TButton",
                     background=c["bg_secondary"], foreground=c["fg"],
                     padding=(10, 4))
    style.map("TButton",
               background=[("active", c["border"]), ("disabled", c["bg"])],
               foreground=[("disabled", c["fg_dim"])])

    style.configure("Accent.TButton",
                     background=c["accent"], foreground=c["bg"],
                     padding=(12, 5), font=("Segoe UI", 9, "bold"))
    style.map("Accent.TButton",
               background=[("active", c["accent_hover"])])

    style.configure("Danger.TButton",
                     background=c["red"], foreground="#ffffff",
                     padding=(12, 5), font=("Segoe UI", 9, "bold"))
    style.map("Danger.TButton",
               background=[("active", c["orange"])])

    style.configure("TNotebook", background=c["bg"], borderwidth=0)
    style.configure("TNotebook.Tab",
                     background=c["bg_secondary"], foreground=c["fg"],
                     padding=(14, 6))
    style.map("TNotebook.Tab",
               background=[("selected", c["bg"])],
               foreground=[("selected", c["accent"])])

    style.configure("Treeview",
                     background=c["bg_secondary"], foreground=c["fg"],
                     fieldbackground=c["bg_secondary"], rowheight=24)
    style.map("Treeview", background=[("selected", c["selection"])])
    style.configure("Treeview.Heading",
                     background=c["border"], foreground=c["fg"],
                     font=("Segoe UI", 9, "bold"))

    style.configure("TLabelframe", background=c["bg"], foreground=c["accent"])
    style.configure("TLabelframe.Label",
                     background=c["bg"], foreground=c["accent"],
                     font=("Segoe UI", 10, "bold"))

    style.configure("Status.TLabel",
                     background=c["bg_secondary"], foreground=c["fg_dim"],
                     padding=(8, 3))
    style.configure("Connected.TLabel",
                     background=c["bg_secondary"], foreground=c["green"],
                     padding=(8, 3))

    style.configure("TCheckbutton",
                     background=c["bg"], foreground=c["fg"])

    style.configure("TCombobox",
                     fieldbackground=c["bg_input"], foreground=c["fg"],
                     selectbackground=c["selection"])

    style.configure("TSpinbox",
                     fieldbackground=c["bg_input"], foreground=c["fg"])

    style.configure("Horizontal.TProgressbar",
                     background=c["accent"], troughcolor=c["bg_secondary"])

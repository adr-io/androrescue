"""Farben, Schriften und ttk-Styles für die Oberfläche."""

from __future__ import annotations

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

BG = "#0b1220"
CARD = "#111c33"
CARD2 = "#16233d"
ENTRY_BG = "#0a1424"
LOG_BG = "#070d18"
FG = "#e6eef8"
MUTED = "#8fa6bc"
BORDER = "#243450"
ACCENT = "#34d399"
ACCENT_DARK = "#052e22"
AMBER = "#fbbf24"
RED = "#f87171"
BLUE = "#60a5fa"


def pick_fonts(root: tk.Misc) -> tuple[str, str]:
    families = set(tkfont.families(root))
    for name in ("Inter", "Noto Sans", "Segoe UI", "DejaVu Sans", "Liberation Sans", "Arial"):
        if name in families:
            family = name
            break
    else:
        family = "TkDefaultFont"
    for name in ("JetBrains Mono", "Cascadia Mono", "Consolas", "DejaVu Sans Mono", "Liberation Mono", "Courier New"):
        if name in families:
            mono = name
            break
    else:
        mono = "TkFixedFont"
    return family, mono


def apply_theme(root: tk.Tk, family: str, mono: str) -> ttk.Style:
    for named in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        try:
            tkfont.nametofont(named).configure(family=family, size=10)
        except tk.TclError:
            pass
    try:
        tkfont.nametofont("TkFixedFont").configure(family=mono, size=9)
    except tk.TclError:
        pass

    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    style.configure(".", background=BG, foreground=FG, fieldbackground=ENTRY_BG,
                    bordercolor=BORDER, focuscolor=ACCENT, font=(family, 10))
    style.configure("TFrame", background=BG)
    style.configure("Card.TFrame", background=CARD)
    style.configure("Card2.TFrame", background=CARD2)
    style.configure("TLabel", background=BG, foreground=FG)
    style.configure("Muted.TLabel", background=BG, foreground=MUTED)
    style.configure("Card.TLabel", background=CARD, foreground=FG)
    style.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
    style.configure("CardTitle.TLabel", background=CARD, foreground=FG, font=(family, 13, "bold"))
    style.configure("Title.TLabel", background=BG, foreground=FG, font=(family, 21, "bold"))
    style.configure("Sub.TLabel", background=BG, foreground=MUTED, font=(family, 10))
    style.configure("H2.TLabel", background=BG, foreground=FG, font=(family, 14, "bold"))
    style.configure("Accent.TLabel", background=BG, foreground=ACCENT, font=(family, 10, "bold"))

    style.configure("TButton", background=CARD2, foreground=FG, bordercolor=BORDER,
                    padding=(11, 6), relief="flat", focusthickness=1, focuscolor=ACCENT)
    style.map("TButton",
              background=[("active", "#1e2f4f"), ("pressed", "#15233c"), ("disabled", "#0f1a2d")],
              foreground=[("disabled", "#53677e")])
    style.configure("Accent.TButton", background=ACCENT, foreground=ACCENT_DARK,
                    font=(family, 10, "bold"), bordercolor=ACCENT, padding=(13, 7))
    style.map("Accent.TButton",
              background=[("active", "#6ee7b7"), ("pressed", "#10b981"), ("disabled", "#1f4d3e")],
              foreground=[("disabled", "#6b8f82")])
    style.configure("Danger.TButton", foreground=RED, background=CARD2, bordercolor="#4a2530")
    style.map("Danger.TButton", background=[("active", "#3a1d27")])

    style.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(0, 4, 0, 0))
    style.configure("TNotebook.Tab", background=CARD, foreground=MUTED, padding=(18, 9),
                    borderwidth=0, font=(family, 10, "bold"))
    style.map("TNotebook.Tab",
              background=[("selected", BG), ("active", CARD2)],
              foreground=[("selected", ACCENT), ("active", FG)])
    style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=FG,
                    rowheight=27, borderwidth=0, relief="flat")
    style.configure("Treeview.Heading", background="#0d1830", foreground=MUTED,
                    relief="flat", padding=(8, 7), font=(family, 9, "bold"))
    style.map("Treeview", background=[("selected", "#134e4a")], foreground=[("selected", "#ffffff")])
    style.map("Treeview.Heading", background=[("active", "#15233d")])
    style.configure("TCheckbutton", background=BG, foreground=FG, focuscolor=ACCENT)
    style.map("TCheckbutton", background=[("active", BG)], foreground=[("disabled", "#53677e")])
    style.configure("Card.TCheckbutton", background=CARD, foreground=FG, focuscolor=ACCENT)
    style.map("Card.TCheckbutton", background=[("active", CARD)])
    style.configure("TRadiobutton", background=BG, foreground=FG, focuscolor=ACCENT)
    style.configure("TEntry", fieldbackground=ENTRY_BG, foreground=FG, insertcolor=FG,
                    bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER, padding=6)
    style.map("TEntry", bordercolor=[("focus", ACCENT)])
    style.configure("TCombobox", fieldbackground=ENTRY_BG, background=CARD2, foreground=FG,
                    arrowcolor=FG, bordercolor=BORDER, padding=6)
    style.map("TCombobox",
              fieldbackground=[("readonly", ENTRY_BG), ("disabled", "#0f1a2d")],
              foreground=[("readonly", FG), ("disabled", "#53677e")],
              bordercolor=[("focus", ACCENT)])
    style.configure("TProgressbar", background=ACCENT, troughcolor=ENTRY_BG,
                    bordercolor=BG, lightcolor=ACCENT, darkcolor=ACCENT, thickness=8)
    style.configure("TLabelframe", background=BG, foreground=MUTED, bordercolor=BORDER,
                    relief="solid", borderwidth=1)
    style.configure("TLabelframe.Label", background=BG, foreground=MUTED, font=(family, 10, "bold"))
    style.configure("Card.TLabelframe", background=CARD, foreground=MUTED, bordercolor=BORDER,
                    relief="solid", borderwidth=1)
    style.configure("Card.TLabelframe.Label", background=CARD, foreground=ACCENT,
                    font=(family, 10, "bold"))
    style.configure("Vertical.TScrollbar", background=CARD2, troughcolor=BG,
                    bordercolor=BG, arrowcolor=MUTED)
    style.configure("Horizontal.TScrollbar", background=CARD2, troughcolor=BG,
                    bordercolor=BG, arrowcolor=MUTED)
    style.configure("TSeparator", background=BORDER)

    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", FG)
    root.option_add("*TCombobox*Listbox.selectBackground", "#134e4a")
    root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")
    root.option_add("*TCombobox*Listbox.font", (family, 10))
    return style


def set_text(widget: tk.Text, text: str) -> None:
    widget.configure(state="normal")
    widget.delete("1.0", "end")
    widget.insert("1.0", text)
    widget.configure(state="disabled")

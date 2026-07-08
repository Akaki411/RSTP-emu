import tkinter as tk
from tkinter import ttk


def setup_style(root):
    style = ttk.Style()
    try:
        style.theme_use("clam")
    except tk.TclError:
        pass

    dark_bg = "#2b2b2b"
    fg = "#ffffff"
    sel_bg = "#0078d7"

    style.configure(
        "Dark.TCombobox",
        fieldbackground=dark_bg,
        background=dark_bg,
        foreground=fg,
        arrowcolor=fg,
        bordercolor="#444444",
        lightcolor=dark_bg,
        darkcolor=dark_bg,
        relief="flat",
        padding=4,
    )
    style.map(
        "Dark.TCombobox",
        fieldbackground=[("readonly", dark_bg)],
        background=[("readonly", dark_bg)],
        foreground=[("readonly", fg)],
        selectbackground=[("readonly", dark_bg)],
        selectforeground=[("readonly", fg)],
        arrowcolor=[("active", fg)],
    )

    root.option_add("*TCombobox*Listbox.background", dark_bg)
    root.option_add("*TCombobox*Listbox.foreground", fg)
    root.option_add("*TCombobox*Listbox.selectBackground", sel_bg)
    root.option_add("*TCombobox*Listbox.selectForeground", fg)
    root.option_add("*TCombobox*Listbox.borderWidth", 0)

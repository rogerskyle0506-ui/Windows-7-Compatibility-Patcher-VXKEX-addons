"""
Obsidian Forge v6.0 UI Theme Engine — Full Image-Backed Edition.
Pure Tkinter / ttk (100% Python 3.7.9 + Windows 7 SP1 safe).
"""

import os
import tkinter as tk
from tkinter import ttk

from src.core.paths import get_asset_path

BG_DARK        = "#0B0D11"
BG_SIDEBAR     = "#0E1117"
BG_PANEL       = "#131720"
BG_CARD        = "#181E2A"
BG_CARD_ALT    = "#1E2534"
BG_INPUT       = "#0F131B"
BORDER_SUBTLE  = "#273142"
BORDER_GLOW    = "#3A4B66"

CRIMSON        = "#FF2A3C"
CRIMSON_HOVER  = "#FF4D5D"
CYAN           = "#00E5FF"
CYAN_DIM       = "#00B8CC"
PURPLE         = "#9D6BFF"

OK_GREEN       = "#22D36B"
WARN_AMBER     = "#FFB020"
ERR_RED        = "#FF4557"

TEXT_PRIMARY   = "#F1F5FA"
TEXT_SECONDARY = "#9AA8BE"
TEXT_MUTED     = "#68768C"

# Backward-compatible PALETTE dict & aliases (used by VideoGamePatchesPanel)
PALETTE = {
    "bg": BG_DARK,
    "panel": BG_PANEL,
    "card": BG_CARD,
    "card_alt": BG_CARD_ALT,
    "input": BG_INPUT,
    "border": BORDER_SUBTLE,
    "crimson": CRIMSON,
    "cyan": CYAN,
    "purple": PURPLE,
    "text": TEXT_PRIMARY,
    "muted": TEXT_SECONDARY,
    "pass": OK_GREEN,
    "warn": WARN_AMBER,
    "fail": ERR_RED,
}

BG_BASE   = BG_DARK
BG_LOG    = BG_INPUT
BG_CARD2  = BG_CARD_ALT
FG_MAIN   = TEXT_PRIMARY
FG_DIM    = TEXT_SECONDARY
FG_MUTED  = TEXT_MUTED
ACCENT    = CRIMSON
ACCENT2   = CYAN
BORDER    = BORDER_SUBTLE
NEON_PINK = CRIMSON
NEON_CYAN = CYAN
NEON_PURP = PURPLE
OK_COLOR  = OK_GREEN
WARN_COL  = WARN_AMBER
ERR_COLOR = ERR_RED

FONT_HERO     = ("Segoe UI", 15, "bold")
FONT_TITLE    = ("Segoe UI", 12, "bold")
FONT_SUBTITLE = ("Segoe UI", 10, "bold")
FONT_BODY     = ("Segoe UI", 9)
FONT_BODY_B   = ("Segoe UI", 9, "bold")
FONT_SMALL    = ("Segoe UI", 8)
FONT_SMALL_B  = ("Segoe UI", 8, "bold")
FONT_MONO     = ("Consolas", 9)
FONT_MONO_SM  = ("Consolas", 8)

_PHOTO_CACHE = {}


def load_photo(filename, cache_key=None):
    key = cache_key or filename
    if key in _PHOTO_CACHE:
        return _PHOTO_CACHE[key]
    path = get_asset_path(filename)
    if not os.path.isfile(path):
        return None
    try:
        img = tk.PhotoImage(file=path)
        _PHOTO_CACHE[key] = img
        return img
    except Exception:
        return None


def load_setup_bg_photo():
    return load_photo("rabbit_bg_setup.png", "setup_bg")


def load_header_bg_photo():
    return load_photo("rabbit_header_bg.png", "header_bg")


def load_header_bar_photo():
    return load_photo("header_bar_ui.png", "header_bar")


def load_section_banner_photo():
    return load_photo("banner_section_ui.png", "banner_section")


def load_mascot_badge():
    return load_photo("rabbit_badge.png", "mascot_badge")


def load_emblem(name):
    mapping = {
        "mascot":  "rabbit_badge.png",
        "updater": "emblem_updater_ui.png",
        "triage":  "emblem_triage_ui.png",
        "errors":  "emblem_errors_ui.png",
        "vxkex":   "emblem_vxkex_ui.png",
        "tls":     "emblem_tls_ui.png",
        "mods":    "emblem_mods_ui.png",
        "gaming":  "emblem_gaming_ui.png",
    }
    return load_photo(mapping.get(name, name), "emblem_" + name)


def load_button_plate(style_key, size_key="md", hover=False):
    suffix = "_hover" if hover else ""
    fname = "btn_%s_%s%s.png" % (style_key, size_key, suffix)
    return load_photo(fname, fname)


def style_text_widget(txt, mono=True):
    """Apply consistent Obsidian Forge console styling & color tags to any tk.Text."""
    txt.configure(
        bg=BG_INPUT,
        fg=TEXT_PRIMARY,
        insertbackground=CYAN,
        selectbackground="#26364D",
        selectforeground="#FFFFFF",
        font=FONT_MONO_SM if mono else FONT_BODY,
        relief="flat",
        bd=0,
    )
    txt.tag_configure("ok", foreground=OK_GREEN)
    txt.tag_configure("warn", foreground=WARN_AMBER)
    txt.tag_configure("err", foreground=ERR_RED)
    txt.tag_configure("fail", foreground=ERR_RED)
    txt.tag_configure("cyan", foreground=CYAN)
    txt.tag_configure("muted", foreground=TEXT_SECONDARY)


def apply_window_icon(root):
    badge = load_mascot_badge()
    if badge is not None:
        try:
            root.iconphoto(True, badge)
            return True
        except Exception:
            pass
    return False


def apply_obsidian_theme(root):
    root.configure(bg=BG_DARK)
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(".", background=BG_PANEL, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.configure("TFrame", background=BG_PANEL)
    style.configure("Card.TFrame", background=BG_CARD)
    style.configure("TLabel", background=BG_PANEL, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.configure("Card.TLabel", background=BG_CARD, foreground=TEXT_PRIMARY, font=FONT_BODY)
    style.configure("Muted.TLabel", background=BG_PANEL, foreground=TEXT_SECONDARY, font=FONT_SMALL)

    style.configure("TLabelframe", background=BG_CARD, bordercolor=BORDER_SUBTLE, relief="solid")
    style.configure("TLabelframe.Label", background=BG_CARD, foreground=CYAN, font=FONT_SMALL_B)

    style.configure("Primary.TButton", background=CRIMSON, foreground="#FFFFFF", font=FONT_BODY_B, padding=[10, 6], borderwidth=0)
    style.map("Primary.TButton", background=[("active", CRIMSON_HOVER)])
    style.configure("Cyan.TButton", background="#0D3B49", foreground=CYAN, font=FONT_BODY_B, padding=[10, 6], borderwidth=1)
    style.map("Cyan.TButton", background=[("active", "#135266")])
    style.configure("Green.TButton", background="#124A2E", foreground=OK_GREEN, font=FONT_BODY_B, padding=[10, 6], borderwidth=1)
    style.map("Green.TButton", background=[("active", "#19663F")])
    style.configure("TButton", background=BG_CARD_ALT, foreground=TEXT_PRIMARY, font=FONT_BODY_B, padding=[10, 5], borderwidth=1)
    style.map("TButton", background=[("active", "#2A3549")])

    style.configure("TNotebook", background=BG_PANEL, borderwidth=0, tabmargins=[2, 4, 2, 0])
    style.configure("TNotebook.Tab", background=BG_CARD, foreground=TEXT_SECONDARY, padding=[12, 6], font=FONT_BODY_B, borderwidth=0)
    style.map("TNotebook.Tab", background=[("selected", BG_CARD_ALT), ("active", "#232B3B")], foreground=[("selected", CYAN), ("active", TEXT_PRIMARY)])

    style.configure("Treeview", background=BG_INPUT, foreground=TEXT_PRIMARY, fieldbackground=BG_INPUT, borderwidth=0, rowheight=26, font=FONT_BODY)
    style.configure("Treeview.Heading", background=BG_CARD_ALT, foreground=CYAN, relief="flat", font=FONT_BODY_B, padding=[8, 6])
    style.map("Treeview", background=[("selected", "#26364D")], foreground=[("selected", "#FFFFFF")])

    style.configure("Cyan.Horizontal.TProgressbar", troughcolor=BG_INPUT, background=CYAN, bordercolor=BORDER_SUBTLE, lightcolor=CYAN, darkcolor=CYAN_DIM, thickness=12)
    style.configure("Crimson.Horizontal.TProgressbar", troughcolor=BG_INPUT, background=CRIMSON, bordercolor=BORDER_SUBTLE, lightcolor=CRIMSON_HOVER, darkcolor=CRIMSON, thickness=12)
    style.configure("Vertical.TScrollbar", background=BG_CARD_ALT, troughcolor=BG_INPUT, bordercolor=BG_PANEL, arrowcolor=TEXT_SECONDARY, relief="flat")
    style.map("Vertical.TScrollbar", background=[("active", BORDER_GLOW)])
    style.configure("TCombobox", fieldbackground=BG_INPUT, background=BG_CARD_ALT, foreground=TEXT_PRIMARY, arrowcolor=CYAN)

    apply_window_icon(root)
    return style


def make_button(parent, text, command, kind="secondary", size="auto", padx=12, pady=6, font=None, width=None):
    plate_map = {
        "primary":   ("primary", "#FFFFFF"),
        "cyan":      ("cyan",    "#E6FCFF"),
        "success":   ("cyan",    "#A8FFD0"),
        "warning":   ("primary", "#FFE099"),
        "secondary": ("steel",   TEXT_PRIMARY),
        "ghost":     ("steel",   TEXT_SECONDARY),
    }
    style_key, fg_col = plate_map.get(kind, ("steel", TEXT_PRIMARY))

    if size == "auto":
        tlen = len(str(text or ""))
        sz_key = "sm" if tlen <= 13 else ("md" if tlen <= 23 else "lg")
    else:
        sz_key = size

    img_norm = load_button_plate(style_key, sz_key, hover=False)
    img_hov = load_button_plate(style_key, sz_key, hover=True) or img_norm

    try:
        parent_bg = parent.cget("bg")
    except Exception:
        parent_bg = BG_CARD

    if img_norm is not None:
        btn = tk.Button(
            parent,
            text=text,
            image=img_norm,
            compound="center",
            command=command,
            bg=parent_bg,
            fg=fg_col,
            activebackground=parent_bg,
            activeforeground="#FFFFFF",
            relief="flat",
            bd=0,
            highlightthickness=0,
            cursor="hand2",
            font=(font or FONT_SMALL_B) if sz_key == "sm" else (font or FONT_BODY_B),
        )
        btn._img_norm = img_norm
        btn._img_hov = img_hov

        def _enter(_e):
            try:
                if str(btn.cget("state")) != "disabled":
                    btn.configure(image=img_hov, fg="#FFFFFF")
            except Exception:
                pass

        def _leave(_e):
            try:
                if str(btn.cget("state")) != "disabled":
                    btn.configure(image=img_norm, fg=fg_col)
            except Exception:
                pass

        btn.bind("<Enter>", _enter)
        btn.bind("<Leave>", _leave)
        return btn

    bg = CRIMSON if kind == "primary" else (CYAN if kind == "cyan" else BG_CARD_ALT)
    fg = "#081018" if kind == "cyan" else "#FFFFFF"
    kw = dict(text=text, command=command, bg=bg, fg=fg, activebackground=BG_CARD_ALT, activeforeground="#FFFFFF", relief="flat", bd=0, cursor="hand2", padx=padx, pady=pady, font=font or FONT_BODY_B)
    if width is not None:
        kw["width"] = width
    return tk.Button(parent, **kw)


def make_card(parent, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=10):
    outer = tk.Frame(parent, bg=border, bd=0)
    inner = tk.Frame(outer, bg=bg, padx=padx, pady=pady)
    inner.pack(fill="both", expand=True, padx=1, pady=1)
    outer.body = inner
    return outer


def bind_canvas_mousewheel(canvas, inner_widget=None):
    def _on_wheel(event):
        try:
            if not canvas.winfo_exists():
                return
            delta = int(-1 * (event.delta / 120)) if event.delta else 0
            if delta == 0 and getattr(event, "num", None) in (4, 5):
                delta = -1 if event.num == 4 else 1
            if delta:
                canvas.yview_scroll(delta, "units")
        except Exception:
            pass

    def _bind(_e):
        try:
            canvas.bind_all("<MouseWheel>", _on_wheel)
            canvas.bind_all("<Button-4>", _on_wheel)
            canvas.bind_all("<Button-5>", _on_wheel)
        except Exception:
            pass

    def _unbind(_e):
        try:
            canvas.unbind_all("<MouseWheel>")
            canvas.unbind_all("<Button-4>")
            canvas.unbind_all("<Button-5>")
        except Exception:
            pass

    canvas.bind("<Enter>", _bind)
    canvas.bind("<Leave>", _unbind)
    if inner_widget is not None:
        inner_widget.bind("<Enter>", _bind)
        inner_widget.bind("<Leave>", _unbind)


class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind("<Enter>", self._show, add="+")
        widget.bind("<Leave>", self._hide, add="+")

    def _show(self, _e=None):
        if self.tip or not self.text:
            return
        try:
            x = self.widget.winfo_rootx() + 18
            y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
            self.tip = tw = tk.Toplevel(self.widget)
            tw.wm_overrideredirect(True)
            tw.wm_geometry("+%d+%d" % (x, y))
            frame = tk.Frame(tw, bg=CYAN, bd=0)
            frame.pack()
            tk.Label(frame, text=self.text, bg="#10151F", fg=TEXT_PRIMARY, font=FONT_SMALL, padx=8, pady=5, justify="left", wraplength=320).pack(padx=1, pady=1)
        except Exception:
            self.tip = None

    def _hide(self, _e=None):
        if self.tip is not None:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None


HoverTip = ToolTip


def add_tooltip(widget, text):
    return ToolTip(widget, text)


def make_section_banner(parent, title, subtitle, emblem_key=None, right_widget_factory=None):
    outer = tk.Frame(parent, bg=BORDER_SUBTLE, height=84)
    outer.pack(fill="x", padx=12, pady=(10, 8))
    outer.pack_propagate(False)

    canvas = tk.Canvas(outer, bg=BG_CARD, height=82, highlightthickness=0, bd=0)
    canvas.pack(fill="both", expand=True, padx=1, pady=1)

    bimg = load_section_banner_photo()
    bg_item = None
    if bimg is not None:
        bg_item = canvas.create_image(480, 41, anchor="center", image=bimg)
        canvas._bg_ref = bimg

    x_text = 18
    if emblem_key:
        emb = load_emblem(emblem_key)
        if emb is not None:
            canvas.create_image(42, 41, anchor="center", image=emb)
            canvas._emb_ref = emb
            x_text = 78

    canvas.create_text(x_text, 27, text=title, fill=TEXT_PRIMARY, font=FONT_TITLE, anchor="w")
    sub_id = canvas.create_text(x_text, 55, text=subtitle, fill=TEXT_SECONDARY, font=FONT_SMALL, anchor="w", width=650)

    right_id = None
    if right_widget_factory:
        rframe = tk.Frame(canvas, bg="#141923")
        right_widget_factory(rframe)
        right_id = canvas.create_window(860, 41, anchor="e", window=rframe)

    def _resize(e):
        if bg_item is not None:
            canvas.coords(bg_item, e.width // 2, 41)
        max_w = max(260, e.width - x_text - (190 if right_id else 24))
        canvas.itemconfigure(sub_id, width=max_w)
        if right_id is not None:
            canvas.coords(right_id, max(320, e.width - 16), 41)

    canvas.bind("<Configure>", _resize)
    return outer

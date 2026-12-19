"""Rabbit's Skull-Cyberpunk Theme (matched to 6370.jpg) for Windows 7 Tkinter (Python 3.7)."""
import os
import sys
import tkinter as tk
from tkinter import ttk

# Palette sampled directly from the Skull-Rabbit console artwork (6370.jpg)
PALETTE = {
    "bg": "#0C0F14",          # Deep smoky charcoal-black
    "panel": "#141921",       # Dark riveted console slate
    "card": "#1B222D",        # Elevated metal panel card
    "input": "#090B0F",       # Terminal / text box background
    "border": "#2C3748",      # Brushed dark steel border
    "magenta": "#F43F5E",     # Glowing crimson eye / waveform accent (kept key name for compatibility)
    "crimson": "#F43F5E",     # Alias for crimson glow
    "cyan": "#22D3EE",        # Electric hologram cyan waveform
    "purple": "#A855F7",      # Secondary highlight
    "amber": "#F59E0B",       # Vacuum-tube warm amber glow
    "text": "#F1F5F9",        # Clean crisp bone-white text
    "muted": "#94A3B8",       # Cool steel helper text
    "pass": "#22C55E",        # Windows Update healthy green
    "warn": "#F59E0B",        # Windows Update amber warning
    "fail": "#F43F5E",        # Windows Update crimson alert
    "btn_bg": "#222B38",      # Standard dark button
    "btn_hover": "#2F3C4F",   # Button hover
    "accent_bg": "#BE123C",   # Primary CTA button (rich crimson)
    "accent_hover": "#E11D48",
    "cyan_bg": "#0E7490",     # Secondary CTA button (electric cyan-teal)
    "cyan_hover": "#0891B2",
    "green_bg": "#15803D",    # Go / Install green CTA
    "green_hover": "#16A34A",
}


def find_asset_path(rel_path):
    """Locate bundled asset in PyInstaller _MEIPASS or source tree."""
    if hasattr(sys, "_MEIPASS"):
        p = os.path.join(sys._MEIPASS, rel_path)
        if os.path.isfile(p):
            return p
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    p = os.path.join(base, rel_path)
    if os.path.isfile(p):
        return p
    p2 = os.path.join(os.getcwd(), rel_path)
    if os.path.isfile(p2):
        return p2
    return None


def apply_rabbit_theme(root):
    """Apply Rabbit's dark steel, crimson & electric-cyan theme to a Tk/Toplevel window."""
    p = PALETTE
    root.configure(bg=p["bg"])
    style = ttk.Style(root)
    try:
        style.theme_use("clam")
    except Exception:
        pass

    style.configure(".", background=p["bg"], foreground=p["text"], font=("Segoe UI", 9))
    style.configure("TFrame", background=p["bg"])
    style.configure("Panel.TFrame", background=p["panel"])
    style.configure("Card.TFrame", background=p["card"])

    style.configure("TLabel", background=p["bg"], foreground=p["text"], font=("Segoe UI", 9))
    style.configure("Panel.TLabel", background=p["panel"], foreground=p["text"], font=("Segoe UI", 9))
    style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"], font=("Segoe UI", 9))
    style.configure("PanelMuted.TLabel", background=p["panel"], foreground=p["muted"], font=("Segoe UI", 8))
    style.configure("Title.TLabel", background=p["panel"], foreground=p["cyan"], font=("Segoe UI", 13, "bold"))
    style.configure("SubTitle.TLabel", background=p["panel"], foreground=p["crimson"], font=("Segoe UI", 9, "bold"))
    style.configure("Section.TLabel", background=p["bg"], foreground=p["cyan"], font=("Segoe UI", 10, "bold"))

    style.configure(
        "TLabelframe",
        background=p["panel"],
        foreground=p["cyan"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["border"],
    )
    style.configure(
        "TLabelframe.Label",
        background=p["panel"],
        foreground=p["cyan"],
        font=("Segoe UI", 9, "bold"),
    )

    style.configure(
        "TButton",
        background=p["btn_bg"],
        foreground=p["text"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["bg"],
        padding=(10, 6),
        font=("Segoe UI", 9),
    )
    style.map(
        "TButton",
        background=[("active", p["btn_hover"]), ("disabled", "#151A22")],
        foreground=[("disabled", "#556070")],
        bordercolor=[("active", p["cyan"])],
    )

    style.configure(
        "Primary.TButton",
        background=p["accent_bg"],
        foreground="#FFFFFF",
        bordercolor=p["crimson"],
        padding=(14, 7),
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Primary.TButton",
        background=[("active", p["accent_hover"]), ("disabled", "#381822")],
        foreground=[("disabled", "#8A6B75")],
    )

    style.configure(
        "Cyan.TButton",
        background=p["cyan_bg"],
        foreground="#FFFFFF",
        bordercolor=p["cyan"],
        padding=(14, 7),
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Cyan.TButton",
        background=[("active", p["cyan_hover"]), ("disabled", "#12323D")],
        foreground=[("disabled", "#6C8D96")],
    )

    style.configure(
        "Green.TButton",
        background=p["green_bg"],
        foreground="#FFFFFF",
        bordercolor=p["pass"],
        padding=(14, 7),
        font=("Segoe UI", 10, "bold"),
    )
    style.map(
        "Green.TButton",
        background=[("active", p["green_hover"]), ("disabled", "#153620")],
        foreground=[("disabled", "#6B8C76")],
    )

    style.configure(
        "TCheckbutton",
        background=p["bg"],
        foreground=p["text"],
        indicatorcolor=p["input"],
        font=("Segoe UI", 9),
    )
    style.map("TCheckbutton", background=[("active", p["bg"])], indicatorcolor=[("selected", p["cyan"])])

    style.configure(
        "Panel.TCheckbutton",
        background=p["panel"],
        foreground=p["text"],
        indicatorcolor=p["input"],
    )
    style.map("Panel.TCheckbutton", background=[("active", p["panel"])], indicatorcolor=[("selected", p["cyan"])])

    style.configure(
        "TEntry",
        fieldbackground=p["input"],
        foreground=p["text"],
        insertcolor=p["cyan"],
        bordercolor=p["border"],
    )
    style.configure(
        "TCombobox",
        fieldbackground=p["input"],
        background=p["btn_bg"],
        foreground=p["text"],
        arrowcolor=p["cyan"],
        bordercolor=p["border"],
    )
    style.map("TCombobox", fieldbackground=[("readonly", p["input"])], foreground=[("readonly", p["text"])])

    style.configure("TNotebook", background=p["bg"], bordercolor=p["border"], tabmargins=[4, 4, 4, 0])
    style.configure(
        "TNotebook.Tab",
        background=p["panel"],
        foreground=p["muted"],
        padding=(12, 7),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["card"]), ("active", p["btn_bg"])],
        foreground=[("selected", p["cyan"]), ("active", p["text"])],
    )

    style.configure(
        "Treeview",
        background=p["input"],
        fieldbackground=p["input"],
        foreground=p["text"],
        bordercolor=p["border"],
        rowheight=26,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Treeview.Heading",
        background=p["card"],
        foreground=p["cyan"],
        bordercolor=p["border"],
        font=("Segoe UI", 9, "bold"),
    )
    style.map("Treeview", background=[("selected", "#1E3A5F")], foreground=[("selected", "#FFFFFF")])
    style.map("Treeview.Heading", background=[("active", p["btn_hover"])])

    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=p["input"],
        background=p["cyan"],
        bordercolor=p["border"],
        lightcolor=p["cyan"],
        darkcolor=p["cyan_bg"],
    )

    style.configure(
        "Vertical.TScrollbar",
        background=p["btn_bg"],
        troughcolor=p["input"],
        bordercolor=p["border"],
        arrowcolor=p["cyan"],
    )

    # Set taskbar / window icon cleanly on Windows 7
    ico_path = find_asset_path(os.path.join("assets", "rabbit_icon.ico"))
    if ico_path and os.name == "nt":
        try:
            root.iconbitmap(default=ico_path)
        except Exception:
            pass
    else:
        badge_path = find_asset_path(os.path.join("assets", "rabbit_badge.png"))
        if badge_path:
            try:
                ico = tk.PhotoImage(file=badge_path)
                root._rabbit_icon = ico
                root.iconphoto(True, ico)
            except Exception:
                pass
    return style


def style_text_widget(widget, mono=False):
    p = PALETTE
    widget.configure(
        bg=p["input"],
        fg=p["text"],
        insertbackground=p["cyan"],
        selectbackground="#1E3A5F",
        selectforeground="#FFFFFF",
        relief="flat",
        highlightthickness=1,
        highlightbackground=p["border"],
        highlightcolor=p["cyan"],
        font=("Consolas", 9) if mono else ("Segoe UI", 9),
        padx=8,
        pady=6,
    )
    widget.tag_configure("ok", foreground=p["pass"])
    widget.tag_configure("warn", foreground=p["warn"])
    widget.tag_configure("fail", foreground=p["fail"])
    widget.tag_configure("cyan", foreground=p["cyan"])
    widget.tag_configure("magenta", foreground=p["crimson"])
    widget.tag_configure("muted", foreground=p["muted"])


def load_banner_photo():
    """Load assets/rabbit_banner.png for the Welcome / Setup screen if bundled."""
    banner_path = find_asset_path(os.path.join("assets", "rabbit_banner.png"))
    if banner_path:
        try:
            return tk.PhotoImage(file=banner_path)
        except Exception:
            return None
    return None


def build_rabbit_header(parent, title_text, subtitle_text, right_widget_builder=None):
    """Top header bar displaying the Skull-Rabbit badge + crimson/cyan accent stripe."""
    p = PALETTE
    header = tk.Frame(parent, bg=p["panel"], highlightthickness=0)
    header.pack(fill="x")

    stripe = tk.Canvas(header, height=3, bg=p["panel"], highlightthickness=0)
    stripe.pack(fill="x")
    stripe.create_rectangle(0, 0, 560, 3, fill=p["crimson"], outline="")
    stripe.create_rectangle(560, 0, 1800, 3, fill=p["cyan"], outline="")

    inner = tk.Frame(header, bg=p["panel"], padx=12, pady=8)
    inner.pack(fill="x")

    badge = tk.Canvas(inner, width=60, height=60, bg=p["panel"], highlightthickness=0)
    badge.pack(side="left", padx=(0, 12))

    badge_path = (
        find_asset_path(os.path.join("assets", "rabbit_badge.png"))
        or find_asset_path(os.path.join("assets", "rabbit_logo.png"))
    )
    loaded = False
    if badge_path:
        try:
            raw = tk.PhotoImage(file=badge_path)
            factor = max(1, int(max(raw.width(), raw.height()) / 58))
            scaled = raw.subsample(factor, factor) if factor > 1 else raw
            badge._logo_ref = scaled
            badge.create_image(30, 30, image=scaled)
            loaded = True
        except Exception:
            loaded = False

    if not loaded:
        badge.create_oval(3, 3, 57, 57, fill="#1B222D", outline=p["cyan"], width=2)
        badge.create_oval(7, 7, 53, 53, fill="#0C0F14", outline=p["crimson"], width=1)
        badge.create_polygon(20, 30, 16, 11, 25, 16, 26, 30, fill="#E2E8F0", outline=p["crimson"], width=1)
        badge.create_polygon(40, 30, 44, 11, 35, 16, 34, 30, fill="#E2E8F0", outline=p["cyan"], width=1)
        badge.create_oval(17, 26, 43, 48, fill="#E2E8F0", outline=p["border"], width=1)
        badge.create_oval(22, 34, 28, 39, fill=p["crimson"], outline="")
        badge.create_oval(32, 34, 38, 39, fill=p["cyan"], outline="")

    text_col = tk.Frame(inner, bg=p["panel"])
    text_col.pack(side="left", fill="x", expand=True)
    tk.Label(
        text_col,
        text=title_text,
        bg=p["panel"],
        fg=p["text"],
        font=("Segoe UI", 13, "bold"),
        anchor="w",
    ).pack(anchor="w")
    tk.Label(
        text_col,
        text=subtitle_text,
        bg=p["panel"],
        fg=p["cyan"],
        font=("Segoe UI", 9),
        anchor="w",
    ).pack(anchor="w")

    if callable(right_widget_builder):
        right_box = tk.Frame(inner, bg=p["panel"])
        right_box.pack(side="right", padx=(8, 0))
        right_widget_builder(right_box)

    tk.Frame(header, bg=p["border"], height=1).pack(fill="x")
    return header


class HoverTip:
    """Friendly plain-English hover tooltip."""

    def __init__(self, widget, text):
        self.widget = widget
        self.text = text
        self.tip = None
        widget.bind("<Enter>", self._show)
        widget.bind("<Leave>", self._hide)

    def _show(self, _event=None):
        if self.tip or not self.text:
            return
        x = self.widget.winfo_rootx() + 18
        y = self.widget.winfo_rooty() + self.widget.winfo_height() + 6
        self.tip = tk.Toplevel(self.widget)
        self.tip.wm_overrideredirect(True)
        self.tip.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(
            self.tip,
            text=self.text,
            justify="left",
            background=PALETTE["card"],
            foreground=PALETTE["text"],
            relief="solid",
            borderwidth=1,
            font=("Segoe UI", 8),
            padx=8,
            pady=4,
            wraplength=330,
        )
        lbl.pack()

    def _hide(self, _event=None):
        if self.tip:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None

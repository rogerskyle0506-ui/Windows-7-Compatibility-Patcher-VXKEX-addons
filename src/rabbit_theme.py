"""Rabbit's Cyberpunk Neon Theme for Windows 7 Tkinter / TTK apps (Python 3.7 compatible)."""
import os
import sys
import tkinter as tk
from tkinter import ttk

# Palette sampled directly from the Rabbit TV Nightly Build emblem
PALETTE = {
    "bg": "#11131C",          # Deep obsidian gunmetal
    "panel": "#181B28",       # Dark cyber-slate panel
    "card": "#202436",        # Elevated control / card surface
    "input": "#0D0F17",       # Text box / log terminal background
    "border": "#313854",      # Metallic gear border
    "magenta": "#FF33CC",     # Primary neon pink/magenta
    "cyan": "#00E5FF",        # Primary neon electric cyan
    "purple": "#9D4EDD",      # Accent neon purple
    "text": "#F1F5F9",        # Crisp silver-white text
    "muted": "#94A3B8",       # Steel gray helper text
    "pass": "#22C55E",        # Neon green
    "warn": "#F59E0B",        # Neon amber
    "fail": "#FF4D6D",        # Neon crimson
    "btn_bg": "#252A40",      # Standard dark button
    "btn_hover": "#343B59",   # Button hover
    "accent_bg": "#B5179E",   # Primary CTA button (deep neon magenta)
    "accent_hover": "#D946EF",
    "cyan_bg": "#007799",     # Secondary CTA button (deep neon cyan)
    "cyan_hover": "#00A8CC",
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
    """Configure a sleek dark cyberpunk ttk theme that renders reliably on Windows 7."""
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
    style.configure("Muted.TLabel", background=p["bg"], foreground=p["muted"], font=("Segoe UI", 8))
    style.configure("PanelMuted.TLabel", background=p["panel"], foreground=p["muted"], font=("Segoe UI", 8))
    style.configure("Title.TLabel", background=p["panel"], foreground=p["cyan"], font=("Segoe UI", 13, "bold"))
    style.configure("SubTitle.TLabel", background=p["panel"], foreground=p["magenta"], font=("Segoe UI", 9, "bold"))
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

    # Standard buttons
    style.configure(
        "TButton",
        background=p["btn_bg"],
        foreground=p["text"],
        bordercolor=p["border"],
        lightcolor=p["border"],
        darkcolor=p["bg"],
        padding=(10, 5),
        font=("Segoe UI", 9),
    )
    style.map(
        "TButton",
        background=[("active", p["btn_hover"]), ("disabled", "#181A24")],
        foreground=[("disabled", "#5A627A")],
        bordercolor=[("active", p["cyan"])],
    )

    # Primary neon magenta CTA button
    style.configure(
        "Primary.TButton",
        background=p["accent_bg"],
        foreground="#FFFFFF",
        bordercolor=p["magenta"],
        padding=(12, 6),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Primary.TButton",
        background=[("active", p["accent_hover"]), ("disabled", "#3A1C35")],
        foreground=[("disabled", "#8A6F85")],
    )

    # Secondary neon cyan CTA button
    style.configure(
        "Cyan.TButton",
        background=p["cyan_bg"],
        foreground="#FFFFFF",
        bordercolor=p["cyan"],
        padding=(12, 6),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Cyan.TButton",
        background=[("active", p["cyan_hover"]), ("disabled", "#16343D")],
        foreground=[("disabled", "#6C8D96")],
    )

    # Checkbutton & Entry & Combobox
    style.configure(
        "TCheckbutton",
        background=p["bg"],
        foreground=p["text"],
        indicatorcolor=p["input"],
        font=("Segoe UI", 9),
    )
    style.map(
        "TCheckbutton",
        background=[("active", p["bg"])],
        indicatorcolor=[("selected", p["magenta"])],
    )
    style.configure(
        "Panel.TCheckbutton",
        background=p["panel"],
        foreground=p["text"],
        indicatorcolor=p["input"],
    )
    style.map(
        "Panel.TCheckbutton",
        background=[("active", p["panel"])],
        indicatorcolor=[("selected", p["magenta"])],
    )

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
    style.map(
        "TCombobox",
        fieldbackground=[("readonly", p["input"])],
        foreground=[("readonly", p["text"])],
    )

    # Notebook tabs
    style.configure("TNotebook", background=p["bg"], bordercolor=p["border"], tabmargins=[4, 4, 4, 0])
    style.configure(
        "TNotebook.Tab",
        background=p["panel"],
        foreground=p["muted"],
        padding=(12, 6),
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "TNotebook.Tab",
        background=[("selected", p["card"]), ("active", p["btn_bg"])],
        foreground=[("selected", p["cyan"]), ("active", p["text"])],
    )

    # Treeview
    style.configure(
        "Treeview",
        background=p["input"],
        fieldbackground=p["input"],
        foreground=p["text"],
        bordercolor=p["border"],
        rowheight=24,
        font=("Segoe UI", 9),
    )
    style.configure(
        "Treeview.Heading",
        background=p["card"],
        foreground=p["cyan"],
        bordercolor=p["border"],
        font=("Segoe UI", 9, "bold"),
    )
    style.map(
        "Treeview",
        background=[("selected", "#3B1D5E")],
        foreground=[("selected", "#FFFFFF")],
    )
    style.map("Treeview.Heading", background=[("active", p["btn_hover"])])

    # Progressbar
    style.configure(
        "Horizontal.TProgressbar",
        troughcolor=p["input"],
        background=p["magenta"],
        bordercolor=p["border"],
        lightcolor=p["cyan"],
        darkcolor=p["purple"],
    )

    # Scrollbar
    style.configure(
        "Vertical.TScrollbar",
        background=p["btn_bg"],
        troughcolor=p["input"],
        bordercolor=p["border"],
        arrowcolor=p["cyan"],
    )

    # Apply window icon if PNG exists
    logo_path = find_asset_path(os.path.join("assets", "rabbit_logo.png"))
    if logo_path:
        try:
            ico = tk.PhotoImage(file=logo_path)
            root._rabbit_icon = ico
            root.iconphoto(True, ico)
        except Exception:
            pass
    return style


def style_text_widget(widget, mono=False):
    """Apply dark neon terminal styling to a standard tk.Text widget."""
    p = PALETTE
    widget.configure(
        bg=p["input"],
        fg=p["text"],
        insertbackground=p["cyan"],
        selectbackground="#4C1D95",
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
    widget.tag_configure("magenta", foreground=p["magenta"])
    widget.tag_configure("muted", foreground=p["muted"])


def build_rabbit_header(parent, title_text, subtitle_text, right_widget_builder=None):
    """Build the cyberpunk Rabbit banner with emblem (PNG if present, neon vector fallback otherwise)."""
    p = PALETTE
    header = tk.Frame(parent, bg=p["panel"], highlightthickness=0)
    header.pack(fill="x")

    # Neon top accent stripe (magenta -> cyan split)
    stripe = tk.Canvas(header, height=3, bg=p["panel"], highlightthickness=0)
    stripe.pack(fill="x")
    stripe.create_rectangle(0, 0, 520, 3, fill=p["magenta"], outline="")
    stripe.create_rectangle(520, 0, 1600, 3, fill=p["cyan"], outline="")

    inner = tk.Frame(header, bg=p["panel"], padx=10, pady=8)
    inner.pack(fill="x")

    # Emblem badge (56x56)
    badge = tk.Canvas(inner, width=56, height=56, bg=p["panel"], highlightthickness=0)
    badge.pack(side="left", padx=(0, 12))

    logo_path = find_asset_path(os.path.join("assets", "rabbit_logo.png"))
    loaded_png = False
    if logo_path:
        try:
            raw = tk.PhotoImage(file=logo_path)
            # Subsample down cleanly to ~54px without needing Pillow
            factor = max(1, int(max(raw.width(), raw.height()) / 54))
            scaled = raw.subsample(factor, factor) if factor > 1 else raw
            badge._logo_ref = scaled
            badge.create_image(28, 28, image=scaled)
            loaded_png = True
        except Exception:
            loaded_png = False

    if not loaded_png:
        # Crisp cyberpunk gear + rabbit ears vector emblem matching 7235.png palette
        badge.create_oval(3, 3, 53, 53, fill="#1E2233", outline=p["magenta"], width=2)
        badge.create_oval(7, 7, 49, 49, fill="#12141F", outline=p["cyan"], width=2)
        # Stylized rabbit ears
        badge.create_polygon(19, 28, 15, 11, 24, 15, 25, 28, fill="#CBD5E1", outline=p["magenta"], width=1)
        badge.create_polygon(37, 28, 41, 11, 32, 15, 31, 28, fill="#CBD5E1", outline=p["cyan"], width=1)
        # Head + glowing eyes
        badge.create_oval(16, 25, 40, 45, fill="#E2E8F0", outline=p["purple"], width=1)
        badge.create_oval(21, 32, 26, 36, fill=p["fail"], outline="")
        badge.create_oval(30, 32, 35, 36, fill=p["fail"], outline="")
        badge.create_polygon(26, 38, 30, 38, 28, 41, fill=p["magenta"], outline="")

    # Title + subtitle
    text_col = tk.Frame(inner, bg=p["panel"])
    text_col.pack(side="left", fill="x", expand=True)
    tk.Label(
        text_col,
        text=title_text,
        bg=p["panel"],
        fg=p["cyan"],
        font=("Segoe UI", 13, "bold"),
        anchor="w",
    ).pack(anchor="w")
    tk.Label(
        text_col,
        text=subtitle_text,
        bg=p["panel"],
        fg=p["magenta"],
        font=("Segoe UI", 9, "bold"),
        anchor="w",
    ).pack(anchor="w")

    if callable(right_widget_builder):
        right_box = tk.Frame(inner, bg=p["panel"])
        right_box.pack(side="right", padx=(8, 0))
        right_widget_builder(right_box)

    # Bottom divider
    tk.Frame(header, bg=p["border"], height=1).pack(fill="x")
    return header


class HoverTip:
    """Lightweight plain-English hover tooltip for non-technical users."""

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
            highlightbackground=PALETTE["cyan"],
            font=("Segoe UI", 8),
            padx=8,
            pady=4,
            wraplength=320,
        )
        lbl.pack()

    def _hide(self, _event=None):
        if self.tip:
            try:
                self.tip.destroy()
            except Exception:
                pass
            self.tip = None

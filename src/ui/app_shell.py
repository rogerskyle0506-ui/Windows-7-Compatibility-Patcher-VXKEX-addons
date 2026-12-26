"""Main Application Shell for Rabbit's Windows 7 Universal Revival Patcher v6.0."""

import json
import os
import sys
import tkinter as tk
from tkinter import messagebox

from src.core.event_bus import EventBus
from src.core.health_scanner import is_admin
from src.core.logger import configure_win7_openssl_guard, init_startup_logging, log_error, log_info
from src.core.menu_music import MenuMusicPlayer
from src.core.paths import APP_NAME, APP_VERSION, get_config_dir
from src.ui.error_tab import ErrorLookupTab
from src.ui.games_tab import GamesTab
from src.ui.mods_tab import ModsStoreTab
from src.ui.setup_view import GuidedSetupView
from src.ui.theme import (
    BG_CARD, BG_CARD_ALT, BG_DARK, BG_PANEL, BG_SIDEBAR, BORDER_SUBTLE,
    CRIMSON, CYAN, FONT_BODY_B, FONT_SMALL, FONT_SMALL_B, OK_GREEN,
    TEXT_PRIMARY, TEXT_SECONDARY, WARN_AMBER, apply_obsidian_theme,
    load_header_bg_photo, load_mascot_badge, make_button,
)
from src.ui.tls_tab import TlsBridgeTab
from src.ui.triage_tab import TriageTab
from src.ui.updater_tab import UpdaterTab
from src.ui.vxkex_tab import VxKexTab


def _state_file():
    return os.path.join(get_config_dir(), "setup_state_v6.json")


def _is_setup_completed():
    p = _state_file()
    if not os.path.isfile(p):
        return False
    try:
        with open(p, "r", encoding="utf-8") as f:
            return bool(json.load(f).get("setup_completed"))
    except Exception:
        return False


def _save_setup_completed(done=True):
    try:
        with open(_state_file(), "w", encoding="utf-8") as f:
            json.dump({"setup_completed": bool(done), "version": APP_VERSION}, f)
    except Exception:
        pass


NAV_ITEMS = [
    ("updater", "Win7 Updater",        "15-Point System Scan & Fixes"),
    ("games",   "Video Game Patches",  "Epic, Steam, Xbox, Rockstar, EA"),
    ("mods",    "Mods & Power Tools",  "51 Tweaks, Activators & Apps"),
    ("triage",  "Fix a Broken App",    "Async EXE / DLL Scanner & Stubs"),
    ("vxkex",   "Win10/11 App Mode",   "VxKex Profiles & Services"),
    ("errors",  "Error Translator",    "Plain-English Error Lookup"),
    ("tls",     "Internet Bridge",     "Local Modern TLS 1.3 Sidekick"),
]


class RabbitsRevivalApp:
    def __init__(self, root, initial_target=None):
        self.root = root
        self.initial_target = initial_target
        self.root.title("%s v%s" % (APP_NAME, APP_VERSION))
        self.root.geometry("1180x740")
        self.root.minsize(980, 640)

        apply_obsidian_theme(self.root)
        self.event_bus = EventBus(self.root)
        self.pro_var = tk.BooleanVar(value=False)
        self.status_var = tk.StringVar(value="Ready — Obsidian Forge v%s" % APP_VERSION)

        self.music = MenuMusicPlayer(volume_pct=50)
        self.music.start()

        self.container = tk.Frame(self.root, bg=BG_DARK)
        self.container.pack(fill="both", expand=True)

        self.pages = {}
        self.nav_rows = {}
        self.active_page = None
        self.tls_tab = None
        self.updater_tab = None

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if initial_target and os.path.isfile(initial_target):
            self._show_main_shell(start_page="triage", triage_file=initial_target)
        elif _is_setup_completed():
            self._show_main_shell(start_page="updater")
        else:
            self._show_setup_view()

    def _clear_container(self):
        for comp in (self.updater_tab, self.tls_tab):
            if comp is not None:
                try:
                    comp.shutdown()
                except Exception:
                    pass
        for child in self.container.winfo_children():
            child.destroy()
        self.pages.clear()
        self.nav_rows.clear()
        self.active_page = None
        self.tls_tab = None
        self.updater_tab = None

    def _show_setup_view(self):
        self._clear_container()
        GuidedSetupView(self.container, on_complete=self._finish_setup).pack(fill="both", expand=True)

    def _finish_setup(self, mark_done=True):
        if mark_done:
            _save_setup_completed(True)
        self._show_main_shell(start_page="updater")

    def _set_status(self, msg):
        def _do():
            try:
                self.status_var.set(str(msg))
            except Exception:
                pass
        self.root.after(0, _do)

    def _jump_and_run_action(self, action_id):
        self.select_page("updater")
        if self.updater_tab is not None:
            self.updater_tab.trigger_catalog_action(action_id, confirm=True)

    def _jump_and_scan_exe(self, exe_path):
        self.select_page("triage")
        if "triage" in self.pages:
            self.pages["triage"].load_and_scan(exe_path)

    def _show_main_shell(self, start_page="updater", triage_file=None):
        self._clear_container()

        # 1. Seamless 128px Full-Color Skull-Rabbit Hero Header
        hero = tk.Frame(self.container, bg=BG_DARK, height=128)
        hero.pack(fill="x")
        hero.pack_propagate(False)
        hero_canvas = tk.Canvas(hero, bg=BG_DARK, height=128, highlightthickness=0, bd=0)
        hero_canvas.pack(fill="both", expand=True)
        hbg = load_header_bg_photo()
        bg_id = hero_canvas.create_image(590, 64, anchor="center", image=hbg) if hbg is not None else None
        if hbg is not None:
            hero_canvas.hbg_ref = hbg

        left_hdr = tk.Frame(hero_canvas, bg=BG_DARK)
        tk.Label(left_hdr, text="RABBIT'S WIN7 REVIVAL", bg=BG_DARK, fg=TEXT_PRIMARY, font=("Segoe UI", 14, "bold"), anchor="w").pack(fill="x")
        tk.Label(left_hdr, text="UNIVERSAL PATCHER  •  v%s OBSIDIAN FORGE" % APP_VERSION, bg=BG_DARK, fg=CYAN, font=FONT_SMALL_B, anchor="w").pack(fill="x")
        left_id = hero_canvas.create_window(18, 64, anchor="w", window=left_hdr)

        right_hdr = tk.Frame(hero_canvas, bg=BG_DARK)
        tk.Label(right_hdr, text="ADMIN PRIVILEGES: ON" if is_admin() else "STANDARD USER (RUN AS ADMIN)", bg="#141923", fg=OK_GREEN if is_admin() else WARN_AMBER, font=FONT_SMALL_B, padx=9, pady=4).pack(anchor="e")
        make_button(right_hdr, "Backup & Setup", self._show_setup_view, kind="secondary", size="sm").pack(anchor="e", pady=(6, 0))
        right_id = hero_canvas.create_window(1162, 64, anchor="e", window=right_hdr)

        def _resize_hero(e):
            if bg_id is not None:
                hero_canvas.coords(bg_id, e.width // 2, 64)
            hero_canvas.coords(left_id, 18, 64)
            hero_canvas.coords(right_id, max(420, e.width - 18), 64)

        hero_canvas.bind("<Configure>", _resize_hero)
        tk.Frame(self.container, bg=CRIMSON, height=2).pack(fill="x")

        # 2. Split Body: Left Navigation Rail + Active Workspace
        body = tk.Frame(self.container, bg=BG_PANEL)
        body.pack(fill="both", expand=True)

        sidebar = tk.Frame(body, bg=BG_SIDEBAR, width=232)
        sidebar.pack(side="left", fill="y")
        sidebar.pack_propagate(False)

        brand = tk.Frame(sidebar, bg=BG_SIDEBAR, padx=12, pady=10)
        brand.pack(fill="x")
        badge = load_mascot_badge()
        if badge is not None:
            bl = tk.Label(brand, image=badge, bg=BG_SIDEBAR, bd=0)
            bl.image = badge
            bl.pack(side="left", padx=(0, 8))
        btxt = tk.Frame(brand, bg=BG_SIDEBAR)
        btxt.pack(side="left", fill="x", expand=True)
        tk.Label(btxt, text="CONTROL RAIL", bg=BG_SIDEBAR, fg=TEXT_PRIMARY, font=FONT_BODY_B, anchor="w").pack(fill="x")
        tk.Label(btxt, text="7 Revival Modules", bg=BG_SIDEBAR, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w").pack(fill="x")
        tk.Frame(sidebar, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10, pady=(0, 8))

        for key, title, subtitle in NAV_ITEMS:
            row = tk.Frame(sidebar, bg=BG_SIDEBAR, cursor="hand2")
            row.pack(fill="x", padx=8, pady=2)
            bar = tk.Frame(row, bg=BG_SIDEBAR, width=4)
            bar.pack(side="left", fill="y")
            inner = tk.Frame(row, bg=BG_SIDEBAR, padx=10, pady=7)
            inner.pack(side="left", fill="both", expand=True)
            t_lbl = tk.Label(inner, text=title, bg=BG_SIDEBAR, fg=TEXT_PRIMARY, font=FONT_BODY_B, anchor="w")
            t_lbl.pack(fill="x")
            s_lbl = tk.Label(inner, text=subtitle, bg=BG_SIDEBAR, fg=TEXT_SECONDARY, font=("Segoe UI", 7), anchor="w")
            s_lbl.pack(fill="x")
            self.nav_rows[key] = (row, bar, inner, t_lbl, s_lbl)
            for w in (row, inner, t_lbl, s_lbl):
                w.bind("<Button-1>", lambda _e, k=key: self.select_page(k))
                w.bind("<Enter>", lambda _e, k=key: self._hover_nav(k, True))
                w.bind("<Leave>", lambda _e, k=key: self._hover_nav(k, False))

        tk.Frame(sidebar, bg=BG_SIDEBAR).pack(fill="both", expand=True)
        tk.Frame(sidebar, bg=BORDER_SUBTLE, height=1).pack(fill="x", padx=10, pady=(6, 6))
        pro_box = tk.Frame(sidebar, bg=BG_CARD, padx=10, pady=8)
        pro_box.pack(fill="x", padx=10, pady=(0, 10))
        tk.Checkbutton(pro_box, text="Show Pro / Tech Details", variable=self.pro_var, command=self._on_pro_toggled, bg=BG_CARD, fg=CYAN, selectcolor=BG_DARK, activebackground=BG_CARD, activeforeground=CYAN, font=FONT_SMALL_B).pack(anchor="w")
        tk.Label(pro_box, text="Reveals KB numbers, registry keys & delay DLLs", bg=BG_CARD, fg=TEXT_SECONDARY, font=("Segoe UI", 7), wraplength=190, justify="left", anchor="w").pack(fill="x", pady=(2, 0))

        tk.Frame(body, bg=BORDER_SUBTLE, width=1).pack(side="left", fill="y")
        self.stage = tk.Frame(body, bg=BG_PANEL)
        self.stage.pack(side="left", fill="both", expand=True)

        self.updater_tab      = UpdaterTab(self.stage, self.pro_var, self.event_bus, self._set_status)
        self.pages["updater"] = self.updater_tab
        self.pages["games"]   = GamesTab(self.stage, on_run_action=self._jump_and_run_action, on_scan_exe=self._jump_and_scan_exe, on_vxkex_changed=lambda: self.event_bus.emit("system_changed", {"source": "games"}))
        self.pages["mods"]    = ModsStoreTab(self.stage, self.pro_var, self.event_bus, self._set_status)
        self.pages["triage"]  = TriageTab(self.stage, self.pro_var, self.event_bus, self._set_status)
        self.pages["vxkex"]   = VxKexTab(self.stage, self.pro_var, self.event_bus, self._set_status)
        self.pages["errors"]  = ErrorLookupTab(self.stage, self.pro_var, self._set_status)
        self.tls_tab          = TlsBridgeTab(self.stage, self._set_status)
        self.pages["tls"]     = self.tls_tab

        self.event_bus.subscribe("system_changed", lambda _p: self.pages["games"].refresh_status())

        tk.Frame(self.container, bg=BORDER_SUBTLE, height=1).pack(fill="x")
        sbar = tk.Frame(self.container, bg="#080A0E", height=28)
        sbar.pack(fill="x")
        sbar.pack_propagate(False)
        tk.Label(sbar, textvariable=self.status_var, bg="#080A0E", fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w").pack(side="left", padx=12, fill="x", expand=True)
        tk.Label(sbar, text="STUDIO AUDIO: 50% LOOP  •  WINDOWS 7 SP1 ENGINE", bg="#080A0E", fg=CYAN, font=("Segoe UI", 7, "bold")).pack(side="right", padx=12)

        self.select_page(start_page)
        if triage_file:
            self.pages["triage"].load_and_scan(triage_file)

    def _hover_nav(self, key, entering):
        if key == self.active_page:
            return
        row, bar, inner, t_lbl, s_lbl = self.nav_rows[key]
        bg = BG_CARD if entering else BG_SIDEBAR
        for w in (row, inner, t_lbl, s_lbl):
            w.configure(bg=bg)
        bar.configure(bg=BORDER_SUBTLE if entering else BG_SIDEBAR)

    def select_page(self, key):
        if key not in self.pages:
            return
        if self.active_page and self.active_page in self.pages:
            self.pages[self.active_page].pack_forget()
        self.active_page = key
        self.pages[key].pack(fill="both", expand=True)
        for k, (row, bar, inner, t_lbl, s_lbl) in self.nav_rows.items():
            if k == key:
                for w in (row, inner, t_lbl, s_lbl):
                    w.configure(bg=BG_CARD_ALT)
                bar.configure(bg=CRIMSON)
                t_lbl.configure(fg=CYAN)
            else:
                for w in (row, inner, t_lbl, s_lbl):
                    w.configure(bg=BG_SIDEBAR)
                bar.configure(bg=BG_SIDEBAR)
                t_lbl.configure(fg=TEXT_PRIMARY)

    def _on_pro_toggled(self):
        for page in self.pages.values():
            if hasattr(page, "refresh_pro_mode"):
                try:
                    page.refresh_pro_mode()
                except Exception:
                    pass

    def _on_close(self):
        for comp in (self.updater_tab, self.tls_tab, self.music):
            if comp is not None:
                try:
                    comp.shutdown() if hasattr(comp, "shutdown") else comp.stop()
                except Exception:
                    pass
        try:
            self.root.destroy()
        except Exception:
            pass


def main():
    configure_win7_openssl_guard()
    log_path = init_startup_logging()
    try:
        target = sys.argv[1] if len(sys.argv) > 1 and os.path.isfile(sys.argv[1]) else None
        root = tk.Tk()
        RabbitsRevivalApp(root, initial_target=target)
        log_info("Main GUI window initialized cleanly.")
        root.mainloop()
    except Exception as exc:
        log_error("Fatal startup exception", exc)
        try:
            r = tk.Tk()
            r.withdraw()
            messagebox.showerror("Rabbit's Win7 Revival Patcher — Startup Error", "An unexpected error occurred:\n\n%s\n\nDetailed crash log saved at:\n%s" % (exc, log_path))
            r.destroy()
        except Exception:
            pass
        raise

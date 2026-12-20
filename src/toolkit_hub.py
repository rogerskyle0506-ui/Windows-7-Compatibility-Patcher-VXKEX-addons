import os
import sys
import tempfile
import traceback
import faulthandler

# Prevent OpenSSL 1.1.1 AVX/AVX2 illegal-instruction crashes on Windows 7 CPUs
os.environ.setdefault("OPENSSL_ia32cap", "~0x200000200000000")

# Always log native C crashes & startup progress so the app can NEVER fail silently
_LOG_PATH = os.path.join(tempfile.gettempdir(), "RabbitsWin7Patcher_startup.log")
try:
    _FAULT_FILE = open(_LOG_PATH, "w", encoding="utf-8")
    faulthandler.enable(file=_FAULT_FILE, all_threads=True)
    _FAULT_FILE.write("Starting RabbitsWin7UniversalRevivalPatcher...\n")
    _FAULT_FILE.flush()
except Exception:
    _FAULT_FILE = None


def _trace(step):
    if _FAULT_FILE:
        try:
            _FAULT_FILE.write(f"[BOOT] {step}\n")
            _FAULT_FILE.flush()
        except Exception:
            pass

import time
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

_trace("Core stdlib + tkinter loaded")

from fix_engine import FixEngine
from win7_health import (
    get_system_profile,
    run_health_checks,
    apply_tls12_registry_fix,
    update_root_certificates,
    create_restore_point,
    is_admin,
)
from auto_patcher import (
    PATCH_CATALOG,
    build_patch_plan,
    run_patch_action,
    install_msu_file,
    install_cab_file,
    install_patcher_to_pc,
    is_setup_completed,
    mark_setup_completed,
    DownloadsWatcher,
    get_patch_cache_dir,
    get_install_dir,
)
from dll_triage import DllTriagePanel
from vxkex_manager import VxKexManagerPanel
from tls_sidekick import TLSSidekickServer, DEFAULT_HOST, DEFAULT_PORT
from menu_music import MenuMusicPlayer
from game_patcher import VideoGamePatchesPanel
from rabbit_theme import (
    PALETTE,
    apply_rabbit_theme,
    style_text_widget,
    build_rabbit_header,
    load_banner_photo,
    load_setup_bg_photo,
    HoverTip,
)


class GuidedSetupScreen(ttk.Frame):
    """
    Cinema Flanking 2-Step Guided Setup Screen:
    Displays the full-color, untouched Skull-Rabbit studio background (assets/rabbit_bg_setup.png)
    dead-center with ZERO dark overlay or washout:
      - Left dark wing  -> Step 1 (Safety Backup) + Step 2 (Install to PC & Open Patcher)
      - Center stage    -> 100% OPEN showcasing the Skull-Rabbit, waveforms & console!
      - Right dark wing -> Plain-English overview + Live Setup Status log
    """

    def __init__(self, parent, sys_profile, on_enter_main):
        super().__init__(parent)
        self.sys_profile = sys_profile
        self.on_enter_main = on_enter_main
        self.backup_done = False
        self.busy = False

        # Slim top title strip (keeps full room below for the full-size 16:9 artwork!)
        build_rabbit_header(
            self,
            "Rabbit's Windows 7 Universal Revival Patcher",
            f"Simple 2-Step Guided Setup  •  Detected: {sys_profile['summary']}",
            hero_mode=False,
        )

        # Full-bleed studio stage Canvas displaying the untouched background artwork
        self.stage = tk.Canvas(self, bg=PALETTE["bg"], highlightthickness=0, bd=0)
        self.stage.pack(fill="both", expand=True)

        bg_img = load_setup_bg_photo()
        self._bg_img_id = None
        if bg_img is not None:
            self.stage._bg_ref = bg_img
            self._bg_img_id = self.stage.create_image(560, 315, image=bg_img, anchor="center")

        # --- LEFT WING (docked in the natural 0%-25% dark studio wall: width 276px) ---
        left_wing = tk.Frame(self.stage, bg=PALETTE["bg"])

        # STEP 1 CARD
        self.card1 = tk.Frame(
            left_wing,
            bg=PALETTE["card"],
            padx=12,
            pady=12,
            highlightthickness=2,
            highlightbackground=PALETTE["crimson"],
        )
        self.card1.pack(fill="x", pady=(0, 12))

        s1_top = tk.Frame(self.card1, bg=PALETTE["card"])
        s1_top.pack(fill="x")
        tk.Label(
            s1_top,
            text="STEP 1 — Safety Backup",
            bg=PALETTE["card"],
            fg=PALETTE["crimson"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        self.lbl_s1_state = tk.Label(
            s1_top,
            text="WAITING",
            bg=PALETTE["card"],
            fg=PALETTE["warn"],
            font=("Segoe UI", 8, "bold"),
        )
        self.lbl_s1_state.pack(side="right")

        tk.Label(
            self.card1,
            text=(
                "Save a Windows System Restore Point first so you can always roll "
                "your PC right back to today's snapshot."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=248,
            justify="left",
            pady=6,
        ).pack(anchor="w")

        self.btn_step1 = ttk.Button(
            self.card1,
            text="1. Create Safety Backup Now",
            style="Primary.TButton",
            command=self.run_step1_backup,
        )
        self.btn_step1.pack(fill="x", pady=(2, 4))

        self.btn_skip1 = ttk.Button(
            self.card1,
            text="Skip Backup (Already Backed Up)",
            command=self.skip_step1,
        )
        self.btn_skip1.pack(fill="x")

        # STEP 2 CARD
        self.card2 = tk.Frame(
            left_wing,
            bg=PALETTE["card"],
            padx=12,
            pady=12,
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        self.card2.pack(fill="x", pady=(0, 12))

        s2_top = tk.Frame(self.card2, bg=PALETTE["card"])
        s2_top.pack(fill="x")
        tk.Label(
            s2_top,
            text="STEP 2 — Install Patcher",
            bg=PALETTE["card"],
            fg=PALETTE["cyan"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        self.lbl_s2_state = tk.Label(
            s2_top,
            text="STEP 1 FIRST",
            bg=PALETTE["card"],
            fg=PALETTE["muted"],
            font=("Segoe UI", 8, "bold"),
        )
        self.lbl_s2_state.pack(side="right")

        tk.Label(
            self.card2,
            text=(
                "Installs Rabbit's Patcher onto your PC, adds the Skull-Rabbit icon to "
                "your Desktop & right-click menu, and opens the Revival Patcher automatically."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=248,
            justify="left",
            pady=6,
        ).pack(anchor="w")

        self.btn_step2 = ttk.Button(
            self.card2,
            text="2. Install to PC & Open Patcher",
            style="Green.TButton",
            command=self.run_step2_install,
            state="disabled",
        )
        self.btn_step2.pack(fill="x", pady=(2, 4))

        ttk.Button(
            self.card2,
            text="Open Without Installing",
            command=lambda: self.on_enter_main(),
        ).pack(fill="x")

        # --- RIGHT WING (docked in the natural 75%-100% dark studio wall: width 276px) ---
        right_wing = tk.Frame(self.stage, bg=PALETTE["bg"])

        info_card = tk.Frame(
            right_wing,
            bg=PALETTE["card"],
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        info_card.pack(fill="x", pady=(0, 12))
        tk.Label(
            info_card,
            text="Keep Windows 7 Alive",
            bg=PALETTE["card"],
            fg=PALETTE["cyan"],
            font=("Segoe UI", 10, "bold"),
            anchor="w",
        ).pack(anchor="w")
        tk.Label(
            info_card,
            text=(
                "• Works on ALL Windows 7 editions\n"
                "• Deep-scans 15 system requirements\n"
                "• Plain-English steps & live progress\n"
                "• Dedicated Epic, Steam & Xbox fixes\n"
                "• 100% local, ad-free & user-confirmed"
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            justify="left",
            wraplength=248,
            pady=4,
        ).pack(anchor="w")
        tk.Label(
            info_card,
            text=f"Folder: {get_install_dir()}",
            bg=PALETTE["card"],
            fg=PALETTE["muted"],
            font=("Segoe UI", 7),
            wraplength=248,
            justify="left",
        ).pack(anchor="w", pady=(2, 0))

        # Live Setup Status Card
        log_card = tk.Frame(
            right_wing,
            bg=PALETTE["card"],
            padx=10,
            pady=10,
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        log_card.pack(fill="both", expand=True)
        tk.Label(
            log_card,
            text="Live Setup Status",
            bg=PALETTE["card"],
            fg=PALETTE["cyan"],
            font=("Segoe UI", 9, "bold"),
            anchor="w",
        ).pack(anchor="w", pady=(0, 4))
        self.prog = ttk.Progressbar(log_card, mode="indeterminate")
        self.prog.pack(fill="x", pady=(0, 6))
        self.log_txt = tk.Text(log_card, wrap="word", height=13, width=32)
        style_text_widget(self.log_txt, mono=True)
        self.log_txt.pack(fill="both", expand=True)

        # Place left & right wings on the Canvas so the CENTER stays 100% open for the Skull-Rabbit!
        self._left_win = self.stage.create_window(16, 18, window=left_wing, anchor="nw", width=278)
        self._right_win = self.stage.create_window(1104, 18, window=right_wing, anchor="ne", width=278)

        def _layout_stage(event):
            w = max(920, event.width)
            h = max(560, event.height)
            if self._bg_img_id is not None:
                self.stage.coords(self._bg_img_id, w // 2, h // 2)
            wing_w = min(295, max(250, int(w * 0.245)))
            self.stage.coords(self._left_win, 14, 16)
            self.stage.itemconfigure(self._left_win, width=wing_w)
            self.stage.coords(self._right_win, w - 14, 16)
            self.stage.itemconfigure(self._right_win, width=wing_w, height=max(420, h - 32))

        self.stage.bind("<Configure>", _layout_stage)

        self.log("Welcome! Click '1. Create Safety Backup Now' on the left to start.", "cyan")
        if not is_admin() and os.name == "nt":
            self.log("[TIP] Right-click the EXE and pick 'Run as administrator' for full patching.", "warn")

    def log(self, msg, tag=None):
        def _w():
            ts = time.strftime("%H:%M:%S")
            self.log_txt.insert("end", f"[{ts}] {msg}\n", tag or "")
            self.log_txt.see("end")
        self.after(0, _w)

    def _unlock_step2(self):
        self.card1.configure(highlightbackground=PALETTE["pass"], highlightthickness=1)
        self.card2.configure(highlightbackground=PALETTE["cyan"], highlightthickness=2)
        self.lbl_s2_state.configure(text="READY — CLICK BELOW", fg=PALETTE["cyan"])
        self.btn_step2.configure(state="normal")

    def run_step1_backup(self):
        if self.busy:
            return
        self.busy = True
        self.btn_step1.configure(state="disabled")
        self.btn_skip1.configure(state="disabled")
        self.lbl_s1_state.configure(text="WORKING...", fg=PALETTE["cyan"])
        self.prog.start(12)
        self.log(">>> Creating Windows 7 System Restore Point (this takes 15-45 seconds)...", "magenta")

        def worker():
            ok, msg = create_restore_point(log_cb=lambda m: self.log(m))
            def done():
                self.prog.stop()
                self.busy = False
                if ok:
                    self.backup_done = True
                    self.lbl_s1_state.configure(text="BACKUP SAVED", fg=PALETTE["pass"])
                    self.log(f"[OK] {msg}", "ok")
                    self.log("Now move on to Step 2 — click 'Step 2: Install to My PC & Open Patcher'!", "cyan")
                    self._unlock_step2()
                else:
                    self.lbl_s1_state.configure(text="SKIPPED / OFF", fg=PALETTE["warn"])
                    self.log(f"[WARN] {msg}", "warn")
                    self.log("System Protection may be turned off on C:. You can still move on to Step 2!", "cyan")
                    self.btn_step1.configure(state="normal")
                    self._unlock_step2()
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def skip_step1(self):
        if self.busy:
            return
        self.lbl_s1_state.configure(text="SKIPPED", fg=PALETTE["muted"])
        self.log("Skipped Step 1 backup. Now click 'Step 2: Install to My PC & Open Patcher'!", "cyan")
        self._unlock_step2()

    def run_step2_install(self):
        if self.busy:
            return
        self.busy = True
        self.btn_step2.configure(state="disabled")
        self.lbl_s2_state.configure(text="INSTALLING...", fg=PALETTE["cyan"])
        self.prog.start(12)
        self.log(">>> Installing Rabbit's Windows 7 Universal Revival Patcher to your PC...", "cyan")

        def worker():
            ok, res = install_patcher_to_pc(log_cb=lambda m: self.log(m))
            if self.backup_done:
                mark_setup_completed(installed_exe=res if ok else "", backup_done=True)

            def done():
                self.prog.stop()
                self.busy = False
                if ok:
                    self.lbl_s2_state.configure(text="INSTALLED!", fg=PALETTE["pass"])
                    self.card2.configure(highlightbackground=PALETTE["pass"], highlightthickness=2)
                    self.log("[OK] Install complete! Opening Rabbit's Windows 7 Universal Revival Patcher...", "ok")
                    self.after(900, self.on_enter_main)
                else:
                    self.lbl_s2_state.configure(text="ISSUE", fg=PALETTE["fail"])
                    self.log(f"[WARN] {res}", "warn")
                    self.btn_step2.configure(state="normal")
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()


class MainRevivalApp(ttk.Frame):
    """
    Main Windows 7 Universal Revival Patcher — designed to feel as simple and clear
    as Windows 7 Windows Update, while keeping deep technical power one click away.
    """

    def __init__(self, parent, sys_profile, initial_scan_file=None, on_open_setup=None):
        super().__init__(parent)
        self.root = parent
        self.sys_profile = sys_profile
        self.on_open_setup = on_open_setup
        self.fix_engine = FixEngine()
        self.tls_server = None
        self.pro_mode_var = tk.BooleanVar(value=False)
        self.health_results = []
        self.patch_plan = []
        self.plan_vars = {}
        self._busy = False
        self.msu_watcher = DownloadsWatcher(
            on_msu_detected=self._on_msu_found_in_downloads,
            log_cb=lambda m: self.log_wizard(m, "cyan"),
        )

        # Top Rabbit Header
        def build_right_controls(box):
            row1 = tk.Frame(box, bg=PALETTE["bg"])
            row1.pack(anchor="e", pady=(0, 4))
            admin_color = PALETTE["pass"] if is_admin() else PALETTE["fail"]
            admin_txt = "ADMIN: READY" if is_admin() else "RUN AS ADMIN"
            tk.Label(
                row1,
                text=admin_txt,
                bg=PALETTE["card"],
                fg=admin_color,
                font=("Segoe UI", 8, "bold"),
                padx=8,
                pady=2,
                relief="solid",
                bd=1,
            ).pack(side="left", padx=(0, 6))
            if callable(self.on_open_setup):
                ttk.Button(row1, text="Backup & Setup Wizard", command=self.on_open_setup).pack(side="left")

            chk = ttk.Checkbutton(
                box,
                text="Pro Mode (Show Technical KB & Registry Details)",
                style="Panel.TCheckbutton",
                variable=self.pro_mode_var,
                command=self._refresh_labels_for_mode,
            )
            chk.pack(anchor="e")
            HoverTip(chk, "Turn ON to see technical Windows KB numbers and registry paths. Keep OFF for simple everyday English.")

        build_rabbit_header(
            self,
            "Rabbit's Windows 7 Universal Revival Patcher",
            f"All-Editions Universal Updater  •  {self.sys_profile['summary']}",
            right_widget_builder=build_right_controls,
        )

        # Clean 6-Tab Notebook in Everyday English
        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_wizard = ttk.Frame(self.nb, padding=8)
        self.tab_triage = ttk.Frame(self.nb)
        self.tab_errors = ttk.Frame(self.nb, padding=8)
        self.tab_vxkex = ttk.Frame(self.nb)
        self.tab_tls = ttk.Frame(self.nb, padding=8)
        self.tab_apps = ttk.Frame(self.nb, padding=8)
        self.tab_games = ttk.Frame(self.nb)

        self.nb.add(self.tab_wizard, text="1. Windows 7 Updater")
        self.nb.add(self.tab_triage, text="2. Fix a Broken Program")
        self.nb.add(self.tab_errors, text="3. Look Up an Error")
        self.nb.add(self.tab_vxkex, text="4. Windows 10/11 App Mode")
        self.nb.add(self.tab_tls, text="5. Modern Internet Bridge")
        self.nb.add(self.tab_apps, text="6. Essential Win7 Apps")
        self.nb.add(self.tab_games, text="7. Video Game Patches")

        self._build_updater_tab()
        self._build_triage_tab(initial_scan_file)
        self._build_error_tab()
        self._build_vxkex_tab()
        self._build_tls_tab()
        self._build_apps_tab()
        self._build_games_tab()

        if initial_scan_file:
            self.nb.select(self.tab_triage)

    # ==================================================================
    # TAB 1: Windows 7 Windows-Update-Style Home Screen
    # ==================================================================
    def _build_updater_tab(self):
        # Windows 7 Updater Style Status Shield Banner
        self.shield_bar = tk.Frame(
            self.tab_wizard,
            bg=PALETTE["card"],
            highlightthickness=1,
            highlightbackground=PALETTE["border"],
        )
        self.shield_bar.pack(fill="x", pady=(0, 8))

        self.shield_stripe = tk.Frame(self.shield_bar, bg=PALETTE["cyan"], width=10)
        self.shield_stripe.pack(side="left", fill="y")

        shield_body = tk.Frame(self.shield_bar, bg=PALETTE["card"], padx=14, pady=10)
        shield_body.pack(side="left", fill="both", expand=True)

        self.lbl_banner_title = tk.Label(
            shield_body,
            text="Checking your Windows 7 PC for missing updates and fixes...",
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 12, "bold"),
            anchor="w",
        )
        self.lbl_banner_title.pack(anchor="w")

        self.lbl_banner_sub = tk.Label(
            shield_body,
            text="Nothing is changed until you review the list and click Install.",
            bg=PALETTE["card"],
            fg=PALETTE["muted"],
            font=("Segoe UI", 9),
            anchor="w",
        )
        self.lbl_banner_sub.pack(anchor="w", pady=(2, 0))

        shield_actions = tk.Frame(self.shield_bar, bg=PALETTE["card"], padx=12, pady=10)
        shield_actions.pack(side="right")

        self.btn_run_all = ttk.Button(
            shield_actions,
            text="Install All Needed Fixes",
            style="Green.TButton",
            command=self.confirm_and_run_plan,
            state="disabled",
        )
        self.btn_run_all.pack(side="right", padx=(6, 0))
        HoverTip(self.btn_run_all, "Reviews every checked fix with you, then applies registry updates and downloads/runs official installers automatically.")

        self.btn_deep_scan = ttk.Button(
            shield_actions,
            text="Check for Missing Fixes",
            style="Cyan.TButton",
            command=self.start_deep_scan,
        )
        self.btn_deep_scan.pack(side="right")

        # Secondary utility bar
        subbar = ttk.Frame(self.tab_wizard)
        subbar.pack(fill="x", pady=(0, 6))
        self.btn_run_one = ttk.Button(subbar, text="Fix Highlighted Row Only", command=self.run_selected_item_only, state="disabled")
        self.btn_run_one.pack(side="left", padx=2)
        ttk.Button(subbar, text="Save Safety Restore Point", command=self._do_restore_point).pack(side="left", padx=4)
        ttk.Button(subbar, text="Install Local .MSU / .CAB File...", command=self._install_local_pkg).pack(side="left", padx=4)
        self.btn_watch = ttk.Button(subbar, text="Auto-Install Downloaded Updates (.msu): OFF", command=self.toggle_msu_watcher)
        self.btn_watch.pack(side="right", padx=2)
        HoverTip(self.btn_watch, "When ON, any Microsoft .msu patch you download in your browser is installed automatically after you click Yes.")

        # Split pane: Top = Scan Table + Checklist | Bottom = Live Progress & Plain-English Log
        paned = ttk.PanedWindow(self.tab_wizard, orient="vertical")
        paned.pack(fill="both", expand=True)

        top_split = ttk.PanedWindow(paned, orient="horizontal")
        paned.add(top_split, weight=3)

        # Left: Deep System Check Results
        scan_frame = ttk.LabelFrame(top_split, text="Your Windows 7 System Health (15 Deep Checks)", padding=4)
        cols = ("status", "item", "detail")
        self.health_tree = ttk.Treeview(scan_frame, columns=cols, show="headings", height=10)
        self.health_tree.heading("status", text="Status")
        self.health_tree.heading("item", text="System Check")
        self.health_tree.heading("detail", text="Result")
        self.health_tree.column("status", width=65, anchor="center")
        self.health_tree.column("item", width=255)
        self.health_tree.column("detail", width=290)
        self.health_tree.tag_configure("PASS", foreground=PALETTE["pass"])
        self.health_tree.tag_configure("WARN", foreground=PALETTE["warn"])
        self.health_tree.tag_configure("FAIL", foreground=PALETTE["fail"])
        self.health_tree.tag_configure("INFO", foreground=PALETTE["cyan"])
        vsb_h = ttk.Scrollbar(scan_frame, orient="vertical", command=self.health_tree.yview)
        self.health_tree.configure(yscrollcommand=vsb_h.set)
        self.health_tree.pack(side="left", fill="both", expand=True)
        vsb_h.pack(side="right", fill="y")
        self.health_tree.bind("<<TreeviewSelect>>", self._on_health_select)
        top_split.add(scan_frame, weight=3)

        # Right: Windows-Update-Style Checklist
        plan_frame = ttk.LabelFrame(top_split, text="Updates & Fixes Ready to Install", padding=6)
        self.plan_canvas = tk.Canvas(plan_frame, bg=PALETTE["panel"], highlightthickness=0)
        plan_vsb = ttk.Scrollbar(plan_frame, orient="vertical", command=self.plan_canvas.yview)
        self.plan_inner = tk.Frame(self.plan_canvas, bg=PALETTE["panel"])
        self.plan_inner.bind("<Configure>", lambda e: self.plan_canvas.configure(scrollregion=self.plan_canvas.bbox("all")))
        self.plan_canvas.create_window((0, 0), window=self.plan_inner, anchor="nw")
        self.plan_canvas.configure(yscrollcommand=plan_vsb.set)
        self.plan_canvas.pack(side="left", fill="both", expand=True)
        plan_vsb.pack(side="right", fill="y")
        top_split.add(plan_frame, weight=2)

        # Bottom: Live Progress + Activity Feed
        log_frame = ttk.LabelFrame(paned, text="Live Activity Feed (Watch Every Step As It Runs)", padding=6)
        prog_row = ttk.Frame(log_frame)
        prog_row.pack(fill="x", pady=(0, 4))
        self.prog_var = tk.IntVar(value=0)
        self.prog_bar = ttk.Progressbar(prog_row, variable=self.prog_var, maximum=100)
        self.prog_bar.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.prog_lbl = ttk.Label(prog_row, text="Starting check...", style="Muted.TLabel")
        self.prog_lbl.pack(side="right")

        self.wizard_log = tk.Text(log_frame, wrap="word", height=8)
        style_text_widget(self.wizard_log, mono=True)
        log_vsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.wizard_log.yview)
        self.wizard_log.configure(yscrollcommand=log_vsb.set)
        self.wizard_log.pack(side="left", fill="both", expand=True)
        log_vsb.pack(side="right", fill="y")
        paned.add(log_frame, weight=2)

        self._health_map = {}
        self.log_wizard("Rabbit's Windows 7 Universal Revival Patcher v5.3 ready!", "cyan")
        self.log_wizard(f"System: {self.sys_profile['summary']}", "muted")
        self.log_wizard(f"Downloads folder for updates: {get_patch_cache_dir()}", "muted")
        self.after(200, self.start_deep_scan)

    def log_wizard(self, msg, tag=None):
        def _write():
            ts = time.strftime("%H:%M:%S")
            line = f"[{ts}] {msg}\n"
            chosen = tag
            if not chosen:
                low = msg.lower()
                if "[ok]" in low or "pass" in low or "installed!" in low or "complete" in low:
                    chosen = "ok"
                elif "[warn]" in low or "[tip]" in low:
                    chosen = "warn"
                elif "[fail]" in low or "error" in low:
                    chosen = "fail"
                elif ">>>" in msg or "[reg]" in low or "[cert]" in low or "[update]" in low:
                    chosen = "magenta"
                elif "[net]" in low or "[run]" in low or "[watch]" in low:
                    chosen = "cyan"
            if chosen:
                self.wizard_log.insert("end", line, chosen)
            else:
                self.wizard_log.insert("end", line)
            self.wizard_log.see("end")
        self.after(0, _write)

    def _set_progress(self, pct, status_text):
        def _upd():
            self.prog_var.set(max(0, min(100, int(pct))))
            self.prog_lbl.config(text=status_text)
        self.after(0, _upd)

    def start_deep_scan(self):
        if self._busy:
            return
        self._busy = True
        self.btn_deep_scan.config(state="disabled")
        self.shield_stripe.config(bg=PALETTE["cyan"])
        self.lbl_banner_title.config(text="Scanning your Windows 7 PC for missing updates and fixes...")
        self.lbl_banner_sub.config(text="Checking all Windows 7 patches, app libraries, certificates, and compatibility engines...")
        self._set_progress(20, "Scanning Windows 7 system files & settings...")
        self.log_wizard(">>> Scanning your Windows 7 PC...", "cyan")

        def worker():
            try:
                results = run_health_checks(log_cb=lambda m: self.log_wizard(m))
                plan = build_patch_plan(results)
                self.after(0, lambda: self._finish_deep_scan(results, plan))
            except Exception as e:
                self.log_wizard(f"[ERROR] Scan failed: {e}", "fail")
                self.after(0, self._unlock_busy)

        threading.Thread(target=worker, daemon=True).start()

    def _unlock_busy(self):
        self._busy = False
        self.btn_deep_scan.config(state="normal")

    def _finish_deep_scan(self, results, plan):
        self.health_results = results
        self.patch_plan = plan
        self._render_health_table()
        self._render_patch_plan()

        fails = sum(1 for r in results if r["status"] == "FAIL")
        warns = sum(1 for r in results if r["status"] == "WARN")
        if plan:
            self.btn_run_all.config(state="normal", text=f"Install All Needed Fixes ({len(plan)})")
            if fails > 0:
                self.shield_stripe.config(bg=PALETTE["fail"])
                self.lbl_banner_title.config(text=f"{fails} important fix(es) and {warns} recommended update(s) are available")
            else:
                self.shield_stripe.config(bg=PALETTE["warn"])
                self.lbl_banner_title.config(text=f"{len(plan)} recommended Windows 7 update(s) are available")
            self.lbl_banner_sub.config(text="Review the checked list on the right, then click 'Install All Needed Fixes' to begin.")
            self._set_progress(100, f"Scan complete: {len(plan)} update(s) ready to install.")
            self.log_wizard(f"[OK] Scan finished! {len(plan)} fix(es) ready. Click 'Install All Needed Fixes' when ready.", "ok")
        else:
            self.btn_run_all.config(state="disabled", text="Up to Date")
            self.shield_stripe.config(bg=PALETTE["pass"])
            self.lbl_banner_title.config(text="Your Windows 7 PC is up to date!")
            self.lbl_banner_sub.config(text="All core Windows 7 patches, app libraries, certificates, and VxKex passed.")
            self._set_progress(100, "Everything looks great — no critical fixes needed!")
            self.log_wizard("[OK] All 15 Windows 7 checks passed! Your system is ready for modern apps.", "ok")
        self._unlock_busy()

    def _render_health_table(self):
        for item in self.health_tree.get_children():
            self.health_tree.delete(item)
        self._health_map.clear()
        pro = self.pro_mode_var.get()
        for row in self.health_results:
            label = row["name"] if pro else row.get("plain_name", row["name"])
            status = row["status"]
            friendly_status = {"PASS": "OK", "FAIL": "NEEDED", "WARN": "UPDATE", "INFO": "INFO"}.get(status, status) if not pro else status
            iid = self.health_tree.insert("", "end", values=(friendly_status, label, row["detail"]), tags=(status,))
            self._health_map[iid] = row

    def _render_patch_plan(self):
        for w in self.plan_inner.winfo_children():
            w.destroy()
        self.plan_vars.clear()
        pro = self.pro_mode_var.get()

        if not self.patch_plan:
            tk.Label(
                self.plan_inner,
                text="All core Windows 7 updates and app libraries are already installed!\n\nOpen Tab 6 anytime to install Supermium or r3dfox browsers.",
                bg=PALETTE["panel"],
                fg=PALETTE["pass"],
                wraplength=340,
                justify="left",
                font=("Segoe UI", 9, "bold"),
                pady=12,
            ).pack(anchor="w")
            return

        for idx, item in enumerate(self.patch_plan, 1):
            aid = item["id"]
            var = tk.BooleanVar(value=True)
            self.plan_vars[aid] = var

            card = tk.Frame(self.plan_inner, bg=PALETTE["card"], padx=8, pady=6, highlightthickness=1, highlightbackground=PALETTE["border"])
            card.pack(fill="x", pady=4)

            top_row = tk.Frame(card, bg=PALETTE["card"])
            top_row.pack(fill="x")
            chk = tk.Checkbutton(
                top_row,
                text=f"{idx}. {item['title']}",
                variable=var,
                bg=PALETTE["card"],
                fg=PALETTE["text"],
                selectcolor=PALETTE["input"],
                activebackground=PALETTE["card"],
                activeforeground=PALETTE["cyan"],
                font=("Segoe UI", 9, "bold"),
                anchor="w",
                wraplength=310,
                justify="left",
            )
            chk.pack(side="left", fill="x", expand=True)

            desc = item["tech_desc"] if pro else item["plain_desc"]
            tk.Label(
                card,
                text=desc,
                bg=PALETTE["card"],
                fg=PALETTE["muted"],
                wraplength=325,
                justify="left",
                font=("Segoe UI", 8),
            ).pack(anchor="w", pady=(2, 4))

            btn_row = tk.Frame(card, bg=PALETTE["card"])
            btn_row.pack(fill="x")
            tag_color = PALETTE["fail"] if item["priority"] == "Important" else PALETTE["warn"]
            tk.Label(btn_row, text=f"{item['priority']}  •  {item['category']}", bg=PALETTE["card"], fg=tag_color, font=("Segoe UI", 8, "bold")).pack(side="left")
            ttk.Button(btn_row, text="Install", command=lambda a=aid: self._run_single_action_confirmed(a)).pack(side="right")

    def _refresh_labels_for_mode(self):
        self._render_health_table()
        self._render_patch_plan()

    def _on_health_select(self, _event=None):
        sel = self.health_tree.selection()
        if not sel:
            self.btn_run_one.config(state="disabled")
            return
        row = self._health_map.get(sel[0])
        self.btn_run_one.config(state="normal" if (row and row.get("action_id")) else "disabled")

    def run_selected_item_only(self):
        sel = self.health_tree.selection()
        if not sel:
            return
        row = self._health_map.get(sel[0])
        if row and row.get("action_id"):
            self._run_single_action_confirmed(row["action_id"])

    def _run_single_action_confirmed(self, action_id):
        if self._busy:
            messagebox.showinfo("Please Wait", "An update is already running right now.")
            return
        item = PATCH_CATALOG.get(action_id)
        if not item:
            return
        if not messagebox.askyesno(
            "Confirm This Fix",
            f"Ready to install:\n\n  • {item['title']}\n\n"
            f"What this does:\n{item['plain_desc']}\n\nGo ahead?",
        ):
            return
        self._execute_action_list([action_id], ask_restore=False)

    def confirm_and_run_plan(self):
        if self._busy:
            return
        chosen = [item["id"] for item in self.patch_plan if self.plan_vars.get(item["id"], tk.BooleanVar(value=False)).get()]
        if not chosen:
            messagebox.showinfo("Nothing Checked", "Check at least one update in the list on the right first.")
            return

        summary_lines = [f"  {i}. {PATCH_CATALOG[aid]['title']}" for i, aid in enumerate(chosen, 1)]
        msg = (
            f"Ready to install {len(chosen)} checked Windows 7 fix(es):\n\n"
            + "\n".join(summary_lines)
            + "\n\nYou can watch every step live in the Activity Feed below.\n"
            + "Continue?"
        )
        if not messagebox.askyesno("Confirm Windows 7 Updates", msg):
            return

        self._execute_action_list(chosen, ask_restore=False)

    def _execute_action_list(self, action_ids, ask_restore=False):
        self._busy = True
        self.btn_deep_scan.config(state="disabled")
        self.btn_run_all.config(state="disabled")

        has_msu = any(PATCH_CATALOG.get(a, {}).get("mode") == "ms_catalog" for a in action_ids)
        if has_msu and not self.msu_watcher.is_running:
            self.msu_watcher.start()
            self.btn_watch.config(text="Auto-Install Downloaded Updates (.msu): ON")

        def worker():
            try:
                total_steps = len(action_ids) + (1 if ask_restore else 0)
                step_num = 0
                if ask_restore:
                    step_num += 1
                    self._set_progress(5, "Saving Windows Safety Restore Point...")
                    ok, rmsg = create_restore_point(log_cb=lambda m: self.log_wizard(m))
                    self.log_wizard(("[OK] " if ok else "[WARN] ") + rmsg)

                for aid in action_ids:
                    step_num += 1
                    base_pct = int(((step_num - 1) / float(max(1, total_steps))) * 100)
                    title = PATCH_CATALOG[aid]["title"]
                    self._set_progress(base_pct, f"Step {step_num} of {total_steps}: {title}")

                    def on_dl_prog(pct, done_b, tot_b):
                        mb_done = done_b / (1024.0 * 1024.0)
                        if tot_b > 0:
                            mb_tot = tot_b / (1024.0 * 1024.0)
                            self._set_progress(pct, f"Downloading: {mb_done:.1f} / {mb_tot:.1f} MB ({pct}%)")
                        else:
                            self._set_progress(50, f"Downloading: {mb_done:.1f} MB...")

                    ok, amsg = run_patch_action(aid, log_cb=lambda m: self.log_wizard(m), progress_cb=on_dl_prog)
                    self.log_wizard(("[OK] " if ok else "[WARN] ") + amsg)

                self._set_progress(100, "All selected updates started! Click 'Check for Missing Fixes' once setups finish.")
                self.log_wizard(">>> All selected updates processed! Click 'Check for Missing Fixes' once finished (or after restarting).", "ok")
            finally:
                self.after(0, self._unlock_after_batch)

        threading.Thread(target=worker, daemon=True).start()

    def _unlock_after_batch(self):
        self._busy = False
        self.btn_deep_scan.config(state="normal")
        if self.patch_plan:
            self.btn_run_all.config(state="normal")

    def toggle_msu_watcher(self):
        if self.msu_watcher.is_running:
            self.msu_watcher.stop()
            self.btn_watch.config(text="Auto-Install Downloaded Updates (.msu): OFF")
        else:
            self.msu_watcher.start()
            self.btn_watch.config(text="Auto-Install Downloaded Updates (.msu): ON")

    def _on_msu_found_in_downloads(self, pkg_path):
        def _prompt():
            fname = os.path.basename(pkg_path)
            self.log_wizard(f"[WATCH] Finished download detected: {fname}", "cyan")
            if messagebox.askyesno(
                "Windows 7 Update Ready to Install!",
                f"We noticed you just downloaded:\n\n  {fname}\n\n"
                "Install it automatically right now? (Watch live progress in the Activity Feed.)",
            ):
                self._run_local_pkg_install(pkg_path)
        self.after(0, _prompt)

    def _install_local_pkg(self):
        path = filedialog.askopenfilename(
            title="Select a Windows Update (.msu or .cab) file to install",
            filetypes=[("Windows Updates (.msu, .cab)", "*.msu;*.cab"), ("All Files", "*.*")],
        )
        if path:
            self._run_local_pkg_install(path)

    def _run_local_pkg_install(self, pkg_path):
        fname = os.path.basename(pkg_path)
        self._set_progress(30, f"Installing {fname} via Windows DISM...")
        self.log_wizard(f">>> Starting automatic install of {fname}...", "magenta")

        def _inst():
            if pkg_path.lower().endswith(".cab"):
                ok, msg = install_cab_file(pkg_path, log_cb=lambda m: self.log_wizard(m))
            else:
                ok, msg = install_msu_file(pkg_path, log_cb=lambda m: self.log_wizard(m))
            self.log_wizard(("[OK] " if ok else "[WARN] ") + msg)
            self._set_progress(100, msg)
            def _notify():
                if ok:
                    messagebox.showinfo("Update Installed", msg)
                    self.start_deep_scan()
                else:
                    messagebox.showwarning("Update Notice", msg)
            self.after(0, _notify)

        threading.Thread(target=_inst, daemon=True).start()

    def _do_restore_point(self):
        self.log_wizard(">>> Saving a Windows 7 Safety Restore Point...", "cyan")
        def worker():
            ok, msg = create_restore_point(log_cb=lambda m: self.log_wizard(m))
            self.log_wizard(("[OK] " if ok else "[WARN] ") + msg)
            self.after(0, lambda: messagebox.showinfo("Safety Backup", msg) if ok else messagebox.showerror("Safety Backup", msg))
        threading.Thread(target=worker, daemon=True).start()

    # ==================================================================
    # TAB 2..6
    # ==================================================================
    def _build_triage_tab(self, initial_scan_file):
        self.triage_panel = DllTriagePanel(
            self.tab_triage,
            fix_engine=self.fix_engine,
            initial_file=initial_scan_file,
            on_vxkex_added=lambda: self.vxkex_panel.refresh(),
        )
        self.triage_panel.pack(fill="both", expand=True)

    def _build_error_tab(self):
        ttk.Label(
            self.tab_errors,
            text="Got an error popup? Type or paste the error code (like 0xc000007b), missing file name, or popup text below for plain-English steps:",
            style="Muted.TLabel",
        ).pack(anchor="w")

        qrow = ttk.Frame(self.tab_errors)
        qrow.pack(fill="x", pady=6)
        self.err_query = tk.StringVar()
        ent = ttk.Entry(qrow, textvariable=self.err_query, font=("Segoe UI", 10))
        ent.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ent.bind("<Return>", lambda e: self.lookup_error())
        ttk.Button(qrow, text="Find Plain-English Fix", style="Primary.TButton", command=self.lookup_error).pack(side="left", padx=2)
        ttk.Button(qrow, text="Show All Fixes", command=self.show_all_fixes).pack(side="left", padx=2)

        qbtns = ttk.Frame(self.tab_errors)
        qbtns.pack(fill="x", pady=(0, 6))
        ttk.Label(qbtns, text="Common Errors:", style="Muted.TLabel").pack(side="left", padx=(0, 4))
        for sample in (
            "0xc000007b",
            "The parameter is incorrect",
            "api-ms-win-crt-runtime-l1-1-0.dll",
            "VCRUNTIME140.dll",
            "ProcessPrng",
            "Requires Windows 10",
            "Entry Point Not Found",
        ):
            ttk.Button(
                qbtns,
                text=sample,
                command=lambda s=sample: (self.err_query.set(s), self.lookup_error()),
            ).pack(side="left", padx=2)

        self.err_tree = ttk.Treeview(self.tab_errors, columns=("cat", "title"), show="headings", height=6)
        self.err_tree.heading("cat", text="Topic")
        self.err_tree.heading("title", text="Fix Guide (Click any row to read easy steps)")
        self.err_tree.column("cat", width=185)
        self.err_tree.column("title", width=840)
        self.err_tree.pack(fill="x", pady=(0, 6))
        self.err_tree.bind("<<TreeviewSelect>>", self._on_err_select)

        self.err_detail = tk.Text(self.tab_errors, wrap="word")
        style_text_widget(self.err_detail, mono=False)
        self.err_detail.pack(fill="both", expand=True)

        self.err_links = ttk.Frame(self.tab_errors)
        self.err_links.pack(fill="x", pady=(6, 0))

        self._err_map = {}
        self.show_all_fixes()

    def lookup_error(self):
        q = self.err_query.get().strip()
        hits = self.fix_engine.lookup_error_text(q)
        self._populate_err_results(hits, query=q)

    def show_all_fixes(self):
        self._populate_err_results(self.fix_engine.entries, query="")

    def _populate_err_results(self, hits, query=""):
        for item in self.err_tree.get_children():
            self.err_tree.delete(item)
        self._err_map.clear()
        for c in self.err_links.winfo_children():
            c.destroy()
        self.err_detail.delete("1.0", "end")

        for fix in hits:
            iid = self.err_tree.insert("", "end", values=(fix.get("category", "Fix"), fix.get("title", "")))
            self._err_map[iid] = fix

        if hits:
            first = self.err_tree.get_children()[0]
            self.err_tree.selection_set(first)
            self._display_err_fix(hits[0], query)
        else:
            self.err_detail.insert(
                "1.0",
                f"No exact built-in match found for:\n  {query}\n\n"
                "Click a safe Online Fix Search button below to search Microsoft help pages and Windows 7 guides.",
            )
            self._add_online_search_buttons(query)

    def _on_err_select(self, _event=None):
        sel = self.err_tree.selection()
        if not sel:
            return
        fix = self._err_map.get(sel[0])
        if fix:
            self._display_err_fix(fix, self.err_query.get().strip())

    def _display_err_fix(self, fix, query=""):
        for c in self.err_links.winfo_children():
            c.destroy()
        self.err_detail.delete("1.0", "end")
        self.err_detail.insert("1.0", FixEngine.format_entry_text(fix))
        for lnk in fix.get("links", []):
            url = lnk["url"]
            ttk.Button(
                self.err_links,
                text=f"Official: {lnk['label']}",
                command=lambda u=url: webbrowser.open(u),
            ).pack(side="left", padx=3)
        if query:
            self._add_online_search_buttons(query, limit=2)

    def _add_online_search_buttons(self, query, limit=4):
        for lnk in self.fix_engine.build_online_search_links(query)[:limit]:
            url = lnk["url"]
            ttk.Button(
                self.err_links,
                text=lnk["label"],
                command=lambda u=url: webbrowser.open(u),
            ).pack(side="right", padx=3)

    def _build_vxkex_tab(self):
        def jump_to_scan(exe_path):
            self.nb.select(self.tab_triage)
            self.triage_panel.load_and_scan(exe_path)

        self.vxkex_panel = VxKexManagerPanel(self.tab_vxkex, on_scan_exe=jump_to_scan)
        self.vxkex_panel.pack(fill="both", expand=True)

    def _build_tls_tab(self):
        try:
            import ssl as _ssl_mod
            ssl_txt = _ssl_mod.OPENSSL_VERSION
        except Exception as _e:
            ssl_txt = f"SSL fallback ({_e})"
        ttk.Label(
            self.tab_tls,
            text=f"Modern Internet Bridge ({ssl_txt}) — Helps older Windows 7 programs connect to modern HTTPS websites.",
            style="Section.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        ctrl = ttk.Frame(self.tab_tls)
        ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Local Address:").pack(side="left")
        self.tls_host = tk.StringVar(value=DEFAULT_HOST)
        ttk.Entry(ctrl, textvariable=self.tls_host, width=14).pack(side="left", padx=4)
        ttk.Label(ctrl, text="Port:").pack(side="left")
        self.tls_port = tk.StringVar(value=str(DEFAULT_PORT))
        ttk.Entry(ctrl, textvariable=self.tls_port, width=7).pack(side="left", padx=4)

        self.btn_tls_start = ttk.Button(ctrl, text="Turn ON Modern Internet Bridge", style="Green.TButton", command=self.start_tls)
        self.btn_tls_start.pack(side="left", padx=4)
        self.btn_tls_stop = ttk.Button(ctrl, text="Turn OFF", command=self.stop_tls, state="disabled")
        self.btn_tls_stop.pack(side="left", padx=4)
        ttk.Button(ctrl, text="Test Connection in Browser", command=self.test_tls_health).pack(side="left", padx=4)
        self.tls_status = ttk.Label(ctrl, text="Status: OFF", style="Muted.TLabel")
        self.tls_status.pack(side="right", padx=6)

        self.tls_log = tk.Text(self.tab_tls, wrap="word")
        style_text_widget(self.tls_log, mono=True)
        self.tls_log.pack(fill="both", expand=True)
        self._append_tls_log(
            "Ready. Click 'Turn ON Modern Internet Bridge' to listen on http://127.0.0.1:8899\n"
            "  * Easy URL mode  : http://127.0.0.1:8899/https://example.com\n"
            "  * App Proxy mode : Set HTTP_PROXY=http://127.0.0.1:8899 in older apps"
        )

    def _append_tls_log(self, msg):
        def _write():
            self.tls_log.insert("end", msg + "\n")
            self.tls_log.see("end")
        self.after(0, _write)

    def start_tls(self):
        try:
            host = self.tls_host.get().strip() or DEFAULT_HOST
            port = int(self.tls_port.get().strip())
            self.tls_server = TLSSidekickServer(host=host, port=port, log_callback=self._append_tls_log)
            self.tls_server.start()
            self.btn_tls_start.config(state="disabled")
            self.btn_tls_stop.config(state="normal")
            self.tls_status.config(text=f"Status: RUNNING on {host}:{port}")
            self._append_tls_log(f"[STARTED] Modern Internet Bridge listening on http://{host}:{port}")
        except Exception as e:
            messagebox.showerror("Bridge Error", str(e))

    def stop_tls(self):
        if self.tls_server:
            self.tls_server.stop()
            self.tls_server = None
        self.btn_tls_start.config(state="normal")
        self.btn_tls_stop.config(state="disabled")
        self.tls_status.config(text="Status: OFF")
        self._append_tls_log("[STOPPED] Modern Internet Bridge turned off.")

    def test_tls_health(self):
        host = self.tls_host.get().strip() or DEFAULT_HOST
        port = self.tls_port.get().strip() or str(DEFAULT_PORT)
        webbrowser.open(f"http://{host}:{port}/health")

    def _build_apps_tab(self):
        ttk.Label(
            self.tab_apps,
            text="Click any card below to automatically download the official latest Windows 7 version and start setup for you.",
            style="Muted.TLabel",
            wraplength=1040,
        ).pack(anchor="w", pady=(0, 8))

        canvas = tk.Canvas(self.tab_apps, bg=PALETTE["bg"], highlightthickness=0)
        vsb = ttk.Scrollbar(self.tab_apps, orient="vertical", command=canvas.yview)
        grid_frame = tk.Frame(canvas, bg=PALETTE["bg"])
        grid_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=grid_frame, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)
        canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        featured_ids = [
            "legacy_update",
            "vxkex_next",
            "vxkex_latest",
            "vcredist_aio",
            "webview2_win7",
            "dotnet_48",
            "directx_2010",
            "supermium_browser",
            "r3dfox_browser",
            "reg_tls12",
            "root_certs",
        ]

        for idx, aid in enumerate(featured_ids):
            item = PATCH_CATALOG[aid]
            card = tk.Frame(
                grid_frame,
                bg=PALETTE["card"],
                padx=12,
                pady=10,
                highlightthickness=1,
                highlightbackground=PALETTE["border"],
            )
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)
            grid_frame.columnconfigure(0, weight=1, minsize=480)
            grid_frame.columnconfigure(1, weight=1, minsize=480)

            tk.Label(card, text=item["category"].upper(), bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
            tk.Label(card, text=item["title"], bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=440, justify="left").pack(anchor="w", pady=(2, 4))
            tk.Label(card, text=item["plain_desc"], bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 9), wraplength=440, justify="left").pack(anchor="w", pady=(0, 8))

            def launch_from_store(target_aid=aid):
                self.nb.select(self.tab_wizard)
                self._run_single_action_confirmed(target_aid)

            ttk.Button(
                card,
                text="Download & Auto-Install",
                style="Green.TButton" if aid in ("legacy_update", "vxkex_latest", "vcredist_aio", "webview2_win7") else "Cyan.TButton",
                command=launch_from_store,
            ).pack(anchor="e")

    def _build_games_tab(self):
        def trigger_from_games(action_id):
            self.nb.select(self.tab_wizard)
            self._run_single_action_confirmed(action_id)

        def scan_from_games(exe_path):
            self.nb.select(self.tab_triage)
            self.triage_panel.load_and_scan(exe_path)

        self.games_panel = VideoGamePatchesPanel(
            self.tab_games,
            on_run_action=trigger_from_games,
            on_scan_exe=scan_from_games,
            on_vxkex_changed=lambda: self.vxkex_panel.refresh(),
        )
        self.games_panel.pack(fill="both", expand=True)

    def shutdown(self):
        if self.msu_watcher.is_running:
            self.msu_watcher.stop()
        if self.tls_server:
            self.tls_server.stop()


class RabbitsRevivalShell:
    """Top-level window that transitions seamlessly from 2-Step Guided Setup into the Main Patcher."""

    def __init__(self, root, initial_scan_file=None, force_setup=False):
        self.root = root
        self.root.title("Rabbit's Windows 7 Universal Revival Patcher v5.3")
        self.root.geometry("1120x740")
        self.root.minsize(1040, 680)
        apply_rabbit_theme(self.root)

        self.sys_profile = get_system_profile()
        self.music_player = MenuMusicPlayer(volume_pct=50, log_cb=_trace)
        self.current_view = None
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        if initial_scan_file:
            self.show_main(initial_scan_file=initial_scan_file)
        elif force_setup or not is_setup_completed():
            self.show_setup()
        else:
            self.show_main()

        # Auto-play background soundtrack at a clear, punchy level (50%)
        self.root.after(350, self.music_player.start)

    def _clear_view(self):
        if self.current_view is not None:
            if hasattr(self.current_view, "shutdown"):
                self.current_view.shutdown()
            self.current_view.destroy()
            self.current_view = None

    def show_setup(self):
        self._clear_view()
        self.current_view = GuidedSetupScreen(
            self.root,
            self.sys_profile,
            on_enter_main=lambda: self.show_main(),
        )
        self.current_view.pack(fill="both", expand=True)

    def show_main(self, initial_scan_file=None):
        self._clear_view()
        self.current_view = MainRevivalApp(
            self.root,
            self.sys_profile,
            initial_scan_file=initial_scan_file,
            on_open_setup=self.show_setup,
        )
        self.current_view.pack(fill="both", expand=True)

    def _on_close(self):
        try:
            self.music_player.stop()
        except Exception:
            pass
        self._clear_view()
        self.root.destroy()


def main():
    try:
        _trace("Entered main()")
        force_setup = "--setup" in sys.argv
        initial = None
        for arg in sys.argv[1:]:
            if not arg.startswith("-") and os.path.isfile(arg):
                initial = arg
                break
        _trace("Creating Tk root window")
        root = tk.Tk()
        _trace("Initializing RabbitsRevivalShell")
        RabbitsRevivalShell(root, initial_scan_file=initial, force_setup=force_setup)
        _trace("Entering Tk mainloop")
        root.mainloop()
    except Exception as exc:
        err = traceback.format_exc()
        _trace("UNHANDLED EXCEPTION:\n" + err)
        try:
            import ctypes
            ctypes.windll.user32.MessageBoxW(
                0,
                f"Startup error:\n\n{exc}\n\nFull log saved to:\n{_LOG_PATH}",
                "Rabbit's Win7 Revival Patcher Error",
                0x10,
            )
        except Exception:
            pass
        raise


if __name__ == "__main__":
    main()
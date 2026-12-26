"""Full-Bleed 2-Step Guided Setup View (Obsidian Forge v6.0)."""

import threading
import tkinter as tk
from tkinter import messagebox

from src.core.health_scanner import create_restore_point, is_admin
from src.core.paths import APP_VERSION
from src.engines.auto_patcher import install_patcher_to_pc
from src.ui.theme import (
    BG_CARD, BG_DARK, BG_INPUT, BORDER_SUBTLE, CRIMSON, CYAN,
    FONT_MONO_SM, FONT_SMALL, FONT_SMALL_B, FONT_SUBTITLE, OK_GREEN,
    TEXT_PRIMARY, TEXT_SECONDARY, WARN_AMBER, load_header_bar_photo,
    load_setup_bg_photo, make_button,
)


class GuidedSetupView(tk.Frame):
    def __init__(self, parent, on_complete):
        super().__init__(parent, bg=BG_DARK)
        self.on_complete = on_complete
        self.backup_done = False
        self._busy = False
        self._bg_photo = load_setup_bg_photo()
        self._hbar_photo = load_header_bar_photo()
        self._build_ui()

    def _build_ui(self):
        top_canvas = tk.Canvas(self, bg="#080A0E", height=54, highlightthickness=0, bd=0)
        top_canvas.pack(fill="x")
        hb_id = None
        if self._hbar_photo is not None:
            hb_id = top_canvas.create_image(590, 27, anchor="center", image=self._hbar_photo)
            top_canvas._hb_ref = self._hbar_photo

        top_canvas.create_text(18, 20, text="RABBIT'S WINDOWS 7 UNIVERSAL REVIVAL PATCHER", fill=TEXT_PRIMARY, font=("Segoe UI", 12, "bold"), anchor="w")
        top_canvas.create_text(18, 39, text="v%s  •  OBSIDIAN FORGE EDITION  •  SINGLE-EXE INSTALLER" % APP_VERSION, fill=CYAN, font=FONT_SMALL_B, anchor="w")
        adm_id = top_canvas.create_text(1150, 27, text="ADMIN READY" if is_admin() else "STANDARD USER", fill=OK_GREEN if is_admin() else WARN_AMBER, font=FONT_SMALL_B, anchor="e")

        def _resize_top(e):
            if hb_id is not None:
                top_canvas.coords(hb_id, e.width // 2, 27)
            top_canvas.coords(adm_id, max(380, e.width - 18), 27)

        top_canvas.bind("<Configure>", _resize_top)
        tk.Frame(self, bg=CRIMSON, height=2).pack(fill="x")

        self.canvas = tk.Canvas(self, bg=BG_DARK, highlightthickness=0, bd=0)
        self.canvas.pack(fill="both", expand=True)
        self._bg_item = self.canvas.create_image(0, 0, anchor="center", image=self._bg_photo) if self._bg_photo is not None else None

        self.left_wing = tk.Frame(self.canvas, bg=BG_DARK)
        self._build_left_wing(self.left_wing)
        self.right_wing = tk.Frame(self.canvas, bg=BG_DARK)
        self._build_right_wing(self.right_wing)

        self._left_win = self.canvas.create_window(20, 20, anchor="nw", window=self.left_wing, width=308)
        self._right_win = self.canvas.create_window(800, 20, anchor="ne", window=self.right_wing, width=308)
        self.canvas.bind("<Configure>", self._on_resize)

    def _build_left_wing(self, parent):
        s1_border = tk.Frame(parent, bg=CRIMSON, bd=0)
        s1_border.pack(fill="x", pady=(0, 12))
        s1 = tk.Frame(s1_border, bg=BG_CARD, padx=14, pady=12)
        s1.pack(fill="x", padx=1, pady=1)

        tk.Label(s1, text="STEP 1  •  SAFETY BACKUP", bg=BG_CARD, fg=CRIMSON, font=FONT_SMALL_B, anchor="w").pack(fill="x")
        tk.Label(s1, text="Create a Windows Restore Point", bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_SUBTITLE, anchor="w").pack(fill="x", pady=(2, 4))
        tk.Label(s1, text="Saves a clean safety snapshot of your Windows 7 PC before any patches, drivers, or mods are applied.", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=272, justify="left", anchor="w").pack(fill="x", pady=(0, 10))
        self.btn_backup = make_button(s1, "1. Create Safety Backup Now", self._run_backup, kind="primary", size="lg")
        self.btn_backup.pack(pady=(0, 4))
        self.lbl_backup_status = tk.Label(s1, text="Status: Waiting to start", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w")
        self.lbl_backup_status.pack(fill="x", pady=(4, 0))

        s2_border = tk.Frame(parent, bg=CYAN, bd=0)
        s2_border.pack(fill="x", pady=(0, 10))
        s2 = tk.Frame(s2_border, bg=BG_CARD, padx=14, pady=12)
        s2.pack(fill="x", padx=1, pady=1)

        tk.Label(s2, text="STEP 2  •  INSTALL & LAUNCH", bg=BG_CARD, fg=CYAN, font=FONT_SMALL_B, anchor="w").pack(fill="x")
        tk.Label(s2, text="Install to PC & Open Patcher", bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_SUBTITLE, anchor="w").pack(fill="x", pady=(2, 4))
        tk.Label(s2, text="Adds Desktop, Start Menu, and Right-Click 'Send To' shortcuts with the Skull-Rabbit icon, then opens the main Patcher.", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=272, justify="left", anchor="w").pack(fill="x", pady=(0, 10))
        self.btn_install = make_button(s2, "2. Install & Open Main Patcher", self._run_install, kind="cyan", size="lg")
        self.btn_install.pack(pady=(0, 2))
        self.btn_skip = make_button(parent, "Skip Setup — Open Patcher  >", self._skip_setup, kind="secondary", size="lg")
        self.btn_skip.pack(pady=(4, 0))

    def _build_right_wing(self, parent):
        c1_border = tk.Frame(parent, bg=BORDER_SUBTLE, bd=0)
        c1_border.pack(fill="x", pady=(0, 12))
        c1 = tk.Frame(c1_border, bg=BG_CARD, padx=14, pady=12)
        c1.pack(fill="x", padx=1, pady=1)
        tk.Label(c1, text="WHAT THIS PATCHER DOES", bg=BG_CARD, fg=CYAN, font=FONT_SMALL_B, anchor="w").pack(fill="x")
        for b in [
            "• 15-Point Universal Win7 Health Scan",
            "• Zero-404 Direct Updates + DISM Installer",
            "• Epic, Steam, Xbox, Rockstar & EA Fixes",
            "• 51 Built-In Tweaks & Power Mods Store",
            "• Async Broken EXE/DLL Fixer + Stubs",
            "• Built-In Modern TLS 1.3 Internet Bridge",
        ]:
            tk.Label(c1, text=b, bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_SMALL, anchor="w").pack(fill="x", pady=1)

        c2_border = tk.Frame(parent, bg=BORDER_SUBTLE, bd=0)
        c2_border.pack(fill="both", expand=True)
        c2 = tk.Frame(c2_border, bg=BG_CARD, padx=12, pady=10)
        c2.pack(fill="both", expand=True, padx=1, pady=1)
        tk.Label(c2, text="LIVE SETUP STATUS", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL_B, anchor="w").pack(fill="x", pady=(0, 6))
        self.log_box = tk.Text(c2, height=11, bg=BG_INPUT, fg=TEXT_PRIMARY, font=FONT_MONO_SM, relief="flat", bd=0, wrap="word", state="disabled")
        self.log_box.pack(fill="both", expand=True)
        self._log("Ready. Start with Step 1 (Backup) or skip straight into the Patcher.")

    def _on_resize(self, event):
        w, h = max(event.width, 640), max(event.height, 420)
        if self._bg_item is not None:
            self.canvas.coords(self._bg_item, w // 2, h // 2)
        wing_w = min(312, max(268, int(w * 0.27)))
        self.canvas.coords(self._left_win, 18, 20)
        self.canvas.itemconfigure(self._left_win, width=wing_w)
        self.canvas.coords(self._right_win, w - 18, 20)
        self.canvas.itemconfigure(self._right_win, width=wing_w)

    def _log(self, text):
        def _append():
            try:
                self.log_box.configure(state="normal")
                self.log_box.insert("end", str(text) + "\n")
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
            except Exception:
                pass
        self.after(0, _append)

    def _set_busy(self, busy):
        self._busy = busy
        st = "disabled" if busy else "normal"
        for btn in (self.btn_backup, self.btn_install, self.btn_skip):
            try:
                btn.configure(state=st)
            except Exception:
                pass

    def _run_backup(self):
        if self._busy:
            return
        self._set_busy(True)
        self.lbl_backup_status.configure(text="Status: Creating restore point...", fg=CYAN)
        self._log("[STEP 1] Creating Windows 7 System Restore Point...")
        def _worker():
            ok, msg = create_restore_point(label="Rabbits Win7 Universal Revival Patcher v6.0", log_cb=self._log)
            def _done():
                self._set_busy(False)
                if ok:
                    self.backup_done = True
                    self.lbl_backup_status.configure(text="Status: Safety Backup Created!", fg=OK_GREEN)
                    self._log("[OK] " + msg)
                else:
                    self.lbl_backup_status.configure(text="Status: Restore point skipped/warned", fg=WARN_AMBER)
                    self._log("[WARN] " + msg)
            self.after(0, _done)
        threading.Thread(target=_worker, daemon=True).start()

    def _run_install(self):
        if self._busy:
            return
        if not self.backup_done:
            if not messagebox.askyesno("Continue Without Backup?", "You haven't created a Safety Backup yet.\n\nInstall and open the Patcher anyway?", parent=self):
                return
        self._set_busy(True)
        self._log("[STEP 2] Installing Rabbit's Win7 Revival Patcher to this PC...")
        def _worker():
            try:
                res = install_patcher_to_pc(log_cb=self._log)
                ok = res[0] if isinstance(res, tuple) else bool(res)
                msg = res[1] if isinstance(res, tuple) and len(res) > 1 else "Installed cleanly."
                self._log(("[OK] " if ok else "[WARN] ") + str(msg))
            except Exception as exc:
                self._log("[WARN] Install notice: %s" % exc)
            finally:
                self.after(0, lambda: self._set_busy(False))
                self.after(650, lambda: self.on_complete(mark_done=True))
        threading.Thread(target=_worker, daemon=True).start()

    def _skip_setup(self):
        self.on_complete(mark_done=True)

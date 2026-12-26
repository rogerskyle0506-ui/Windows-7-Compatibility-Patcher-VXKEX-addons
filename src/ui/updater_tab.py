"""Section 1: Windows 7 Universal Updater (Obsidian Forge v6.0)."""

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.core.health_scanner import create_restore_point, get_system_profile, run_health_checks
from src.core.paths import get_downloads_dir
from src.engines.auto_patcher import (
    PATCH_CATALOG, DownloadsWatcher, build_patch_plan,
    install_cab_file, install_msu_file, run_patch_action,
)
from src.ui.theme import (
    BG_CARD, BG_CARD_ALT, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CRIMSON, CYAN,
    ERR_RED, FONT_BODY_B, FONT_MONO_SM, FONT_SMALL, FONT_SMALL_B, FONT_TITLE,
    OK_GREEN, TEXT_PRIMARY, TEXT_SECONDARY, WARN_AMBER, add_tooltip,
    bind_canvas_mousewheel, make_button, make_card, make_section_banner,
)


class UpdaterTab(tk.Frame):
    def __init__(self, parent, pro_var, event_bus, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.pro_var = pro_var
        self.event_bus = event_bus
        self.status_cb = status_cb
        self.last_checks = []
        self.last_profile = {}
        self.plan_vars = {}
        self._busy = False
        self.watcher = None

        self._build_ui()
        self.event_bus.subscribe("system_changed", self._on_external_change)
        self._start_watcher()
        self.after(200, self.run_scan)

    def _build_ui(self):
        make_section_banner(
            self,
            "Windows 7 Universal Updater & Deep Scanner",
            "15-point system scan, zero-404 direct Microsoft/Legacy downloads, live DISM .MSU/.CAB installer & automatic Downloads watcher.",
            emblem_key="updater",
            right_widget_factory=self._build_banner_actions,
        )

        strip_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=8)
        strip_card.pack(fill="x", padx=12, pady=(0, 8))
        sb = strip_card.body

        self.shield_strip = tk.Frame(sb, bg=CYAN, width=6)
        self.shield_strip.pack(side="left", fill="y", padx=(0, 10))
        info = tk.Frame(sb, bg=BG_CARD)
        info.pack(side="left", fill="x", expand=True)
        self.lbl_headline = tk.Label(info, text="Scanning your Windows 7 PC (15 deep checks)...", bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_TITLE, anchor="w")
        self.lbl_headline.pack(fill="x")
        self.lbl_os_detail = tk.Label(info, text="Checking Service Pack, SHA-2, Root Certificates, TLS 1.2, VC++, WebView2 & VxKex...", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w")
        self.lbl_os_detail.pack(fill="x")

        btns = tk.Frame(sb, bg=BG_CARD)
        btns.pack(side="right", padx=(8, 0))
        self.btn_local = make_button(btns, "Install .MSU / .CAB", self._install_local_pkg, kind="secondary", size="md")
        self.btn_local.pack(side="left", padx=(0, 6))
        self.btn_backup = make_button(btns, "Backup Point", self._make_backup, kind="secondary", size="sm")
        self.btn_backup.pack(side="left")
        add_tooltip(self.btn_local, "Pick any local Windows 7 .msu or .cab update file to install cleanly via DISM.")

        split = tk.PanedWindow(self, orient="horizontal", bg=BG_PANEL, sashwidth=6, sashrelief="flat", bd=0)
        split.pack(fill="both", expand=True, padx=12, pady=(0, 8))

        left_wrap = make_card(split, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        lb = left_wrap.body
        hdr = tk.Frame(lb, bg=BG_CARD)
        hdr.pack(fill="x", pady=(0, 6))
        tk.Label(hdr, text="RECOMMENDED FIXES & SYSTEM CHECKS", bg=BG_CARD, fg=CYAN, font=FONT_SMALL_B).pack(side="left")
        self.lbl_plan_count = tk.Label(hdr, text="", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL)
        self.lbl_plan_count.pack(side="right")

        cwrap = tk.Frame(lb, bg=BG_INPUT)
        cwrap.pack(fill="both", expand=True)
        self.plan_canvas = tk.Canvas(cwrap, bg=BG_INPUT, highlightthickness=0, bd=0)
        vbar = ttk.Scrollbar(cwrap, orient="vertical", command=self.plan_canvas.yview)
        self.plan_inner = tk.Frame(self.plan_canvas, bg=BG_INPUT)
        self.plan_inner.bind("<Configure>", lambda _e: self.plan_canvas.configure(scrollregion=self.plan_canvas.bbox("all")))
        self._plan_win = self.plan_canvas.create_window((0, 0), window=self.plan_inner, anchor="nw")
        self.plan_canvas.bind("<Configure>", lambda e: self.plan_canvas.itemconfigure(self._plan_win, width=e.width))
        self.plan_canvas.configure(yscrollcommand=vbar.set)
        self.plan_canvas.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")
        bind_canvas_mousewheel(self.plan_canvas, self.plan_inner)

        act = tk.Frame(lb, bg=BG_CARD)
        act.pack(fill="x", pady=(8, 0))
        self.btn_run_selected = make_button(act, "Install All Checked Fixes", self._run_selected_plan, kind="primary", size="lg")
        self.btn_run_selected.pack(side="left", padx=(0, 6))
        make_button(act, "Downloads", self._open_downloads, kind="secondary", size="sm").pack(side="right")
        split.add(left_wrap, minsize=430)

        right_wrap = make_card(split, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        rb = right_wrap.body
        rhdr = tk.Frame(rb, bg=BG_CARD)
        rhdr.pack(fill="x", pady=(0, 6))
        tk.Label(rhdr, text="LIVE PATCHING ACTIVITY FEED", bg=BG_CARD, fg=CRIMSON, font=FONT_SMALL_B).pack(side="left")
        make_button(rhdr, "Clear Log", self._clear_log, kind="ghost", size="sm").pack(side="right")

        log_frame = tk.Frame(rb, bg=BG_INPUT)
        log_frame.pack(fill="both", expand=True)
        self.log_text = tk.Text(log_frame, bg=BG_INPUT, fg=TEXT_PRIMARY, font=FONT_MONO_SM, relief="flat", bd=0, wrap="word", state="disabled")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)
        self.log_text.tag_configure("ok", foreground=OK_GREEN)
        self.log_text.tag_configure("warn", foreground=WARN_AMBER)
        self.log_text.tag_configure("err", foreground=ERR_RED)
        self.log_text.tag_configure("cyan", foreground=CYAN)
        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

        pwrap = tk.Frame(rb, bg=BG_CARD)
        pwrap.pack(fill="x", pady=(8, 0))
        self.lbl_prog = tk.Label(pwrap, text="Idle — Ready", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w")
        self.lbl_prog.pack(fill="x")
        self.pbar = ttk.Progressbar(pwrap, mode="determinate", style="Cyan.Horizontal.TProgressbar", maximum=100)
        self.pbar.pack(fill="x", pady=(4, 0))
        split.add(right_wrap, minsize=340)

    def _build_banner_actions(self, parent):
        self.btn_rescan = make_button(parent, "Re-Scan PC", self.run_scan, kind="cyan", size="sm")
        self.btn_rescan.pack()

    def _start_watcher(self):
        try:
            self.watcher = DownloadsWatcher(on_msu_detected=self._on_msu_detected, log_cb=lambda m: self.log(m))
            self.watcher.start()
        except Exception:
            self.watcher = None

    def _on_msu_detected(self, filepath):
        def _ask():
            if self._busy:
                return
            if messagebox.askyesno("Windows 7 Update Detected", "Detected newly downloaded update:\n\n%s\n\nInstall automatically via DISM now?" % os.path.basename(filepath), parent=self):
                self._run_local_package_path(filepath)
        self.after(0, _ask)

    def shutdown(self):
        if self.watcher is not None:
            try:
                self.watcher.stop()
            except Exception:
                pass

    def log(self, msg, tag=None):
        def _do():
            try:
                self.log_text.configure(state="normal")
                self.log_text.insert("end", str(msg) + "\n", tag) if tag else self.log_text.insert("end", str(msg) + "\n")
                self.log_text.see("end")
                self.log_text.configure(state="disabled")
            except Exception:
                pass
        self.after(0, _do)

    def _clear_log(self):
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", "end")
        self.log_text.configure(state="disabled")

    def _set_progress(self, downloaded, total):
        def _do():
            try:
                if total and total > 0:
                    pct = min(100.0, (downloaded / float(total)) * 100.0)
                    self.pbar["value"] = pct
                    self.lbl_prog.configure(text="Downloading: %.1f MB / %.1f MB (%.0f%%)" % (downloaded / 1048576.0, total / 1048576.0, pct))
                else:
                    self.lbl_prog.configure(text="Downloading: %.1f MB..." % (downloaded / 1048576.0))
            except Exception:
                pass
        self.after(0, _do)

    def _on_external_change(self, _payload=None):
        if not self._busy:
            self.run_scan()

    def refresh_pro_mode(self):
        if self.last_checks:
            self._render_report(self.last_profile, self.last_checks)

    def run_scan(self):
        if self._busy:
            return
        self.status_cb("Running 15-point Windows 7 deep system scan...")
        self.lbl_headline.configure(text="Scanning your Windows 7 PC (15 deep checks)...")
        self.btn_rescan.configure(state="disabled")
        def _worker():
            profile = get_system_profile()
            checks = run_health_checks(log_cb=lambda m: self.log(m))
            self.last_profile = profile
            self.last_checks = checks
            self.after(0, lambda: self._render_report(profile, checks))
        threading.Thread(target=_worker, daemon=True).start()

    def _render_report(self, profile, checks):
        self.btn_rescan.configure(state="normal")
        for child in self.plan_inner.winfo_children():
            child.destroy()
        self.plan_vars.clear()

        ok_n = sum(1 for c in checks if c.get("status") == "PASS")
        warn_n = sum(1 for c in checks if c.get("status") == "WARN")
        fail_n = sum(1 for c in checks if c.get("status") == "FAIL")

        os_summary = "%s  |  %d/%d Passed" % (profile.get("summary", "Windows 7"), ok_n, len(checks))
        self.lbl_os_detail.configure(text=os_summary)
        self.status_cb("Scan complete — %s" % os_summary)

        if fail_n == 0 and warn_n == 0:
            self.shield_strip.configure(bg=OK_GREEN)
            self.lbl_headline.configure(text="Your Windows 7 PC Is Fully Revived & Up to Date!", fg=OK_GREEN)
        elif fail_n > 0:
            self.shield_strip.configure(bg=CRIMSON)
            self.lbl_headline.configure(text="%d Important Fix%s Recommended for Your PC" % (fail_n, "" if fail_n == 1 else "es"), fg=TEXT_PRIMARY)
        else:
            self.shield_strip.configure(bg=WARN_AMBER)
            self.lbl_headline.configure(text="%d Optional Upgrade%s Available" % (warn_n, "" if warn_n == 1 else "s"), fg=TEXT_PRIMARY)

        plan = build_patch_plan(checks)
        self.lbl_plan_count.configure(text="%d ready fix(es) • %d checks" % (len(plan), len(checks)))
        pro = bool(self.pro_var.get())

        if plan:
            tk.Label(self.plan_inner, text="READY TO INSTALL (CHECKED BY DEFAULT)", bg=BG_INPUT, fg=CRIMSON, font=FONT_SMALL_B, anchor="w").pack(fill="x", padx=8, pady=(8, 4))
            for item in plan:
                cid = item.get("id")
                var = tk.BooleanVar(value=(item.get("priority") == "Important"))
                self.plan_vars[cid] = var
                row = tk.Frame(self.plan_inner, bg=BG_CARD, padx=10, pady=8, highlightbackground=BORDER_SUBTLE, highlightthickness=1)
                row.pack(fill="x", padx=8, pady=4)
                top_r = tk.Frame(row, bg=BG_CARD)
                top_r.pack(fill="x")
                tk.Checkbutton(top_r, text=item.get("title", cid), variable=var, bg=BG_CARD, fg=TEXT_PRIMARY, selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=TEXT_PRIMARY, font=FONT_BODY_B).pack(side="left", anchor="w")
                make_button(top_r, "Install", lambda c=cid: self.trigger_catalog_action(c), kind="cyan", size="sm").pack(side="right")
                desc = item.get("reason") or item.get("plain_desc", "")
                if pro and item.get("tech_desc"):
                    desc = desc + "\n[PRO] " + item["tech_desc"]
                tk.Label(row, text=desc, bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=410, justify="left", anchor="w").pack(fill="x", padx=(22, 0), pady=(2, 0))

        tk.Label(self.plan_inner, text="FULL 15-POINT SYSTEM SCAN RESULTS", bg=BG_INPUT, fg=CYAN, font=FONT_SMALL_B, anchor="w").pack(fill="x", padx=8, pady=(12, 4))
        for chk in checks:
            st = chk.get("status", "INFO")
            badge_col = OK_GREEN if st == "PASS" else (ERR_RED if st == "FAIL" else WARN_AMBER)
            row = tk.Frame(self.plan_inner, bg=BG_CARD_ALT, padx=10, pady=6)
            row.pack(fill="x", padx=8, pady=2)
            tk.Label(row, text=st, bg=badge_col, fg="#081018", font=FONT_SMALL_B, width=7, pady=1).pack(side="left", padx=(0, 8))
            col = tk.Frame(row, bg=BG_CARD_ALT)
            col.pack(side="left", fill="x", expand=True)
            title = chk.get("name") if pro else (chk.get("plain_name") or chk.get("name", "Check"))
            tk.Label(col, text=title, bg=BG_CARD_ALT, fg=TEXT_PRIMARY, font=FONT_BODY_B, anchor="w").pack(fill="x")
            tk.Label(col, text=chk.get("detail", ""), bg=BG_CARD_ALT, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=360, justify="left", anchor="w").pack(fill="x")

    def trigger_catalog_action(self, action_id, confirm=True):
        if self._busy:
            messagebox.showinfo("Busy", "Another fix is currently running. Please wait for it to finish.", parent=self)
            return
        cat = PATCH_CATALOG.get(action_id, {})
        name = cat.get("title", action_id)
        if confirm and not messagebox.askyesno("Confirm Fix", "Apply / Install:\n\n%s\n\nContinue?" % name, parent=self):
            return
        self._execute_ids([action_id])

    def _run_selected_plan(self):
        if self._busy:
            return
        selected = [cid for cid, var in self.plan_vars.items() if var.get()]
        if not selected:
            messagebox.showinfo("Nothing Checked", "Check at least one fix to install.", parent=self)
            return
        names = "\n".join("  • " + PATCH_CATALOG.get(c, {}).get("title", c) for c in selected)
        if not messagebox.askyesno("Confirm System Patching", "Install %d selected fix(es)?\n\n%s" % (len(selected), names), parent=self):
            return
        self._execute_ids(selected)

    def _execute_ids(self, ids):
        self._busy = True
        self.btn_run_selected.configure(state="disabled")
        self.btn_rescan.configure(state="disabled")
        self.pbar["value"] = 0
        def _worker():
            ok_count = 0
            for idx, cid in enumerate(ids, 1):
                label = PATCH_CATALOG.get(cid, {}).get("title", cid)
                self.status_cb("Installing (%d/%d): %s" % (idx, len(ids), label))
                self.log("\n--- [%d/%d] %s ---" % (idx, len(ids), label), "cyan")
                ok, msg = run_patch_action(cid, log_cb=lambda m: self.log(m), progress_cb=self._set_progress, auto_launch=True)
                if ok:
                    ok_count += 1
                    self.log("[OK] %s" % msg, "ok")
                else:
                    self.log("[WARN] %s" % msg, "err")
            def _finish():
                self._busy = False
                self.btn_run_selected.configure(state="normal")
                self.btn_rescan.configure(state="normal")
                self.pbar["value"] = 100
                self.lbl_prog.configure(text="Completed %d of %d action(s)." % (ok_count, len(ids)))
                self.status_cb("Completed %d/%d fixes — refreshing scan..." % (ok_count, len(ids)))
                self.event_bus.emit("system_changed", {"source": "updater"})
                self.run_scan()
            self.after(0, _finish)
        threading.Thread(target=_worker, daemon=True).start()

    def _install_local_pkg(self):
        if self._busy:
            return
        path = filedialog.askopenfilename(parent=self, title="Select a Windows 7 .MSU or .CAB Update File", initialdir=get_downloads_dir(), filetypes=[("Windows Update Packages", "*.msu *.cab"), ("All Files", "*.*")])
        if path:
            self._run_local_package_path(path)

    def _run_local_package_path(self, path):
        self._busy = True
        self.log("\n--- Installing Local Package: %s ---" % os.path.basename(path), "cyan")
        self.status_cb("Installing %s via DISM..." % os.path.basename(path))
        def _worker():
            ok, msg = install_cab_file(path, log_cb=lambda m: self.log(m)) if path.lower().endswith(".cab") else install_msu_file(path, log_cb=lambda m: self.log(m))
            def _done():
                self._busy = False
                self.log(("[OK] " if ok else "[ERR] ") + msg, "ok" if ok else "err")
                self.status_cb(msg)
                if ok:
                    messagebox.showinfo("Update Installed", msg, parent=self)
                    self.event_bus.emit("system_changed", {"source": "local_pkg"})
                    self.run_scan()
                else:
                    messagebox.showwarning("Install Notice", msg, parent=self)
            self.after(0, _done)
        threading.Thread(target=_worker, daemon=True).start()

    def _make_backup(self):
        self.status_cb("Creating Windows 7 System Restore Point...")
        self.log("[BACKUP] Creating Windows System Restore Point...", "cyan")
        def _worker():
            ok, msg = create_restore_point("Rabbits Win7 Universal Revival Patcher v6.0", log_cb=lambda m: self.log(m))
            self.log(("[OK] " if ok else "[WARN] ") + msg, "ok" if ok else "warn")
            self.after(0, lambda: self.status_cb(msg))
        threading.Thread(target=_worker, daemon=True).start()

    def _open_downloads(self):
        try:
            if os.name == "nt":
                os.startfile(get_downloads_dir())
        except Exception:
            pass

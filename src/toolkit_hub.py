import os
import sys
import time
import threading
import webbrowser
import tkinter as tk
from tkinter import ttk, messagebox

try:
    import ssl
except Exception:
    ssl = None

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
    DownloadsWatcher,
    get_patch_cache_dir,
)
from dll_triage import DllTriagePanel
from vxkex_manager import VxKexManagerPanel
from tls_sidekick import TLSSidekickServer, DEFAULT_HOST, DEFAULT_PORT
from rabbit_theme import (
    PALETTE,
    apply_rabbit_theme,
    style_text_widget,
    build_rabbit_header,
    HoverTip,
)


class RabbitsUniversalRevivalPatcher:
    """Flagship Single-File Windows 7 Universal Revival Patcher with Rabbit Cyberpunk Theme."""

    def __init__(self, root, initial_scan_file=None):
        self.root = root
        self.root.title("Rabbit's Windows 7 Universal Revival Patcher v3.0")
        self.root.geometry("1100x760")
        self.root.minsize(960, 660)

        apply_rabbit_theme(self.root)
        self.fix_engine = FixEngine()
        self.tls_server = None
        self.sys_profile = get_system_profile()
        self.pro_mode_var = tk.BooleanVar(value=False)
        self.health_results = []
        self.patch_plan = []
        self.plan_vars = {}
        self._busy = False
        self.msu_watcher = DownloadsWatcher(
            on_msu_detected=self._on_msu_found_in_downloads,
            log_cb=lambda m: self.log_wizard(m, "cyan"),
        )

        # Header banner with Rabbit theme & Plain-English / Pro toggle
        def build_right_controls(box):
            admin_color = PALETTE["pass"] if is_admin() else PALETTE["fail"]
            admin_txt = "ADMIN: READY" if is_admin() else "RUN AS ADMIN!"
            tk.Label(
                box,
                text=admin_txt,
                bg=PALETTE["card"],
                fg=admin_color,
                font=("Segoe UI", 8, "bold"),
                padx=8,
                pady=3,
                relief="solid",
                bd=1,
            ).pack(anchor="e", pady=(0, 4))

            chk = ttk.Checkbutton(
                box,
                text="Show Pro / Technical Details",
                style="Panel.TCheckbutton",
                variable=self.pro_mode_var,
                command=self._refresh_labels_for_mode,
            )
            chk.pack(anchor="e")
            HoverTip(chk, "Switch between friendly plain-English labels and detailed KB / Registry technical descriptions.")

        build_rabbit_header(
            self.root,
            "Rabbit's Windows 7 Universal Revival Patcher",
            f"All-Editions Deep Scanner  •  Automated Guided Patcher  •  {self.sys_profile['summary']}",
            right_widget_builder=build_right_controls,
        )

        # 6-Tab Main Notebook
        self.nb = ttk.Notebook(self.root)
        self.nb.pack(fill="both", expand=True, padx=8, pady=8)

        self.tab_wizard = ttk.Frame(self.nb, padding=8)
        self.tab_triage = ttk.Frame(self.nb)
        self.tab_errors = ttk.Frame(self.nb, padding=8)
        self.tab_vxkex = ttk.Frame(self.nb)
        self.tab_tls = ttk.Frame(self.nb, padding=8)
        self.tab_apps = ttk.Frame(self.nb, padding=8)

        self.nb.add(self.tab_wizard, text="1. 1-Click Revival Wizard")
        self.nb.add(self.tab_triage, text="2. Fix a Broken App")
        self.nb.add(self.tab_errors, text="3. Look Up Error Message")
        self.nb.add(self.tab_vxkex, text="4. Run Win10/11 Apps (VxKex)")
        self.nb.add(self.tab_tls, text="5. Modern Internet Bridge")
        self.nb.add(self.tab_apps, text="6. Essential Win7 Installs")

        self._build_wizard_tab()
        self._build_triage_tab(initial_scan_file)
        self._build_error_tab()
        self._build_vxkex_tab()
        self._build_tls_tab()
        self._build_apps_tab()

        if initial_scan_file:
            self.nb.select(self.tab_triage)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ==================================================================
    # TAB 1: 1-Click Universal Revival Wizard (Deep Scan -> Confirm -> Patch)
    # ==================================================================
    def _build_wizard_tab(self):
        ttk.Label(
            self.tab_wizard,
            text=(
                "Step 1: Deep Scan your Windows 7 copy (works on ALL editions & 32/64-bit).  "
                "Step 2: Review the missing patches & confirm.  "
                "Step 3: Watch live as Rabbit's Patcher updates registry keys, downloads missing files, and runs installers!"
            ),
            style="Muted.TLabel",
            wraplength=1040,
        ).pack(anchor="w", pady=(0, 6))

        # Primary Action Bar
        bar = ttk.Frame(self.tab_wizard)
        bar.pack(fill="x", pady=(0, 6))

        self.btn_deep_scan = ttk.Button(
            bar,
            text="1. Deep Scan My Windows 7 PC",
            style="Cyan.TButton",
            command=self.start_deep_scan,
        )
        self.btn_deep_scan.pack(side="left", padx=3)
        HoverTip(self.btn_deep_scan, "Checks your exact Windows 7 Edition, SP1, SHA-2, Safe DLL Loading, UCRT, VC++, DirectX, .NET 4.8, TLS 1.2 & VxKex.")

        self.btn_run_all = ttk.Button(
            bar,
            text="2. Confirm & Install All Needed Patches",
            style="Primary.TButton",
            command=self.confirm_and_run_plan,
            state="disabled",
        )
        self.btn_run_all.pack(side="left", padx=3)
        HoverTip(self.btn_run_all, "Shows the exact list of changes & downloads, asks your permission, creates a Restore Point, and runs every checked patch automatically.")

        self.btn_run_one = ttk.Button(
            bar,
            text="Fix Highlighted Item Only",
            command=self.run_selected_item_only,
            state="disabled",
        )
        self.btn_run_one.pack(side="left", padx=3)

        self.btn_backup = ttk.Button(bar, text="Create Restore Point", command=self._do_restore_point)
        self.btn_backup.pack(side="left", padx=3)

        self.btn_watch = ttk.Button(bar, text="Auto-Watch Downloads (.msu): OFF", command=self.toggle_msu_watcher)
        self.btn_watch.pack(side="right", padx=3)
        HoverTip(self.btn_watch, "When ON, any Microsoft .msu patch you download in your browser is detected and installed automatically after you click Yes.")

        # Split pane: Top = Scan Results + Needed Patches | Bottom = Live Neon Log
        paned = ttk.PanedWindow(self.tab_wizard, orient="vertical")
        paned.pack(fill="both", expand=True)

        top_split = ttk.PanedWindow(paned, orient="horizontal")
        paned.add(top_split, weight=3)

        # Left: Full System Deep Scan Table
        scan_frame = ttk.LabelFrame(top_split, text="System Deep Scan Results (All Windows 7 Editions)", padding=4)
        cols = ("status", "item", "detail")
        self.health_tree = ttk.Treeview(scan_frame, columns=cols, show="headings", height=10)
        self.health_tree.heading("status", text="Status")
        self.health_tree.heading("item", text="Windows 7 Component")
        self.health_tree.heading("detail", text="What We Found")
        self.health_tree.column("status", width=65, anchor="center")
        self.health_tree.column("item", width=250)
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

        # Right: Automated Patch Plan Checklist
        plan_frame = ttk.LabelFrame(top_split, text="Needed Patches & Auto-Install Checklist", padding=6)
        self.plan_canvas = tk.Canvas(plan_frame, bg=PALETTE["panel"], highlightthickness=0)
        plan_vsb = ttk.Scrollbar(plan_frame, orient="vertical", command=self.plan_canvas.yview)
        self.plan_inner = tk.Frame(self.plan_canvas, bg=PALETTE["panel"])
        self.plan_inner.bind("<Configure>", lambda e: self.plan_canvas.configure(scrollregion=self.plan_canvas.bbox("all")))
        self.plan_canvas.create_window((0, 0), window=self.plan_inner, anchor="nw")
        self.plan_canvas.configure(yscrollcommand=plan_vsb.set)
        self.plan_canvas.pack(side="left", fill="both", expand=True)
        plan_vsb.pack(side="right", fill="y")
        top_split.add(plan_frame, weight=2)

        # Bottom: Live View Patching Terminal + Progress Bar
        log_frame = ttk.LabelFrame(paned, text="Live Patching & Download Console Log", padding=6)
        prog_row = ttk.Frame(log_frame)
        prog_row.pack(fill="x", pady=(0, 4))
        self.prog_var = tk.IntVar(value=0)
        self.prog_bar = ttk.Progressbar(prog_row, variable=self.prog_var, maximum=100)
        self.prog_bar.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.prog_lbl = ttk.Label(prog_row, text="Ready — click '1. Deep Scan My Windows 7 PC'", style="Muted.TLabel")
        self.prog_lbl.pack(side="right")

        self.wizard_log = tk.Text(log_frame, wrap="word", height=9)
        style_text_widget(self.wizard_log, mono=True)
        log_vsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.wizard_log.yview)
        self.wizard_log.configure(yscrollcommand=log_vsb.set)
        self.wizard_log.pack(side="left", fill="both", expand=True)
        log_vsb.pack(side="right", fill="y")
        paned.add(log_frame, weight=2)

        self._health_map = {}
        self.log_wizard("Welcome to Rabbit's Windows 7 Universal Revival Patcher v3.0!", "magenta")
        self.log_wizard(f"Detected System: {self.sys_profile['summary']}", "cyan")
        self.log_wizard(f"Downloads Cache Folder: {get_patch_cache_dir()}", "muted")
        self.root.after(250, self.start_deep_scan)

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
                elif ">>>" in msg or "[reg]" in low or "[cert]" in low or "[wusa]" in low:
                    chosen = "magenta"
                elif "[net]" in low or "[run]" in low or "[watch]" in low:
                    chosen = "cyan"
            if chosen:
                self.wizard_log.insert("end", line, chosen)
            else:
                self.wizard_log.insert("end", line)
            self.wizard_log.see("end")
        self.root.after(0, _write)

    def _set_progress(self, pct, status_text):
        def _upd():
            self.prog_var.set(max(0, min(100, int(pct))))
            self.prog_lbl.config(text=status_text)
        self.root.after(0, _upd)

    def start_deep_scan(self):
        if self._busy:
            return
        self._busy = True
        self.btn_deep_scan.config(state="disabled")
        self._set_progress(15, "Deep scanning Windows 7 system files & registry...")
        self.log_wizard(">>> Starting Deep Universal Windows 7 Scan...", "cyan")

        def worker():
            try:
                results = run_health_checks(log_cb=lambda m: self.log_wizard(m))
                plan = build_patch_plan(results)
                self.root.after(0, lambda: self._finish_deep_scan(results, plan))
            except Exception as e:
                self.log_wizard(f"[ERROR] Deep scan failed: {e}", "fail")
                self.root.after(0, self._unlock_busy)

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
            self.btn_run_all.config(state="normal")
            self._set_progress(100, f"Scan done: {fails} critical, {warns} recommended — {len(plan)} patch(es) ready!")
            self.log_wizard(
                f"[OK] Scan finished! Found {len(plan)} patch/download step(s) needed. Review the checklist and click '2. Confirm & Install All Needed Patches'.",
                "ok",
            )
        else:
            self.btn_run_all.config(state="disabled")
            self._set_progress(100, "Awesome! Your Windows 7 system passed every core check!")
            self.log_wizard("[OK] Your Windows 7 PC passed every core check! You are fully patched.", "ok")
        self._unlock_busy()

    def _render_health_table(self):
        for item in self.health_tree.get_children():
            self.health_tree.delete(item)
        self._health_map.clear()
        pro = self.pro_mode_var.get()
        for row in self.health_results:
            label = row["name"] if pro else row.get("plain_name", row["name"])
            status = row["status"]
            iid = self.health_tree.insert("", "end", values=(status, label, row["detail"]), tags=(status,))
            self._health_map[iid] = row

    def _render_patch_plan(self):
        for w in self.plan_inner.winfo_children():
            w.destroy()
        self.plan_vars.clear()
        pro = self.pro_mode_var.get()

        if not self.patch_plan:
            tk.Label(
                self.plan_inner,
                text="All core Windows 7 patches, runtimes & VxKex are already in place!\n\nCheck Tab 6 if you want modern browsers (Supermium / r3dfox).",
                bg=PALETTE["panel"],
                fg=PALETTE["pass"],
                wraplength=340,
                justify="left",
                font=("Segoe UI", 9, "bold"),
                pady=10,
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
                fg=PALETTE["cyan"] if item["priority"] == "CRITICAL" else PALETTE["text"],
                selectcolor=PALETTE["input"],
                activebackground=PALETTE["card"],
                activeforeground=PALETTE["magenta"],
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
                wraplength=320,
                justify="left",
                font=("Segoe UI", 8),
            ).pack(anchor="w", pady=(2, 4))

            btn_row = tk.Frame(card, bg=PALETTE["card"])
            btn_row.pack(fill="x")
            tag_color = PALETTE["fail"] if item["priority"] == "CRITICAL" else PALETTE["warn"]
            tk.Label(btn_row, text=f"[{item['priority']} • {item['category']}]", bg=PALETTE["card"], fg=tag_color, font=("Segoe UI", 8, "bold")).pack(side="left")
            ttk.Button(
                btn_row,
                text="Install Now",
                command=lambda a=aid: self._run_single_action_confirmed(a),
            ).pack(side="right")

    def _refresh_labels_for_mode(self):
        self._render_health_table()
        self._render_patch_plan()

    def _on_health_select(self, _event=None):
        sel = self.health_tree.selection()
        if not sel:
            self.btn_run_one.config(state="disabled")
            return
        row = self._health_map.get(sel[0])
        if row and row.get("action_id"):
            self.btn_run_one.config(state="normal")
        else:
            self.btn_run_one.config(state="disabled")

    def run_selected_item_only(self):
        sel = self.health_tree.selection()
        if not sel:
            return
        row = self._health_map.get(sel[0])
        if row and row.get("action_id"):
            self._run_single_action_confirmed(row["action_id"])

    def _run_single_action_confirmed(self, action_id):
        if self._busy:
            messagebox.showinfo("Busy", "A patch step is already running. Please wait a moment.")
            return
        item = PATCH_CATALOG.get(action_id)
        if not item:
            return
        if not messagebox.askyesno(
            "Confirm Patch / Download",
            f"Ready to run:\n\n  • {item['title']}\n\n"
            f"What this does:\n{item['plain_desc']}\n\nContinue?",
        ):
            return
        self._execute_action_list([action_id], ask_restore=False)

    def confirm_and_run_plan(self):
        if self._busy:
            return
        chosen = [item["id"] for item in self.patch_plan if self.plan_vars.get(item["id"], tk.BooleanVar(value=False)).get()]
        if not chosen:
            messagebox.showinfo("Nothing Checked", "Check at least one item in the Needed Patches checklist first.")
            return

        summary_lines = [f"  {i}. {PATCH_CATALOG[aid]['title']}" for i, aid in enumerate(chosen, 1)]
        msg = (
            f"Rabbit's Universal Revival Patcher will apply {len(chosen)} checked step(s):\n\n"
            + "\n".join(summary_lines)
            + "\n\nEvery registry edit and download will appear live in the console log.\n"
            + "Do you confirm and want to continue?"
        )
        if not messagebox.askyesno("Confirm Universal Windows 7 Patching", msg):
            return

        do_restore = messagebox.askyesno(
            "Safety Backup First?",
            "Create a Windows System Restore Point before patching? (Recommended)",
        )
        self._execute_action_list(chosen, ask_restore=do_restore)

    def _execute_action_list(self, action_ids, ask_restore=False):
        self._busy = True
        self.btn_deep_scan.config(state="disabled")
        self.btn_run_all.config(state="disabled")

        # Turn on Downloads watcher automatically if any ms_catalog KB is in the list
        has_msu = any(PATCH_CATALOG.get(a, {}).get("mode") == "ms_catalog" for a in action_ids)
        if has_msu and not self.msu_watcher.is_running:
            self.msu_watcher.start()
            self.btn_watch.config(text="Auto-Watch Downloads (.msu): ON")

        def worker():
            try:
                total_steps = len(action_ids) + (1 if ask_restore else 0)
                step_num = 0
                if ask_restore:
                    step_num += 1
                    self._set_progress(5, "Creating Windows System Restore Point...")
                    ok, rmsg = create_restore_point(log_cb=lambda m: self.log_wizard(m))
                    self.log_wizard(("[OK] " if ok else "[WARN] ") + rmsg)

                for aid in action_ids:
                    step_num += 1
                    base_pct = int(((step_num - 1) / float(max(1, total_steps))) * 100)
                    title = PATCH_CATALOG[aid]["title"]
                    self._set_progress(base_pct, f"Step {step_num}/{total_steps}: {title}")

                    def on_dl_prog(pct, done_b, tot_b):
                        mb_done = done_b / (1024.0 * 1024.0)
                        if tot_b > 0:
                            mb_tot = tot_b / (1024.0 * 1024.0)
                            self._set_progress(pct, f"Downloading {title}: {mb_done:.1f} / {mb_tot:.1f} MB ({pct}%)")
                        else:
                            self._set_progress(50, f"Downloading {title}: {mb_done:.1f} MB...")

                    ok, amsg = run_patch_action(aid, log_cb=lambda m: self.log_wizard(m), progress_cb=on_dl_prog)
                    self.log_wizard(("[OK] " if ok else "[WARN] ") + amsg)

                self._set_progress(100, "All selected steps processed! Re-scan after installers finish.")
                self.log_wizard(">>> Patch batch complete! Click '1. Deep Scan My Windows 7 PC' after installers finish or reboot.", "ok")
            finally:
                self.root.after(0, self._unlock_after_batch)

        threading.Thread(target=worker, daemon=True).start()

    def _unlock_after_batch(self):
        self._busy = False
        self.btn_deep_scan.config(state="normal")
        if self.patch_plan:
            self.btn_run_all.config(state="normal")

    def toggle_msu_watcher(self):
        if self.msu_watcher.is_running:
            self.msu_watcher.stop()
            self.btn_watch.config(text="Auto-Watch Downloads (.msu): OFF")
        else:
            self.msu_watcher.start()
            self.btn_watch.config(text="Auto-Watch Downloads (.msu): ON")

    def _on_msu_found_in_downloads(self, msu_path):
        def _prompt():
            fname = os.path.basename(msu_path)
            self.log_wizard(f"[WATCH] Detected finished Microsoft Update download: {fname}", "cyan")
            if messagebox.askyesno(
                "Microsoft Update Downloaded!",
                f"Detected finished download in your Downloads folder:\n\n  {fname}\n\n"
                "Run Windows Update Installer (wusa.exe) automatically now?",
            ):
                def _inst():
                    ok, msg = install_msu_file(msu_path, log_cb=lambda m: self.log_wizard(m))
                    self.log_wizard(("[OK] " if ok else "[WARN] ") + msg)
                threading.Thread(target=_inst, daemon=True).start()
        self.root.after(0, _prompt)

    def _do_restore_point(self):
        self.log_wizard(">>> Creating Windows System Restore Point...", "cyan")
        def worker():
            ok, msg = create_restore_point(log_cb=lambda m: self.log_wizard(m))
            self.log_wizard(("[OK] " if ok else "[WARN] ") + msg)
            self.root.after(0, lambda: messagebox.showinfo("Restore Point", msg) if ok else messagebox.showerror("Restore Point", msg))
        threading.Thread(target=worker, daemon=True).start()

    # ==================================================================
    # TAB 2: Fix a Broken App (DLL Scanner)
    # ==================================================================
    def _build_triage_tab(self, initial_scan_file):
        self.triage_panel = DllTriagePanel(
            self.tab_triage,
            fix_engine=self.fix_engine,
            initial_file=initial_scan_file,
            on_vxkex_added=lambda: self.vxkex_panel.refresh(),
        )
        self.triage_panel.pack(fill="both", expand=True)

    # ==================================================================
    # TAB 3: Look Up an Error Message
    # ==================================================================
    def _build_error_tab(self):
        ttk.Label(
            self.tab_errors,
            text="Got an error popup? Type or paste the error code (like 0xc000007b), missing DLL name, or popup wording below for plain-English steps:",
            style="Muted.TLabel",
        ).pack(anchor="w")

        qrow = ttk.Frame(self.tab_errors)
        qrow.pack(fill="x", pady=6)
        self.err_query = tk.StringVar()
        ent = ttk.Entry(qrow, textvariable=self.err_query, font=("Segoe UI", 10))
        ent.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ent.bind("<Return>", lambda e: self.lookup_error())
        ttk.Button(qrow, text="Find Step-by-Step Fix", style="Primary.TButton", command=self.lookup_error).pack(side="left", padx=2)
        ttk.Button(qrow, text="Show All Built-in Fixes", command=self.show_all_fixes).pack(side="left", padx=2)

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
        self.err_tree.heading("cat", text="Category")
        self.err_tree.heading("title", text="Matching Fix Guide (Click to view instructions)")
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
                f"No exact offline match found for:\n  {query}\n\n"
                "Click any safe Online Fix Search button below to look up Microsoft Docs, VxKex issues, and Windows 7 guides.",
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

    # ==================================================================
    # TAB 4: Run Win10/11 Apps (VxKex & Services)
    # ==================================================================
    def _build_vxkex_tab(self):
        def jump_to_scan(exe_path):
            self.nb.select(self.tab_triage)
            self.triage_panel.load_and_scan(exe_path)

        self.vxkex_panel = VxKexManagerPanel(self.tab_vxkex, on_scan_exe=jump_to_scan)
        self.vxkex_panel.pack(fill="both", expand=True)

    # ==================================================================
    # TAB 5: Modern Internet Bridge (TLS 1.3 Sidekick)
    # ==================================================================
    def _build_tls_tab(self):
        ssl_txt = ssl.OPENSSL_VERSION if ssl else "SSL unavailable"
        ttk.Label(
            self.tab_tls,
            text=f"Modern Internet Bridge ({ssl_txt}) — Lets older Windows 7 apps talk to modern TLS 1.3 HTTPS websites safely.",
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

        self.btn_tls_start = ttk.Button(ctrl, text="Turn ON Modern Internet Bridge", style="Primary.TButton", command=self.start_tls)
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
            "Ready. Click 'Turn ON Modern Internet Bridge' to start listening on http://127.0.0.1:8899\n"
            "  * Easy URL mode  : http://127.0.0.1:8899/https://example.com\n"
            "  * App Proxy mode : Set HTTP_PROXY=http://127.0.0.1:8899 in older apps or scripts"
        )

    def _append_tls_log(self, msg):
        def _write():
            self.tls_log.insert("end", msg + "\n")
            self.tls_log.see("end")
        self.root.after(0, _write)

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

    # ==================================================================
    # TAB 6: Essential Windows 7 Software (1-Click Download & Auto-Run)
    # ==================================================================
    def _build_apps_tab(self):
        ttk.Label(
            self.tab_apps,
            text="Need the essential Windows 7 revival programs? Click any card to download the latest official release over TLS 1.3 and launch setup automatically.",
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
            "vxkex_latest",
            "vcredist_aio",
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

            tk.Label(card, text=item["category"].upper(), bg=PALETTE["card"], fg=PALETTE["magenta"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
            tk.Label(card, text=item["title"], bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=440, justify="left").pack(anchor="w", pady=(2, 4))
            tk.Label(card, text=item["plain_desc"], bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 9), wraplength=440, justify="left").pack(anchor="w", pady=(0, 8))

            def launch_from_store(target_aid=aid):
                self.nb.select(self.tab_wizard)
                self._run_single_action_confirmed(target_aid)

            ttk.Button(
                card,
                text="Download & Auto-Install",
                style="Primary.TButton" if aid in ("legacy_update", "vxkex_latest", "vcredist_aio") else "Cyan.TButton",
                command=launch_from_store,
            ).pack(anchor="e")

    def _on_close(self):
        if self.msu_watcher.is_running:
            self.msu_watcher.stop()
        if self.tls_server:
            self.tls_server.stop()
        self.root.destroy()


def main():
    initial = sys.argv[1] if len(sys.argv) >= 2 and os.path.isfile(sys.argv[1]) else None
    root = tk.Tk()
    RabbitsUniversalRevivalPatcher(root, initial_scan_file=initial)
    root.mainloop()


if __name__ == "__main__":
    main()
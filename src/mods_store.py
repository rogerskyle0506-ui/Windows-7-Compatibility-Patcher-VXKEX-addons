"""
Rabbit's Tab 6: Windows 7 Mods & Power Tools Store (Python 3.7 compatible).
Everything stays seamless inside the patcher:
  - Category filter bar + live search box
  - 10 Built-In 1-Click Reversible Windows 7 System Tweaks (live ON/OFF status)
  - 30+ Verified Aftermarket Mods & Essential Win7 Apps (in-app download + auto-launch)
  - Embedded live download progress bar & status strip right at the bottom of Tab 6!
"""
import time
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from win7_mods import BUILTIN_MODS
from auto_patcher import PATCH_CATALOG, run_patch_action
from rabbit_theme import PALETTE, style_text_widget, HoverTip


CATEGORIES = [
    "All",
    "1-Click System Tweaks",
    "Activation & Revival",
    "Speed & Control",
    "Security & Privacy",
    "Drivers & Audio",
    "Desktop & Visuals",
    "Browsers & Daily Tools",
]

# Ordered catalog of all downloadable mods/apps to display in Tab 6 with clean store categories
STORE_DOWNLOAD_ITEMS = [
    # Activation & Revival
    ("mas_tsforge", "Activation & Revival", "Primary.TButton", "Download & Run Activator"),
    ("legacy_update", "Activation & Revival", "Green.TButton", "Download & Auto-Install"),
    ("vxkex_next", "Activation & Revival", "Green.TButton", "Download & Auto-Install"),
    ("vxkex_latest", "Activation & Revival", "Cyan.TButton", "Download & Auto-Install"),
    ("vcredist_aio", "Activation & Revival", "Green.TButton", "Download & Auto-Install"),
    ("webview2_win7", "Activation & Revival", "Green.TButton", "Download & Auto-Install"),
    ("dotnet_48", "Activation & Revival", "Cyan.TButton", "Download & Auto-Install"),
    ("directx_2010", "Activation & Revival", "Cyan.TButton", "Download & Auto-Install"),
    ("reg_tls12", "Activation & Revival", "Cyan.TButton", "Apply Registry Fix"),
    ("root_certs", "Activation & Revival", "Cyan.TButton", "Update Certificates"),
    ("uefiseven_page", "Activation & Revival", None, "Open Official Releases"),

    # Speed & Control
    ("everything_search", "Speed & Control", "Green.TButton", "Download & Auto-Install"),
    ("autoruns_sysinternals", "Speed & Control", "Cyan.TButton", "Download & Launch"),
    ("system_informer", "Speed & Control", "Cyan.TButton", "Download & Auto-Install"),
    ("shellexview", "Speed & Control", "Cyan.TButton", "Download & Launch"),
    ("bleachbit_win7", "Speed & Control", "Cyan.TButton", "Download Win7 v4.7.0"),
    ("bcuninstaller_win7", "Speed & Control", "Cyan.TButton", "Download Win7 v5.9"),
    ("wiztree_page", "Speed & Control", None, "Open Official Download"),
    ("islc_page", "Speed & Control", None, "Open Official Download"),

    # Security & Privacy
    ("zeropatch_agent", "Security & Privacy", "Primary.TButton", "Download & Auto-Install"),
    ("simplewall", "Security & Privacy", "Green.TButton", "Download & Auto-Install"),
    ("openhashtab_win7", "Security & Privacy", "Cyan.TButton", "Download Win7 v3.0.2"),

    # Drivers & Audio
    ("sdio_drivers", "Drivers & Audio", "Green.TButton", "Download & Launch"),
    ("equalizer_apo", "Drivers & Audio", "Cyan.TButton", "Download & Auto-Install"),
    ("xbox_controller_drv", "Drivers & Audio", "Primary.TButton", "Download & Patch Driver"),
    ("vigembus", "Drivers & Audio", "Cyan.TButton", "Download & Auto-Install"),
    ("ddu_page", "Drivers & Audio", None, "Open Official Download"),
    ("nvcleanstall_page", "Drivers & Audio", None, "Open Official Download"),

    # Desktop & Visuals
    ("winaero_tweaker", "Desktop & Visuals", "Primary.TButton", "Download & Launch"),
    ("taskbar_tweaker", "Desktop & Visuals", "Green.TButton", "Download & Auto-Install"),
    ("open_shell", "Desktop & Visuals", "Green.TButton", "Download & Auto-Install"),
    ("rainmeter_win7", "Desktop & Visuals", "Cyan.TButton", "Download Win7 v4.5.28"),
    ("ultrauxtheme_page", "Desktop & Visuals", None, "Open Official Download"),

    # Browsers & Daily Tools
    ("supermium_browser", "Browsers & Daily Tools", "Green.TButton", "Download & Auto-Install"),
    ("r3dfox_browser", "Browsers & Daily Tools", "Green.TButton", "Download & Auto-Install"),
    ("seven_zip", "Browsers & Daily Tools", "Cyan.TButton", "Download & Auto-Install"),
    ("mpc_hc", "Browsers & Daily Tools", "Cyan.TButton", "Download & Auto-Install"),
    ("lockhunter", "Browsers & Daily Tools", "Cyan.TButton", "Download & Auto-Install"),
    ("playnite", "Browsers & Daily Tools", "Cyan.TButton", "Download & Auto-Install"),
    ("heroic_launcher", "Browsers & Daily Tools", "Cyan.TButton", "Download & Auto-Install"),
    ("prism_launcher", "Browsers & Daily Tools", "Cyan.TButton", "Download Win7 Legacy"),
]


class ModsStorePanel(ttk.Frame):
    """Seamless All-in-One Windows 7 Mods, Tweaks & Essential Power Tools Store."""

    def __init__(self, parent, external_log_cb=None):
        super().__init__(parent, padding=8)
        self.external_log_cb = external_log_cb
        self.active_category = "All"
        self.search_var = tk.StringVar(value="")
        self._busy = False
        self._cat_buttons = {}

        # Top description + search bar
        top_row = ttk.Frame(self)
        top_row.pack(fill="x", pady=(0, 6))
        ttk.Label(
            top_row,
            text="Take back full control of Windows 7 — toggle built-in tweaks instantly or download & auto-launch verified Win7 mods right here:",
            style="Muted.TLabel",
        ).pack(side="left", anchor="w")

        search_box = ttk.Frame(top_row)
        search_box.pack(side="right")
        ttk.Label(search_box, text="Search:", style="Muted.TLabel").pack(side="left", padx=(0, 4))
        ent = ttk.Entry(search_box, textvariable=self.search_var, width=26)
        ent.pack(side="left")
        self.search_var.trace_add("write", lambda *_: self.render_cards())
        ttk.Button(search_box, text="Clear", command=lambda: self.search_var.set("")).pack(side="left", padx=(4, 0))

        # Category Filter Bar
        cat_bar = ttk.Frame(self)
        cat_bar.pack(fill="x", pady=(0, 6))
        for cat in CATEGORIES:
            btn = ttk.Button(
                cat_bar,
                text=cat,
                style="Cyan.TButton" if cat == self.active_category else "TButton",
                command=lambda c=cat: self.select_category(c),
            )
            btn.pack(side="left", padx=(0, 4), pady=2)
            self._cat_buttons[cat] = btn

        # Scrollable 2-column Card Grid
        grid_wrap = ttk.Frame(self)
        grid_wrap.pack(fill="both", expand=True)

        self.canvas = tk.Canvas(grid_wrap, bg=PALETTE["bg"], highlightthickness=0, bd=0)
        vsb = ttk.Scrollbar(grid_wrap, orient="vertical", command=self.canvas.yview)
        self.grid_frame = tk.Frame(self.canvas, bg=PALETTE["bg"])
        self.grid_frame.bind("<Configure>", lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win_id = self.canvas.create_window((0, 0), window=self.grid_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=vsb.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        # Keep cards stretched cleanly across window width + mousewheel scrolling
        def _on_canvas_resize(event):
            self.canvas.itemconfigure(self._win_id, width=max(700, event.width))

        self.canvas.bind("<Configure>", _on_canvas_resize)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        # Docked Live Progress & Status Strip right inside Tab 6 (seamless — no tab jumping!)
        status_box = ttk.LabelFrame(self, text="Live Mod Installer & Tweak Status", padding=6)
        status_box.pack(fill="x", pady=(6, 0))

        prow = ttk.Frame(status_box)
        prow.pack(fill="x", pady=(0, 4))
        self.prog_var = tk.IntVar(value=0)
        self.prog_bar = ttk.Progressbar(prow, variable=self.prog_var, maximum=100)
        self.prog_bar.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.status_lbl = ttk.Label(prow, text="Ready — pick any tweak or mod above.", style="Muted.TLabel")
        self.status_lbl.pack(side="right")

        self.log_txt = tk.Text(status_box, wrap="word", height=4)
        style_text_widget(self.log_txt, mono=True)
        self.log_txt.pack(fill="x")

        self.render_cards()

    def _on_mousewheel(self, event):
        # Only scroll when pointer is over this panel
        try:
            w = self.winfo_containing(event.x_root, event.y_root)
            if w is not None and str(w).startswith(str(self.canvas)):
                self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass

    def _log(self, msg, tag=None):
        def _w():
            ts = time.strftime("%H:%M:%S")
            self.log_txt.insert("end", f"[{ts}] {msg}\n", tag or "")
            self.log_txt.see("end")
        self.after(0, _w)
        if callable(self.external_log_cb):
            try:
                self.external_log_cb(msg)
            except Exception:
                pass

    def _set_progress(self, pct, txt):
        def _u():
            self.prog_var.set(max(0, min(100, int(pct))))
            self.status_lbl.config(text=txt)
        self.after(0, _u)

    def select_category(self, cat):
        self.active_category = cat
        for name, btn in self._cat_buttons.items():
            btn.configure(style="Cyan.TButton" if name == cat else "TButton")
        self.canvas.yview_moveto(0)
        self.render_cards()

    def render_cards(self):
        for w in self.grid_frame.winfo_children():
            w.destroy()

        q = self.search_var.get().strip().lower()
        cat = self.active_category

        cards_to_draw = []

        # 1. Built-In 1-Click Offline System Tweaks
        for mod in BUILTIN_MODS:
            if cat not in ("All", mod["group"]):
                continue
            blob = f"{mod['title']} {mod['desc']} {mod['group']}".lower()
            if q and q not in blob:
                continue
            cards_to_draw.append(("builtin", mod))

        # 2. Automated Downloadable Aftermarket Mods & Apps
        for aid, group, btn_style, btn_label in STORE_DOWNLOAD_ITEMS:
            item = PATCH_CATALOG.get(aid)
            if not item:
                continue
            if cat not in ("All", group):
                continue
            blob = f"{item['title']} {item['plain_desc']} {group} {aid}".lower()
            if q and q not in blob:
                continue
            cards_to_draw.append(("download", (aid, group, btn_style, btn_label, item)))

        self.grid_frame.columnconfigure(0, weight=1, uniform="modcol")
        self.grid_frame.columnconfigure(1, weight=1, uniform="modcol")

        if not cards_to_draw:
            tk.Label(
                self.grid_frame,
                text="No mods matched your search. Click 'Clear' or pick another category.",
                bg=PALETTE["bg"],
                fg=PALETTE["muted"],
                font=("Segoe UI", 10),
                pady=24,
            ).grid(row=0, column=0, columnspan=2)
            return

        for idx, (kind, payload) in enumerate(cards_to_draw):
            row = idx // 2
            col = idx % 2
            card = tk.Frame(
                self.grid_frame,
                bg=PALETTE["card"],
                padx=12,
                pady=10,
                highlightthickness=1,
                highlightbackground=PALETTE["border"],
            )
            card.grid(row=row, column=col, sticky="nsew", padx=6, pady=5)

            if kind == "builtin":
                mod = payload
                is_on = False
                try:
                    is_on = bool(mod["check"]())
                except Exception:
                    is_on = False

                hdr = tk.Frame(card, bg=PALETTE["card"])
                hdr.pack(fill="x")
                tk.Label(hdr, text="1-CLICK BUILT-IN TWEAK (OFFLINE)", bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 7, "bold")).pack(side="left")
                state_txt = "ACTIVE" if is_on else "OFF"
                state_col = PALETTE["pass"] if is_on else PALETTE["muted"]
                tk.Label(hdr, text=state_txt, bg=PALETTE["card"], fg=state_col, font=("Segoe UI", 8, "bold")).pack(side="right")

                tk.Label(card, text=mod["title"], bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=445, justify="left").pack(anchor="w", pady=(2, 4))
                tk.Label(card, text=mod["desc"], bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 8), wraplength=445, justify="left").pack(anchor="w", pady=(0, 8))

                brow = tk.Frame(card, bg=PALETTE["card"])
                brow.pack(fill="x", side="bottom")
                if is_on:
                    ttk.Button(brow, text="Undo / Turn Off", command=lambda m=mod: self.run_builtin_mod(m, False)).pack(side="right")
                else:
                    ttk.Button(brow, text="Apply 1-Click Tweak", style="Green.TButton", command=lambda m=mod: self.run_builtin_mod(m, True)).pack(side="right")

            else:
                aid, group, btn_style, btn_label, item = payload
                hdr = tk.Frame(card, bg=PALETTE["card"])
                hdr.pack(fill="x")
                tk.Label(hdr, text=group.upper(), bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 7, "bold")).pack(side="left")
                auto_badge = "AUTO DOWNLOAD + RUN" if item.get("mode") != "browser_guide" else "OFFICIAL SITE"
                tk.Label(hdr, text=auto_badge, bg=PALETTE["card"], fg=PALETTE["muted"], font=("Segoe UI", 7, "bold")).pack(side="right")

                tk.Label(card, text=item["title"], bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=445, justify="left").pack(anchor="w", pady=(2, 4))
                tk.Label(card, text=item["plain_desc"], bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 8), wraplength=445, justify="left").pack(anchor="w", pady=(0, 8))

                brow = tk.Frame(card, bg=PALETTE["card"])
                brow.pack(fill="x", side="bottom")
                kw = {"style": btn_style} if btn_style else {}
                ttk.Button(brow, text=btn_label, command=lambda a=aid: self.run_download_mod(a), **kw).pack(side="right")

    def run_builtin_mod(self, mod, enable):
        verb = "Apply" if enable else "Turn OFF / Undo"
        if not messagebox.askyesno(
            f"{verb} Built-In Windows 7 Mod?",
            f"{verb}:\n\n  • {mod['title']}\n\n{mod['desc']}\n\nContinue?",
        ):
            return
        self._set_progress(40, f"{verb}: {mod['title']}...")
        self._log(f">>> {verb}: {mod['title']}", "magenta")

        def worker():
            ok, msg = mod["apply"](enable=enable)
            self._log(("[OK] " if ok else "[WARN] ") + msg, "ok" if ok else "warn")
            self._set_progress(100, msg)
            def done():
                self.render_cards()
                if ok:
                    messagebox.showinfo("Tweak Updated", msg)
                else:
                    messagebox.showwarning("Tweak Notice", msg)
            self.after(0, done)

        threading.Thread(target=worker, daemon=True).start()

    def run_download_mod(self, action_id):
        if self._busy:
            messagebox.showinfo("Please Wait", "A download is already running in Tab 6. Wait for it to finish first.")
            return
        item = PATCH_CATALOG.get(action_id)
        if not item:
            return
        if not messagebox.askyesno(
            "Confirm Mod Download & Auto-Launch",
            f"Ready to fetch & launch:\n\n  • {item['title']}\n\n"
            f"{item['plain_desc']}\n\nContinue?",
        ):
            return

        self._busy = True
        self._set_progress(10, f"Starting {item['title']}...")
        self._log(f">>> Starting: {item['title']}", "cyan")

        def worker():
            try:
                def on_prog(pct, done_b, tot_b):
                    mb = done_b / (1024.0 * 1024.0)
                    if tot_b > 0:
                        tot_mb = tot_b / (1024.0 * 1024.0)
                        self._set_progress(pct, f"Downloading {item['title'][:36]}: {mb:.1f} / {tot_mb:.1f} MB ({pct}%)")
                    else:
                        self._set_progress(50, f"Downloading {item['title'][:36]}: {mb:.1f} MB...")

                ok, msg = run_patch_action(action_id, log_cb=lambda m: self._log(m), progress_cb=on_prog)
                self._log(("[OK] " if ok else "[WARN] ") + msg, "ok" if ok else "warn")
                self._set_progress(100, msg)
            finally:
                def unlock():
                    self._busy = False
                self.after(0, unlock)

        threading.Thread(target=worker, daemon=True).start()

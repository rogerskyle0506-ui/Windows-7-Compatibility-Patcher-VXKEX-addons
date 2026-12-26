"""Section 6: Win7 Mods & Power Tools Store (Obsidian Forge v6.0 — 51 Integrated Tools)."""

import os
import threading
import tkinter as tk
from tkinter import messagebox, ttk

from src.core.paths import get_downloads_dir
from src.engines.auto_patcher import PATCH_CATALOG, run_patch_action
from src.engines.win7_mods import BUILTIN_MODS
from src.ui.theme import (
    BG_CARD, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CRIMSON, CYAN, ERR_RED,
    FONT_BODY, FONT_BODY_B, FONT_SMALL, FONT_SMALL_B, OK_GREEN,
    TEXT_PRIMARY, TEXT_SECONDARY, bind_canvas_mousewheel, make_button,
    make_card, make_section_banner,
)

CATEGORIES = [
    ("All", "All (51)"),
    ("1-Click System Tweaks", "1-Click Tweaks"),
    ("Activation & Revival", "Activation & Revival"),
    ("Speed & Control", "Speed & Control"),
    ("Security & Privacy", "Security"),
    ("Drivers & Audio", "Drivers & Audio"),
    ("Desktop & Visuals", "Visuals"),
    ("Browsers & Daily Tools", "Daily Tools"),
]

STORE_DOWNLOAD_ITEMS = [
    ("mas_tsforge", "Activation & Revival", "primary", "Run Activator"),
    ("legacy_update", "Activation & Revival", "cyan", "Auto-Install"),
    ("vxkex_next", "Activation & Revival", "cyan", "Auto-Install"),
    ("vxkex_latest", "Activation & Revival", "cyan", "Auto-Install"),
    ("vcredist_aio", "Activation & Revival", "cyan", "Auto-Install"),
    ("webview2_win7", "Activation & Revival", "cyan", "Auto-Install"),
    ("dotnet_48", "Activation & Revival", "cyan", "Auto-Install"),
    ("directx_2010", "Activation & Revival", "cyan", "Auto-Install"),
    ("reg_tls12", "Activation & Revival", "cyan", "Apply Fix"),
    ("root_certs", "Activation & Revival", "cyan", "Update Certs"),
    ("uefiseven_page", "Activation & Revival", "secondary", "Open Page"),
    ("everything_search", "Speed & Control", "cyan", "Auto-Install"),
    ("autoruns_sysinternals", "Speed & Control", "cyan", "Download"),
    ("system_informer", "Speed & Control", "cyan", "Auto-Install"),
    ("shellexview", "Speed & Control", "cyan", "Download"),
    ("bleachbit_win7", "Speed & Control", "cyan", "Get Win7 v4.7"),
    ("bcuninstaller_win7", "Speed & Control", "cyan", "Get Win7 v5.9"),
    ("wiztree_page", "Speed & Control", "secondary", "Open Page"),
    ("islc_page", "Speed & Control", "secondary", "Open Page"),
    ("zeropatch_agent", "Security & Privacy", "primary", "Auto-Install"),
    ("simplewall", "Security & Privacy", "cyan", "Auto-Install"),
    ("openhashtab_win7", "Security & Privacy", "cyan", "Get Win7 3.0"),
    ("sdio_drivers", "Drivers & Audio", "cyan", "Download"),
    ("equalizer_apo", "Drivers & Audio", "cyan", "Auto-Install"),
    ("xbox_controller_drv", "Drivers & Audio", "primary", "Patch Driver"),
    ("vigembus", "Drivers & Audio", "cyan", "Auto-Install"),
    ("ddu_page", "Drivers & Audio", "secondary", "Open Page"),
    ("nvcleanstall_page", "Drivers & Audio", "secondary", "Open Page"),
    ("winaero_tweaker", "Desktop & Visuals", "primary", "Download"),
    ("taskbar_tweaker", "Desktop & Visuals", "cyan", "Auto-Install"),
    ("open_shell", "Desktop & Visuals", "cyan", "Auto-Install"),
    ("rainmeter_win7", "Desktop & Visuals", "cyan", "Get Win7 4.5"),
    ("ultrauxtheme_page", "Desktop & Visuals", "secondary", "Open Page"),
    ("supermium_browser", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("r3dfox_browser", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("seven_zip", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("mpc_hc", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("lockhunter", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("playnite", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("heroic_launcher", "Browsers & Daily Tools", "cyan", "Auto-Install"),
    ("prism_launcher", "Browsers & Daily Tools", "cyan", "Get Legacy"),
]


class ModsStoreTab(tk.Frame):
    def __init__(self, parent, pro_var, event_bus, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.pro_var = pro_var
        self.event_bus = event_bus
        self.status_cb = status_cb
        self.active_cat = "All"
        self.search_var = tk.StringVar(value="")
        self._busy = False
        self._build_ui()
        self.search_var.trace_add("write", lambda *_: self._render_cards())
        self._render_cards()

    def _build_ui(self):
        make_section_banner(
            self,
            "Windows 7 Mods & Power Tools Store",
            "10 built-in 1-click reversible offline system tweaks + 41 curated Windows 7 power tools, activators & utilities — all inside one store.",
            emblem_key="mods",
            right_widget_factory=lambda r: make_button(r, "Downloads", self._open_downloads, kind="secondary", size="sm").pack(),
        )

        ctrl = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=8)
        ctrl.pack(fill="x", padx=12, pady=(0, 8))
        cb = ctrl.body

        cats_row = tk.Frame(cb, bg=BG_CARD)
        cats_row.pack(fill="x")
        for key, label in CATEGORIES:
            make_button(cats_row, label, lambda k=key: self._select_cat(k), kind="primary" if key == "All" else "secondary", size="sm").pack(side="left", padx=2, pady=2)

        search_row = tk.Frame(cb, bg=BG_CARD)
        search_row.pack(fill="x", pady=(6, 0))
        tk.Label(search_row, text="Instant Search:", bg=BG_CARD, fg=CYAN, font=FONT_SMALL_B).pack(side="left", padx=(0, 6))
        tk.Entry(search_row, textvariable=self.search_var, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        self.lbl_count = tk.Label(search_row, text="", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL)
        self.lbl_count.pack(side="right")

        wrap = tk.Frame(self, bg=BG_PANEL)
        wrap.pack(fill="both", expand=True, padx=12, pady=(0, 8))
        self.canvas = tk.Canvas(wrap, bg=BG_PANEL, highlightthickness=0, bd=0)
        vbar = ttk.Scrollbar(wrap, orient="vertical", command=self.canvas.yview)
        self.inner = tk.Frame(self.canvas, bg=BG_PANEL)
        self.inner.bind("<Configure>", lambda _e: self.canvas.configure(scrollregion=self.canvas.bbox("all")))
        self._win_id = self.canvas.create_window((0, 0), window=self.inner, anchor="nw")
        self.canvas.bind("<Configure>", lambda e: self.canvas.itemconfigure(self._win_id, width=e.width))
        self.canvas.configure(yscrollcommand=vbar.set)
        self.canvas.pack(side="left", fill="both", expand=True)
        vbar.pack(side="right", fill="y")
        bind_canvas_mousewheel(self.canvas, self.inner)

        foot = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=8)
        foot.pack(fill="x", padx=12, pady=(0, 10))
        fb = foot.body
        self.lbl_prog = tk.Label(fb, text="Ready — click any tweak or tool above to run seamlessly inside the patcher.", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w")
        self.lbl_prog.pack(fill="x")
        self.pbar = ttk.Progressbar(fb, mode="determinate", style="Cyan.Horizontal.TProgressbar", maximum=100)
        self.pbar.pack(fill="x", pady=(4, 0))

    def _select_cat(self, key):
        self.active_cat = key
        self._render_cards()

    def refresh_pro_mode(self):
        self._render_cards()

    def _matches(self, q, *fields):
        if not q:
            return True
        blob = " ".join(str(f or "") for f in fields).lower()
        return all(tok in blob for tok in q.split())

    def _render_cards(self):
        for w in self.inner.winfo_children():
            w.destroy()
        q = self.search_var.get().strip().lower()
        pro = bool(self.pro_var.get())
        shown = 0

        if self.active_cat in ("All", "1-Click System Tweaks"):
            matching = [m for m in BUILTIN_MODS if self._matches(q, m["id"], m["title"], m["desc"], m["group"], "tweak offline")]
            if matching:
                tk.Label(self.inner, text="BUILT-IN 1-CLICK OFFLINE WINDOWS 7 TWEAKS (REVERSIBLE)", bg=BG_PANEL, fg=CRIMSON, font=FONT_SMALL_B, anchor="w").pack(fill="x", pady=(4, 4))
                for mod in matching:
                    shown += 1
                    self._add_builtin_card(mod)

        if self.active_cat != "1-Click System Tweaks":
            items = []
            for cid, cat_name, btn_kind, btn_lbl in STORE_DOWNLOAD_ITEMS:
                if cid not in PATCH_CATALOG:
                    continue
                if self.active_cat != "All" and cat_name != self.active_cat:
                    continue
                meta = PATCH_CATALOG[cid]
                if self._matches(q, cid, meta.get("title", ""), meta.get("plain_desc", ""), meta.get("tech_desc", ""), cat_name):
                    items.append((cid, cat_name, btn_kind, btn_lbl, meta))
            if items:
                tk.Label(self.inner, text="CURATED WINDOWS 7 MODS, ACTIVATORS & POWER TOOLS", bg=BG_PANEL, fg=CYAN, font=FONT_SMALL_B, anchor="w").pack(fill="x", pady=(10, 4))
                for cid, cat_name, btn_kind, btn_lbl, meta in items:
                    shown += 1
                    self._add_store_card(cid, cat_name, btn_kind, btn_lbl, meta, pro)

        self.lbl_count.configure(text="%d item(s) • Filter: %s" % (shown, self.active_cat))
        self.canvas.yview_moveto(0)

    def _add_builtin_card(self, mod):
        try:
            active = bool(mod["check"]())
        except Exception:
            active = False
        card = make_card(self.inner, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=8)
        card.pack(fill="x", pady=3)
        b = card.body
        top = tk.Frame(b, bg=BG_CARD)
        top.pack(fill="x")
        tk.Label(top, text="ACTIVE" if active else "OFF", bg=OK_GREEN if active else "#364152", fg="#081018" if active else TEXT_PRIMARY, font=FONT_SMALL_B, width=7, pady=1).pack(side="left", padx=(0, 8))
        tk.Label(top, text=mod["title"], bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_BODY_B).pack(side="left")
        make_button(top, "Turn Off" if active else "Apply Tweak", lambda m=mod, en=(not active): self._toggle_builtin(m, en), kind="secondary" if active else "cyan", size="sm").pack(side="right")
        tk.Label(b, text=mod["desc"], bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=740, justify="left", anchor="w").pack(fill="x", pady=(4, 0))

    def _add_store_card(self, cid, cat_name, btn_kind, btn_lbl, meta, pro):
        card = make_card(self.inner, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=8)
        card.pack(fill="x", pady=3)
        b = card.body
        top = tk.Frame(b, bg=BG_CARD)
        top.pack(fill="x")
        tk.Label(top, text=cat_name.upper(), bg="#222C3D", fg=CYAN, font=FONT_SMALL_B, padx=6, pady=1).pack(side="left", padx=(0, 8))
        tk.Label(top, text=meta.get("title", cid), bg=BG_CARD, fg=TEXT_PRIMARY, font=FONT_BODY_B).pack(side="left")
        make_button(top, btn_lbl, lambda c=cid, nm=meta.get("title", cid): self._run_store_item(c, nm), kind=btn_kind, size="sm").pack(side="right")
        desc = meta.get("plain_desc", "")
        if pro and meta.get("tech_desc"):
            desc = desc + "\n[PRO] " + meta["tech_desc"]
        tk.Label(b, text=desc, bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, wraplength=740, justify="left", anchor="w").pack(fill="x", pady=(4, 0))

    def _toggle_builtin(self, mod, enable):
        verb = "Apply" if enable else "Undo / Turn Off"
        if not messagebox.askyesno("Confirm Built-In Tweak", "%s:\n\n%s\n\nContinue?" % (verb, mod["title"]), parent=self):
            return
        ok, msg = mod["apply"](enable)
        self.lbl_prog.configure(text=msg, fg=OK_GREEN if ok else ERR_RED)
        self.status_cb(msg)
        if ok:
            self._render_cards()
            self.event_bus.emit("system_changed", {"source": "mods_builtin"})
        else:
            messagebox.showwarning("Tweak Notice", msg, parent=self)

    def _run_store_item(self, cid, name):
        if self._busy:
            messagebox.showinfo("Busy", "A download is already in progress. Wait for it to complete first.", parent=self)
            return
        if not messagebox.askyesno("Download & Run", "Run / Download:\n\n%s\n\nSaved cleanly inside Downloads\\RabbitsWin7Patches." % name, parent=self):
            return
        self._busy = True
        self.pbar["value"] = 0
        self.lbl_prog.configure(text="Starting %s..." % name, fg=CYAN)
        self.status_cb("Downloading %s..." % name)

        def _prog(dl, total):
            def _u():
                if total and total > 0:
                    pct = min(100.0, (dl / float(total)) * 100.0)
                    self.pbar["value"] = pct
                    self.lbl_prog.configure(text="%s — %.1f / %.1f MB (%.0f%%)" % (name, dl / 1048576.0, total / 1048576.0, pct))
                else:
                    self.lbl_prog.configure(text="%s — %.1f MB downloaded..." % (name, dl / 1048576.0))
            self.after(0, _u)

        def _worker():
            ok, msg = run_patch_action(cid, log_cb=lambda m: self.after(0, lambda t=m: self.lbl_prog.configure(text=t[:140])), progress_cb=_prog, auto_launch=True)
            def _done():
                self._busy = False
                self.pbar["value"] = 100 if ok else 0
                self.lbl_prog.configure(text=msg, fg=OK_GREEN if ok else ERR_RED)
                self.status_cb(msg)
                if ok:
                    self.event_bus.emit("system_changed", {"source": "mods_store", "id": cid})
                else:
                    messagebox.showwarning("Download Notice", msg, parent=self)
            self.after(0, _done)
        threading.Thread(target=_worker, daemon=True).start()

    def _open_downloads(self):
        try:
            if os.name == "nt":
                os.startfile(get_downloads_dir())
        except Exception:
            pass

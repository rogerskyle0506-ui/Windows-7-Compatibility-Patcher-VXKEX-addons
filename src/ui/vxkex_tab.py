"""Section 4: Windows 10/11 App Mode (VxKex Manager) & Async Services Helper (v6.0)."""

import os
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.core.vxkex_registry import (
    WIN_VERSIONS, control_service, is_vxkex_installed, list_vxkex_entries,
    list_windows_services, remove_vxkex_profile, set_vxkex_profile,
)
from src.ui.theme import (
    BG_CARD, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CYAN, FONT_BODY, FONT_BODY_B,
    FONT_SMALL, FONT_SMALL_B, TEXT_PRIMARY, TEXT_SECONDARY, make_button,
    make_card, make_section_banner,
)


class VxKexTab(tk.Frame):
    def __init__(self, parent, pro_var, event_bus, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.pro_var = pro_var
        self.event_bus = event_bus
        self.status_cb = status_cb
        self.show_internal = tk.BooleanVar(value=False)
        self.exe_var = tk.StringVar(value="")
        self.ver_var = tk.StringVar(value="WIN10")
        self.strong_var = tk.BooleanVar(value=True)
        self.child_off_var = tk.BooleanVar(value=False)
        self.svc_filter = tk.StringVar(value="")
        self._svc_loading = False

        self._build_ui()
        self.event_bus.subscribe("system_changed", lambda _p: self.refresh_apps())
        self.after(250, self.refresh_apps)
        self.after(600, self.refresh_services_async)

    def _build_ui(self):
        badge = "VxKex Installed" if is_vxkex_installed() else "VxKex Not Detected (Install from Updater or Game Patches)"
        make_section_banner(
            self,
            "Windows 10 / 11 App Mode (VxKex Manager)",
            "Configure per-app Windows 10/11 compatibility spoofing and manage Windows 7 services asynchronously. Status: " + badge,
            emblem_key="vxkex",
        )

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        app_tab = tk.Frame(nb, bg=BG_PANEL)
        nb.add(app_tab, text="  Modern App Mode (VxKex)  ")
        self._build_apps_subtab(app_tab)
        svc_tab = tk.Frame(nb, bg=BG_PANEL)
        nb.add(svc_tab, text="  Background Services  ")
        self._build_services_subtab(svc_tab)

    def _build_apps_subtab(self, parent):
        form = make_card(parent, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=10)
        form.pack(fill="x", pady=(8, 8))
        fb = form.body

        r1 = tk.Frame(fb, bg=BG_CARD)
        r1.pack(fill="x")
        tk.Label(r1, text="Program (.exe):", bg=BG_CARD, fg=CYAN, font=FONT_BODY_B).pack(side="left", padx=(0, 6))
        tk.Entry(r1, textvariable=self.exe_var, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY).pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 6))
        make_button(r1, "Browse", self._browse_exe, kind="secondary", size="sm").pack(side="left", padx=(0, 6))
        tk.Label(r1, text="OS:", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL_B).pack(side="left", padx=(4, 4))
        ttk.Combobox(r1, textvariable=self.ver_var, values=[v[0] for v in WIN_VERSIONS], width=8, state="readonly").pack(side="left", padx=(0, 8))
        make_button(r1, "Save Profile", self._save_profile, kind="primary", size="sm").pack(side="left")

        r2 = tk.Frame(fb, bg=BG_CARD)
        r2.pack(fill="x", pady=(8, 0))
        tk.Checkbutton(r2, text="Strong Version Spoof (recommended for modern launchers)", variable=self.strong_var, bg=BG_CARD, fg=TEXT_PRIMARY, selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=TEXT_PRIMARY, font=FONT_SMALL).pack(side="left", padx=(0, 14))
        tk.Checkbutton(r2, text="Disable VxKex for Child Processes (fixes Steam/Rockstar launches)", variable=self.child_off_var, bg=BG_CARD, fg=TEXT_PRIMARY, selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=TEXT_PRIMARY, font=FONT_SMALL).pack(side="left")

        tcard = make_card(parent, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        tcard.pack(fill="both", expand=True)
        tb = tcard.body
        top = tk.Frame(tb, bg=BG_CARD)
        top.pack(fill="x", pady=(0, 6))
        tk.Checkbutton(top, text="Pro: Show internal VxKex system keys", variable=self.show_internal, command=self.refresh_apps, bg=BG_CARD, fg=TEXT_SECONDARY, selectcolor=BG_INPUT, activebackground=BG_CARD, activeforeground=TEXT_PRIMARY, font=FONT_SMALL).pack(side="left")
        make_button(top, "Remove", self._delete_selected, kind="secondary", size="sm").pack(side="right", padx=(6, 0))
        make_button(top, "Refresh", self.refresh_apps, kind="cyan", size="sm").pack(side="right")

        self.tree = ttk.Treeview(tb, columns=("exe", "enabled", "ver", "strong", "child"), show="headings", selectmode="browse")
        for col, lbl, w in [("exe", "Program Executable", 260), ("enabled", "Enabled", 85), ("ver", "Spoofed OS", 95), ("strong", "Strong Spoof", 100), ("child", "Child-Off", 95)]:
            self.tree.heading(col, text=lbl)
            self.tree.column(col, width=w, anchor="w" if col == "exe" else "center")
        self.tree.bind("<<TreeviewSelect>>", self._on_select_app)
        sc = ttk.Scrollbar(tb, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=sc.set)
        self.tree.pack(side="left", fill="both", expand=True)
        sc.pack(side="right", fill="y")

    def _build_services_subtab(self, parent):
        bar = make_card(parent, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=8)
        bar.pack(fill="x", pady=(8, 8))
        bb = bar.body
        tk.Label(bb, text="Filter:", bg=BG_CARD, fg=CYAN, font=FONT_BODY_B).pack(side="left", padx=(0, 6))
        ent = tk.Entry(bb, textvariable=self.svc_filter, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY)
        ent.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 8))
        ent.bind("<Return>", lambda _e: self.refresh_services_async())
        make_button(bb, "Refresh", self.refresh_services_async, kind="cyan", size="sm").pack(side="left", padx=(0, 4))
        make_button(bb, "Start", lambda: self._svc_action("start"), kind="success", size="sm").pack(side="left", padx=2)
        make_button(bb, "Stop", lambda: self._svc_action("stop"), kind="warning", size="sm").pack(side="left", padx=2)

        scard = make_card(parent, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        scard.pack(fill="both", expand=True)
        sb = scard.body
        self.lbl_svc_status = tk.Label(sb, text="Loading Windows services in background...", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w")
        self.lbl_svc_status.pack(fill="x", pady=(0, 6))
        self.svc_tree = ttk.Treeview(sb, columns=("name", "display", "start"), show="headings", selectmode="browse")
        for col, lbl, w in [("name", "Service Name", 190), ("display", "Display Name", 360), ("start", "Startup Type", 110)]:
            self.svc_tree.heading(col, text=lbl)
            self.svc_tree.column(col, width=w, anchor="center" if col == "start" else "w")
        ssc = ttk.Scrollbar(sb, orient="vertical", command=self.svc_tree.yview)
        self.svc_tree.configure(yscrollcommand=ssc.set)
        self.svc_tree.pack(side="left", fill="both", expand=True)
        ssc.pack(side="right", fill="y")

    def _browse_exe(self):
        p = filedialog.askopenfilename(parent=self, title="Select Program (.exe)", filetypes=[("Executables", "*.exe"), ("All Files", "*.*")])
        if p:
            self.exe_var.set(os.path.basename(p))

    def _on_select_app(self, _e=None):
        sel = self.tree.selection()
        if sel:
            vals = self.tree.item(sel[0], "values")
            if vals:
                self.exe_var.set(vals[0])
                self.ver_var.set(vals[2] or "WIN10")
                self.strong_var.set(vals[3] == "Yes")
                self.child_off_var.set(vals[4] == "Yes")

    def refresh_apps(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        for e in list_vxkex_entries(include_internal=bool(self.show_internal.get())):
            self.tree.insert("", "end", values=(e["exe"], "ON" if e["enabled"] else "OFF", e["win_ver"], "Yes" if e["strong_spoof"] else "No", "Yes" if e["disable_for_child"] else "No"))

    def _save_profile(self):
        exe = self.exe_var.get().strip()
        if not exe:
            messagebox.showwarning("Missing Program", "Type or browse for a program executable name (e.g. steam.exe).", parent=self)
            return
        ok, msg = set_vxkex_profile(exe, enabled=True, win_ver=self.ver_var.get(), strong_spoof=self.strong_var.get(), disable_for_child=self.child_off_var.get())
        if ok:
            self.refresh_apps()
            self.event_bus.emit("system_changed", {"source": "vxkex"})
            messagebox.showinfo("Saved", msg, parent=self)
        else:
            messagebox.showwarning("Could Not Save", msg, parent=self)

    def _delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        exe = self.tree.item(sel[0], "values")[0]
        if not messagebox.askyesno("Remove Profile?", "Remove VxKex compatibility settings for %s?" % exe, parent=self):
            return
        ok, msg = remove_vxkex_profile(exe)
        if ok:
            self.refresh_apps()
            self.event_bus.emit("system_changed", {"source": "vxkex"})
        else:
            messagebox.showwarning("Error", msg, parent=self)

    def refresh_services_async(self):
        if self._svc_loading:
            return
        self._svc_loading = True
        flt = self.svc_filter.get()
        self.lbl_svc_status.configure(text="Loading services...")
        def _worker():
            items = list_windows_services(filter_text=flt)
            def _render():
                self._svc_loading = False
                for row in self.svc_tree.get_children():
                    self.svc_tree.delete(row)
                for s in items:
                    self.svc_tree.insert("", "end", values=(s["name"], s["display"], s["start"]))
                self.lbl_svc_status.configure(text="%d Windows service(s) displayed." % len(items))
            self.after(0, _render)
        threading.Thread(target=_worker, daemon=True).start()

    def _svc_action(self, action):
        sel = self.svc_tree.selection()
        if not sel:
            messagebox.showinfo("Select a Service", "Click a service in the list first.", parent=self)
            return
        svc_name = self.svc_tree.item(sel[0], "values")[0]
        ok, msg = control_service(svc_name, action)
        self.status_cb(msg)
        if ok:
            self.refresh_services_async()
        else:
            messagebox.showwarning("Service Control", msg, parent=self)

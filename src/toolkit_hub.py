import os
import sys
try:
    import ssl
except Exception:
    ssl = None
import webbrowser
import threading
import tkinter as tk
from tkinter import ttk, messagebox

from fix_engine import FixEngine
from win7_health import (
    run_health_checks,
    apply_tls12_registry_fix,
    update_root_certificates,
    create_restore_point,
    is_admin,
)
from dll_triage import DllTriagePanel
from vxkex_manager import VxKexManagerPanel
from tls_sidekick import TLSSidekickServer, DEFAULT_HOST, DEFAULT_PORT


class Win7RevivalHub:
    def __init__(self, root, initial_scan_file=None):
        self.root = root
        self.root.title("Win7 Revival & VxKex Toolkit Hub v2.1 (100% Local & Ad-Free)")
        self.root.geometry("1020x700")
        self.fix_engine = FixEngine()
        self.tls_server = None

        # Top banner
        banner = ttk.Frame(root, padding=(10, 6))
        banner.pack(fill="x")
        ttk.Label(
            banner,
            text="Win7 Revival & VxKex Toolkit v2.1",
            font=("Segoe UI", 12, "bold"),
        ).pack(side="left")
        admin_badge = "Administrator Mode" if is_admin() else "Standard Mode (Right-click -> Run as Admin for patches)"
        ttk.Label(banner, text=admin_badge).pack(side="right")

        # Main 5-tab notebook
        self.nb = ttk.Notebook(root)
        self.nb.pack(fill="both", expand=True, padx=6, pady=(0, 6))

        self.tab_health = ttk.Frame(self.nb, padding=8)
        self.tab_triage = ttk.Frame(self.nb)
        self.tab_errors = ttk.Frame(self.nb, padding=8)
        self.tab_vxkex = ttk.Frame(self.nb)
        self.tab_tls = ttk.Frame(self.nb, padding=8)

        self.nb.add(self.tab_health, text="1. Win7 Health & Patches")
        self.nb.add(self.tab_triage, text="2. DLL & App Scanner")
        self.nb.add(self.tab_errors, text="3. Error Code & Fix Finder")
        self.nb.add(self.tab_vxkex, text="4. VxKex & Services")
        self.nb.add(self.tab_tls, text="5. TLS 1.3 Sidekick")

        self._build_health_tab()
        self._build_triage_tab(initial_scan_file)
        self._build_error_tab()
        self._build_vxkex_tab()
        self._build_tls_tab()

        if initial_scan_file:
            self.nb.select(self.tab_triage)

        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ------------------------------------------------------------------
    # Tab 1: System Health & Win7 Core Patches
    # ------------------------------------------------------------------
    def _build_health_tab(self):
        bar = ttk.Frame(self.tab_health)
        bar.pack(fill="x", pady=(0, 6))
        ttk.Button(bar, text="Re-Scan Windows 7 Health", command=self.refresh_health).pack(side="left", padx=3)
        ttk.Button(bar, text="1. Create Restore Point", command=self._do_restore_point).pack(side="left", padx=3)
        ttk.Button(bar, text="Apply TLS 1.2 Registry Fix", command=self._do_tls12_fix).pack(side="left", padx=3)
        ttk.Button(bar, text="Update Root Certificates", command=self._do_root_certs).pack(side="left", padx=3)
        ttk.Button(
            bar,
            text="Open Legacy Update",
            command=lambda: webbrowser.open("https://legacyupdate.net/"),
        ).pack(side="right", padx=3)

        cols = ("status", "name", "detail")
        self.health_tree = ttk.Treeview(self.tab_health, columns=cols, show="headings", height=11)
        self.health_tree.heading("status", text="Status")
        self.health_tree.heading("name", text="Windows 7 Requirement")
        self.health_tree.heading("detail", text="Details (Click any FAIL/WARN item for step-by-step fix)")
        self.health_tree.column("status", width=80, anchor="center")
        self.health_tree.column("name", width=320)
        self.health_tree.column("detail", width=560)
        self.health_tree.pack(fill="x", pady=(0, 6))
        self.health_tree.bind("<<TreeviewSelect>>", self._on_health_select)

        fix_box = ttk.LabelFrame(self.tab_health, text="Step-by-Step Fix Instructions", padding=6)
        fix_box.pack(fill="both", expand=True)
        self.health_detail = tk.Text(fix_box, wrap="word", font=("Segoe UI", 9))
        self.health_detail.pack(fill="both", expand=True)
        self.health_links = ttk.Frame(fix_box)
        self.health_links.pack(fill="x", pady=(4, 0))

        self._health_map = {}
        self.refresh_health()

    def refresh_health(self):
        for item in self.health_tree.get_children():
            self.health_tree.delete(item)
        self._health_map.clear()
        items = run_health_checks()
        for entry in items:
            iid = self.health_tree.insert("", "end", values=(entry["status"], entry["name"], entry["detail"]))
            self._health_map[iid] = entry
        self.health_detail.delete("1.0", "end")
        self.health_detail.insert(
            "1.0",
            "Click any FAIL or WARN row above to see exact step-by-step instructions and official Microsoft links.\n"
            "Tip: Always click '1. Create Restore Point' before installing patches or registry tweaks.",
        )

    def _on_health_select(self, _event=None):
        sel = self.health_tree.selection()
        if not sel:
            return
        item = self._health_map.get(sel[0])
        for c in self.health_links.winfo_children():
            c.destroy()
        self.health_detail.delete("1.0", "end")

        if not item or not item.get("fix_id"):
            self.health_detail.insert("1.0", f"{item['name']}: {item['status']}\n\n{item['detail']}")
            return
        fix = self.fix_engine.get_by_id(item["fix_id"])
        if fix:
            self.health_detail.insert("1.0", FixEngine.format_entry_text(fix))
            for lnk in fix.get("links", []):
                url = lnk["url"]
                ttk.Button(
                    self.health_links,
                    text=f"Open: {lnk['label']}",
                    command=lambda u=url: webbrowser.open(u),
                ).pack(side="left", padx=3)

    def _do_restore_point(self):
        def worker():
            ok, msg = create_restore_point()
            self.root.after(0, lambda: messagebox.showinfo("Restore Point", msg) if ok else messagebox.showerror("Restore Point", msg))
        threading.Thread(target=worker, daemon=True).start()

    def _do_tls12_fix(self):
        if not messagebox.askyesno(
            "Apply TLS 1.2 Registry Fix?",
            "This enables TLS 1.1 & TLS 1.2 for Windows 7 WinHTTP, SChannel, and .NET Framework 4.x "
            "(Official Microsoft Easy Fix 51044 settings).\n\nProceed?",
        ):
            return
        ok, msg = apply_tls12_registry_fix()
        if ok:
            messagebox.showinfo("TLS 1.2 Applied", msg)
            self.refresh_health()
        else:
            messagebox.showerror("TLS 1.2 Fix", msg)

    def _do_root_certs(self):
        self.health_detail.delete("1.0", "end")
        self.health_detail.insert("1.0", "Downloading fresh Microsoft Trusted Root Certificates via certutil... Please wait...")
        def worker():
            ok, msg = update_root_certificates()
            self.root.after(0, lambda: messagebox.showinfo("Root Certificates", msg) if ok else messagebox.showerror("Root Certificates", msg))
        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------------
    # Tab 2: DLL & App Scanner
    # ------------------------------------------------------------------
    def _build_triage_tab(self, initial_scan_file):
        self.triage_panel = DllTriagePanel(
            self.tab_triage,
            fix_engine=self.fix_engine,
            initial_file=initial_scan_file,
            on_vxkex_added=lambda: self.vxkex_panel.refresh(),
        )
        self.triage_panel.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Tab 3: Paste-an-Error Code & Fix Finder
    # ------------------------------------------------------------------
    def _build_error_tab(self):
        ttk.Label(
            self.tab_errors,
            text="Paste any missing DLL name, error code (e.g. 0xc000007b, 0x80070643), or popup message:",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        qrow = ttk.Frame(self.tab_errors)
        qrow.pack(fill="x", pady=6)
        self.err_query = tk.StringVar()
        ent = ttk.Entry(qrow, textvariable=self.err_query, font=("Segoe UI", 10))
        ent.pack(side="left", fill="x", expand=True, padx=(0, 6))
        ent.bind("<Return>", lambda e: self.lookup_error())
        ttk.Button(qrow, text="Find Step-by-Step Fix", command=self.lookup_error).pack(side="left", padx=2)
        ttk.Button(qrow, text="Show All Built-in Fixes", command=self.show_all_fixes).pack(side="left", padx=2)

        # Quick common buttons
        qbtns = ttk.Frame(self.tab_errors)
        qbtns.pack(fill="x", pady=(0, 6))
        ttk.Label(qbtns, text="Quick picks:").pack(side="left", padx=(0, 4))
        for sample in (
            "0xc000007b",
            "api-ms-win-crt-runtime-l1-1-0.dll",
            "VCRUNTIME140.dll",
            "ProcessPrng",
            "0x80092026",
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
        self.err_tree.heading("title", text="Matching Fix Guide (Click to view)")
        self.err_tree.column("cat", width=180)
        self.err_tree.column("title", width=760)
        self.err_tree.pack(fill="x", pady=(0, 6))
        self.err_tree.bind("<<TreeviewSelect>>", self._on_err_select)

        self.err_detail = tk.Text(self.tab_errors, wrap="word", font=("Segoe UI", 9))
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
                "Click one of the targeted Online Fix Search buttons below to search official docs, "
                "VxKex GitHub issues, and Windows 7 troubleshooting threads safely (no shady DLL sites).",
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

    # ------------------------------------------------------------------
    # Tab 4: VxKex & Services Manager
    # ------------------------------------------------------------------
    def _build_vxkex_tab(self):
        def jump_to_scan(exe_path):
            self.nb.select(self.tab_triage)
            self.triage_panel.load_and_scan(exe_path)

        self.vxkex_panel = VxKexManagerPanel(self.tab_vxkex, on_scan_exe=jump_to_scan)
        self.vxkex_panel.pack(fill="both", expand=True)

    # ------------------------------------------------------------------
    # Tab 5: TLS 1.3 Sidekick Proxy
    # ------------------------------------------------------------------
    def _build_tls_tab(self):
        info = ttk.Frame(self.tab_tls)
        info.pack(fill="x", pady=(0, 6))
        ttk.Label(
            info,
            text=f"Local TLS 1.3 Gateway ({ssl.OPENSSL_VERSION if ssl else 'SSL unavailable'}) — Helps older Win7 apps connect to modern HTTPS servers.",
            font=("Segoe UI", 9, "bold"),
        ).pack(anchor="w")

        ctrl = ttk.Frame(self.tab_tls)
        ctrl.pack(fill="x", pady=(0, 6))
        ttk.Label(ctrl, text="Host:").pack(side="left")
        self.tls_host = tk.StringVar(value=DEFAULT_HOST)
        ttk.Entry(ctrl, textvariable=self.tls_host, width=14).pack(side="left", padx=4)
        ttk.Label(ctrl, text="Port:").pack(side="left")
        self.tls_port = tk.StringVar(value=str(DEFAULT_PORT))
        ttk.Entry(ctrl, textvariable=self.tls_port, width=7).pack(side="left", padx=4)

        self.btn_tls_start = ttk.Button(ctrl, text="Start TLS 1.3 Sidekick", command=self.start_tls)
        self.btn_tls_start.pack(side="left", padx=4)
        self.btn_tls_stop = ttk.Button(ctrl, text="Stop", command=self.stop_tls, state="disabled")
        self.btn_tls_stop.pack(side="left", padx=4)
        ttk.Button(ctrl, text="Test /health in Browser", command=self.test_tls_health).pack(side="left", padx=4)
        self.tls_status = ttk.Label(ctrl, text="Status: STOPPED")
        self.tls_status.pack(side="right", padx=6)

        self.tls_log = tk.Text(self.tab_tls, wrap="word", font=("Consolas", 9))
        self.tls_log.pack(fill="both", expand=True)
        self._append_tls_log(
            "Ready. Click 'Start TLS 1.3 Sidekick' to listen on http://127.0.0.1:8899\n"
            "  * Prefix mode : http://127.0.0.1:8899/https://example.com\n"
            "  * Proxy mode  : Set HTTP_PROXY=http://127.0.0.1:8899 in legacy apps/scripts"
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
            self._append_tls_log(f"[STARTED] Listening on http://{host}:{port}")
        except Exception as e:
            messagebox.showerror("TLS Sidekick Error", str(e))

    def stop_tls(self):
        if self.tls_server:
            self.tls_server.stop()
            self.tls_server = None
        self.btn_tls_start.config(state="normal")
        self.btn_tls_stop.config(state="disabled")
        self.tls_status.config(text="Status: STOPPED")
        self._append_tls_log("[STOPPED] TLS Sidekick shut down.")

    def test_tls_health(self):
        host = self.tls_host.get().strip() or DEFAULT_HOST
        port = self.tls_port.get().strip() or str(DEFAULT_PORT)
        webbrowser.open(f"http://{host}:{port}/health")

    def _on_close(self):
        if self.tls_server:
            self.tls_server.stop()
        self.root.destroy()


def main():
    initial = sys.argv[1] if len(sys.argv) >= 2 and os.path.isfile(sys.argv[1]) else None
    root = tk.Tk()
    Win7RevivalHub(root, initial_scan_file=initial)
    root.mainloop()


if __name__ == "__main__":
    main()
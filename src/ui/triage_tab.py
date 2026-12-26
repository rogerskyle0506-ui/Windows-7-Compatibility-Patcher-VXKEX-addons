"""Section 2: Broken Program & Missing DLL Fixer (Obsidian Forge v6.0)."""

import os
import shutil
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.core.paths import get_downloads_dir, get_stub_dll_path
from src.core.vxkex_registry import set_vxkex_profile
from src.engines.pe_scanner import patch_pe_subsystem_win7, scan_binary
from src.ui.theme import (
    BG_CARD, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CYAN, ERR_RED,
    FONT_BODY, FONT_BODY_B, FONT_MONO_SM, OK_GREEN, TEXT_PRIMARY,
    WARN_AMBER, make_button, make_card, make_section_banner,
)

try:
    from stub.stub_generator import generate_cpp_stub
except Exception:
    generate_cpp_stub = None


class TriageTab(tk.Frame):
    def __init__(self, parent, pro_var, event_bus, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.pro_var = pro_var
        self.event_bus = event_bus
        self.status_cb = status_cb
        self.current_path = tk.StringVar(value="")
        self.last_scan = None
        self._scanning = False
        self._build_ui()

    def _build_ui(self):
        make_section_banner(
            self,
            "Broken Program & Missing DLL Fixer",
            "Pick any .exe or .dll that refuses to open on Windows 7. Deep-scans missing imports, 32/64-bit mismatches & header locks asynchronously.",
            emblem_key="triage",
        )

        pick_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=10)
        pick_card.pack(fill="x", padx=12, pady=(0, 8))
        pb = pick_card.body

        row1 = tk.Frame(pb, bg=BG_CARD)
        row1.pack(fill="x")
        tk.Label(row1, text="Target Program:", bg=BG_CARD, fg=CYAN, font=FONT_BODY_B).pack(side="left", padx=(0, 8))
        tk.Entry(row1, textvariable=self.current_path, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY).pack(
            side="left", fill="x", expand=True, ipady=5, padx=(0, 8)
        )
        make_button(row1, "Browse EXE", self._browse, kind="secondary", size="sm").pack(side="left", padx=(0, 6))
        self.btn_scan = make_button(row1, "Deep Scan Now", self.run_scan, kind="primary", size="md")
        self.btn_scan.pack(side="left")

        row2 = tk.Frame(pb, bg=BG_CARD)
        row2.pack(fill="x", pady=(10, 0))
        make_button(row2, "1. Enable Win10 Mode", self._enable_vxkex, kind="cyan", size="md").pack(side="left", padx=(0, 6))
        make_button(row2, "2. Unlock Win7 Header", self._unlock_header, kind="secondary", size="md").pack(side="left", padx=(0, 6))
        make_button(row2, "3. Inject Stub DLL", self._inject_stub, kind="secondary", size="md").pack(side="left", padx=(0, 6))
        make_button(row2, "Gen C++ Stub", self._gen_cpp_stub, kind="ghost", size="sm").pack(side="right")

        res_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        res_card.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        rb = res_card.body

        self.out = tk.Text(rb, bg=BG_INPUT, fg=TEXT_PRIMARY, font=FONT_MONO_SM, relief="flat", bd=0, wrap="word", state="disabled")
        sc = ttk.Scrollbar(rb, orient="vertical", command=self.out.yview)
        self.out.configure(yscrollcommand=sc.set)
        self.out.tag_configure("hdr", foreground=CYAN, font=("Consolas", 9, "bold"))
        self.out.tag_configure("ok", foreground=OK_GREEN)
        self.out.tag_configure("warn", foreground=WARN_AMBER)
        self.out.tag_configure("err", foreground=ERR_RED)
        self.out.pack(side="left", fill="both", expand=True)
        sc.pack(side="right", fill="y")

        self._write_lines([
            ("Pick any .EXE or .DLL above and click 'Deep Scan Now' to inspect what it needs on Windows 7 SP1.", "hdr"),
            ("Tip: You can also right-click any program in Windows Explorer -> Send To -> Fix with Rabbit's Win7 Patcher.", None),
        ])

    def load_and_scan(self, path):
        if path and os.path.isfile(path):
            self.current_path.set(path)
            self.run_scan()

    def _browse(self):
        p = filedialog.askopenfilename(parent=self, title="Select a Broken Program (.exe or .dll)", filetypes=[("Programs & DLLs", "*.exe *.dll"), ("All Files", "*.*")])
        if p:
            self.current_path.set(p)
            self.run_scan()

    def _write_lines(self, pairs):
        self.out.configure(state="normal")
        self.out.delete("1.0", "end")
        for text, tag in pairs:
            self.out.insert("end", text + "\n", tag) if tag else self.out.insert("end", text + "\n")
        self.out.configure(state="disabled")

    def run_scan(self):
        path = self.current_path.get().strip().strip('"')
        if not path or not os.path.isfile(path):
            messagebox.showwarning("No File Selected", "Choose an existing .EXE or .DLL file first.", parent=self)
            return
        if self._scanning:
            return
        self._scanning = True
        self.btn_scan.configure(state="disabled", text="Scanning...")
        self.status_cb("Deep scanning %s in background..." % os.path.basename(path))
        self._write_lines([("Scanning %s (imports, delay-loads & sibling DLLs)..." % path, "hdr")])
        def _worker():
            res = scan_binary(path, scan_siblings=True)
            self.last_scan = res
            self.after(0, lambda: self._render_scan(res))
        threading.Thread(target=_worker, daemon=True).start()

    def _render_scan(self, res):
        self._scanning = False
        self.btn_scan.configure(state="normal", text="Deep Scan Now")
        if not res.get("ok"):
            self._write_lines([("Scan Error: " + str(res.get("error")), "err")])
            self.status_cb("Binary scan failed.")
            return
        lines = [
            ("=== DEEP SCAN REPORT: %s ===" % res["name"], "hdr"),
            ("Architecture:         %s" % res["arch"], None),
            ("Required OS Header:   %s  |  Subsystem: %s%s" % (res["os_version"], res["subsystem_version"], "  [LOCKED ABOVE WIN7!]" if res["needs_subsystem_patch"] else "  [Win7 OK]"), "warn" if res["needs_subsystem_patch"] else "ok"),
            ("Sibling DLLs Checked: %d" % res.get("siblings_scanned", 0), None),
            ("", None),
            ("RECOMMENDED NEXT STEPS:", "hdr"),
        ]
        for rec in res["recommendations"]:
            lines.append(("  -> " + rec, "ok" if "No missing" in rec else "warn"))
        if res["missing_dlls"]:
            lines.append(("", None))
            lines.append(("MISSING REQUIRED DLLs (%d):" % len(res["missing_dlls"]), "err"))
            for d in res["missing_dlls"]:
                lines.append(("  [MISSING] %-36s  %s" % (d["dll"], d["reason"]), "err"))
        if res["missing_apis"]:
            lines.append(("", None))
            lines.append(("MISSING WINDOWS 10/11 API FUNCTIONS (%d):" % len(res["missing_apis"]), "warn"))
            for a in res["missing_apis"]:
                lines.append(("  [API] %-22s -> %s" % (a["dll"], a["func"]), "warn"))
        if res["arch_mismatches"]:
            lines.append(("", None))
            lines.append(("32-BIT / 64-BIT MISMATCHES (%d — causes 0xc000007b!):" % len(res["arch_mismatches"]), "err"))
            for m in res["arch_mismatches"]:
                lines.append(("  [MISMATCH] %s is %s (program needs %s)" % (m["dll"], m["actual"], m["expected"]), "err"))
        if self.pro_var.get() and res["delay_missing_dlls"]:
            lines.append(("", None))
            lines.append(("[PRO] DELAY-LOADED MISSING DLLs (%d):" % len(res["delay_missing_dlls"]), "hdr"))
            for d in res["delay_missing_dlls"]:
                lines.append(("  [DELAY] %-36s  %s" % (d["dll"], d["reason"]), None))
        self._write_lines(lines)
        self.status_cb("Scan finished for %s (%d missing DLLs, %d missing Win10 APIs)" % (res["name"], len(res["missing_dlls"]), len(res["missing_apis"])))

    def _enable_vxkex(self):
        path = self.current_path.get().strip().strip('"')
        if not path:
            messagebox.showwarning("No Program", "Pick a program first.", parent=self)
            return
        ok, msg = set_vxkex_profile(os.path.basename(path), enabled=True, win_ver="WIN10", strong_spoof=True)
        if ok:
            self.event_bus.emit("system_changed", {"source": "triage_vxkex"})
            messagebox.showinfo("Win10 Mode Enabled", msg, parent=self)
        else:
            messagebox.showwarning("VxKex Notice", msg, parent=self)

    def _unlock_header(self):
        path = self.current_path.get().strip().strip('"')
        if not path or not os.path.isfile(path):
            return
        if not messagebox.askyesno("Unlock Windows 7 PE Header?", "Lower OS/Subsystem version header inside:\n%s\n\nto Windows 7 (6.1) with .win7bak backup?" % path, parent=self):
            return
        ok, msg = patch_pe_subsystem_win7(path)
        messagebox.showinfo("Header Unlock", msg, parent=self) if ok else messagebox.showwarning("Header Unlock", msg, parent=self)
        if ok:
            self.run_scan()

    def _inject_stub(self):
        if not self.last_scan or not self.last_scan.get("ok"):
            messagebox.showinfo("Scan First", "Run 'Deep Scan Now' first so 64-bit vs 32-bit matches accurately.", parent=self)
            return
        is_64 = self.last_scan.get("is_64bit", True)
        stub_src = get_stub_dll_path(is_64bit=is_64)
        if not stub_src:
            messagebox.showwarning("Stub DLL Not Found", "Bundled stub_shim DLL was not found in this build.", parent=self)
            return
        target_dir = os.path.dirname(self.last_scan["path"])
        dest_path = os.path.join(target_dir, os.path.basename(stub_src))
        if not messagebox.askyesno("Confirm Safe Stub Injection", "Copy %s (%s) into:\n%s?" % (os.path.basename(stub_src), "64-bit" if is_64 else "32-bit", target_dir), parent=self):
            return
        try:
            if os.path.isfile(dest_path) and not os.path.isfile(dest_path + ".win7bak"):
                shutil.copy2(dest_path, dest_path + ".win7bak")
            shutil.copy2(stub_src, dest_path)
            messagebox.showinfo("Stub Deployed", "Copied %s beside %s." % (os.path.basename(stub_src), self.last_scan["name"]), parent=self)
        except Exception as exc:
            messagebox.showwarning("Copy Failed", str(exc), parent=self)

    def _gen_cpp_stub(self):
        if generate_cpp_stub is None:
            messagebox.showwarning("Unavailable", "C++ Stub Generator unavailable.", parent=self)
            return
        if not self.last_scan or not self.last_scan.get("missing_apis"):
            messagebox.showinfo("No Missing APIs", "Scan a program with missing Win10/11 API functions first.", parent=self)
            return
        by_dll = {}
        for item in self.last_scan["missing_apis"]:
            by_dll.setdefault(item["dll"], []).append(item["func"])
        dll_name = next(iter(by_dll.keys()))
        out_dir = os.path.join(get_downloads_dir(), "GeneratedStubs")
        res = generate_cpp_stub(dll_name, by_dll[dll_name], out_dir)
        messagebox.showinfo("C++ Stub Generated", "Generated %d stub(s) for %s in:\n%s" % (res["count"], dll_name, out_dir), parent=self)

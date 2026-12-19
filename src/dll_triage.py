import os
import sys
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from fix_engine import FixEngine
from pe_scanner import scan_binary, format_scan_report, patch_pe_subsystem_to_win7
from vxkex_registry import save_vxkex_profile
from win7_health import is_admin
from auto_patcher import inject_stub_dll
from rabbit_theme import apply_rabbit_theme, style_text_widget, build_rabbit_header, HoverTip

_BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_STUB_DIR = os.path.join(_BASE, "stub")
if os.path.isdir(_STUB_DIR) and _STUB_DIR not in sys.path:
    sys.path.insert(0, _STUB_DIR)

try:
    from stub_generator import generate_cpp_stubs
except ImportError:
    def generate_cpp_stubs(missing_pairs):
        lines = ['// Paste inside extern "C" { ... } in stub/stub_shim.cpp']
        for dll, fn in missing_pairs:
            lines.append(f"// From {dll}")
            lines.append(f"__declspec(dllexport) HRESULT WINAPI {fn}(void* a, void* b) {{ return E_NOTIMPL; }}")
        return "\n".join(lines)


class DllTriagePanel(ttk.Frame):
    """Plain-English + Pro DLL Triage Scanner, PE Unlocker & Safe Stub DLL Injector."""

    def __init__(self, parent, fix_engine=None, initial_file=None, on_vxkex_added=None):
        super().__init__(parent, padding=8)
        self.fix_engine = fix_engine or FixEngine()
        self.on_vxkex_added = on_vxkex_added
        self.last_result = None

        # Plain-English helper bar
        ttk.Label(
            self,
            text="Pick any app or installer that refuses to open on Windows 7. We will deep-scan it, find every missing file, and tell you the exact fix.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        # File picker row
        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Broken App or Installer (.exe / .dll):").pack(side="left")
        self.path_var = tk.StringVar(value=initial_file or "")
        ttk.Entry(top, textvariable=self.path_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(top, text="Choose File...", command=self.browse_file).pack(side="left", padx=2)
        btn_scan = ttk.Button(top, text="Deep Scan File", style="Primary.TButton", command=self.run_scan)
        btn_scan.pack(side="left", padx=3)
        HoverTip(btn_scan, "Checks static & delay-loaded DLLs, 32/64-bit mismatches, PE version locks, and VxKex coverage.")

        opts = ttk.Frame(self)
        opts.pack(fill="x", pady=(0, 6))
        self.siblings_var = tk.BooleanVar(value=True)
        chk = ttk.Checkbutton(
            opts,
            text="Deep scan all helper DLLs inside the same folder (catches hidden crashes after launch)",
            variable=self.siblings_var,
        )
        chk.pack(side="left")

        # Action bar with plain-English labels + technical parentheticals
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(0, 6))

        self.btn_vxkex = ttk.Button(
            actions,
            text="Make App Think It's Win10 (Add to VxKex)",
            style="Cyan.TButton",
            command=self.add_to_vxkex,
            state="disabled",
        )
        self.btn_vxkex.pack(side="left", padx=3)
        HoverTip(self.btn_vxkex, "Adds this .exe to VxKex with Windows 10 Strong Spoof so it can use Windows 10 APIs.")

        self.btn_patch = ttk.Button(
            actions,
            text="Unlock 'Requires Win10' Lock (PE Header 6.1)",
            command=self.patch_pe,
            state="disabled",
        )
        self.btn_patch.pack(side="left", padx=3)
        HoverTip(self.btn_patch, "Lowers the .exe's minimum OS header from 10.0 to 6.1 (Windows 7). Automatically creates a .win7bak backup first.")

        self.btn_inject = ttk.Button(
            actions,
            text="Inject Missing Stub DLL (Safe Backup)",
            command=self.inject_stub_dialog,
            state="disabled",
        )
        self.btn_inject.pack(side="left", padx=3)
        HoverTip(self.btn_inject, "Places our Windows 7 micro-shim DLL (ProcessPrng, DPI, Thread APIs) into the app folder after you confirm.")

        self.btn_stub = ttk.Button(
            actions,
            text="Pro: Generate C++ Stub Code",
            command=self.show_stub_code,
            state="disabled",
        )
        self.btn_stub.pack(side="left", padx=3)

        self.btn_save = ttk.Button(actions, text="Save Report (.txt)", command=self.save_report, state="disabled")
        self.btn_save.pack(side="right", padx=3)

        # Split pane: Scan Results (top) + Step-by-Step Fixes (bottom)
        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True)

        res_frame = ttk.LabelFrame(paned, text="Deep Scan Report (Missing DLLs, 32/64-bit Mismatches & Win10 APIs)", padding=4)
        self.report_box = tk.Text(res_frame, wrap="word", height=13)
        style_text_widget(self.report_box, mono=True)
        vsb1 = ttk.Scrollbar(res_frame, orient="vertical", command=self.report_box.yview)
        self.report_box.configure(yscrollcommand=vsb1.set)
        self.report_box.pack(side="left", fill="both", expand=True)
        vsb1.pack(side="right", fill="y")
        paned.add(res_frame, weight=3)

        fix_frame = ttk.LabelFrame(paned, text="Plain-English Step-by-Step Fixes & Official Download Links", padding=4)
        self.fix_list = ttk.Treeview(fix_frame, columns=("cat", "title"), show="headings", height=4)
        self.fix_list.heading("cat", text="Fix Type")
        self.fix_list.heading("title", text="Recommended Solution (Click any row to read easy steps)")
        self.fix_list.column("cat", width=175)
        self.fix_list.column("title", width=640)
        self.fix_list.pack(fill="x", pady=(0, 4))
        self.fix_list.bind("<<TreeviewSelect>>", self._on_fix_selected)

        self.fix_detail = tk.Text(fix_frame, wrap="word", height=7)
        style_text_widget(self.fix_detail, mono=False)
        self.fix_detail.pack(fill="both", expand=True)

        self.link_bar = ttk.Frame(fix_frame)
        self.link_bar.pack(fill="x", pady=(4, 0))
        paned.add(fix_frame, weight=2)

        self._fix_map = {}

        if initial_file and os.path.isfile(initial_file):
            self.after(150, self.run_scan)

    def browse_file(self):
        path = filedialog.askopenfilename(
            title="Select an App or Installer to Scan",
            filetypes=[("Windows Programs & DLLs", "*.exe;*.dll"), ("All Files", "*.*")],
        )
        if path:
            self.path_var.set(path)
            self.run_scan()

    def load_and_scan(self, exe_path):
        self.path_var.set(exe_path)
        self.run_scan()

    def run_scan(self):
        target = self.path_var.get().strip().strip('"')
        if not target or not os.path.isfile(target):
            messagebox.showwarning("Choose a File", "Please pick a valid .exe or .dll file first.")
            return
        try:
            res = scan_binary(target, scan_sibling_dlls=self.siblings_var.get(), fix_engine=self.fix_engine)
        except Exception as e:
            messagebox.showerror("Scan Error", f"Could not scan file:\n{e}")
            return

        self.last_result = res
        report_text = format_scan_report(res)

        self.report_box.delete("1.0", "end")
        self.report_box.insert("1.0", report_text)

        self.btn_vxkex.config(state="normal" if target.lower().endswith(".exe") else "disabled")
        self.btn_patch.config(state="normal" if res["needs_pe_patch"] else "disabled")
        has_missing_fn = bool(res["still_missing"] or res["delay_still_missing"] or res["missing_dlls"])
        self.btn_stub.config(state="normal" if (res["still_missing"] or res["delay_still_missing"]) else "disabled")
        self.btn_inject.config(state="normal" if has_missing_fn else "disabled")
        self.btn_save.config(state="normal")

        for item in self.fix_list.get_children():
            self.fix_list.delete(item)
        self._fix_map.clear()
        self.fix_detail.delete("1.0", "end")
        self._clear_link_bar()

        for fix in res["recommended_fixes"]:
            iid = self.fix_list.insert("", "end", values=(fix.get("category", "Fix"), fix.get("title", "")))
            self._fix_map[iid] = fix

        if res["recommended_fixes"]:
            first = self.fix_list.get_children()[0]
            self.fix_list.selection_set(first)
            self._show_fix(res["recommended_fixes"][0])
        else:
            self.fix_detail.insert(
                "1.0",
                "Good news! Every required file was found on Windows 7 + VxKex.\n\n"
                "If this app still refuses to open:\n"
                "  1. Click 'Make App Think It's Win10 (Add to VxKex)' above.\n"
                "  2. Or copy the exact error message into the 'Look Up an Error Message' tab.",
            )

    def _clear_link_bar(self):
        for child in self.link_bar.winfo_children():
            child.destroy()

    def _on_fix_selected(self, _event=None):
        sel = self.fix_list.selection()
        if not sel:
            return
        fix = self._fix_map.get(sel[0])
        if fix:
            self._show_fix(fix)

    def _show_fix(self, fix):
        self.fix_detail.delete("1.0", "end")
        self.fix_detail.insert("1.0", FixEngine.format_entry_text(fix))
        self._clear_link_bar()
        for lnk in fix.get("links", []):
            url = lnk["url"]
            ttk.Button(
                self.link_bar,
                text=f"Open Official Link: {lnk['label']}",
                command=lambda u=url: webbrowser.open(u),
            ).pack(side="left", padx=3)

    def add_to_vxkex(self):
        if not self.last_result:
            return
        if not is_admin():
            messagebox.showerror("Admin Needed", "Right-click the patcher and choose 'Run as administrator' first.")
            return
        exe_path = self.last_result["exe_path"]
        exe_name = self.last_result["exe_name"]
        try:
            save_vxkex_profile(
                exe_name=exe_name,
                spoof=4,
                strong=True,
                no_child=False,
                no_ash=False,
                filter_path=exe_path,
            )
            messagebox.showinfo(
                "Done!",
                f"{exe_name} is now set to run in Windows 10 compatibility mode (VxKex Strong Spoof).\n\n"
                "Try opening the app now!",
            )
            if callable(self.on_vxkex_added):
                self.on_vxkex_added()
        except Exception as e:
            messagebox.showerror("VxKex Error", str(e))

    def patch_pe(self):
        if not self.last_result:
            return
        exe_path = self.last_result["exe_path"]
        if not messagebox.askyesno(
            "Confirm Unlocking Windows 10 Header Lock",
            f"This app's header currently blocks Windows 7 from even starting it.\n\n"
            f"File: {exe_path}\n\n"
            "We will safely lower its header to Windows 7 (6.1) and automatically save a backup copy (.win7bak).\n"
            "Continue?",
        ):
            return
        try:
            ok, msg = patch_pe_subsystem_to_win7(exe_path)
            messagebox.showinfo("PE Header Unlock", msg)
            if ok:
                self.run_scan()
        except Exception as e:
            messagebox.showerror("Patch Failed", str(e))

    def inject_stub_dialog(self):
        if not self.last_result:
            return
        res = self.last_result
        candidates = []
        for d in res["missing_dlls"]:
            if d not in candidates:
                candidates.append(d)
        for d, _fn in (res["still_missing"] + res["delay_still_missing"]):
            if d not in candidates:
                candidates.append(d)
        if not candidates:
            candidates = ["bcryptprimitives.dll"]

        win = tk.Toplevel(self)
        win.title("Inject Windows 7 Compatibility Stub DLL")
        win.geometry("480x235")
        apply_rabbit_theme(win)
        win.grab_set()

        ttk.Label(
            win,
            text="Only inject a stub DLL into an app's own folder when VxKex does not already cover the missing DLL/API.\n"
                 "Existing files are backed up to .win7bak automatically.",
            wraplength=450,
            padding=(12, 10),
        ).pack(anchor="w")

        ttk.Label(win, text="Target DLL name to place beside the app (.exe):", padding=(12, 2)).pack(anchor="w")
        dll_var = tk.StringVar(value=candidates[0])
        ttk.Combobox(win, textvariable=dll_var, values=candidates).pack(fill="x", padx=12, pady=4)

        arch_txt = "64-bit (stub_shim_x64.dll)" if res["is_64bit"] else "32-bit (stub_shim_x86.dll)"
        ttk.Label(win, text=f"Detected App Architecture: {arch_txt}", style="Muted.TLabel", padding=(12, 2)).pack(anchor="w")

        def do_inject():
            chosen = dll_var.get().strip()
            if not chosen or not chosen.lower().endswith(".dll"):
                messagebox.showwarning("Invalid Name", "Please pick or type a valid .dll filename.")
                return
            if not messagebox.askyesno(
                "Confirm Stub DLL Injection",
                f"Copy {arch_txt} into:\n{os.path.dirname(res['exe_path'])}\nas {chosen}?\n\n"
                "You can undo this anytime by deleting that DLL (or renaming .win7bak back).",
            ):
                return
            ok, msg = inject_stub_dll(res["exe_path"], chosen, res["is_64bit"])
            win.destroy()
            if ok:
                messagebox.showinfo("Stub DLL Injected", msg)
                self.run_scan()
            else:
                messagebox.showerror("Injection Failed", msg)

        ttk.Button(win, text="Confirm & Inject Stub DLL", style="Primary.TButton", command=do_inject).pack(pady=12)

    def show_stub_code(self):
        if not self.last_result:
            return
        missing = list(self.last_result["still_missing"]) + list(self.last_result["delay_still_missing"])
        code = generate_cpp_stubs(missing)

        win = tk.Toplevel(self)
        win.title(f"Pro C++ Micro-Shim Stubs — {self.last_result['exe_name']}")
        win.geometry("760x460")
        apply_rabbit_theme(win)
        ttk.Label(
            win,
            text='Paste this inside extern "C" { ... } in stub/stub_shim.cpp on GitHub to rebuild stub_shim_x64.dll & x86.dll:',
            padding=8,
        ).pack(anchor="w")
        txt = tk.Text(win, wrap="none")
        style_text_widget(txt, mono=True)
        txt.pack(fill="both", expand=True, padx=8, pady=4)
        txt.insert("1.0", code)

        def copy_all():
            self.clipboard_clear()
            self.clipboard_append(code)
            messagebox.showinfo("Copied", "C++ stub code copied to clipboard.")

        ttk.Button(win, text="Copy Code to Clipboard", style="Cyan.TButton", command=copy_all).pack(pady=8)

    def save_report(self):
        if not self.last_result:
            return
        default_name = self.last_result["exe_name"] + ".triage.txt"
        out = filedialog.asksaveasfilename(
            defaultextension=".txt",
            initialfile=default_name,
            filetypes=[("Text Files", "*.txt")],
        )
        if out:
            with open(out, "w", encoding="utf-8") as f:
                f.write(format_scan_report(self.last_result) + "\n")
            messagebox.showinfo("Saved", f"Saved scan report to:\n{out}")


def main():
    initial = sys.argv[1] if len(sys.argv) >= 2 else None
    root = tk.Tk()
    root.title("Rabbit's Win7 DLL & Broken App Fixer v3.0")
    root.geometry("980x700")
    apply_rabbit_theme(root)
    build_rabbit_header(
        root,
        "Rabbit's Win7 Broken App & DLL Fixer",
        "Deep PE Scanner  •  32/64-bit Mismatch Catcher  •  Guided Plain-English Fixes",
    )
    panel = DllTriagePanel(root, initial_file=initial)
    panel.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()
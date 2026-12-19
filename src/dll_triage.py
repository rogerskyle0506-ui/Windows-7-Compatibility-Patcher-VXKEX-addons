import os
import sys
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from fix_engine import FixEngine
from pe_scanner import scan_binary, format_scan_report, patch_pe_subsystem_to_win7
from vxkex_registry import save_vxkex_profile
from win7_health import is_admin

# Add stub folder to path if running from source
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
    """Reusable DLL Triage + Step-by-Step Fixer panel (used standalone and inside Hub)."""

    def __init__(self, parent, fix_engine=None, initial_file=None, on_vxkex_added=None):
        super().__init__(parent, padding=8)
        self.fix_engine = fix_engine or FixEngine()
        self.on_vxkex_added = on_vxkex_added
        self.last_result = None

        # Top controls
        top = ttk.Frame(self)
        top.pack(fill="x", pady=(0, 6))
        ttk.Label(top, text="Target EXE / DLL:").pack(side="left")
        self.path_var = tk.StringVar(value=initial_file or "")
        ttk.Entry(top, textvariable=self.path_var).pack(side="left", fill="x", expand=True, padx=6)
        ttk.Button(top, text="Browse...", command=self.browse_file).pack(side="left", padx=2)
        ttk.Button(top, text="Scan Now", command=self.run_scan).pack(side="left", padx=2)

        opts = ttk.Frame(self)
        opts.pack(fill="x", pady=(0, 6))
        self.siblings_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(
            opts,
            text="Also scan local DLLs in the same app folder (catches hidden crashes)",
            variable=self.siblings_var,
        ).pack(side="left")

        # Action bar
        actions = ttk.Frame(self)
        actions.pack(fill="x", pady=(0, 6))
        self.btn_vxkex = ttk.Button(actions, text="+ Add App to VxKex (Win10)", command=self.add_to_vxkex, state="disabled")
        self.btn_vxkex.pack(side="left", padx=3)
        self.btn_patch = ttk.Button(actions, text="Patch PE Header to Win7 (6.1)", command=self.patch_pe, state="disabled")
        self.btn_patch.pack(side="left", padx=3)
        self.btn_stub = ttk.Button(actions, text="Generate C++ Stub Code", command=self.show_stub_code, state="disabled")
        self.btn_stub.pack(side="left", padx=3)
        self.btn_save = ttk.Button(actions, text="Save Report (.txt)", command=self.save_report, state="disabled")
        self.btn_save.pack(side="right", padx=3)

        # Split pane: Scan Results (top) + Step-by-Step Fixes & Links (bottom)
        paned = ttk.PanedWindow(self, orient="vertical")
        paned.pack(fill="both", expand=True)

        res_frame = ttk.LabelFrame(paned, text="Scan Results (Missing DLLs, Architecture Mismatches, & Win10 APIs)", padding=4)
        self.report_box = tk.Text(res_frame, wrap="word", font=("Consolas", 9), height=14)
        vsb1 = ttk.Scrollbar(res_frame, orient="vertical", command=self.report_box.yview)
        self.report_box.configure(yscrollcommand=vsb1.set)
        self.report_box.pack(side="left", fill="both", expand=True)
        vsb1.pack(side="right", fill="y")
        paned.add(res_frame, weight=3)

        fix_frame = ttk.LabelFrame(paned, text="Step-by-Step Fixes & Official Downloads", padding=4)
        self.fix_list = ttk.Treeview(fix_frame, columns=("cat", "title"), show="headings", height=5)
        self.fix_list.heading("cat", text="Category")
        self.fix_list.heading("title", text="Recommended Fix (Click to view steps)")
        self.fix_list.column("cat", width=165)
        self.fix_list.column("title", width=520)
        self.fix_list.pack(fill="x", pady=(0, 4))
        self.fix_list.bind("<<TreeviewSelect>>", self._on_fix_selected)

        self.fix_detail = tk.Text(fix_frame, wrap="word", font=("Segoe UI", 9), height=8)
        self.fix_detail.pack(fill="both", expand=True)

        self.link_bar = ttk.Frame(fix_frame)
        self.link_bar.pack(fill="x", pady=(4, 0))
        paned.add(fix_frame, weight=2)

        self._fix_map = {}

        if initial_file and os.path.isfile(initial_file):
            self.after(150, self.run_scan)

    def browse_file(self):
        path = filedialog.askopenfilename(
            title="Select EXE or DLL to scan",
            filetypes=[("Windows Binaries", "*.exe;*.dll"), ("All Files", "*.*")],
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
            messagebox.showwarning("No File", "Pick a valid .exe or .dll file first.")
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
        has_missing_fn = bool(res["still_missing"] or res["delay_still_missing"])
        self.btn_stub.config(state="normal" if has_missing_fn else "disabled")
        self.btn_save.config(state="normal")

        # Populate fix recommendations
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
                "No missing static/delay DLLs matched known blockers!\n"
                "If this app still fails to open, copy the error popup text into the 'Error Fixer' tab.",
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
                text=f"Open: {lnk['label']}",
                command=lambda u=url: webbrowser.open(u),
            ).pack(side="left", padx=3)

    def add_to_vxkex(self):
        if not self.last_result:
            return
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to add VxKex profiles.")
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
            messagebox.showinfo("Added to VxKex", f"Enabled VxKex (Windows 10 + Strong Spoof) for:\n{exe_path}")
            if callable(self.on_vxkex_added):
                self.on_vxkex_added()
        except Exception as e:
            messagebox.showerror("VxKex Error", str(e))

    def patch_pe(self):
        if not self.last_result:
            return
        exe_path = self.last_result["exe_path"]
        if not messagebox.askyesno(
            "Patch PE Header?",
            f"Lower PE OS/Subsystem Version to Windows 7 (6.1) for:\n{exe_path}\n\n"
            "A backup (.win7bak) will be created automatically first.",
        ):
            return
        try:
            ok, msg = patch_pe_subsystem_to_win7(exe_path)
            messagebox.showinfo("PE Header Patch", msg)
            if ok:
                self.run_scan()
        except Exception as e:
            messagebox.showerror("Patch Failed", str(e))

    def show_stub_code(self):
        if not self.last_result:
            return
        missing = list(self.last_result["still_missing"]) + list(self.last_result["delay_still_missing"])
        code = generate_cpp_stubs(missing)

        win = tk.Toplevel(self)
        win.title(f"Generated C++ Micro-Shim Stubs — {self.last_result['exe_name']}")
        win.geometry("760x460")
        ttk.Label(
            win,
            text="Copy this code into stub/stub_shim.cpp in your GitHub repo and push to build stub_shim_x64.dll / x86.dll:",
            padding=6,
        ).pack(anchor="w")
        txt = tk.Text(win, font=("Consolas", 9), wrap="none")
        txt.pack(fill="both", expand=True, padx=6, pady=4)
        txt.insert("1.0", code)

        def copy_all():
            self.clipboard_clear()
            self.clipboard_append(code)
            messagebox.showinfo("Copied", "C++ stub code copied to clipboard.")

        ttk.Button(win, text="Copy Code to Clipboard", command=copy_all).pack(pady=6)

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
    root.title("Win7 DLL Triage & Guided Fixer v2.0")
    root.geometry("920x660")
    panel = DllTriagePanel(root, initial_file=initial)
    panel.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()

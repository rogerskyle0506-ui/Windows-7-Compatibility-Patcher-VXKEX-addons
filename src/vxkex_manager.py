import os
import subprocess
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from win7_health import is_admin, get_vxkex_dir
from vxkex_registry import (
    WINVER_MAP,
    WINVER_REV,
    list_vxkex_profiles,
    save_vxkex_profile,
    delete_vxkex_profile,
    export_profiles_json,
    import_profiles_json,
    sync_folder_updates,
    list_third_party_services,
    launch_stubborn_installer,
)
from rabbit_theme import apply_rabbit_theme, build_rabbit_header, HoverTip

INTERNAL_VXKEX_KEYS = {"{vxkexpropagationvirtualkey}"}


class VxKexManagerPanel(ttk.Frame):
    """Plain-English + Pro VxKex Profile Manager, Installer Unlocker & Background Service Helper."""

    def __init__(self, parent, on_scan_exe=None):
        super().__init__(parent, padding=8)
        self.on_scan_exe = on_scan_exe
        self.kex_dir = get_vxkex_dir()
        self.entries = {}
        self.show_internal_var = tk.BooleanVar(value=False)

        # Plain-English helper + status bar
        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", pady=(0, 6))
        admin_txt = "Admin Rights: READY" if is_admin() else "Admin Rights: NO (Right-click -> Run as Admin to save)"
        kex_txt = f"VxKex Engine: {self.kex_dir}" if self.kex_dir else "VxKex Engine: Not installed yet (Install in Tab 1 or Tab 6)"
        ttk.Label(status_frame, text=f"{admin_txt}   |   {kex_txt}").pack(side="left")

        ttk.Label(
            self,
            text="Control which modern apps pretend to run on Windows 10 or 11. Click 'Run Stubborn Installer' to bypass 'Requires Windows 10' setups.",
            style="Muted.TLabel",
        ).pack(anchor="w", pady=(0, 6))

        # Sub-tabs
        sub_nb = ttk.Notebook(self)
        sub_nb.pack(fill="both", expand=True)

        prof_tab = ttk.Frame(sub_nb, padding=6)
        svc_tab = ttk.Frame(sub_nb, padding=6)
        sub_nb.add(prof_tab, text="Apps Running in Win10/11 Mode (VxKex)")
        sub_nb.add(svc_tab, text="Background Services Helper")

        # --- Profiles Toolbar ---
        bar1 = ttk.Frame(prof_tab)
        bar1.pack(fill="x", pady=(0, 4))

        b_add = ttk.Button(bar1, text="+ Add App (.exe)", style="Cyan.TButton", command=self.add_exe)
        b_add.pack(side="left", padx=3)
        HoverTip(b_add, "Pick any program .exe so Windows 7 runs it with VxKex Windows 10/11 compatibility.")

        b_inst = ttk.Button(bar1, text="Run Stubborn Installer (Win10 Mode)", style="Primary.TButton", command=self.run_installer_wizard)
        b_inst.pack(side="left", padx=3)
        HoverTip(b_inst, "Automatically sets Windows 10 Strong Spoof on a setup .exe and launches it right away.")

        b_edit = ttk.Button(bar1, text="Edit Settings", command=self.edit_selected)
        b_edit.pack(side="left", padx=3)

        b_sync = ttk.Button(bar1, text="Fix Self-Updating App Folder", command=self.sync_update_folder)
        b_sync.pack(side="left", padx=3)
        HoverTip(b_sync, "For apps that update into new version folders (like Electron/Discord/Signal), reapplies VxKex to every copy.")

        ttk.Button(bar1, text="Refresh", command=self.refresh).pack(side="left", padx=3)
        ttk.Button(bar1, text="Remove Selected", command=self.delete_selected).pack(side="right", padx=3)

        bar2 = ttk.Frame(prof_tab)
        bar2.pack(fill="x", pady=(0, 6))
        ttk.Button(bar2, text="Backup Profiles (.json)", command=self.export_json).pack(side="left", padx=3)
        ttk.Button(bar2, text="Restore Profiles (.json)", command=self.import_json).pack(side="left", padx=3)
        if self.kex_dir and os.path.isfile(os.path.join(self.kex_dir, "KexCfg.exe")):
            ttk.Button(bar2, text="Pro: Open Native VxKex Config", command=self.launch_kexcfg).pack(side="left", padx=3)

        ttk.Checkbutton(
            bar2,
            text="Pro: Show internal VxKex system keys",
            variable=self.show_internal_var,
            command=self.refresh,
        ).pack(side="right", padx=4)

        cols = ("exe", "filter_path", "spoof", "strong", "no_child", "no_ash")
        self.tree = ttk.Treeview(prof_tab, columns=cols, show="headings")
        self.tree.heading("exe", text="Program Name")
        self.tree.heading("filter_path", text="Exact File Path")
        self.tree.heading("spoof", text="Pretend OS")
        self.tree.heading("strong", text="Deep Spoof")
        self.tree.heading("no_child", text="Skip Child Apps")
        self.tree.heading("no_ash", text="Skip App Hacks")

        self.tree.column("exe", width=175)
        self.tree.column("filter_path", width=290)
        self.tree.column("spoof", width=105)
        self.tree.column("strong", width=85, anchor="center")
        self.tree.column("no_child", width=95, anchor="center")
        self.tree.column("no_ash", width=95, anchor="center")

        vsb = ttk.Scrollbar(prof_tab, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda e: self.edit_selected())

        # --- Background Services Tab ---
        sbar = ttk.Frame(svc_tab)
        sbar.pack(fill="x", pady=(0, 6))
        ttk.Label(
            sbar,
            text="Third-party Windows background services — scan for missing DLLs or turn on Windows 10 mode if a service fails to start:",
        ).pack(side="left")
        ttk.Button(sbar, text="Refresh Services", command=self.refresh_services).pack(side="right", padx=3)

        sact = ttk.Frame(svc_tab)
        sact.pack(fill="x", pady=(0, 6))
        ttk.Button(sact, text="Turn On Win10 Mode (VxKex) for Service", style="Cyan.TButton", command=self.vxkex_service).pack(side="left", padx=3)
        ttk.Button(sact, text="Deep Scan Service in Broken App Fixer", command=self.scan_service).pack(side="left", padx=3)

        scols = ("service", "display", "exe_path")
        self.svc_tree = ttk.Treeview(svc_tab, columns=scols, show="headings")
        self.svc_tree.heading("service", text="Service ID")
        self.svc_tree.heading("display", text="Friendly Name")
        self.svc_tree.heading("exe_path", text="Program Path")
        self.svc_tree.column("service", width=165)
        self.svc_tree.column("display", width=240)
        self.svc_tree.column("exe_path", width=440)
        svsb = ttk.Scrollbar(svc_tab, orient="vertical", command=self.svc_tree.yview)
        self.svc_tree.configure(yscrollcommand=svsb.set)
        self.svc_tree.pack(side="left", fill="both", expand=True)
        svsb.pack(side="right", fill="y")
        self.svc_map = {}

        self.refresh()
        self.refresh_services()

    def refresh(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self.entries.clear()
        show_internal = self.show_internal_var.get()
        try:
            for data in list_vxkex_profiles():
                if not show_internal and data["exe"].lower() in INTERNAL_VXKEX_KEYS:
                    continue
                spoof_label = WINVER_REV.get(data["spoof"], f"Custom ({data['spoof']})")
                iid = self.tree.insert(
                    "",
                    "end",
                    values=(
                        data["exe"],
                        data["filter_path"],
                        spoof_label,
                        "Yes" if data["strong"] else "No",
                        "Yes" if data["no_child"] else "No",
                        "Yes" if data["no_ash"] else "No",
                    ),
                )
                self.entries[iid] = data
        except PermissionError:
            messagebox.showerror("Admin Required", "Right-click and Run as Administrator to read/write VxKex profiles.")
        except Exception:
            pass

    def refresh_services(self):
        for item in self.svc_tree.get_children():
            self.svc_tree.delete(item)
        self.svc_map.clear()
        for svc in list_third_party_services():
            iid = self.svc_tree.insert("", "end", values=(svc["service"], svc["display"], svc["exe_path"]))
            self.svc_map[iid] = svc

    def add_exe(self):
        path = filedialog.askopenfilename(title="Pick an App (.exe)", filetypes=[("Windows Programs", "*.exe")])
        if not path:
            return
        self._open_editor({
            "exe": os.path.basename(path),
            "subkey": None,
            "filter_path": os.path.normpath(path),
            "spoof": 4,
            "strong": True,
            "no_child": False,
            "no_ash": False,
            "use_filter": True,
        })

    def edit_selected(self):
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("Select an App", "Click an app in the list first.")
            return
        data = dict(self.entries[sel[0]])
        data["use_filter"] = data["subkey"] is not None
        self._open_editor(data)

    def _open_editor(self, data):
        win = tk.Toplevel(self)
        win.title(f"VxKex Compatibility Settings — {data['exe']}")
        win.geometry("470x340")
        apply_rabbit_theme(win)
        win.grab_set()

        ttk.Label(win, text=f"Program: {data['exe']}", style="Section.TLabel").pack(anchor="w", padx=12, pady=(10, 4))
        ttk.Label(win, text="Which Windows version should this app think you are running?").pack(anchor="w", padx=12)
        spoof_var = tk.StringVar(value=WINVER_REV.get(data["spoof"], "Windows 10"))
        ttk.Combobox(win, textvariable=spoof_var, values=list(WINVER_MAP.keys()), state="readonly").pack(
            fill="x", padx=12, pady=4
        )

        strong_var = tk.BooleanVar(value=data["strong"])
        child_var = tk.BooleanVar(value=data["no_child"])
        ash_var = tk.BooleanVar(value=data["no_ash"])
        filter_var = tk.BooleanVar(value=data.get("use_filter", False))

        ttk.Checkbutton(win, text="Deep Version Spoof (Recommended — Strong Version Spoof)", variable=strong_var).pack(
            anchor="w", padx=12, pady=2
        )
        ttk.Checkbutton(win, text="Don't pass VxKex to helper sub-processes (DisableForChild)", variable=child_var).pack(
            anchor="w", padx=12, pady=2
        )
        ttk.Checkbutton(win, text="Turn off built-in app workarounds (DisableAppSpecific)", variable=ash_var).pack(
            anchor="w", padx=12, pady=2
        )

        path_text = "" if data["filter_path"] == "(Any path)" else data["filter_path"]
        path_var = tk.StringVar(value=path_text)
        ttk.Checkbutton(win, text="Apply ONLY to this exact file location (IFEO UseFilter)", variable=filter_var).pack(
            anchor="w", padx=12, pady=(8, 2)
        )
        ttk.Entry(win, textvariable=path_var).pack(fill="x", padx=12, pady=2)

        def save():
            if not is_admin():
                messagebox.showerror("Admin Required", "Run as Administrator to save VxKex settings.")
                return
            try:
                fp = path_var.get().strip() if filter_var.get() else None
                save_vxkex_profile(
                    exe_name=data["exe"],
                    spoof=WINVER_MAP[spoof_var.get()],
                    strong=strong_var.get(),
                    no_child=child_var.get(),
                    no_ash=ash_var.get(),
                    filter_path=fp,
                    subkey=data["subkey"] if filter_var.get() else None,
                )
                win.destroy()
                self.refresh()
            except Exception as e:
                messagebox.showerror("Save Failed", str(e))

        ttk.Button(win, text="Save Compatibility Settings", style="Primary.TButton", command=save).pack(pady=12)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to remove profiles.")
            return
        data = self.entries[sel[0]]
        if data["exe"].lower() in INTERNAL_VXKEX_KEYS:
            if not messagebox.askyesno(
                "Warning — Internal VxKex Key",
                "That entry is an internal VxKex system key. Deleting it can affect child-process propagation.\nAre you sure?",
            ):
                return
        label = f"{data['exe']} ({data['filter_path']})" if data["subkey"] else data["exe"]
        if not messagebox.askyesno("Confirm Remove", f"Remove VxKex settings for {label}?"):
            return
        try:
            delete_vxkex_profile(data["exe"], data["subkey"])
            self.refresh()
        except Exception as e:
            messagebox.showerror("Delete Error", str(e))

    def run_installer_wizard(self):
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to spoof & launch installers.")
            return
        path = filedialog.askopenfilename(
            title="Pick a Stubborn Setup / Installer (.exe)",
            filetypes=[("Setup Programs", "*.exe")],
        )
        if not path:
            return
        try:
            exe_name = launch_stubborn_installer(path, spoof=4, strong=True)
            self.refresh()
            messagebox.showinfo(
                "Installer Started in Win10 Mode",
                f"Enabled Windows 10 Deep Spoof on {exe_name} and launched it!\n\n"
                "Tip: If it still says 'not a valid Win32 application', scan it in Tab 2 "
                "and click 'Unlock Requires Win10 Lock (PE Header 6.1)' first.",
            )
        except Exception as e:
            messagebox.showerror("Launch Error", str(e))

    def sync_update_folder(self):
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to sync VxKex profiles.")
            return
        folder = filedialog.askdirectory(title="Select App Base Folder (e.g. AppData\Local\MyApp)")
        if not folder:
            return
        exe_file = filedialog.askopenfilename(
            title="Pick the app's main .exe inside that folder",
            initialdir=folder,
            filetypes=[("Windows Programs", "*.exe")],
        )
        if not exe_file:
            return
        exe_name = os.path.basename(exe_file)
        try:
            applied = sync_folder_updates(folder, exe_name, spoof=4, strong=True)
            self.refresh()
            messagebox.showinfo(
                "Folder Synced",
                f"Applied Windows 10 Spoof to {len(applied)} version(s) of {exe_name}:\n\n"
                + "\n".join(applied[:10]),
            )
        except Exception as e:
            messagebox.showerror("Sync Error", str(e))

    def export_json(self):
        out = filedialog.asksaveasfilename(
            defaultextension=".json",
            initialfile="vxkex_profiles_backup.json",
            filetypes=[("JSON Backup", "*.json")],
        )
        if out:
            n = export_profiles_json(out)
            messagebox.showinfo("Backup Saved", f"Saved {n} VxKex profiles to:\n{out}")

    def import_json(self):
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to restore profiles.")
            return
        src = filedialog.askopenfilename(filetypes=[("JSON Backup", "*.json")])
        if src:
            try:
                n = import_profiles_json(src)
                self.refresh()
                messagebox.showinfo("Backup Restored", f"Restored {n} VxKex profiles successfully.")
            except Exception as e:
                messagebox.showerror("Restore Error", str(e))

    def vxkex_service(self):
        sel = self.svc_tree.selection()
        if not sel:
            messagebox.showinfo("Select Service", "Click a background service first.")
            return
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to enable VxKex on a service.")
            return
        svc = self.svc_map[sel[0]]
        try:
            save_vxkex_profile(
                exe_name=svc["exe_name"],
                spoof=4,
                strong=True,
                no_child=False,
                no_ash=False,
                filter_path=svc["exe_path"],
            )
            self.refresh()
            messagebox.showinfo(
                "Service Updated",
                f"Enabled Windows 10 Mode (VxKex) on background service:\n{svc['exe_path']}\n\n"
                "Restart that service (or reboot Windows 7) for it to take effect.",
            )
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def scan_service(self):
        sel = self.svc_tree.selection()
        if not sel:
            messagebox.showinfo("Select Service", "Click a background service first.")
            return
        svc = self.svc_map[sel[0]]
        if callable(self.on_scan_exe):
            self.on_scan_exe(svc["exe_path"])
        else:
            messagebox.showinfo("Service Program", f"Scan this file in DllTriage.exe:\n{svc['exe_path']}")

    def launch_kexcfg(self):
        exe = os.path.join(self.kex_dir, "KexCfg.exe")
        if os.path.isfile(exe):
            subprocess.Popen([exe])


def main():
    root = tk.Tk()
    root.title("Rabbit's VxKex & Services Manager v3.0")
    root.geometry("980x620")
    apply_rabbit_theme(root)
    build_rabbit_header(
        root,
        "Rabbit's VxKex & Services Manager",
        "Run Windows 10/11 Apps & Installers on Windows 7  •  Clean Plain-English Controls",
    )
    panel = VxKexManagerPanel(root)
    panel.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()
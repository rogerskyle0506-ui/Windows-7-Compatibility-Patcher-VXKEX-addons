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


class VxKexManagerPanel(ttk.Frame):
    """Reusable VxKex Profile Manager + Installer Spoofer + Background Service Inspector."""

    def __init__(self, parent, on_scan_exe=None):
        super().__init__(parent, padding=8)
        self.on_scan_exe = on_scan_exe
        self.kex_dir = get_vxkex_dir()
        self.entries = {}

        # Status bar
        status_frame = ttk.Frame(self)
        status_frame.pack(fill="x", pady=(0, 6))
        admin_txt = "Admin: YES" if is_admin() else "Admin: NO (Read-Only — Run as Administrator to edit)"
        kex_txt = f"VxKex: {self.kex_dir}" if self.kex_dir else "VxKex: Not found in registry"
        ttk.Label(status_frame, text=f"{admin_txt}   |   {kex_txt}").pack(side="left")

        # Sub-tabs: Profiles | Background Services
        sub_nb = ttk.Notebook(self)
        sub_nb.pack(fill="both", expand=True)

        prof_tab = ttk.Frame(sub_nb, padding=6)
        svc_tab = ttk.Frame(sub_nb, padding=6)
        sub_nb.add(prof_tab, text="VxKex App Profiles")
        sub_nb.add(svc_tab, text="Background Services Helper")

        # --- Profiles Toolbar ---
        bar1 = ttk.Frame(prof_tab)
        bar1.pack(fill="x", pady=(0, 4))
        ttk.Button(bar1, text="+ Add .exe", command=self.add_exe).pack(side="left", padx=3)
        ttk.Button(bar1, text="Edit", command=self.edit_selected).pack(side="left", padx=3)
        ttk.Button(bar1, text="Launch Stubborn Installer", command=self.run_installer_wizard).pack(side="left", padx=3)
        ttk.Button(bar1, text="Sync App Update Folder", command=self.sync_update_folder).pack(side="left", padx=3)
        ttk.Button(bar1, text="Refresh", command=self.refresh).pack(side="left", padx=3)
        ttk.Button(bar1, text="Delete", command=self.delete_selected).pack(side="right", padx=3)

        bar2 = ttk.Frame(prof_tab)
        bar2.pack(fill="x", pady=(0, 6))
        ttk.Button(bar2, text="Export Profiles (JSON)", command=self.export_json).pack(side="left", padx=3)
        ttk.Button(bar2, text="Import Profiles (JSON)", command=self.import_json).pack(side="left", padx=3)
        if self.kex_dir and os.path.isfile(os.path.join(self.kex_dir, "KexCfg.exe")):
            ttk.Button(bar2, text="Open Native KexCfg", command=self.launch_kexcfg).pack(side="left", padx=3)

        cols = ("exe", "filter_path", "spoof", "strong", "no_child", "no_ash")
        self.tree = ttk.Treeview(prof_tab, columns=cols, show="headings")
        self.tree.heading("exe", text="Executable")
        self.tree.heading("filter_path", text="Full Path Filter")
        self.tree.heading("spoof", text="WinVer Spoof")
        self.tree.heading("strong", text="Strong Spoof")
        self.tree.heading("no_child", text="Disable Child")
        self.tree.heading("no_ash", text="Disable Hacks")

        self.tree.column("exe", width=170)
        self.tree.column("filter_path", width=280)
        self.tree.column("spoof", width=105)
        self.tree.column("strong", width=85, anchor="center")
        self.tree.column("no_child", width=90, anchor="center")
        self.tree.column("no_ash", width=90, anchor="center")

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
            text="Third-party Windows background services (inspect DLLs or enable VxKex if a service crashes on Win7):",
        ).pack(side="left")
        ttk.Button(sbar, text="Refresh Services", command=self.refresh_services).pack(side="right", padx=3)

        sact = ttk.Frame(svc_tab)
        sact.pack(fill="x", pady=(0, 6))
        ttk.Button(sact, text="Enable VxKex on Selected Service", command=self.vxkex_service).pack(side="left", padx=3)
        ttk.Button(sact, text="Scan Service EXE in DLL Triage", command=self.scan_service).pack(side="left", padx=3)

        scols = ("service", "display", "exe_path")
        self.svc_tree = ttk.Treeview(svc_tab, columns=scols, show="headings")
        self.svc_tree.heading("service", text="Service Name")
        self.svc_tree.heading("display", text="Display Name")
        self.svc_tree.heading("exe_path", text="Executable Path")
        self.svc_tree.column("service", width=160)
        self.svc_tree.column("display", width=230)
        self.svc_tree.column("exe_path", width=420)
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
        try:
            for data in list_vxkex_profiles():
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
            messagebox.showerror("Admin Required", "Run as Administrator to read/write IFEO registry keys.")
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
        path = filedialog.askopenfilename(title="Select Windows Executable", filetypes=[("Executables", "*.exe")])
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
            messagebox.showinfo("Select an App", "Click a profile in the list first.")
            return
        data = dict(self.entries[sel[0]])
        data["use_filter"] = data["subkey"] is not None
        self._open_editor(data)

    def _open_editor(self, data):
        win = tk.Toplevel(self)
        win.title(f"Configure VxKex — {data['exe']}")
        win.geometry("440x305")
        win.grab_set()

        ttk.Label(win, text=f"Executable: {data['exe']}", font=("Segoe UI", 10, "bold")).pack(
            anchor="w", padx=12, pady=(10, 4)
        )
        ttk.Label(win, text="Windows Version Spoof:").pack(anchor="w", padx=12)
        spoof_var = tk.StringVar(value=WINVER_REV.get(data["spoof"], "Windows 10"))
        ttk.Combobox(win, textvariable=spoof_var, values=list(WINVER_MAP.keys()), state="readonly").pack(
            fill="x", padx=12, pady=4
        )

        strong_var = tk.BooleanVar(value=data["strong"])
        child_var = tk.BooleanVar(value=data["no_child"])
        ash_var = tk.BooleanVar(value=data["no_ash"])
        filter_var = tk.BooleanVar(value=data.get("use_filter", False))

        ttk.Checkbutton(win, text="Strong Version Spoof (Registry + SharedUserData)", variable=strong_var).pack(
            anchor="w", padx=12, pady=2
        )
        ttk.Checkbutton(win, text="Disable VxKex for child processes", variable=child_var).pack(
            anchor="w", padx=12, pady=2
        )
        ttk.Checkbutton(win, text="Disable app-specific compatibility hacks", variable=ash_var).pack(
            anchor="w", padx=12, pady=2
        )

        path_text = "" if data["filter_path"] == "(Any path)" else data["filter_path"]
        path_var = tk.StringVar(value=path_text)
        ttk.Checkbutton(win, text="Limit to exact file path (IFEO UseFilter)", variable=filter_var).pack(
            anchor="w", padx=12, pady=(6, 2)
        )
        ttk.Entry(win, textvariable=path_var).pack(fill="x", padx=12, pady=2)

        def save():
            if not is_admin():
                messagebox.showerror("Admin Required", "Run as Administrator to save registry changes.")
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

        ttk.Button(win, text="Save Profile", command=save).pack(pady=10)

    def delete_selected(self):
        sel = self.tree.selection()
        if not sel:
            return
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to delete profiles.")
            return
        data = self.entries[sel[0]]
        label = f"{data['exe']} ({data['filter_path']})" if data["subkey"] else data["exe"]
        if not messagebox.askyesno("Confirm Delete", f"Remove VxKex settings for {label}?"):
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
            title="Select Stubborn Installer (.exe)",
            filetypes=[("Setup Executables", "*.exe")],
        )
        if not path:
            return
        try:
            exe_name = launch_stubborn_installer(path, spoof=4, strong=True)
            self.refresh()
            messagebox.showinfo(
                "Installer Launched",
                f"Enabled Windows 10 Strong Spoof on {exe_name} and started it.\n\n"
                "Tip: If it still says 'not a valid Win32 application', scan it in DLL Triage "
                "and click 'Patch PE Header to Win7 (6.1)' first.",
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
            filetypes=[("Executables", "*.exe")],
        )
        if not exe_file:
            return
        exe_name = os.path.basename(exe_file)
        try:
            applied = sync_folder_updates(folder, exe_name, spoof=4, strong=True)
            self.refresh()
            messagebox.showinfo(
                "Folder Synced",
                f"Applied VxKex Windows 10 Spoof to {len(applied)} version(s) of {exe_name}:\n\n"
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
            messagebox.showinfo("Exported", f"Exported {n} VxKex profiles to:\n{out}")

    def import_json(self):
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to import profiles.")
            return
        src = filedialog.askopenfilename(filetypes=[("JSON Backup", "*.json")])
        if src:
            try:
                n = import_profiles_json(src)
                self.refresh()
                messagebox.showinfo("Imported", f"Imported {n} VxKex profiles successfully.")
            except Exception as e:
                messagebox.showerror("Import Error", str(e))

    def vxkex_service(self):
        sel = self.svc_tree.selection()
        if not sel:
            messagebox.showinfo("Select Service", "Select a background service first.")
            return
        if not is_admin():
            messagebox.showerror("Admin Required", "Run as Administrator to apply VxKex to a service.")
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
                f"Enabled VxKex (Win10 Strong Spoof) on service executable:\n{svc['exe_path']}\n\n"
                "Restart that service in services.msc (or reboot) for it to take effect.",
            )
        except Exception as e:
            messagebox.showerror("Error", str(e))

    def scan_service(self):
        sel = self.svc_tree.selection()
        if not sel:
            messagebox.showinfo("Select Service", "Select a background service first.")
            return
        svc = self.svc_map[sel[0]]
        if callable(self.on_scan_exe):
            self.on_scan_exe(svc["exe_path"])
        else:
            messagebox.showinfo("Service Binary", f"Scan this file in DllTriage.exe:\n{svc['exe_path']}")

    def launch_kexcfg(self):
        exe = os.path.join(self.kex_dir, "KexCfg.exe")
        if os.path.isfile(exe):
            subprocess.Popen([exe])


def main():
    root = tk.Tk()
    root.title("VxKex Profile & Service Manager v2.0")
    root.geometry("920x560")
    panel = VxKexManagerPanel(root)
    panel.pack(fill="both", expand=True)
    root.mainloop()


if __name__ == "__main__":
    main()

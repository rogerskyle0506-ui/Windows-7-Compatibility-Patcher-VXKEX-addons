"""
Rabbit's Video Game Patches Center v6.0 (Python 3.7 compatible).
Covers every major PC gaming platform on Windows 7 with known working 2025/2026 patches:
  1. Epic Games & Fortnite  (kxnt.dll checker, VxKex NEXT, WebView2 v109, Auto-Patch + -opengl shortcut, Heroic, Cloud Fortnite)
  2. Steam                  (VxKex NEXT Safe Child-Off & Full modes, -cef-disable-gpu shortcut, steam.cfg Freeze/Unfreeze, SteamCMD)
  3. Xbox & Controllers     (Xbox Cloud Gaming + Better xCloud, Automated Xbox One + Series X|S USB Driver Patcher, joy.cpl, ViGEmBus)
  4. Rockstar, Battle.net, EA & Ubisoft (Known Win7 VxKex profiles: Rockstar DisableForChild=True, Battle.net --disable-gpu, EA + Service, Ubisoft)
  5. GOG, Minecraft & Hubs  (GOG Galaxy patch, Heroic Games Launcher, Playnite, Prism Launcher for Minecraft, DirectX & VC++ AIO)
"""
import os
import subprocess
from src.ui import theme as rt
CREATE_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from src.core.health_scanner import is_admin, is_os_64bit, get_vxkex_dir, get_vxkex_version
from src.core.vxkex_registry import save_vxkex_profile
from src.engines.pe_scanner import get_exports
from src.ui.theme import PALETTE, style_text_widget, HoverTip


# ------------------------------------------------------------------
# Detection & Shortcut Helpers
# ------------------------------------------------------------------
def check_kxnt_ntflush_support():
    """Inspect installed VxKex kxnt.dll (x64 & x86) for NtFlushBuffersFileEx export."""
    kex_dir = get_vxkex_dir()
    kex_ver = get_vxkex_version()
    if not kex_dir:
        return {
            "installed": False,
            "kex_dir": None,
            "kex_ver": None,
            "x64_has_ntflush": False,
            "x86_has_ntflush": False,
            "summary": "VxKex is NOT installed yet. Click '1. Upgrade to VxKex NEXT' first!",
        }

    x64_dll = os.path.join(kex_dir, "Kex64", "kxnt.dll")
    x86_dll = os.path.join(kex_dir, "Kex86", "kxnt.dll")
    x64_ok = "NtFlushBuffersFileEx" in get_exports(x64_dll) if os.path.isfile(x64_dll) else False
    x86_ok = "NtFlushBuffersFileEx" in get_exports(x86_dll) if os.path.isfile(x86_dll) else False

    ver_txt = f"v{kex_ver}" if kex_ver else "installed"
    if x64_ok or x86_ok:
        summary = f"VxKex ({ver_txt}) kxnt.dll exports NtFlushBuffersFileEx [READY]"
    else:
        summary = (
            f"Your VxKex ({ver_txt}) kxnt.dll is MISSING NtFlushBuffersFileEx — "
            "that causes the EpicGamesLauncher.exe popup! Upgrade to VxKex NEXT below."
        )
    return {
        "installed": True,
        "kex_dir": kex_dir,
        "kex_ver": kex_ver,
        "x64_has_ntflush": x64_ok,
        "x86_has_ntflush": x86_ok,
        "summary": summary,
    }


def _scan_dirs_for_exes(subpaths, target_names):
    found = []
    seen = set()
    target_low = {t.lower() for t in target_names}
    for drive in ("C:", "D:", "E:", "F:"):
        for sub in subpaths:
            base = os.path.join(drive + os.sep, sub)
            if not os.path.isdir(base):
                continue
            for root_d, _, fns in os.walk(base):
                for fn in fns:
                    if fn.lower() in target_low:
                        full = os.path.normpath(os.path.join(root_d, fn))
                        if full.lower() not in seen:
                            seen.add(full.lower())
                            found.append(full)
    return found


def find_epic_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files (x86)\Epic Games\Launcher",
            r"Program Files\Epic Games\Launcher",
            r"Epic Games\Launcher",
        ],
        {"epicgameslauncher.exe", "epicwebhelper.exe", "crashreportclient.exe"},
    )


def find_steam_dir_and_binaries():
    steam_dir = None
    found = []
    seen = set()
    for drive in ("C:", "D:", "E:", "F:"):
        for sub in (r"Program Files (x86)\Steam", r"Program Files\Steam", r"Steam"):
            sdir = os.path.join(drive + os.sep, sub)
            if not os.path.isfile(os.path.join(sdir, "steam.exe")):
                continue
            if steam_dir is None:
                steam_dir = sdir
            for rel in (
                "steam.exe",
                os.path.join("bin", "cef", "cef.win7x64", "steamwebhelper.exe"),
                os.path.join("bin", "cef", "cef.win7", "steamwebhelper.exe"),
                os.path.join("bin", "cef", "cef.win64", "steamwebhelper.exe"),
            ):
                full = os.path.normpath(os.path.join(sdir, rel))
                if os.path.isfile(full) and full.lower() not in seen:
                    seen.add(full.lower())
                    found.append(full)
    return steam_dir, found


def find_rockstar_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files\Rockstar Games\Launcher",
            r"Program Files (x86)\Rockstar Games\Launcher",
            r"Rockstar Games\Launcher",
        ],
        {"launcher.exe", "launcherpatcher.exe", "socialclubhelper.exe"},
    )


def find_battlenet_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files (x86)\Battle.net",
            r"Program Files\Battle.net",
            r"Battle.net",
        ],
        {"battle.net.exe", "battle.net launcher.exe"},
    )


def find_ea_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files\Electronic Arts\EA Desktop\EA Desktop",
            r"Program Files (x86)\Electronic Arts\EA Desktop\EA Desktop",
        ],
        {"eadesktop.exe", "ealauncher.exe", "eabackgroundservice.exe", "eaupdater.exe"},
    )


def find_ubisoft_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files (x86)\Ubisoft\Ubisoft Game Launcher",
            r"Program Files\Ubisoft\Ubisoft Game Launcher",
        ],
        {"ubisoftconnect.exe", "upc.exe", "uplaywebcore.exe"},
    )


def find_gog_binaries():
    return _scan_dirs_for_exes(
        [
            r"Program Files (x86)\GOG Galaxy",
            r"Program Files\GOG Galaxy",
        ],
        {"galaxyclient.exe", "galaxyclientservice.exe", "galaxyclient helper.exe"},
    )


def create_desktop_exe_shortcut(shortcut_name, target_exe, arguments="", description=""):
    if os.name != "nt":
        return False, "Shortcuts only work on Windows."
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    lnk = os.path.join(desktop, f"{shortcut_name}.lnk")
    work_dir = os.path.dirname(target_exe)
    ps = (
        "$w = New-Object -COM WScript.Shell; "
        f"$s = $w.CreateShortcut('{lnk}'); "
        f"$s.TargetPath = '{target_exe}'; "
        f"$s.Arguments = '{arguments}'; "
        f"$s.WorkingDirectory = '{work_dir}'; "
        f"$s.IconLocation = '{target_exe},0'; "
        f"$s.Description = '{description}'; "
        "$s.Save()"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        capture_output=True,
        text=True,
        timeout=30,
    )
    return (True, lnk) if res.returncode == 0 else (False, res.stderr or "Shortcut creation failed.")


def create_desktop_url_shortcut(label, url):
    if os.name != "nt":
        return False, "Shortcuts only work on Windows."
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    url_file = os.path.join(desktop, f"{label}.url")
    with open(url_file, "w", encoding="utf-8") as f:
        f.write("[InternetShortcut]\n")
        f.write(f"URL={url}\n")
    return True, url_file


def toggle_steam_update_freeze(steam_dir):
    """Toggle steam.cfg BootStrapperInhibitAll to freeze/unfreeze a working Win7 Steam client."""
    cfg_path = os.path.join(steam_dir, "steam.cfg")
    if os.path.isfile(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8", errors="ignore") as f:
                txt = f.read()
            if "BootStrapperInhibitAll=enable" in txt:
                os.remove(cfg_path)
                return "unfrozen", f"Removed {cfg_path} — Steam can update normally again."
        except Exception as e:
            return "error", str(e)

    content = (
        "# Added by Rabbit's Windows 7 Universal Revival Patcher\n"
        "BootStrapperInhibitAll=enable\n"
        "BootStrapperForceSelfUpdate=disable\n"
    )
    with open(cfg_path, "w", encoding="utf-8") as f:
        f.write(content)
    return "frozen", f"Created {cfg_path} — Steam auto-updates are now FROZEN to protect your working Win7 build."


# ------------------------------------------------------------------
# Main 5-Sub-Tab Video Game Patches UI
# ------------------------------------------------------------------
class VideoGamePatchesPanel(ttk.Frame):
    """Tab 7: Full Multi-Platform PC Gaming Patches Center for Windows 7."""

    def __init__(self, parent, on_run_action=None, on_scan_exe=None, on_vxkex_changed=None):
        super().__init__(parent, padding=8)
        self.on_run_action = on_run_action
        self.on_scan_exe = on_scan_exe
        self.on_vxkex_changed = on_vxkex_changed

        ttk.Label(
            self,
            text="Dedicated Windows 7 game patches for Epic Games, Steam, Xbox & Controllers, Rockstar, Battle.net, EA, Ubisoft, GOG & Minecraft.",
            style="Muted.TLabel",
            wraplength=1040,
        ).pack(anchor="w", pady=(0, 6))

        sub = ttk.Notebook(self)
        sub.pack(fill="both", expand=True)

        self.epic_tab = ttk.Frame(sub, padding=8)
        self.steam_tab = ttk.Frame(sub, padding=8)
        self.xbox_tab = ttk.Frame(sub, padding=8)
        self.publishers_tab = ttk.Frame(sub, padding=8)
        self.libraries_tab = ttk.Frame(sub, padding=8)

        sub.add(self.epic_tab, text="Epic Games & Fortnite")
        sub.add(self.steam_tab, text="Steam")
        sub.add(self.xbox_tab, text="Xbox & Controllers")
        sub.add(self.publishers_tab, text="Rockstar, Battle.net, EA & Ubisoft")
        sub.add(self.libraries_tab, text="GOG, Minecraft & Game Hubs")

        self._build_epic_tab()
        self._build_steam_tab()
        self._build_xbox_tab()
        self._build_publishers_tab()
        self._build_libraries_tab()

    def _trigger(self, action_id):
        if callable(self.on_run_action):
            self.on_run_action(action_id)

    def _make_card(self, parent, row, col, cat, title, desc, buttons, padx=(0, 6)):
        card = tk.Frame(parent, bg=PALETTE["card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
        card.grid(row=row, column=col, sticky="nsew", padx=padx, pady=5)
        tk.Label(card, text=cat, bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(card, text=title, bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=455, justify="left").pack(anchor="w", pady=(2, 4))
        tk.Label(card, text=desc, bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 8), wraplength=455, justify="left").pack(anchor="w", pady=(0, 8))

        btn_row = tk.Frame(card, bg=PALETTE["card"])
        btn_row.pack(fill="x", side="bottom")
        for b_txt, b_cmd, b_style in buttons:
            kw = {"style": b_style} if b_style else {}
            ttk.Button(btn_row, text=b_txt, command=b_cmd, **kw).pack(side="left", padx=(0, 5))
        return card

    # ==================================================================
    # SUB-TAB 1: EPIC GAMES & FORTNITE
    # ==================================================================
    def _build_epic_tab(self):
        self.kxnt_card = tk.Frame(
            self.epic_tab,
            bg=PALETTE["card"],
            padx=12,
            pady=10,
            highlightthickness=1,
            highlightbackground=PALETTE["crimson"],
        )
        self.kxnt_card.pack(fill="x", pady=(0, 8))

        top_diag = tk.Frame(self.kxnt_card, bg=PALETTE["card"])
        top_diag.pack(fill="x")
        tk.Label(
            top_diag,
            text="Epic Games Launcher Diagnostic (kxnt.dll / NtFlushBuffersFileEx Check)",
            bg=PALETTE["card"],
            fg=PALETTE["cyan"],
            font=("Segoe UI", 10, "bold"),
        ).pack(side="left")
        ttk.Button(top_diag, text="Re-Check", command=self.refresh_epic_status).pack(side="right")

        self.lbl_kxnt = tk.Label(
            self.kxnt_card,
            text="Checking installed VxKex engine...",
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 9),
            wraplength=980,
            justify="left",
            pady=4,
        )
        self.lbl_kxnt.pack(anchor="w")

        grid = ttk.Frame(self.epic_tab)
        grid.pack(fill="x", pady=(0, 8))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        c1 = tk.Frame(grid, bg=PALETTE["card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=4)
        tk.Label(c1, text="EPIC GAMES LAUNCHER PATCH", bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(c1, text="Fix 'NtFlushBuffersFileEx not found in kxnt' & Launch Crashes", bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=455, justify="left").pack(anchor="w", pady=(2, 4))
        tk.Label(
            c1,
            text=(
                "1. Upgrade VxKex to VxKex NEXT (updates kxnt.dll with newer Win10/11 APIs).\n"
                "2. Install WebView2 v109 (.exe) so Epic's login window loads cleanly.\n"
                "3. Auto-Patch EpicGamesLauncher.exe + EpicWebHelper.exe & add safe Win7 shortcut (-opengl)."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=455,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        b1 = tk.Frame(c1, bg=PALETTE["card"])
        b1.pack(fill="x", pady=(0, 4))
        ttk.Button(b1, text="1. Upgrade to VxKex NEXT", style="Primary.TButton", command=lambda: self._trigger("vxkex_next")).pack(side="left", padx=(0, 4))
        ttk.Button(b1, text="2. Install WebView2 v109", style="Cyan.TButton", command=lambda: self._trigger("webview2_win7")).pack(side="left", padx=4)
        b1b = tk.Frame(c1, bg=PALETTE["card"])
        b1b.pack(fill="x")
        ttk.Button(b1b, text="3. Auto-Patch Epic Launcher", style="Green.TButton", command=self.patch_epic_launcher).pack(side="left", padx=(0, 4))
        ttk.Button(b1b, text="Scan Epic EXE", command=self.scan_epic_exe).pack(side="left", padx=4)

        c2 = tk.Frame(grid, bg=PALETTE["card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=4)
        tk.Label(c2, text="FORTNITE & EPIC LIBRARY ALTERNATIVES", bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(c2, text="Play Epic Games Library & Fortnite on Windows 7", bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=455, justify="left").pack(anchor="w", pady=(2, 4))
        tk.Label(
            c2,
            text=(
                "• Heroic Games Launcher: Clean open-source Epic & GOG client — signs into your real Epic account and plays your library on Win7 + VxKex if Epic's official launcher blocks Win7.\n"
                "• Fortnite: Easy Anti-Cheat's kernel driver blocks native Win7 matches, so play Fortnite right on Win7 via free Xbox Cloud Gaming or GeForce NOW."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=455,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        b2 = tk.Frame(c2, bg=PALETTE["card"])
        b2.pack(fill="x", pady=(0, 4))
        ttk.Button(b2, text="Install Heroic Launcher", style="Cyan.TButton", command=lambda: self._trigger("heroic_launcher")).pack(side="left", padx=(0, 4))
        ttk.Button(b2, text="Official VxKex 1.2.3+", command=lambda: self._trigger("vxkex_latest")).pack(side="left", padx=4)
        b2b = tk.Frame(c2, bg=PALETTE["card"])
        b2b.pack(fill="x")
        ttk.Button(b2b, text="Play Fortnite (Xbox Cloud Free)", style="Green.TButton", command=self.launch_fortnite_xcloud).pack(side="left", padx=(0, 4))
        ttk.Button(b2b, text="GeForce NOW", command=self.launch_fortnite_gfn).pack(side="left", padx=4)

        log_frame = ttk.LabelFrame(self.epic_tab, text="Epic Games & Fortnite Patcher Log", padding=6)
        log_frame.pack(fill="both", expand=True)
        self.game_log = tk.Text(log_frame, wrap="word", height=8)
        style_text_widget(self.game_log, mono=True)
        vsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.game_log.yview)
        self.game_log.configure(yscrollcommand=vsb.set)
        self.game_log.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.after(350, self.refresh_epic_status)

    def _log(self, msg, tag=None):
        self.game_log.insert("end", msg + "\n", tag or "")
        self.game_log.see("end")

    def refresh_epic_status(self):
        diag = check_kxnt_ntflush_support()
        self.lbl_kxnt.config(text=diag["summary"])
        if diag["x64_has_ntflush"] or diag["x86_has_ntflush"]:
            self.kxnt_card.config(highlightbackground=PALETTE["pass"])
            self.lbl_kxnt.config(fg=PALETTE["pass"])
        else:
            self.kxnt_card.config(highlightbackground=PALETTE["crimson"])
            self.lbl_kxnt.config(fg=PALETTE["warn"])

        epic_exes = find_epic_binaries()
        self.game_log.delete("1.0", "end")
        self._log(f"[CHECK] {diag['summary']}", "ok" if (diag["x64_has_ntflush"] or diag["x86_has_ntflush"]) else "warn")
        if epic_exes:
            self._log(f"[FOUND] Detected {len(epic_exes)} Epic Games Launcher binary file(s):", "cyan")
            for p in epic_exes:
                self._log(f"    • {p}")
        else:
            self._log("[INFO] Epic Games Launcher not detected in default folders (you can browse for it anytime).", "muted")

    def patch_epic_launcher(self):
        if not is_admin():
            messagebox.showerror("Admin Needed", "Right-click Rabbit's Patcher and choose 'Run as administrator' first.")
            return
        exes = find_epic_binaries()
        if not exes:
            picked = filedialog.askopenfilename(title="Locate EpicGamesLauncher.exe", filetypes=[("EXE Files", "*.exe")])
            if not picked:
                return
            exes = [os.path.normpath(picked)]

        diag = check_kxnt_ntflush_support()
        if not (diag["x64_has_ntflush"] or diag["x86_has_ntflush"]):
            if messagebox.askyesno(
                "Upgrade VxKex First?",
                "Your installed VxKex (kxnt.dll) is missing NtFlushBuffersFileEx.\n\n"
                "Download & install VxKex NEXT right now first? (Click No to still apply Epic profiles now.)",
            ):
                self._trigger("vxkex_next")
                return

        main_epic = None
        for p in exes:
            bn = os.path.basename(p)
            save_vxkex_profile(exe_name=bn, spoof=4, strong=True, no_child=False, no_ash=False, filter_path=p)
            self._log(f"[OK] Enabled VxKex Win10 Strong Spoof on: {p}", "ok")
            if bn.lower() == "epicgameslauncher.exe" and (main_epic is None or "win64" in p.lower()):
                main_epic = p

        shortcut_msg = ""
        if main_epic:
            ok_s, res_s = create_desktop_exe_shortcut(
                "Epic Games Launcher (Win7 Patched)",
                main_epic,
                arguments="-opengl -SkipBuildPatchPrereq",
                description="Epic Games Launcher configured for Windows 7",
            )
            if ok_s:
                self._log(f"[OK] Added Desktop shortcut: {res_s}", "ok")
                shortcut_msg = "\n\nAdded 'Epic Games Launcher (Win7 Patched)' to your Desktop (-opengl -SkipBuildPatchPrereq)."

        if callable(self.on_vxkex_changed):
            self.on_vxkex_changed()
        messagebox.showinfo("Epic Games Launcher Patched!", f"Patched {len(exes)} Epic Games Launcher file(s).{shortcut_msg}")

    def scan_epic_exe(self):
        exes = find_epic_binaries()
        target = next((p for p in exes if os.path.basename(p).lower() == "epicgameslauncher.exe" and "win64" in p.lower()), None)
        if not target:
            target = next((p for p in exes if os.path.basename(p).lower() == "epicgameslauncher.exe"), None)
        if not target:
            target = filedialog.askopenfilename(title="Pick EpicGamesLauncher.exe", filetypes=[("EXE Files", "*.exe")])
        if target and callable(self.on_scan_exe):
            self.on_scan_exe(target)

    def launch_fortnite_xcloud(self):
        url = "https://www.xbox.com/en-US/play/games/fortnite/BT5P2X999VH2"
        ok, path = create_desktop_url_shortcut("Play Fortnite on Win7 (Xbox Cloud Free)", url)
        if ok:
            self._log(f"[OK] Added Desktop shortcut: {path}", "ok")
        webbrowser.open(url)

    def launch_fortnite_gfn(self):
        url = "https://play.geforcenow.com/"
        ok, path = create_desktop_url_shortcut("Play Fortnite on Win7 (GeForce NOW)", url)
        if ok:
            self._log(f"[OK] Added Desktop shortcut: {path}", "ok")
        webbrowser.open(url)

    # ==================================================================
    # SUB-TAB 2: STEAM PATCHES FOR WINDOWS 7
    # ==================================================================
    def _build_steam_tab(self):
        grid = ttk.Frame(self.steam_tab)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self._make_card(
            grid, 0, 0,
            "STEAM CLIENT — RECOMMENDED WIN7 PATCH",
            "Auto-Patch Steam + steamwebhelper.exe (Safe Child-Off Mode)",
            "Fixes Steam Chromium 126+ crashes & 'Content Servers Unreachable' on Windows 7 using VxKex NEXT. "
            "Sets 'Disable VxKex for child processes' so Steam downloads/updates cleanly without breaking older Win7 games, "
            "and adds a 'Steam (Win7 Safe Mode)' shortcut (-cef-disable-gpu -no-cef-sandbox).",
            [
                ("1. Upgrade VxKex NEXT", lambda: self._trigger("vxkex_next"), "Primary.TButton"),
                ("2. Auto-Patch Steam (Safe)", lambda: self.patch_steam(disable_child=True), "Green.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 0, 1,
            "STEAM CLIENT — FULL WIN10 MODE",
            "Auto-Patch Steam (Full Child Propagation) & Deep Scan",
            "Use Full Mode if you want games launched from Steam to also inherit Windows 10 compatibility automatically. "
            "(If an older game crashes, switch back to Safe Mode on the left and add only newer games individually in Tab 4.)",
            [
                ("Patch Steam (Full Mode)", lambda: self.patch_steam(disable_child=False), "Cyan.TButton"),
                ("Scan steam.exe", self.scan_steam_exe, None),
            ],
            padx=(6, 0),
        )

        self._make_card(
            grid, 1, 0,
            "FREEZE WORKING WIN7 STEAM CLIENT",
            "Toggle steam.cfg Update Freeze (BootStrapperInhibitAll)",
            "Already running a working legacy Windows 7 Steam build? Click below to write steam.cfg so Steam stops "
            "forcing broken updates on startup. Click again anytime to unfreeze and allow updates.",
            [
                ("Toggle Steam Update Freeze (steam.cfg)", self.do_toggle_steam_freeze, "Cyan.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 1, 1,
            "OFFICIAL VALVE BACKUP DOWNLOADER",
            "Install Valve SteamCMD (Works Even Without Steam UI)",
            "Official lightweight Valve tool that signs into your Steam account and downloads/updates your Steam games "
            "and Workshop mods cleanly on Windows 7 even if steamwebhelper.exe breaks.",
            [
                ("Download & Install SteamCMD", lambda: self._trigger("steamcmd"), "Green.TButton"),
            ],
            padx=(6, 0),
        )

    def patch_steam(self, disable_child=True):
        if not is_admin():
            messagebox.showerror("Admin Needed", "Run Rabbit's Patcher as Administrator to patch Steam.")
            return
        steam_dir, exes = find_steam_dir_and_binaries()
        if not exes:
            picked = filedialog.askopenfilename(title="Locate steam.exe", filetypes=[("steam.exe", "*.exe")])
            if not picked:
                return
            exes = [os.path.normpath(picked)]
            steam_dir = os.path.dirname(picked)

        main_steam = None
        for p in exes:
            bn = os.path.basename(p)
            save_vxkex_profile(
                exe_name=bn,
                spoof=4,
                strong=True,
                no_child=disable_child,
                no_ash=False,
                filter_path=p,
            )
            if bn.lower() == "steam.exe":
                main_steam = p

        extra = ""
        if main_steam:
            ok_s, _ = create_desktop_exe_shortcut(
                "Steam (Win7 Safe Mode)",
                main_steam,
                arguments="-cef-disable-gpu -no-cef-sandbox",
                description="Steam configured for Windows 7 with safe CEF flags",
            )
            if ok_s:
                extra = "\n\nAdded 'Steam (Win7 Safe Mode)' shortcut to your Desktop (-cef-disable-gpu -no-cef-sandbox)!"

        if callable(self.on_vxkex_changed):
            self.on_vxkex_changed()

        mode_txt = "Safe Child-Off Mode" if disable_child else "Full Mode"
        messagebox.showinfo(
            "Steam Patched for Windows 7!",
            f"Applied VxKex Windows 10 ({mode_txt}) to {len(exes)} Steam file(s).{extra}\n\n"
            "Make sure you upgraded to VxKex NEXT (1.2.3.2464+) for the Steam CEF fix.",
        )

    def scan_steam_exe(self):
        _, exes = find_steam_dir_and_binaries()
        target = next((p for p in exes if os.path.basename(p).lower() == "steam.exe"), None)
        if not target:
            target = filedialog.askopenfilename(title="Pick steam.exe", filetypes=[("EXE Files", "*.exe")])
        if target and callable(self.on_scan_exe):
            self.on_scan_exe(target)

    def do_toggle_steam_freeze(self):
        steam_dir, _ = find_steam_dir_and_binaries()
        if not steam_dir:
            steam_dir = filedialog.askdirectory(title="Select your Steam install folder (where steam.exe lives)")
        if not steam_dir:
            return
        state, msg = toggle_steam_update_freeze(steam_dir)
        messagebox.showinfo("Steam Update Freeze (steam.cfg)", msg)

    # ==================================================================
    # SUB-TAB 3: XBOX & CONTROLLERS ON WINDOWS 7
    # ==================================================================
    def _build_xbox_tab(self):
        banner = tk.Frame(self.xbox_tab, bg=PALETTE["card"], padx=12, pady=8, highlightthickness=1, highlightbackground=PALETTE["cyan"])
        banner.pack(fill="x", pady=(0, 8))
        tk.Label(
            banner,
            text="Honest Heads-Up on Xbox for Windows 7",
            bg=PALETTE["card"],
            fg=PALETTE["cyan"],
            font=("Segoe UI", 10, "bold"),
        ).pack(anchor="w")
        tk.Label(
            banner,
            text=(
                "Microsoft's Xbox PC App is a Windows 10/11 Microsoft Store (UWP) app tied to Gaming Services and cannot run natively on Windows 7. "
                "HOWEVER, Xbox Cloud Gaming (Game Pass & Fortnite), Better xCloud, and BOTH Xbox One & Xbox Series X|S USB controllers work great on Windows 7 using the 1-click tools below!"
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=980,
            justify="left",
            pady=2,
        ).pack(anchor="w")

        grid = ttk.Frame(self.xbox_tab)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self._make_card(
            grid, 0, 0,
            "XBOX GAME PASS & CLOUD GAMING",
            "Play Xbox Cloud Gaming (xCloud) + Better xCloud on Win7",
            "Streams Xbox Game Pass & free Fortnite right inside Supermium or r3dfox on Windows 7 with full Xbox controller support. "
            "Better xCloud unlocks 1080p high-bitrate streaming, keyboard/mouse support, and cleaner latency.",
            [
                ("Open Xbox Cloud + Shortcut", self.open_xbox_cloud, "Green.TButton"),
                ("Get Better xCloud", lambda: webbrowser.open("https://better-xcloud.github.io/"), "Cyan.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 0, 1,
            "OFFICIAL MICROSOFT DRIVER + SERIES X|S PATCH",
            "Auto-Patch Xbox One & Xbox Series X|S USB Controller Driver",
            "Downloads Microsoft's official Windows 7 Xbox One Controller driver from Microsoft Update Catalog, unpacks it, "
            "and automatically patches xb1usb.inf to add Xbox Series X|S USB IDs (PID_0B12 & PID_0B20)!",
            [
                ("Download & Patch Xbox Driver", lambda: self._trigger("xbox_controller_drv"), "Primary.TButton"),
                ("Test Controller (joy.cpl)", self.open_joy_cpl, None),
            ],
            padx=(6, 0),
        )

        self._make_card(
            grid, 1, 0,
            "UNIVERSAL GAMEPAD SUPPORT",
            "Install ViGEmBus Driver (PlayStation / Switch / Generic Pads)",
            "Signed open-source driver that makes PlayStation DualShock/DualSense, Switch Pro, and older USB gamepads "
            "work as Xbox 360/One controllers in Windows 7 PC games and Xbox Cloud Gaming.",
            [
                ("Install ViGEmBus Driver", lambda: self._trigger("vigembus"), "Cyan.TButton"),
                ("Open Device Manager", self.open_device_mgr, None),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 1, 1,
            "XINPUT GAME CONTROLLER DLLS",
            "Install DirectX June 2010 (Fixes xinput1_3.dll Missing Errors)",
            "Installs Microsoft's official XInput controller runtime DLLs needed by PC games, while VxKex NEXT "
            "handles newer xinput1_4.dll calls automatically.",
            [
                ("Install DirectX June 2010", lambda: self._trigger("directx_2010"), "Green.TButton"),
            ],
            padx=(6, 0),
        )

    def open_xbox_cloud(self):
        url = "https://www.xbox.com/play"
        create_desktop_url_shortcut("Xbox Cloud Gaming (Win7)", url)
        webbrowser.open(url)
        messagebox.showinfo("Xbox Cloud Gaming Ready", "Opened xbox.com/play and placed an 'Xbox Cloud Gaming (Win7)' shortcut on your Desktop!\n\nTip: Open it in Supermium or r3dfox for full controller & 1080p support.")

    def open_joy_cpl(self):
        if os.name == "nt":
            subprocess.Popen(["control.exe", "joy.cpl"])

    def open_device_mgr(self):
        if os.name == "nt":
            subprocess.Popen(["mmc.exe", "devmgmt.msc"])

    # ==================================================================
    # SUB-TAB 4: ROCKSTAR, BATTLE.NET, EA APP & UBISOFT CONNECT
    # ==================================================================
    def _build_publishers_tab(self):
        grid = ttk.Frame(self.publishers_tab)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self._make_card(
            grid, 0, 0,
            "ROCKSTAR GAMES (GTA V, RDR2, LA NOIRE)",
            "Auto-Patch Rockstar Games Launcher (Known Win7 Trick)",
            "Applies VxKex NEXT Windows 10 Strong Spoof to Launcher.exe & LauncherPatcher.exe WITH "
            "'Disable VxKex for child processes' turned ON — the critical Windows 7 fix so Rockstar Launcher starts without breaking GTA V or RDR2.",
            [
                ("Auto-Patch Rockstar Launcher", self.patch_rockstar, "Green.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 0, 1,
            "BLIZZARD BATTLE.NET (WOW, DIABLO, OVERWATCH)",
            "Auto-Patch Battle.net Launcher + Safe GPU Shortcut",
            "Detects Battle.net.exe & Battle.net Launcher.exe, applies VxKex NEXT Windows 10 Strong Spoof, "
            "and adds a 'Battle.net (Win7 Patched)' Desktop shortcut with --disable-gpu to stop black-screen UI crashes.",
            [
                ("Auto-Patch Battle.net", self.patch_battlenet, "Green.TButton"),
            ],
            padx=(6, 0),
        )

        self._make_card(
            grid, 1, 0,
            "ELECTRONIC ARTS (EA APP)",
            "Auto-Patch EA App & EABackgroundService + WebView2",
            "Applies VxKex NEXT Windows 10 Strong Spoof to EADesktop.exe, EALauncher.exe, and EABackgroundService.exe. "
            "Pair with WebView2 v109 (button right beside it) so the EA sign-in screen loads.",
            [
                ("Auto-Patch EA App", self.patch_ea, "Cyan.TButton"),
                ("Install WebView2 v109", lambda: self._trigger("webview2_win7"), None),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 1, 1,
            "UBISOFT CONNECT (ASSASSIN'S CREED, FAR CRY)",
            "Auto-Patch Ubisoft Connect (Best-Effort Win7 Mode)",
            "Applies VxKex NEXT Windows 10 Strong Spoof to UbisoftConnect.exe, upc.exe & UplayWebCore.exe. "
            "Note: Ubisoft enforces strict server-side client checks — if their newest server check still blocks Win7, GeForce NOW streams Ubisoft games in your browser.",
            [
                ("Auto-Patch Ubisoft Connect", self.patch_ubisoft, "Cyan.TButton"),
                ("GeForce NOW", self.launch_fortnite_gfn, None),
            ],
            padx=(6, 0),
        )

    def _apply_launcher_batch(self, label, exes, browse_title, spoof=4, strong=True, no_child=False, shortcut_cfg=None):
        if not is_admin():
            messagebox.showerror("Admin Needed", f"Run Rabbit's Patcher as Administrator to patch {label}.")
            return
        if not exes:
            picked = filedialog.askopenfilename(title=browse_title, filetypes=[("Windows Programs", "*.exe")])
            if not picked:
                return
            exes = [os.path.normpath(picked)]

        main_exe = exes[0]
        for p in exes:
            save_vxkex_profile(
                exe_name=os.path.basename(p),
                spoof=spoof,
                strong=strong,
                no_child=no_child,
                no_ash=False,
                filter_path=p,
            )

        extra = ""
        if shortcut_cfg:
            sc_name, sc_args, sc_match = shortcut_cfg
            target = next((p for p in exes if sc_match in os.path.basename(p).lower()), main_exe)
            ok_s, _ = create_desktop_exe_shortcut(sc_name, target, arguments=sc_args, description=f"{label} for Windows 7")
            if ok_s:
                extra = f"\n\nCreated Desktop shortcut: '{sc_name}' ({sc_args})."

        if callable(self.on_vxkex_changed):
            self.on_vxkex_changed()
        messagebox.showinfo(
            f"{label} Patched!",
            f"Applied Windows 7 compatibility profile to {len(exes)} {label} executable(s).{extra}\n\n"
            "Make sure you are running VxKex NEXT (Tab 7 -> Epic Games -> 1. Upgrade to VxKex NEXT).",
        )

    def patch_rockstar(self):
        self._apply_launcher_batch(
            "Rockstar Games Launcher",
            find_rockstar_binaries(),
            "Locate Rockstar Launcher.exe",
            spoof=4,
            strong=True,
            no_child=True,  # Crucial Win7 Rockstar fix!
        )

    def patch_battlenet(self):
        self._apply_launcher_batch(
            "Battle.net",
            find_battlenet_binaries(),
            "Locate Battle.net.exe",
            spoof=4,
            strong=True,
            no_child=False,
            shortcut_cfg=("Battle.net (Win7 Patched)", "--disable-gpu", "battle.net.exe"),
        )

    def patch_ea(self):
        self._apply_launcher_batch(
            "EA App",
            find_ea_binaries(),
            "Locate EADesktop.exe",
            spoof=4,
            strong=True,
            no_child=False,
        )

    def patch_ubisoft(self):
        self._apply_launcher_batch(
            "Ubisoft Connect",
            find_ubisoft_binaries(),
            "Locate UbisoftConnect.exe or upc.exe",
            spoof=4,
            strong=True,
            no_child=False,
        )

    # ==================================================================
    # SUB-TAB 5: GOG, MINECRAFT & UNIVERSAL GAME LIBRARIES
    # ==================================================================
    def _build_libraries_tab(self):
        grid = ttk.Frame(self.libraries_tab)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        self._make_card(
            grid, 0, 0,
            "GOG GALAXY & DRM-FREE GAMES",
            "Auto-Patch GOG Galaxy + Heroic (DRM-Free Best on Win7)",
            "GOG is the #1 Windows 7-friendly PC store because every game has DRM-free offline installers. "
            "Patch GOG Galaxy with VxKex NEXT here, or use Heroic Games Launcher for a faster Epic + GOG client.",
            [
                ("Auto-Patch GOG Galaxy", self.patch_gog, "Green.TButton"),
                ("Install Heroic Launcher", lambda: self._trigger("heroic_launcher"), "Cyan.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 0, 1,
            "MINECRAFT ON WINDOWS 7",
            "Install Prism Launcher (Windows 7 Legacy Edition)",
            "Official Minecraft Launcher often breaks on Windows 7. Prism Launcher signs into your real Microsoft/Minecraft "
            "account, supports mods (Forge/Fabric/NeoForge), and provides an official Windows 7 build!",
            [
                ("Download & Install Prism Launcher", lambda: self._trigger("prism_launcher"), "Green.TButton"),
            ],
            padx=(6, 0),
        )

        self._make_card(
            grid, 1, 0,
            "UNIFIED GAME HUB",
            "Install Playnite (One Clean Library for Every Store)",
            "Combines your Steam, Epic, GOG, Xbox, EA, Ubisoft, and console emulator games into one fast, "
            "ad-free Windows 7 library with full controller Big-Picture mode.",
            [
                ("Download & Install Playnite", lambda: self._trigger("playnite"), "Cyan.TButton"),
            ],
            padx=(0, 6),
        )

        self._make_card(
            grid, 1, 1,
            "ALL-IN-ONE GAME RUNTIMES",
            "Install VC++ All-in-One + DirectX June 2010",
            "Fixes 95% of 'missing DLL' crashes across all PC games (VCRUNTIME140.dll, MSVCP140.dll, d3dx9_43.dll, xinput1_3.dll).",
            [
                ("Install VC++ AIO", lambda: self._trigger("vcredist_aio"), "Primary.TButton"),
                ("Install DirectX 2010", lambda: self._trigger("directx_2010"), "Cyan.TButton"),
            ],
            padx=(6, 0),
        )

    def patch_gog(self):
        self._apply_launcher_batch(
            "GOG Galaxy",
            find_gog_binaries(),
            "Locate GalaxyClient.exe",
            spoof=4,
            strong=True,
            no_child=True,
        )


class GamesTab(tk.Frame):
    """Obsidian Forge v6.0 wrapper adding the Image-Backed Banner & HD Controller Emblem."""
    def __init__(self, parent, on_run_action, on_scan_exe, on_vxkex_changed):
        super().__init__(parent, bg=rt.BG_PANEL)
        rt.make_section_banner(
            self,
            "Video Game Patches Center (Epic, Steam, Xbox, Rockstar, EA & More)",
            "Live kxnt.dll checker, VxKex NEXT upgrade, Epic/Steam/Rockstar/EA/Ubisoft Win7 auto-patchers, Xbox Series X|S USB driver patcher & Cloud Gaming.",
            emblem_key="gaming",
        )
        self.panel = VideoGamePatchesPanel(
            self,
            on_run_action=on_run_action,
            on_scan_exe=on_scan_exe,
            on_vxkex_changed=on_vxkex_changed,
        )
        self.panel.pack(fill="both", expand=True, padx=6, pady=(0, 6))

    def refresh_status(self):
        if hasattr(self.panel, "refresh_epic_status"):
            self.panel.refresh_epic_status()

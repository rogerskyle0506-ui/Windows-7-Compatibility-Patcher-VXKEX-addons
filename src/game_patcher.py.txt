"""
Rabbit's Video Game Patches Panel & Engine (Python 3.7 compatible).
Covers:
  1. Epic Games Launcher & Fortnite Patches
     - Inspects installed VxKex kxnt.dll for NtFlushBuffersFileEx export
     - 1-click upgrade to VxKex NEXT / Official VxKex 1.2.3+
     - Auto-detects EpicGamesLauncher.exe (Win64 & Win32), EpicWebHelper.exe, CrashReportClient.exe
     - Applies Win10 Strong Spoof + child propagation + creates Win7-safe Desktop shortcut (-opengl -SkipBuildPatchPrereq)
     - 1-click WebView2 v109 + VC++ All-in-One + DirectX June 2010
     - 1-click Heroic Games Launcher (clean Epic Games account client for Win7)
     - 1-click Fortnite Cloud Gaming launcher (Xbox Cloud / GeForce NOW) with honest EAC explanation
  2. Steam & PC Gaming Essentials
     - Auto-detects Steam and applies VxKex Win10 profile to steam.exe & steamwebhelper.exe
"""
import os
import subprocess
import webbrowser
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from win7_health import is_admin, is_os_64bit, get_vxkex_dir, get_vxkex_version
from vxkex_registry import save_vxkex_profile
from pe_scanner import get_exports
from rabbit_theme import PALETTE, style_text_widget, HoverTip


def check_kxnt_ntflush_support():
    """Inspect installed VxKex kxnt.dll (x64 & x86) to see if NtFlushBuffersFileEx is exported."""
    kex_dir = get_vxkex_dir()
    kex_ver = get_vxkex_version()
    if not kex_dir:
        return {
            "installed": False,
            "kex_dir": None,
            "kex_ver": None,
            "x64_has_ntflush": False,
            "x86_has_ntflush": False,
            "summary": "VxKex is NOT installed yet. Install VxKex NEXT below first!",
        }

    x64_dll = os.path.join(kex_dir, "Kex64", "kxnt.dll")
    x86_dll = os.path.join(kex_dir, "Kex86", "kxnt.dll")
    x64_ok = "NtFlushBuffersFileEx" in get_exports(x64_dll) if os.path.isfile(x64_dll) else False
    x86_ok = "NtFlushBuffersFileEx" in get_exports(x86_dll) if os.path.isfile(x86_dll) else False

    ver_txt = f"v{kex_ver}" if kex_ver else "version unknown"
    if x64_ok or x86_ok:
        summary = f"VxKex ({ver_txt}) kxnt.dll exports NtFlushBuffersFileEx [READY]"
    else:
        summary = (
            f"Your VxKex ({ver_txt}) kxnt.dll is MISSING NtFlushBuffersFileEx — "
            "that causes the exact EpicGamesLauncher.exe popup! Upgrade to VxKex NEXT below."
        )
    return {
        "installed": True,
        "kex_dir": kex_dir,
        "kex_ver": kex_ver,
        "x64_has_ntflush": x64_ok,
        "x86_has_ntflush": x86_ok,
        "summary": summary,
    }


def find_epic_binaries(custom_dir=None):
    """Locate Epic Games Launcher executables (Win64 & Win32 + EpicWebHelper) across local drives."""
    search_bases = []
    if custom_dir and os.path.isdir(custom_dir):
        search_bases.append(custom_dir)

    for drive in ("C:", "D:", "E:", "F:"):
        for sub in (
            r"Program Files (x86)\Epic Games\Launcher",
            r"Program Files\Epic Games\Launcher",
            r"Epic Games\Launcher",
        ):
            cand = os.path.join(drive + os.sep, sub)
            if os.path.isdir(cand):
                search_bases.append(cand)

    target_names = {
        "epicgameslauncher.exe",
        "epicwebhelper.exe",
        "crashreportclient.exe",
    }
    found = []
    seen = set()
    for base in search_bases:
        for root_d, _, fns in os.walk(base):
            for fn in fns:
                if fn.lower() in target_names:
                    full = os.path.normpath(os.path.join(root_d, fn))
                    low = full.lower()
                    if low not in seen:
                        seen.add(low)
                        found.append(full)
    return found


def find_steam_binaries():
    """Locate Steam executables across common Windows 7 install drives."""
    found = []
    seen = set()
    for drive in ("C:", "D:", "E:", "F:"):
        for base in (r"Program Files (x86)\Steam", r"Program Files\Steam", r"Steam"):
            sdir = os.path.join(drive + os.sep, base)
            if not os.path.isdir(sdir):
                continue
            for rel in (
                "steam.exe",
                os.path.join("bin", "cef", "cef.win7x64", "steamwebhelper.exe"),
                os.path.join("bin", "cef", "cef.win7", "steamwebhelper.exe"),
            ):
                full = os.path.normpath(os.path.join(sdir, rel))
                if os.path.isfile(full) and full.lower() not in seen:
                    seen.add(full.lower())
                    found.append(full)
    return found


def create_win7_epic_shortcut(epic_exe_path):
    """Create a Windows 7 Desktop shortcut for Epic Games Launcher with safe Win7 flags."""
    if os.name != "nt":
        return False, "Shortcuts only work on Windows."
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    lnk = os.path.join(desktop, "Epic Games Launcher (Win7 Patched).lnk")
    work_dir = os.path.dirname(epic_exe_path)
    ps = (
        "$w = New-Object -COM WScript.Shell; "
        f"$s = $w.CreateShortcut('{lnk}'); "
        f"$s.TargetPath = '{epic_exe_path}'; "
        "$s.Arguments = '-opengl -SkipBuildPatchPrereq'; "
        f"$s.WorkingDirectory = '{work_dir}'; "
        f"$s.IconLocation = '{epic_exe_path},0'; "
        "$s.Description = 'Epic Games Launcher configured for Windows 7'; "
        "$s.Save()"
    )
    res = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
        capture_output=True,
        text=True,
        timeout=30,
    )
    if res.returncode == 0:
        return True, lnk
    return False, res.stderr or "PowerShell shortcut creation failed."


def create_cloud_fortnite_shortcut(url, label):
    """Create a 1-click Desktop web shortcut for playing Fortnite via Cloud Gaming on Win7."""
    if os.name != "nt":
        return False, "Shortcuts only work on Windows."
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    url_file = os.path.join(desktop, f"{label}.url")
    with open(url_file, "w", encoding="utf-8") as f:
        f.write("[InternetShortcut]\n")
        f.write(f"URL={url}\n")
    return True, url_file


class VideoGamePatchesPanel(ttk.Frame):
    """Tab 7: Dedicated Video Game Patches (Epic Games Launcher, Fortnite, Steam & Runtimes)."""

    def __init__(self, parent, on_run_action=None, on_scan_exe=None, on_vxkex_changed=None):
        super().__init__(parent, padding=8)
        self.on_run_action = on_run_action
        self.on_scan_exe = on_scan_exe
        self.on_vxkex_changed = on_vxkex_changed

        ttk.Label(
            self,
            text="Dedicated Windows 7 game launcher patches — fix Epic Games Launcher errors (like NtFlushBuffersFileEx in kxnt), Steam, and Fortnite play options.",
            style="Muted.TLabel",
            wraplength=1040,
        ).pack(anchor="w", pady=(0, 6))

        # Sub-tabs inside Video Game Patches
        sub = ttk.Notebook(self)
        sub.pack(fill="both", expand=True)

        self.epic_tab = ttk.Frame(sub, padding=8)
        self.steam_tab = ttk.Frame(sub, padding=8)
        sub.add(self.epic_tab, text="Epic Games Launcher & Fortnite Patches")
        sub.add(self.steam_tab, text="Steam & PC Gaming Essentials")

        self._build_epic_tab()
        self._build_steam_tab()

    # ------------------------------------------------------------------
    # Sub-Tab 1: Epic Games Launcher & Fortnite Patches
    # ------------------------------------------------------------------
    def _build_epic_tab(self):
        # Live kxnt.dll Diagnostic Banner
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

        # Main 2-column action cards
        grid = ttk.Frame(self.epic_tab)
        grid.pack(fill="x", pady=(0, 8))
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        # Card A: Fix Epic Games Launcher Error (NtFlushBuffersFileEx / WebView2)
        c1 = tk.Frame(grid, bg=PALETTE["card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
        c1.grid(row=0, column=0, sticky="nsew", padx=(0, 6), pady=4)
        tk.Label(c1, text="EPIC GAMES LAUNCHER PATCH", bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(c1, text="Fix 'NtFlushBuffersFileEx not found in kxnt' & Launch Issues", bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=460, justify="left").pack(anchor="w", pady=(2, 4))
        tk.Label(
            c1,
            text=(
                "1. Upgrade VxKex to VxKex NEXT (updates kxnt.dll with newer Windows 10/11 APIs).\n"
                "2. Install WebView2 v109 (.exe) so Epic's sign-in window opens.\n"
                "3. Auto-Patch EpicGamesLauncher.exe + EpicWebHelper.exe with Win10 Strong Spoof & Win7 shortcut (-opengl)."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        b1 = tk.Frame(c1, bg=PALETTE["card"])
        b1.pack(fill="x", pady=(0, 4))
        ttk.Button(b1, text="1. Upgrade to VxKex NEXT", style="Primary.TButton", command=lambda: self._trigger("vxkex_next")).pack(side="left", padx=(0, 4))
        ttk.Button(b1, text="2. Install WebView2 v109", style="Cyan.TButton", command=lambda: self._trigger("webview2_win7")).pack(side="left", padx=4)

        b1b = tk.Frame(c1, bg=PALETTE["card"])
        b1b.pack(fill="x")
        ttk.Button(b1b, text="3. Auto-Patch Epic Games Launcher", style="Green.TButton", command=self.patch_epic_launcher).pack(side="left", padx=(0, 4))
        ttk.Button(b1b, text="Scan Epic EXE", command=self.scan_epic_exe).pack(side="left", padx=4)

        # Card B: Heroic Backup Launcher + Fortnite on Windows 7
        c2 = tk.Frame(grid, bg=PALETTE["card"], padx=12, pady=10, highlightthickness=1, highlightbackground=PALETTE["border"])
        c2.grid(row=0, column=1, sticky="nsew", padx=(6, 0), pady=4)
        tk.Label(c2, text="FORTNITE & EPIC LIBRARY ALTERNATIVES", bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
        tk.Label(c2, text="Play Epic Games Library & Fortnite on Windows 7", bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=460, justify="left").pack(anchor="w", pady=(2, 4))
        tk.Label(
            c2,
            text=(
                "• Epic Games Library (GTA V, single-player & older games): If Epic's Dec 2026 launcher update still blocks Win7, "
                "Heroic Games Launcher signs into your real Epic account and runs your library cleanly.\n"
                "• Fortnite: Easy Anti-Cheat's kernel driver blocks native Win7 matches, so play Fortnite full-screen on Win7 via free Xbox Cloud Gaming or GeForce NOW."
            ),
            bg=PALETTE["card"],
            fg=PALETTE["text"],
            font=("Segoe UI", 8),
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(0, 8))

        b2 = tk.Frame(c2, bg=PALETTE["card"])
        b2.pack(fill="x", pady=(0, 4))
        ttk.Button(b2, text="Install Heroic Games Launcher", style="Cyan.TButton", command=lambda: self._trigger("heroic_launcher")).pack(side="left", padx=(0, 4))
        ttk.Button(b2, text="Official VxKex 1.2.3+", command=lambda: self._trigger("vxkex_latest")).pack(side="left", padx=4)

        b2b = tk.Frame(c2, bg=PALETTE["card"])
        b2b.pack(fill="x")
        ttk.Button(b2b, text="Play Fortnite Free (Xbox Cloud)", style="Green.TButton", command=self.launch_fortnite_xcloud).pack(side="left", padx=(0, 4))
        ttk.Button(b2b, text="Play Fortnite (GeForce NOW)", command=self.launch_fortnite_gfn).pack(side="left", padx=4)

        # Log output for Game Patcher
        log_frame = ttk.LabelFrame(self.epic_tab, text="Epic Games & Fortnite Patcher Log", padding=6)
        log_frame.pack(fill="both", expand=True)
        self.game_log = tk.Text(log_frame, wrap="word", height=9)
        style_text_widget(self.game_log, mono=True)
        vsb = ttk.Scrollbar(log_frame, orient="vertical", command=self.game_log.yview)
        self.game_log.configure(yscrollcommand=vsb.set)
        self.game_log.pack(side="left", fill="both", expand=True)
        vsb.pack(side="right", fill="y")

        self.refresh_epic_status()

    def _log(self, msg, tag=None):
        self.game_log.insert("end", msg + "\n", tag or "")
        self.game_log.see("end")

    def _trigger(self, action_id):
        if callable(self.on_run_action):
            self.on_run_action(action_id)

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
            self._log("[INFO] Epic Games Launcher not found in default Program Files yet. You can still browse for it when patching.", "muted")

    def patch_epic_launcher(self):
        if not is_admin():
            messagebox.showerror("Admin Needed", "Right-click Rabbit's Patcher and choose 'Run as administrator' to apply game launcher patches.")
            return

        exes = find_epic_binaries()
        if not exes:
            picked = filedialog.askopenfilename(
                title="Locate EpicGamesLauncher.exe",
                filetypes=[("EpicGamesLauncher.exe", "*.exe")],
            )
            if not picked:
                return
            exes = [os.path.normpath(picked)]

        diag = check_kxnt_ntflush_support()
        if not (diag["x64_has_ntflush"] or diag["x86_has_ntflush"]):
            if messagebox.askyesno(
                "Upgrade VxKex First?",
                "Your installed VxKex (kxnt.dll) is missing NtFlushBuffersFileEx, which is what caused your EpicGamesLauncher.exe popup.\n\n"
                "Download & install VxKex NEXT right now first? (Recommended! Click No to still apply the Epic VxKex profiles now.)",
            ):
                self._trigger("vxkex_next")
                return

        applied = 0
        main_epic = None
        for p in exes:
            bn = os.path.basename(p)
            save_vxkex_profile(
                exe_name=bn,
                spoof=4,       # Windows 10 (most stable for Epic & WebView2)
                strong=True,
                no_child=False,
                no_ash=False,
                filter_path=p,
            )
            self._log(f"[OK] Enabled VxKex Win10 Strong Spoof on: {p}", "ok")
            applied += 1
            if bn.lower() == "epicgameslauncher.exe":
                if main_epic is None or "win64" in p.lower():
                    main_epic = p

        shortcut_msg = ""
        if main_epic:
            ok_s, res_s = create_win7_epic_shortcut(main_epic)
            if ok_s:
                self._log(f"[OK] Created Win7-safe Desktop shortcut (-opengl -SkipBuildPatchPrereq): {res_s}", "ok")
                shortcut_msg = "\n\nAlso added 'Epic Games Launcher (Win7 Patched)' to your Desktop with safe OpenGL flags!"
            else:
                self._log(f"[WARN] Could not create Desktop shortcut: {res_s}", "warn")

        if callable(self.on_vxkex_changed):
            self.on_vxkex_changed()

        messagebox.showinfo(
            "Epic Games Launcher Patched!",
            f"Applied Windows 10 compatibility settings to {applied} Epic Games Launcher file(s).{shortcut_msg}\n\n"
            "Make sure you also ran '1. Upgrade to VxKex NEXT' and '2. Install WebView2 v109'!",
        )

    def scan_epic_exe(self):
        exes = find_epic_binaries()
        target = None
        for p in exes:
            if os.path.basename(p).lower() == "epicgameslauncher.exe":
                target = p
                if "win64" in p.lower():
                    break
        if not target:
            target = filedialog.askopenfilename(title="Pick EpicGamesLauncher.exe to Deep Scan", filetypes=[("EXE Files", "*.exe")])
        if target and callable(self.on_scan_exe):
            self.on_scan_exe(target)

    def launch_fortnite_xcloud(self):
        url = "https://www.xbox.com/en-US/play/games/fortnite/BT5P2X999VH2"
        ok, path = create_cloud_fortnite_shortcut(url, "Play Fortnite on Win7 (Xbox Cloud Free)")
        if ok:
            self._log(f"[OK] Saved Desktop shortcut: {path}", "ok")
        webbrowser.open(url)
        self._log("[WEB] Opened Fortnite on Xbox Cloud Gaming (works in Supermium / r3dfox on Windows 7!).", "cyan")

    def launch_fortnite_gfn(self):
        url = "https://play.geforcenow.com/"
        ok, path = create_cloud_fortnite_shortcut(url, "Play Fortnite on Win7 (GeForce NOW)")
        if ok:
            self._log(f"[OK] Saved Desktop shortcut: {path}", "ok")
        webbrowser.open(url)
        self._log("[WEB] Opened NVIDIA GeForce NOW (works in Supermium / r3dfox on Windows 7!).", "cyan")

    # ------------------------------------------------------------------
    # Sub-Tab 2: Steam & PC Gaming Essentials
    # ------------------------------------------------------------------
    def _build_steam_tab(self):
        grid = ttk.Frame(self.steam_tab)
        grid.pack(fill="both", expand=True)
        grid.columnconfigure(0, weight=1)
        grid.columnconfigure(1, weight=1)

        cards = [
            (
                "STEAM ON WINDOWS 7",
                "Auto-Patch Steam Client for Windows 7 (VxKex NEXT)",
                "Finds steam.exe and steamwebhelper.exe on your PC and enables Windows 10 compatibility mode (pair with VxKex NEXT 1.2.3.2464+ which specifically fixed Steam on Windows 7).",
                "Auto-Patch Steam Now",
                self.patch_steam,
                "Green.TButton",
            ),
            (
                "ESSENTIAL GAME GRAPHICS",
                "DirectX 9/10/11 Runtime Pack (June 2010)",
                "Installs d3dx9_43.dll, xinput1_3.dll, and xaudio2_7.dll — required by hundreds of PC games and launchers.",
                "Download & Install DirectX",
                lambda: self._trigger("directx_2010"),
                "Cyan.TButton",
            ),
            (
                "ESSENTIAL GAME LIBRARIES",
                "Visual C++ All-in-One Pack (2005-2022 x64 & x86)",
                "Installs every Microsoft C++ library in one click so games stop crashing with missing VCRUNTIME140.dll or MSVCP140.dll.",
                "Download & Install VC++ AIO",
                lambda: self._trigger("vcredist_aio"),
                "Cyan.TButton",
            ),
            (
                "MODERN LAUNCHER WEB ENGINE",
                "Microsoft Edge WebView2 Runtime (Win7 v109 .EXE)",
                "Required by Epic Games Launcher, EA App, and modern game store sign-in screens on Windows 7.",
                "Download & Install WebView2",
                lambda: self._trigger("webview2_win7"),
                "Primary.TButton",
            ),
        ]

        for idx, (cat, title, desc, btn_txt, cmd, style_name) in enumerate(cards):
            card = tk.Frame(grid, bg=PALETTE["card"], padx=14, pady=12, highlightthickness=1, highlightbackground=PALETTE["border"])
            card.grid(row=idx // 2, column=idx % 2, sticky="nsew", padx=6, pady=6)
            tk.Label(card, text=cat, bg=PALETTE["card"], fg=PALETTE["crimson"], font=("Segoe UI", 8, "bold")).pack(anchor="w")
            tk.Label(card, text=title, bg=PALETTE["card"], fg=PALETTE["cyan"], font=("Segoe UI", 10, "bold"), wraplength=440, justify="left").pack(anchor="w", pady=(2, 4))
            tk.Label(card, text=desc, bg=PALETTE["card"], fg=PALETTE["text"], font=("Segoe UI", 9), wraplength=440, justify="left").pack(anchor="w", pady=(0, 10))
            ttk.Button(card, text=btn_txt, style=style_name, command=cmd).pack(anchor="e")

    def patch_steam(self):
        if not is_admin():
            messagebox.showerror("Admin Needed", "Run Rabbit's Patcher as Administrator to patch Steam.")
            return
        exes = find_steam_binaries()
        if not exes:
            picked = filedialog.askopenfilename(title="Locate steam.exe", filetypes=[("steam.exe", "*.exe")])
            if not picked:
                return
            exes = [os.path.normpath(picked)]
        for p in exes:
            save_vxkex_profile(
                exe_name=os.path.basename(p),
                spoof=4,
                strong=True,
                no_child=False,
                no_ash=False,
                filter_path=p,
            )
        if callable(self.on_vxkex_changed):
            self.on_vxkex_changed()
        messagebox.showinfo(
            "Steam Patched!",
            f"Enabled VxKex Windows 10 mode on {len(exes)} Steam executable(s)!\n\n"
            "Tip: Make sure you upgraded to VxKex NEXT (in the Epic Games tab) since VxKex NEXT 1.2.3.2464+ includes the Steam Win7 crash fix.",
        )

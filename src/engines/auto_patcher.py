r"""
Automated Windows 7 Revival Patcher Engine + Self-Installer (Python 3.7 compatible).
- Built-in PC installer (copies single EXE, extracts skull-rabbit icon, creates Desktop/Start/SendTo shortcuts)
- Tracks first-run setup completion cleanly in %APPDATA%\RabbitsWin7Revival
- Streams official Microsoft / GitHub updates over modern TLS 1.3 (requests + certifi)
- Extracts & injects stub_shim_x64.dll / stub_shim_x86.dll directly from INSIDE the single EXE
- Watches Downloads for .msu updates and runs wusa.exe automatically after confirmation
"""
import os
import sys
import json
import re
import time
import shutil
import zipfile
import threading
import subprocess

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0
import webbrowser
# Disable OpenSSL 1.1.1 AVX/AVX2 paths that can crash older Windows 7 CPUs (0xc000001d)
os.environ.setdefault("OPENSSL_ia32cap", "~0x200000200000000")


def _get_http_libs():
    """Lazy-import requests & certifi only when downloading, so the app GUI always opens cleanly."""
    import requests
    import certifi
    return requests, certifi

from src.core.health_scanner import (
    is_admin,
    is_os_64bit,
    apply_tls12_registry_fix,
    update_root_certificates,
    create_restore_point,
)

USER_AGENT = "Rabbits-Win7-Universal-Revival-Patcher/5.4"
APP_EXE_NAME = "RabbitsWin7UniversalRevivalPatcher.exe"


def get_downloads_dir():
    home = os.path.expanduser("~")
    dl = os.path.join(home, "Downloads")
    return dl if os.path.isdir(dl) else home


def get_patch_cache_dir():
    cache = os.path.join(get_downloads_dir(), "RabbitsWin7Patches")
    os.makedirs(cache, exist_ok=True)
    return cache


def get_config_dir():
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    cfg = os.path.join(base, "RabbitsWin7Revival")
    os.makedirs(cfg, exist_ok=True)
    return cfg


def get_setup_state_path():
    return os.path.join(get_config_dir(), "setup_state.json")


def get_install_dir():
    if os.name == "nt":
        pf = os.environ.get("ProgramFiles")
        if pf and is_admin():
            return os.path.join(pf, "RabbitsWin7Revival")
        local = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
        return os.path.join(local, "RabbitsWin7Revival")
    return os.path.join(os.path.expanduser("~"), "RabbitsWin7Revival")


def get_toolkit_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read_setup_state():
    path = get_setup_state_path()
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def is_setup_completed():
    state = read_setup_state()
    if not state.get("installed"):
        return False
    installed_exe = state.get("installed_exe", "")
    # If running frozen on Windows, verify installed file still exists
    if getattr(sys, "frozen", False) and installed_exe:
        return os.path.isfile(installed_exe)
    return True


def mark_setup_completed(installed_exe="", backup_done=False):
    state = read_setup_state()
    state["installed"] = True
    state["installed_exe"] = installed_exe
    state["backup_done"] = bool(backup_done or state.get("backup_done"))
    state["installed_at"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(get_setup_state_path(), "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)


def _find_bundled_file(sub_folder, filename):
    roots = []
    if hasattr(sys, "_MEIPASS"):
        roots.append(os.path.join(sys._MEIPASS, sub_folder))
        roots.append(sys._MEIPASS)
    tk_dir = get_toolkit_dir()
    roots.append(os.path.join(tk_dir, sub_folder))
    roots.append(tk_dir)
    roots.append(os.path.join(os.getcwd(), sub_folder))
    roots.append(os.getcwd())
    for folder in roots:
        cand = os.path.join(folder, filename)
        if os.path.isfile(cand):
            return cand
    return None


def install_patcher_to_pc(log_cb=None):
    """
    Step 2 of the Guided Setup:
    Copies the single EXE cleanly onto the PC, extracts the Rabbit icon,
    and creates Desktop, Start Menu, and Right-Click 'Send To' shortcuts.
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    install_dir = get_install_dir()
    os.makedirs(install_dir, exist_ok=True)
    log(f"  [INSTALL] Install folder: {install_dir}")

    # Extract icon so shortcuts always show the crisp Skull-Rabbit icon
    ico_src = _find_bundled_file("assets", "rabbit_icon.ico")
    ico_dest = os.path.join(install_dir, "rabbit_icon.ico")
    if ico_src and os.path.abspath(ico_src) != os.path.abspath(ico_dest):
        shutil.copy2(ico_src, ico_dest)
        log("  [OK] Installed Rabbit's icon file.")

    # Copy running EXE into the permanent install folder
    if getattr(sys, "frozen", False):
        cur_exe = os.path.abspath(sys.executable)
        dest_exe = os.path.join(install_dir, APP_EXE_NAME)
        if os.path.normcase(cur_exe) != os.path.normcase(dest_exe):
            try:
                shutil.copy2(cur_exe, dest_exe)
                log(f"  [OK] Copied {APP_EXE_NAME} into {install_dir}")
            except Exception as e:
                log(f"  [WARN] Could not copy EXE ({e}); linking to current location instead.")
                dest_exe = cur_exe
        else:
            log("  [OK] Already running from the permanent install folder.")
    else:
        dest_exe = os.path.abspath(sys.argv[0])
        log(f"  [INFO] Source mode detected — linking shortcuts to {dest_exe}")

    if os.name == "nt":
        desktop = os.path.join(os.path.expanduser("~"), "Desktop")
        start_menu = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser("~")),
            "Microsoft", "Windows", "Start Menu", "Programs",
        )
        send_to = os.path.join(
            os.environ.get("APPDATA", os.path.expanduser("~")),
            "Microsoft", "Windows", "SendTo",
        )

        shortcuts = [
            (os.path.join(desktop, "Rabbit's Win7 Revival Patcher.lnk"), "Desktop"),
            (os.path.join(start_menu, "Rabbit's Win7 Revival Patcher.lnk"), "Start Menu"),
            (os.path.join(send_to, "Fix with Rabbit's Win7 Patcher.lnk"), "Right-Click Send To Menu"),
        ]
        icon_loc = ico_dest if os.path.isfile(ico_dest) else dest_exe

        for lnk_path, label in shortcuts:
            try:
                os.makedirs(os.path.dirname(lnk_path), exist_ok=True)
                ps = (
                    "$w = New-Object -COM WScript.Shell; "
                    f"$s = $w.CreateShortcut('{lnk_path}'); "
                    f"$s.TargetPath = '{dest_exe}'; "
                    f"$s.WorkingDirectory = '{install_dir}'; "
                    f"$s.IconLocation = '{icon_loc}'; "
                    "$s.Description = 'Rabbits Windows 7 Universal Revival Patcher'; "
                    "$s.Save()"
                )
                subprocess.run(
                    ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
                    capture_output=True,
                    text=True,
                    timeout=30,
                )
                log(f"  [OK] Added shortcut to {label}.")
            except Exception as e:
                log(f"  [WARN] Could not add {label} shortcut: {e}")

    mark_setup_completed(installed_exe=dest_exe)
    return True, dest_exe


# Catalog of every automated patch, runtime, and companion app
PATCH_CATALOG = {
    "reg_tls12": {
        "id": "reg_tls12",
        "title": "Turn On Modern Secure Internet (TLS 1.2 Fix)",
        "category": "Built-In Fix",
        "mode": "builtin",
        "plain_desc": (
            "Updates Windows 7's built-in internet security settings so installers, "
            "game launchers, and apps stop failing secure HTTPS connections."
        ),
        "tech_desc": "Applies Microsoft Easy Fix 51044 (WinHTTP DefaultSecureProtocols=0xA00, SChannel TLS 1.1/1.2, .NET SchUseStrongCrypto=1).",
    },
    "root_certs": {
        "id": "root_certs",
        "title": "Update Windows 7 Security Certificates",
        "category": "Built-In Fix",
        "mode": "builtin",
        "plain_desc": (
            "Fetches fresh trusted security certificates straight from Microsoft so "
            "Windows 7 trusts modern websites and new installers."
        ),
        "tech_desc": "Runs certutil -generateSSTFromWU and imports trusted roots into Cert:\\LocalMachine\\Root.",
    },
    "legacy_update": {
        "id": "legacy_update",
        "title": "Legacy Update (Fixes Windows 7 Update & Missing Patches)",
        "category": "Core Windows 7 Update",
        "mode": "github_release",
        "repo": "LegacyUpdate/LegacyUpdate",
        "asset_keywords": [".exe"],
        "exclude_keywords": ["arm", "pdb", "symbols"],
        "install_args": [],
        "fallback_url": "https://legacyupdate.net/",
        "plain_desc": (
            "Brings Windows 7's built-in Windows Update back to life and installs missing "
            "official Microsoft security & compatibility updates automatically."
        ),
        "tech_desc": "Downloads official LegacyUpdate setup .exe from github.com/LegacyUpdate/LegacyUpdate and launches it.",
    },
    "vcredist_aio": {
        "id": "vcredist_aio",
        "title": "Visual C++ All-in-One Pack (Fixes Most Missing DLL Errors)",
        "category": "Essential App Libraries",
        "mode": "github_release",
        "repo": "abbodi1406/vcredist",
        "asset_keywords": ["x86_x64", ".zip"],
        "alt_keywords": ["x86_x64", ".exe"],
        "exclude_keywords": ["arm64", "x86.zip"],
        "install_args": ["/y"],
        "fallback_url": "https://github.com/abbodi1406/vcredist/releases",
        "plain_desc": (
            "Installs every Microsoft Visual C++ pack (2005-2022, both 32-bit & 64-bit) plus Universal CRT in one click. "
            "Fixes VCRUNTIME140.dll, MSVCP140.dll, and api-ms-win-crt errors."
        ),
        "tech_desc": "Downloads abbodi1406 VisualCppRedist_AIO_x86_x64, extracts if zipped, and runs with /y.",
    },
    "vxkex_latest": {
        "id": "vxkex_latest",
        "title": "VxKex Official Engine v1.2.3+ (Lets Win10/11 Apps Run on Win7)",
        "category": "Windows 10/11 Compatibility",
        "mode": "github_release",
        "repo": "i486/VxKex",
        "asset_keywords": ["release", ".exe"],
        "alt_keywords": ["setup", ".exe"],
        "exclude_keywords": ["debug", "source", "src", "pdb", "7z"],
        "install_args": [],
        "fallback_url": "https://github.com/i486/VxKex/releases",
        "plain_desc": (
            "Installs or updates official VxKex (Release build) so modern apps, browsers, and launchers "
            "made for Windows 10 or 11 can run smoothly on Windows 7."
        ),
        "tech_desc": "Downloads latest Release KexSetup .exe from github.com/i486/VxKex/releases and launches setup.",
    },
    "vxkex_next": {
        "id": "vxkex_next",
        "title": "VxKex NEXT Engine (Latest Community Build — Best for Epic, Steam & Games)",
        "category": "Video Game Patches",
        "mode": "github_release",
        "repo": "YuZhouRen86/VxKex-NEXT",
        "asset_keywords": ["release", ".exe"],
        "alt_keywords": ["kexsetup", ".exe"],
        "exclude_keywords": ["debug", "source", "src", "pdb", "7z"],
        "install_args": [],
        "fallback_url": "https://github.com/YuZhouRen86/VxKex-NEXT/releases",
        "plain_desc": (
            "Upgrades VxKex to VxKex NEXT (Release build), which fixes Steam, Chromium, 32-bit/64-bit "
            "propagation bugs, and newer Windows 10/11 APIs in kxnt.dll. Keep your settings checked if updating!"
        ),
        "tech_desc": "Downloads latest KexSetup_Release_*.exe from github.com/YuZhouRen86/VxKex-NEXT/releases.",
    },
    "heroic_launcher": {
        "id": "heroic_launcher",
        "title": "Heroic Games Launcher (Lightweight Epic Games & GOG Client for Win7)",
        "category": "Video Game Patches",
        "mode": "github_release",
        "repo": "Heroic-Games-Launcher/HeroicGamesLauncher",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm64", "blockmap", "portable", ".dmg", ".appimage"],
        "install_args": [],
        "fallback_url": "https://github.com/Heroic-Games-Launcher/HeroicGamesLauncher/releases",
        "plain_desc": (
            "Open-source launcher that signs straight into your real Epic Games & GOG accounts and downloads/plays "
            "your Epic Games library cleanly on Windows 7 + VxKex when Epic's official launcher won't cooperate."
        ),
        "tech_desc": "Downloads official Windows Setup .exe from github.com/Heroic-Games-Launcher/HeroicGamesLauncher.",
    },
    "dotnet_48": {
        "id": "dotnet_48",
        "title": "Microsoft .NET Framework 4.8 (Needed by Many Modern Tools)",
        "category": "Essential App Libraries",
        "mode": "direct_exe",
        "url": "https://go.microsoft.com/fwlink/?LinkId=2088631",
        "filename": "ndp48-x86-x64-allos-enu.exe",
        "install_args": ["/passive", "/norestart"],
        "fallback_url": "https://support.microsoft.com/en-us/topic/microsoft-net-framework-4-8-offline-installer-for-windows-9d23f658-3b97-68ab-d013-aa3c3e7495e0",
        "plain_desc": (
            "Installs Microsoft's .NET Framework 4.8 so newer Windows programs stop crashing with error 0xc0000135."
        ),
        "tech_desc": "Downloads official Microsoft ndp48-x86-x64-allos-enu.exe and runs with /passive /norestart.",
    },
    "directx_2010": {
        "id": "directx_2010",
        "title": "DirectX Game & Graphics Pack (June 2010)",
        "category": "Graphics & Games",
        "mode": "direct_dx",
        "url": "https://download.microsoft.com/download/8/4/A/84A35BF1-DAFE-4AE8-82AF-AD2AE20B6B14/directx_Jun2010_redist.exe",
        "filename": "directx_Jun2010_redist.exe",
        "fallback_url": "https://www.microsoft.com/en-us/download/details.aspx?id=8109",
        "plain_desc": (
            "Installs official Microsoft DirectX files (d3dx9_43.dll, xinput1_3.dll) required by games and media apps."
        ),
        "tech_desc": "Downloads directx_Jun2010_redist.exe, unpacks silently, and runs DXSETUP.exe /silent.",
    },
    "supermium_browser": {
        "id": "supermium_browser",
        "title": "Supermium Web Browser (Modern Chrome Made for Windows 7)",
        "category": "Modern Browsers",
        "mode": "github_release",
        "repo": "win32ss/supermium",
        "asset_keywords": ["setup", ".exe"],
        "arch_aware": True,
        "exclude_keywords": ["mini", "pdb", "symbols", ".7z"],
        "install_args": [],
        "fallback_url": "https://github.com/win32ss/supermium/releases",
        "plain_desc": (
            "A modern, actively updated Chrome-based browser built specifically for Windows 7. Works with all modern websites and extensions."
        ),
        "tech_desc": "Downloads latest matching x64/x86 Supermium setup .exe from github.com/win32ss/supermium.",
    },
    "r3dfox_browser": {
        "id": "r3dfox_browser",
        "title": "r3dfox Web Browser (Modern Firefox Made for Windows 7)",
        "category": "Modern Browsers",
        "mode": "github_release",
        "repo": "Eclipse-Community/r3dfox",
        "asset_keywords": ["installer", ".exe"],
        "alt_keywords": ["setup", ".exe"],
        "arch_aware": True,
        "exclude_keywords": ["esr", "portable", ".zip", ".7z"],
        "install_args": [],
        "fallback_url": "https://github.com/Eclipse-Community/r3dfox/releases",
        "plain_desc": (
            "A modern, fast Firefox-based browser maintained specifically for Windows 7 with full TLS 1.3 and add-on support."
        ),
        "tech_desc": "Downloads latest matching x64/x86 r3dfox installer .exe from github.com/Eclipse-Community/r3dfox.",
    },
    "webview2_win7": {
        "id": "webview2_win7",
        "title": "Microsoft Edge WebView2 Runtime (Win7 v109 — Needed for Epic Games Launcher)",
        "category": "Essential App Libraries",
        "mode": "direct_arch_exe",
        "urls_x64": [
            "https://github.com/westinyang/WebView2RuntimeArchive/releases/download/109.0.1518.78/MicrosoftEdgeWebView2RuntimeInstallerX64.exe",
            "https://github.com/aedancullen/webview2-evergreen-standalone-installer-archive/releases/download/109.0.1518.78/MicrosoftEdgeWebView2RuntimeInstallerX64.exe",
            "https://go.microsoft.com/fwlink/p/?LinkId=2124703",
        ],
        "urls_x86": [
            "https://github.com/westinyang/WebView2RuntimeArchive/releases/download/109.0.1518.78/MicrosoftEdgeWebView2RuntimeInstallerX86.exe",
            "https://go.microsoft.com/fwlink/p/?LinkId=2124703",
        ],
        "filename_x64": "MicrosoftEdgeWebView2RuntimeInstallerX64.exe",
        "filename_x86": "MicrosoftEdgeWebView2RuntimeInstallerX86.exe",
        "install_args": ["/silent", "/install"],
        "fallback_url": "https://github.com/westinyang/WebView2RuntimeArchive/releases/tag/109.0.1518.78",
        "plain_desc": (
            "Installs the final official Windows 7 Microsoft Edge WebView2 Runtime (v109) "
            "using the real Microsoft .EXE installer — fixes Epic Games Launcher without messing with CAB files!"
        ),
        "tech_desc": "Downloads Microsoft-signed WebView2 v109 standalone installer (or official Evergreen Bootstrapper) and runs /silent /install.",
    },
    "kb4490628": {
        "id": "kb4490628",
        "title": "Windows Update Helper Patch (Microsoft KB4490628)",
        "category": "Microsoft Update",
        "mode": "direct_msu",
        "kb": "KB4490628",
        "urls_x64": [
            "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/secu/2019/03/windows6.1-kb4490628-x64_d3de52d6987f7c8bdc2c015dca69eac96047c76e.msu",
            "https://catalog.s.download.windowsupdate.com/c/msdownload/update/software/secu/2019/03/windows6.1-kb4490628-x64_d3de52d6987f7c8bdc2c015dca69eac96047c76e.msu",
        ],
        "urls_x86": [
            "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/secu/2019/03/windows6.1-kb4490628-x86_3cdb3df55b9cd7ef7fcb24fc4e237ea287ad0992.msu",
            "https://catalog.s.download.windowsupdate.com/c/msdownload/update/software/secu/2019/03/windows6.1-kb4490628-x86_3cdb3df55b9cd7ef7fcb24fc4e237ea287ad0992.msu",
        ],
        "plain_desc": "Automatically fetches Microsoft KB4490628 live from Microsoft Update Catalog and installs it via DISM.",
        "tech_desc": "Downloads Windows6.1-KB4490628 .msu via live Microsoft Update Catalog lookup + DISM /Online /Add-Package.",
    },
    "kb4474419": {
        "id": "kb4474419",
        "title": "Modern Installer & Driver Trust Patch (Microsoft KB4474419)",
        "category": "Microsoft Update",
        "mode": "direct_msu",
        "kb": "KB4474419",
        "urls_x64": [
            "https://catalog.s.download.windowsupdate.com/c/msdownload/update/software/secu/2019/09/windows6.1-kb4474419-v3-x64_b5614c6cea5cb4e198717789633dca16308ef79c.msu",
            "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/secu/2019/09/windows6.1-kb4474419-v3-x64_b5614c6cea5cb4e198717789633dca16308ef79c.msu",
        ],
        "urls_x86": [
            "https://catalog.s.download.windowsupdate.com/c/msdownload/update/software/secu/2019/09/windows6.1-kb4474419-v3-x86_0f687d50402790f340087c576886501b3223bec6.msu",
            "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/secu/2019/09/windows6.1-kb4474419-v3-x86_0f687d50402790f340087c576886501b3223bec6.msu",
        ],
        "plain_desc": "Automatically fetches Microsoft KB4474419 live from Microsoft Update Catalog so Windows 7 trusts modern SHA-256 installers & drivers.",
        "tech_desc": "Downloads Windows6.1-KB4474419-v3 .msu via live Microsoft Update Catalog lookup + DISM /Online /Add-Package.",
    },
    "kb3063858": {
        "id": "kb3063858",
        "title": "Modern App Loader Patch (Microsoft KB3063858)",
        "category": "Microsoft Update",
        "mode": "direct_msu",
        "kb": "KB3063858",
        "fallback_kbs": ["KB3126587", "KB2533623"],
        "urls_x64": [],
        "urls_x86": [],
        "plain_desc": "Automatically looks up live Microsoft KB3063858 (or KB3126587) from Microsoft Update Catalog and installs it — fixes Error 87 & VxKex.",
        "tech_desc": "Queries live Microsoft Update Catalog for KB3063858 / KB3126587 .msu and installs via DISM /Online /Add-Package.",
    },
    "kb4019990": {
        "id": "kb4019990",
        "title": "Modern Graphics Shader Patch (Microsoft KB4019990)",
        "category": "Microsoft Update",
        "mode": "direct_msu",
        "kb": "KB4019990",
        "urls_x64": [],
        "urls_x86": [
            "https://catalog.s.download.windowsupdate.com/d/msdownload/update/software/updt/2017/05/windows6.1-kb4019990-x86_1365fb557d5e5917cbf59b507eac066ad89ea3f7.msu",
        ],
        "plain_desc": "Automatically fetches official d3dcompiler_47.dll (KB4019990) live from Microsoft Update Catalog and installs it via DISM.",
        "tech_desc": "Queries live Microsoft Update Catalog for Windows6.1-KB4019990 .msu and installs via DISM /Online /Add-Package.",
    },
    "steamcmd": {
        "id": "steamcmd",
        "title": "Valve SteamCMD (Backup Steam Game Downloader for Windows 7)",
        "category": "Video Game Patches",
        "mode": "direct_zip_tool",
        "url": "https://steamcdn-a.akamaihd.net/client/installer/steamcmd.zip",
        "filename": "steamcmd.zip",
        "tool_folder": "SteamCMD",
        "main_exe": "steamcmd.exe",
        "fallback_url": "https://developer.valvesoftware.com/wiki/SteamCMD",
        "plain_desc": (
            "Official Valve command-line tool that downloads and updates your Steam games on Windows 7 "
            "even if the graphical Steam client ever refuses to connect."
        ),
        "tech_desc": "Downloads steamcmd.zip from Valve CDN, extracts to Downloads\\RabbitsWin7Patches\\SteamCMD, and launches steamcmd.exe.",
    },
    "prism_launcher": {
        "id": "prism_launcher",
        "title": "Prism Launcher (Best Modern Minecraft Launcher for Windows 7)",
        "category": "Video Game Patches",
        "mode": "github_release",
        "repo": "PrismLauncher/PrismLauncher",
        "asset_keywords": ["windows", "legacy", "setup", ".exe"],
        "alt_keywords": ["windows", "msvc", "setup", ".exe"],
        "arch_aware": True,
        "exclude_keywords": ["arm64", "portable", ".zip", ".sig", "qt6"],
        "install_args": [],
        "fallback_url": "https://github.com/PrismLauncher/PrismLauncher/releases",
        "plain_desc": (
            "Fast, ad-free Minecraft launcher (supports official Microsoft/Minecraft accounts, Forge, Fabric & modpacks) "
            "with a dedicated Windows 7 legacy build."
        ),
        "tech_desc": "Downloads official PrismLauncher Windows Legacy (Qt5/Win7) Setup .exe from github.com/PrismLauncher/PrismLauncher.",
    },
    "playnite": {
        "id": "playnite",
        "title": "Playnite (All-in-One Game Library for Steam, Epic, GOG, Xbox & EA)",
        "category": "Video Game Patches",
        "mode": "github_release",
        "repo": "JosefNemec/Playnite",
        "asset_keywords": [".exe"],
        "exclude_keywords": ["portable", ".7z", ".zip", "sdk"],
        "install_args": [],
        "fallback_url": "https://github.com/JosefNemec/Playnite/releases",
        "plain_desc": (
            "Clean, lightweight open-source game library that brings all your Steam, Epic, GOG, EA, Ubisoft, "
            "and emulator games together under one fast Windows 7 interface."
        ),
        "tech_desc": "Downloads official Playnite installer .exe from github.com/JosefNemec/Playnite/releases.",
    },
    "vigembus": {
        "id": "vigembus",
        "title": "ViGEmBus Controller Driver (Virtual Xbox 360 / DualShock 4 Support)",
        "category": "Video Game Patches",
        "mode": "github_release",
        "repo": "nefarius/ViGEmBus",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm64", "pdb", "symbols"],
        "install_args": [],
        "fallback_url": "https://github.com/nefarius/ViGEmBus/releases",
        "plain_desc": (
            "Signed open-source controller driver needed by PlayStation, Switch, and third-party gamepads "
            "to work seamlessly as Xbox controllers in Windows 7 games and Xbox Cloud Gaming."
        ),
        "tech_desc": "Downloads official signed ViGEmBus_Setup .exe from github.com/nefarius/ViGEmBus/releases.",
    },
    "xbox_controller_drv": {
        "id": "xbox_controller_drv",
        "title": "Xbox One & Xbox Series X|S USB Controller Driver Patch (Windows 7)",
        "category": "Video Game Patches",
        "mode": "xbox_drv_patch",
        "plain_desc": (
            "Downloads Microsoft's official Windows 7 Xbox One Controller driver from Microsoft Update Catalog, "
            "unpacks it, and automatically patches xb1usb.inf so BOTH Xbox One and Xbox Series X|S controllers work over USB!"
        ),
        "tech_desc": "Fetches Microsoft Xbox One Controller (DFU) .cab, expands it, adds USB\\VID_045E&PID_0B12 to xb1usb.inf, and opens driver folder.",
    },
    "mas_tsforge": {
        "id": "mas_tsforge",
        "title": "MAS — TSforge Activator (Permanent Win7 BIOS & UEFI + ESU)",
        "category": "Activation & Revival",
        "mode": "direct_script",
        "sub_folder": "MAS",
        "filename": "MAS_AIO.cmd",
        "urls": [
            "https://raw.githubusercontent.com/massgravel/Microsoft-Activation-Scripts/master/MAS/All-In-One-Version-KL/MAS_AIO.cmd",
            "https://get.activated.win",
        ],
        "fallback_url": "https://github.com/massgravel/Microsoft-Activation-Scripts",
        "plain_desc": (
            "Modern open-source replacement for Daz Loader (v3.14). Permanently activates Windows 7 offline on BOTH "
            "Legacy BIOS and modern UEFI/GPT PCs (using TSforge) and unlocks Extended Security Updates (ESU)."
        ),
        "tech_desc": "Downloads official MAS_AIO.cmd from massgravel/Microsoft-Activation-Scripts and runs it outside %TEMP%.",
    },
    "zeropatch_agent": {
        "id": "zeropatch_agent",
        "title": "0patch Agent (Live 0-Day Security Micropatches for Win7 til 2028)",
        "category": "Security & Privacy",
        "mode": "direct_exe",
        "url": "https://dist.0patch.com/download/latestagent",
        "filename": "0patchInstaller.msi",
        "install_args": [],
        "fallback_url": "https://0patch.com/",
        "plain_desc": (
            "Installs tiny, rebootless security micropatches that protect Windows 7 against new 0-day threats "
            "through at least January 2028 (free account registration inside the app)."
        ),
        "tech_desc": "Downloads official latest 0patchInstaller.msi directly from dist.0patch.com and launches msiexec.",
    },
    "winaero_tweaker": {
        "id": "winaero_tweaker",
        "title": "Winaero Tweaker (All-in-One Windows 7 Customization Suite)",
        "category": "Desktop & Visuals",
        "mode": "direct_zip_tool",
        "url": "https://winaero.com/downloads/winaerotweaker.zip",
        "filename": "winaerotweaker.zip",
        "tool_folder": "WinaeroTweaker",
        "main_exe": "WinaeroTweaker",
        "fallback_url": "https://winaero.com/winaero-tweaker/",
        "plain_desc": (
            "Unlocks hundreds of hidden Windows 7 tweaks — Aero border size, custom fonts, right-click menus, "
            "classic UI controls, and extra speed/privacy switches."
        ),
        "tech_desc": "Downloads official winaerotweaker.zip from winaero.com, extracts, and launches the setup .exe.",
    },
    "open_shell": {
        "id": "open_shell",
        "title": "Open-Shell (Classic Shell Reborn — Start Menu & Explorer Mod)",
        "category": "Desktop & Visuals",
        "mode": "github_release",
        "repo": "Open-Shell/Open-Shell-Menu",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm", "pdb", "source"],
        "install_args": [],
        "fallback_url": "https://github.com/Open-Shell/Open-Shell-Menu/releases",
        "plain_desc": (
            "Upgrades Windows 7's Start Menu and File Explorer with custom Start buttons, classic toolbars, "
            "and exact folder sizes right in the Explorer status bar."
        ),
        "tech_desc": "Downloads latest OpenShellSetup .exe from github.com/Open-Shell/Open-Shell-Menu.",
    },
    "taskbar_tweaker": {
        "id": "taskbar_tweaker",
        "title": "7+ Taskbar Tweaker (Must-Have Windows 7 Taskbar Mod)",
        "category": "Desktop & Visuals",
        "mode": "direct_exe",
        "url": "https://ramensoftware.com/downloads/7tt_setup.exe",
        "filename": "7tt_setup.exe",
        "install_args": [],
        "fallback_url": "https://ramensoftware.com/7-plus-taskbar-tweaker",
        "plain_desc": (
            "Adds scroll-wheel volume over the taskbar, middle-click to close windows, drag-reorder inside grouped tabs, "
            "and full control over Windows 7 taskbar grouping."
        ),
        "tech_desc": "Downloads official 7tt_setup.exe directly from ramensoftware.com and starts installer.",
    },
    "rainmeter_win7": {
        "id": "rainmeter_win7",
        "title": "Rainmeter 4.5.28 (Final Native Win7 Desktop HUD & Widgets)",
        "category": "Desktop & Visuals",
        "mode": "github_release",
        "repo": "rainmeter/rainmeter",
        "tag": "v4.5.28.3936",
        "asset_keywords": [".exe"],
        "exclude_keywords": ["pdb", "source"],
        "install_args": [],
        "fallback_url": "https://github.com/rainmeter/rainmeter/releases/tag/v4.5.28.3936",
        "plain_desc": (
            "Adds sleek cyberpunk HUD meters, live CPU/RAM/disk monitors, clocks, and audio visualizers to your Windows 7 "
            "Desktop (pinned to v4.5.28 since Rainmeter 5.0 dropped Windows 7!)."
        ),
        "tech_desc": "Downloads Rainmeter 4.5.28 (last native Win7 release) from github.com/rainmeter/rainmeter.",
    },
    "everything_search": {
        "id": "everything_search",
        "title": "Everything Search (Instant 0.1-Second File Finder)",
        "category": "Speed & Control",
        "mode": "direct_arch_exe",
        "urls_x64": ["https://www.voidtools.com/Everything-1.4.1.1032.x64-Setup.exe"],
        "urls_x86": ["https://www.voidtools.com/Everything-1.4.1.1032.x86-Setup.exe"],
        "filename_x64": "Everything-1.4.1.1032.x64-Setup.exe",
        "filename_x86": "Everything-1.4.1.1032.x86-Setup.exe",
        "install_args": [],
        "fallback_url": "https://www.voidtools.com/downloads/",
        "plain_desc": (
            "Finds any file or folder across a 1 TB drive in milliseconds using almost zero RAM — "
            "massively faster than Windows 7's slow built-in search."
        ),
        "tech_desc": "Downloads Voidtools Everything 1.4.1.1032 native x64/x86 Setup .exe.",
    },
    "autoruns_sysinternals": {
        "id": "autoruns_sysinternals",
        "title": "Microsoft Sysinternals Autoruns (Master Startup & Service Killer)",
        "category": "Speed & Control",
        "mode": "direct_zip_tool",
        "url": "https://download.sysinternals.com/files/Autoruns.zip",
        "filename": "Autoruns.zip",
        "tool_folder": "Sysinternals_Autoruns",
        "main_exe": "Autoruns64.exe" if is_os_64bit() else "Autoruns.exe",
        "fallback_url": "https://learn.microsoft.com/en-us/sysinternals/downloads/autoruns",
        "plain_desc": (
            "Shows every hidden startup program, scheduled task, driver, and background service on Windows 7 "
            "so you can uncheck bloatware and speed up boot time."
        ),
        "tech_desc": "Downloads official Autoruns.zip from download.sysinternals.com, extracts, and launches Autoruns.",
    },
    "system_informer": {
        "id": "system_informer",
        "title": "System Informer (Task Manager on Steroids — Formerly Process Hacker)",
        "category": "Speed & Control",
        "mode": "github_release",
        "repo": "winsiderss/systeminformer",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": ["bin", ".zip"],
        "exclude_keywords": ["arm64", "pdb", "sdk", "symbols"],
        "install_args": [],
        "fallback_url": "https://github.com/winsiderss/systeminformer/releases",
        "plain_desc": (
            "Deep real-time process, DLL, disk, and network monitor — see which file is locking a folder, "
            "inspect loaded DLLs, and force-kill frozen programs instantly."
        ),
        "tech_desc": "Downloads latest official System Informer release from github.com/winsiderss/systeminformer.",
    },
    "shellexview": {
        "id": "shellexview",
        "title": "NirSoft ShellExView (Clean Up Bloated Right-Click Menus)",
        "category": "Speed & Control",
        "mode": "direct_arch_zip",
        "url_x64": "https://www.nirsoft.net/utils/shexview-x64.zip",
        "url_x86": "https://www.nirsoft.net/utils/shexview.zip",
        "filename_x64": "shexview-x64.zip",
        "filename_x86": "shexview.zip",
        "tool_folder": "NirSoft_ShellExView",
        "main_exe": "shexview.exe",
        "fallback_url": "https://www.nirsoft.net/utils/shexview.html",
        "plain_desc": (
            "Lightweight portable tool that lets you disable slow or broken right-click menu entries added "
            "by third-party apps so Windows Explorer stays snappy."
        ),
        "tech_desc": "Downloads official NirSoft shexview zip (x64/x86), extracts, and runs shexview.exe.",
    },
    "bleachbit_win7": {
        "id": "bleachbit_win7",
        "title": "BleachBit 4.7.0 (Ad-Free Win7 Junk & Cache Cleaner)",
        "category": "Speed & Control",
        "mode": "github_release",
        "repo": "bleachbit/bleachbit",
        "tag": "v4.7.0",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["english", ".sig", ".rpm", ".deb"],
        "install_args": [],
        "fallback_url": "https://www.bleachbit.org/download/windows",
        "plain_desc": (
            "Open-source, zero-ad replacement for CCleaner that safely wipes browser caches, temp files, "
            "and junk logs (pinned to v4.7.0 — official legacy Windows 7 edition!)."
        ),
        "tech_desc": "Downloads BleachBit 4.7.0 (Windows 7 supported branch) from github.com/bleachbit/bleachbit.",
    },
    "bcuninstaller_win7": {
        "id": "bcuninstaller_win7",
        "title": "Bulk Crap Uninstaller 5.9 (Deep App & Leftover Wiper for Win7)",
        "category": "Speed & Control",
        "mode": "github_release",
        "repo": "Klocman/Bulk-Crap-Uninstaller",
        "tag": "v5.9",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": ["portable", ".zip"],
        "exclude_keywords": ["arm64", ".sig"],
        "install_args": [],
        "fallback_url": "https://github.com/Klocman/Bulk-Crap-Uninstaller/releases/tag/v5.9",
        "plain_desc": (
            "Completely removes stubborn programs along with their leftover registry entries and hidden AppData folders "
            "(pinned to v5.9 — final native Windows 7 .NET 4.8 release!)."
        ),
        "tech_desc": "Downloads BCUninstaller v5.9 from github.com/Klocman/Bulk-Crap-Uninstaller.",
    },
    "simplewall": {
        "id": "simplewall",
        "title": "Simplewall Firewall (Total Control Over Which Apps Use Internet)",
        "category": "Security & Privacy",
        "mode": "github_release",
        "repo": "henrypp/simplewall",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm64", "pdb", ".sig", ".7z"],
        "install_args": [],
        "fallback_url": "https://github.com/henrypp/simplewall/releases",
        "plain_desc": (
            "Ultra-lightweight (<1 MB) open-source firewall for Windows 7 SP1 — blocks spyware, telemetry, "
            "and unwanted apps from accessing the internet unless you click Allow."
        ),
        "tech_desc": "Downloads latest official simplewall setup .exe from github.com/henrypp/simplewall (requires KB3063858).",
    },
    "openhashtab_win7": {
        "id": "openhashtab_win7",
        "title": "OpenHashTab 3.0.2 (Right-Click File Integrity / SHA-256 Checker)",
        "category": "Security & Privacy",
        "mode": "github_release",
        "repo": "namazso/OpenHashTab",
        "tag": "v3.0.2",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm64", "pdb", ".zip"],
        "install_args": [],
        "fallback_url": "https://github.com/namazso/OpenHashTab/releases/tag/v3.0.2",
        "plain_desc": (
            "Adds a 'Hashes' tab to Windows 7 right-click Properties so you can verify SHA-256 checksums "
            "on downloaded installers (pinned to v3.0.2 for native Windows 7 support!)."
        ),
        "tech_desc": "Downloads OpenHashTab v3.0.2 setup .exe from github.com/namazso/OpenHashTab.",
    },
    "sdio_drivers": {
        "id": "sdio_drivers",
        "title": "Snappy Driver Installer Origin (Ad-Free Open-Source Driver Finder)",
        "category": "Drivers & Audio",
        "mode": "direct_zip_tool",
        "url": "https://www.glenn.delahoy.com/downloads/sdio/SDIO_1.17.1.822.zip",
        "filename": "SDIO_Win7.zip",
        "tool_folder": "SnappyDriverInstallerOrigin",
        "main_exe": "SDIO_x64" if is_os_64bit() else "SDIO_R",
        "fallback_url": "https://www.glenn.delahoy.com/snappy-driver-installer-origin/",
        "plain_desc": (
            "Clean, zero-adware portable technician tool that detects missing chipset, audio, Wi-Fi, Ethernet, "
            "and USB drivers on Windows 7 and downloads official matches automatically."
        ),
        "tech_desc": "Downloads portable SDIO zip from glenn.delahoy.com, extracts, and launches SDIO.",
    },
    "equalizer_apo": {
        "id": "equalizer_apo",
        "title": "Equalizer APO (System-Wide Audio Booster & Surround Equalizer)",
        "category": "Drivers & Audio",
        "mode": "direct_arch_exe",
        "urls_x64": ["https://sourceforge.net/projects/equalizerapo/files/1.4.2/EqualizerAPO-x64-1.4.2.exe/download"],
        "urls_x86": ["https://sourceforge.net/projects/equalizerapo/files/1.4.2/EqualizerAPO-x86-1.4.2.exe/download"],
        "filename_x64": "EqualizerAPO-x64-1.4.2.exe",
        "filename_x86": "EqualizerAPO-x86-1.4.2.exe",
        "install_args": [],
        "fallback_url": "https://sourceforge.net/projects/equalizerapo/",
        "plain_desc": (
            "Powerful, zero-latency Windows 7 audio equalizer, preamp volume booster, and surround-sound tuner "
            "that works across every app, browser, and game."
        ),
        "tech_desc": "Downloads official Equalizer APO 1.4.2 (Win7-11 compatible) from SourceForge.",
    },
    "seven_zip": {
        "id": "seven_zip",
        "title": "7-Zip Official (Fast Ad-Free .ZIP / .7Z / .RAR / .CAB Extractor)",
        "category": "Browsers & Daily Tools",
        "mode": "github_release",
        "repo": "ip7z/7zip",
        "asset_keywords": ["-x64.exe"] if is_os_64bit() else [".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["arm64", "extra", "linux", "mac", ".msi", ".7z"],
        "install_args": [],
        "fallback_url": "https://7-zip.org/download.html",
        "plain_desc": (
            "Fastest zero-nag archive manager for Windows 7 — unpacks .zip, .rar, .7z, .cab, and .iso files "
            "right from your right-click menu."
        ),
        "tech_desc": "Downloads latest official 7-Zip Windows installer from github.com/ip7z/7zip.",
    },
    "mpc_hc": {
        "id": "mpc_hc",
        "title": "MPC-HC Media Player (Plays 4K, HEVC, MKV & AV1 Smoothly)",
        "category": "Browsers & Daily Tools",
        "mode": "github_release",
        "repo": "clsid2/mpc-hc",
        "asset_keywords": [".exe"],
        "arch_aware": True,
        "exclude_keywords": ["arm64", ".zip", ".7z", "pdb"],
        "install_args": [],
        "fallback_url": "https://github.com/clsid2/mpc-hc/releases",
        "plain_desc": (
            "Lightweight, actively updated Media Player Classic fork with built-in LAV Filters — plays almost "
            "every modern video and audio format effortlessly."
        ),
        "tech_desc": "Downloads latest MPC-HC installer from github.com/clsid2/mpc-hc.",
    },
    "lockhunter": {
        "id": "lockhunter",
        "title": "LockHunter (Unlock & Delete Stubborn 'File In Use' Files)",
        "category": "Browsers & Daily Tools",
        "mode": "direct_exe",
        "url": "https://lockhunter.com/assets/exe/lockhuntersetup_3-4-3.exe",
        "filename": "lockhuntersetup_3-4-3.exe",
        "install_args": [],
        "fallback_url": "https://lockhunter.com/download.htm",
        "plain_desc": (
            "Right-click any file Windows 7 refuses to delete ('file is open in another program'), see exactly "
            "what is locking it, unlock it, and delete it cleanly."
        ),
        "tech_desc": "Downloads LockHunter 3.4.3 (Windows 7-11 32/64-bit) from lockhunter.com.",
    },
    "wiztree_page": {
        "id": "wiztree_page",
        "title": "WizTree Disk Space Analyzer (Find Huge Files in 2 Seconds)",
        "category": "Speed & Control",
        "mode": "browser_guide",
        "url": "https://diskanalyzer.com/download",
        "plain_desc": "Scans your entire hard drive in seconds using the NTFS table to show exactly what is eating disk space.",
        "tech_desc": "Opens official WizTree download page (diskanalyzer.com/download).",
    },
    "islc_page": {
        "id": "islc_page",
        "title": "ISLC (Intelligent Standby List Cleaner — Stops 8GB RAM Stutter)",
        "category": "Speed & Control",
        "mode": "browser_guide",
        "url": "https://www.wagnardsoft.com/forums/viewtopic.php?t=1256",
        "plain_desc": "Automatically clears Windows 7's cached RAM standby list to stop game and browser hitching on 8 GB RAM PCs.",
        "tech_desc": "Opens official Wagnardsoft ISLC release page.",
    },
    "ddu_page": {
        "id": "ddu_page",
        "title": "DDU — Display Driver Uninstaller (Clean GPU Driver Wiper)",
        "category": "Drivers & Audio",
        "mode": "browser_guide",
        "url": "https://www.wagnardsoft.com/display-driver-uninstaller-ddu-",
        "plain_desc": "Completely removes leftover NVIDIA, AMD, or Intel graphics driver files before doing a clean reinstall.",
        "tech_desc": "Opens official Wagnardsoft DDU page.",
    },
    "nvcleanstall_page": {
        "id": "nvcleanstall_page",
        "title": "NVCleanstall (Debloated Telemetry-Free NVIDIA Driver Installer)",
        "category": "Drivers & Audio",
        "mode": "browser_guide",
        "url": "https://www.techpowerup.com/download/techpowerup-nvcleanstall/",
        "plain_desc": "Lets you install only the clean NVIDIA display + PhysX driver on Windows 7 without GeForce bloat or telemetry.",
        "tech_desc": "Opens official TechPowerUp NVCleanstall download page.",
    },
    "uefiseven_page": {
        "id": "uefiseven_page",
        "title": "UefiSeven (Boot Windows 7 on Modern UEFI-Only Motherboards)",
        "category": "Activation & Revival",
        "mode": "browser_guide",
        "url": "https://git.mananet.net/manatails/uefiseven/-/releases",
        "plain_desc": "Bootloader shim that lets Windows 7 boot cleanly on newer UEFI Class 3 motherboards that removed Legacy CSM.",
        "tech_desc": "Opens official UefiSeven release archive.",
    },
    "ultrauxtheme_page": {
        "id": "ultrauxtheme_page",
        "title": "UltraUXThemePatcher (Unlock Custom Dark & Neon Win7 Themes)",
        "category": "Desktop & Visuals",
        "mode": "browser_guide",
        "url": "https://mhoefs.eu/software_uxtheme.php?lang=en",
        "plain_desc": "Patches Windows 7's theme engine safely so you can install custom third-party dark, cyberpunk, and Aero themes.",
        "tech_desc": "Opens official UltraUXThemePatcher page (mhoefs.eu).",
    },
    "media_pack": {
        "id": "media_pack",
        "title": "Video & Audio Codec Pack for Windows 7 N / KN (KB968211)",
        "category": "Microsoft Update",
        "mode": "browser_guide",
        "url": "https://www.microsoft.com/en-us/download/details.aspx?id=16546",
        "plain_desc": "Adds missing video & sound DLLs (mfplat.dll) on European/Korean Windows 7 N and KN editions.",
        "tech_desc": "Opens official Microsoft Download page for Media Feature Pack KB968211.",
    },
}


def build_patch_plan(health_results):
    """
    Turn a deep system scan into a clean, zero-404 ordered patch plan:
    - If core Windows 7 KBs are missing, puts Legacy Update FIRST (safest official Win7 OS updater)
      while still listing individual KBs (fetched live from Microsoft Update Catalog) right below.
    """
    plan = []
    seen = set()

    def add_action(aid, reason, priority="Recommended"):
        if not aid or aid in seen or aid not in PATCH_CATALOG:
            return
        seen.add(aid)
        item = dict(PATCH_CATALOG[aid])
        item["reason"] = reason
        item["priority"] = priority
        plan.append(item)

    core_kb_ids = {"os_sp1", "kb4490628", "kb4474419", "kb3063858", "kb4019990"}
    missing_core_kbs = [
        r for r in health_results
        if r.get("id") in core_kb_ids and r.get("status") in ("FAIL", "WARN")
    ]
    if missing_core_kbs:
        add_action(
            "legacy_update",
            "Recommended first step: automatically installs all missing Windows 7 OS updates & certificates in the exact right order.",
            priority="Important",
        )

    need_certs = False
    for row in health_results:
        status = row.get("status", "")
        aid = row.get("action_id")
        if status in ("FAIL", "WARN") and aid:
            prio = "Important" if status == "FAIL" else "Recommended"
            add_action(aid, row.get("detail", ""), priority=prio)
            if row.get("id") in ("tls12", "kb4474419"):
                need_certs = True

    if need_certs:
        add_action("root_certs", "Updates Windows 7 trusted certificates for modern HTTPS websites.", priority="Recommended")

    return plan


def _pick_github_asset(assets, keywords, exclude_keywords, arch_aware=False):
    x64 = is_os_64bit()
    arch_good = ("64", "x64", "amd64", "win64") if x64 else ("32", "x86", "win32")
    arch_bad = ("32", "x86", "win32") if x64 else ("64", "x64", "amd64", "win64")

    best = None
    best_score = -1
    for a in assets:
        name = a.get("name", "")
        low = name.lower()
        if any(ex in low for ex in (exclude_keywords or [])):
            continue
        if not all(kw in low for kw in (keywords or [])):
            continue
        score = 10
        if arch_aware:
            if any(tok in low for tok in arch_good):
                score += 8
            if any(tok in low for tok in arch_bad) and ("x86_x64" not in low):
                score -= 10
        if low.endswith(".exe"):
            score += 3
        if score > best_score:
            best_score = score
            best = a
    return best


def resolve_ms_catalog_msu_urls(kb_number, is_64bit, log_cb=None):
    """
    Dynamically query Microsoft Update Catalog (Search.aspx -> DownloadDialog.aspx)
    to retrieve live HTTPS https://catalog.s.download.windowsupdate.com/.../*.msu URLs
    so individual KB downloads never break from retired Microsoft links.
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    requests, certifi = _get_http_libs()
    arch_tok = "x64" if is_64bit else "x86"
    headers = {"User-Agent": USER_AGENT}
    search_url = f"https://www.catalog.update.microsoft.com/Search.aspx?q={kb_number}+Windows+7"
    log(f"  [CATALOG] Looking up live Microsoft Update Catalog link for {kb_number} ({arch_tok})...")

    try:
        resp = requests.get(search_url, headers=headers, verify=certifi.where(), timeout=25)
        resp.raise_for_status()
        html = resp.text

        # Find rows linking each GUID to its title so we pick Windows 7 x64 vs x86 accurately
        # Rows look like: <a id="GUID_link" ...>Title text</a>
        matches = re.findall(
            r'id="([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})_link"[^>]*>([^<]+)<',
            html,
        )
        scored_guids = []
        for guid, title in matches:
            tl = title.lower()
            if "windows 7" not in tl:
                continue
            if "server" in tl and "windows 7" not in tl:
                continue
            score = 0
            if is_64bit:
                if "x64" in tl or "64-bit" in tl:
                    score += 20
                elif "x86" in tl or "32-bit" in tl:
                    score -= 30
            else:
                if "x86" in tl or "32-bit" in tl:
                    score += 20
                elif "x64" in tl or "64-bit" in tl:
                    score -= 30
                else:
                    # Microsoft often omits "x86" on 32-bit Win7 catalog titles ("for Windows 7 (KB...)")
                    score += 10
            if "embedded" in tl:
                score -= 5
            if score > 0:
                scored_guids.append((score, guid, title.strip()))

        scored_guids.sort(key=lambda x: x[0], reverse=True)
        found_urls = []
        seen_urls = set()

        for _score, guid, title in scored_guids[:3]:
            payload = json.dumps([{"size": 0, "languages": "", "uidInfo": guid, "updateID": guid}])
            dl_resp = requests.post(
                "https://www.catalog.update.microsoft.com/DownloadDialog.aspx",
                data={"updateIDs": payload},
                headers=headers,
                verify=certifi.where(),
                timeout=25,
            )
            dl_resp.raise_for_status()
            raw_urls = re.findall(r'''https?://[^\s'"<>]+?\.msu''', dl_resp.text, flags=re.IGNORECASE)
            for u in raw_urls:
                # Prefer HTTPS catalog.s.download.windowsupdate.com
                if u.lower().startswith("http://download.windowsupdate.com/"):
                    u_https = "https://catalog.s.download.windowsupdate.com/" + u[len("http://download.windowsupdate.com/"):]
                    if u_https not in seen_urls:
                        seen_urls.add(u_https)
                        found_urls.append(u_https)
                if u not in seen_urls:
                    seen_urls.add(u)
                    found_urls.append(u)
            if found_urls:
                log(f"  [CATALOG] Found live link for: {title}")
                break
        return found_urls
    except Exception as e:
        log(f"  [WARN] Live catalog lookup failed for {kb_number}: {e}")
        return []




def resolve_ms_catalog_cab_urls(query_str, is_64bit, log_cb=None):
    """Dynamically query Microsoft Update Catalog for a .cab driver package (like Xbox One Controller)."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    requests, certifi = _get_http_libs()
    headers = {"User-Agent": USER_AGENT}
    import urllib.parse
    search_url = "https://www.catalog.update.microsoft.com/Search.aspx?q=" + urllib.parse.quote_plus(query_str)
    log(f"  [CATALOG] Searching Microsoft Update Catalog for: {query_str} ...")
    try:
        resp = requests.get(search_url, headers=headers, verify=certifi.where(), timeout=25)
        resp.raise_for_status()
        matches = re.findall(
            r'id="([0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12})_link"[^>]*>([^<]+)<',
            resp.text,
        )
        # Try first few matching entries and inspect downloaded .cab URLs for x64/amd64 vs x86
        found = []
        seen = set()
        for guid, title in matches[:8]:
            payload = json.dumps([{"size": 0, "languages": "", "uidInfo": guid, "updateID": guid}])
            dl_resp = requests.post(
                "https://www.catalog.update.microsoft.com/DownloadDialog.aspx",
                data={"updateIDs": payload},
                headers=headers,
                verify=certifi.where(),
                timeout=25,
            )
            dl_resp.raise_for_status()
            raw_urls = re.findall(r"""https?://[^\s'"<>]+?\.cab""", dl_resp.text, flags=re.IGNORECASE)
            for u in raw_urls:
                if u.lower().startswith("http://download.windowsupdate.com/"):
                    u = "https://catalog.s.download.windowsupdate.com/" + u[len("http://download.windowsupdate.com/"):]
                if u not in seen:
                    seen.add(u)
                    found.append((title.strip(), u))
            if len(found) >= 4:
                break
        return found
    except Exception as e:
        log(f"  [WARN] Catalog driver lookup failed: {e}")
        return []


def patch_xbox_inf_folder(folder_path, log_cb=None):
    """
    Patch Microsoft's official xb1usb.inf inside an extracted Xbox One driver folder so
    Xbox Series X|S USB controllers (USB\\VID_045E&PID_0B12) are also recognized on Windows 7.
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    inf_path = None
    for r, _, fns in os.walk(folder_path):
        for fn in fns:
            if fn.lower() == "xb1usb.inf":
                inf_path = os.path.join(r, fn)
                break
        if inf_path:
            break

    if not inf_path:
        return False, "xb1usb.inf not found in extracted folder."

    with open(inf_path, "r", encoding="utf-8", errors="ignore") as f:
        text = f.read()

    if "PID_0B12" in text.upper():
        log("  [OK] xb1usb.inf already includes Xbox Series X|S (PID_0B12)!")
        return True, inf_path

    # Safely append Series X|S USB ID right next to existing Xbox One Controller lines
    # (keeps original Xbox One IDs working AND adds Series X|S PID_0B12 + PID_0B20!)
    lines = text.splitlines()
    new_lines = []
    added = False
    for line in lines:
        new_lines.append(line)
        if not added and "VID_045E&PID_02D1" in line.upper() and "=" in line:
            new_lines.append(re.sub(r"PID_02D1", "PID_0B12", line, flags=re.IGNORECASE))
            new_lines.append(re.sub(r"PID_02D1", "PID_0B20", line, flags=re.IGNORECASE))
            added = True
        elif not added and "VID_045E&PID_02DD" in line.upper() and "=" in line:
            new_lines.append(re.sub(r"PID_02DD", "PID_0B12", line, flags=re.IGNORECASE))
            new_lines.append(re.sub(r"PID_02DD", "PID_0B20", line, flags=re.IGNORECASE))
            added = True
        elif not added and "VID_045E&PID_02D2" in line.upper() and "=" in line:
            new_lines.append(re.sub(r"PID_02D2", "PID_0B12", line, flags=re.IGNORECASE))
            added = True

    if added:
        bak = inf_path + ".orig"
        if not os.path.isfile(bak):
            shutil.copy2(inf_path, bak)
        with open(inf_path, "w", encoding="utf-8", newline="\r\n") as f:
            f.write("\n".join(new_lines) + "\n")
        log("  [OK] Patched xb1usb.inf to support BOTH Xbox One AND Xbox Series X|S controllers (PID_0B12)!")
        return True, inf_path
    return False, "Could not locate Xbox One PID entry inside xb1usb.inf."


def download_file_stream(url, dest_path, log_cb=None, progress_cb=None):
    requests, certifi = _get_http_libs()
    headers = {"User-Agent": USER_AGENT}
    with requests.get(url, headers=headers, stream=True, verify=certifi.where(), timeout=30, allow_redirects=True) as r:
        r.raise_for_status()
        total = int(r.headers.get("Content-Length", 0))
        downloaded = 0
        tmp_path = dest_path + ".part"
        with open(tmp_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=65536):
                if chunk:
                    f.write(chunk)
                    downloaded += len(chunk)
                    if callable(progress_cb):
                        pct = int((downloaded * 100) / total) if total > 0 else 0
                        progress_cb(pct, downloaded, total)
        if os.path.isfile(dest_path):
            os.remove(dest_path)
        os.rename(tmp_path, dest_path)
    if callable(log_cb):
        mb = os.path.getsize(dest_path) / (1024.0 * 1024.0)
        log_cb(f"  [OK] Finished downloading {os.path.basename(dest_path)} ({mb:.2f} MB)")
    return dest_path


def run_patch_action(action_id, log_cb=None, progress_cb=None, auto_launch=True):
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    item = PATCH_CATALOG.get(action_id)
    if not item:
        return False, f"Unknown fix ID: {action_id}"

    mode = item["mode"]
    log(f"\n>>> Starting: {item['title']}")

    if mode == "builtin":
        if action_id == "reg_tls12":
            return apply_tls12_registry_fix(log_cb=log)
        if action_id == "root_certs":
            return update_root_certificates(log_cb=log)
        return False, "Unsupported built-in fix."

    cache_dir = get_patch_cache_dir()

    if mode == "github_release":
        repo = item["repo"]
        pin_tag = item.get("tag")
        if pin_tag:
            api_url = f"https://api.github.com/repos/{repo}/releases/tags/{pin_tag}"
        else:
            api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        log(f"  [NET] Checking for the latest official version from {repo}...")
        try:
            requests, certifi = _get_http_libs()
            resp = requests.get(api_url, headers={"User-Agent": USER_AGENT}, verify=certifi.where(), timeout=20)
            resp.raise_for_status()
            rel = resp.json()
            tag = rel.get("tag_name", "latest")
            assets = rel.get("assets", [])
            log(f"  [NET] Found latest release: {tag}")

            asset = _pick_github_asset(
                assets,
                item.get("asset_keywords"),
                item.get("exclude_keywords"),
                arch_aware=item.get("arch_aware", False),
            )
            if not asset and item.get("alt_keywords"):
                asset = _pick_github_asset(
                    assets,
                    item.get("alt_keywords"),
                    item.get("exclude_keywords"),
                    arch_aware=item.get("arch_aware", False),
                )

            if not asset:
                url = rel.get("html_url") or item.get("fallback_url")
                log(f"  [INFO] Opening official download page in your browser: {url}")
                webbrowser.open(url)
                return True, f"Opened official download page for {item['title']}."

            dl_url = asset["browser_download_url"]
            dest = os.path.join(cache_dir, asset["name"])
            log(f"  [NET] Downloading {asset['name']} ...")
            download_file_stream(dl_url, dest, log_cb=log, progress_cb=progress_cb)
            return _launch_downloaded_package(dest, item.get("install_args", []), log_cb=log, auto_launch=auto_launch)
        except Exception as e:
            fb = item.get("fallback_url")
            log(f"  [WARN] Could not auto-download ({e}). Opening official page instead...")
            if fb:
                webbrowser.open(fb)
            return False, f"Auto-download skipped ({e}). Opened official page."

    if mode == "direct_script":
        sub_dir = os.path.join(cache_dir, item.get("sub_folder", "Scripts"))
        os.makedirs(sub_dir, exist_ok=True)
        dest = os.path.join(sub_dir, item["filename"])
        last_err = None
        for u in item.get("urls", []):
            try:
                log(f"  [NET] Downloading {item['filename']} ...")
                download_file_stream(u, dest, log_cb=log, progress_cb=progress_cb)
                return _launch_downloaded_package(dest, [], log_cb=log, auto_launch=auto_launch)
            except Exception as e:
                last_err = e
                log(f"  [WARN] Mirror skipped ({e}), trying next...")
        if item.get("fallback_url"):
            webbrowser.open(item["fallback_url"])
        return False, f"Direct script download failed ({last_err}). Opened official page."

    if mode == "direct_arch_zip":
        x64 = is_os_64bit()
        url = item["url_x64"] if x64 else item["url_x86"]
        fname = item["filename_x64"] if x64 else item["filename_x86"]
        dest = os.path.join(cache_dir, fname)
        out_dir = os.path.join(cache_dir, item.get("tool_folder", "Tool"))
        try:
            log(f"  [NET] Downloading {fname} ({'64-bit' if x64 else '32-bit'})...")
            download_file_stream(url, dest, log_cb=log, progress_cb=progress_cb)
            os.makedirs(out_dir, exist_ok=True)
            log(f"  [ZIP] Extracting to {out_dir} ...")
            with zipfile.ZipFile(dest, "r") as zf:
                zf.extractall(out_dir)
            if os.name == "nt" and auto_launch:
                exe_hint = item.get("main_exe", "").lower()
                found_exe = None
                for r, _, fns in os.walk(out_dir):
                    for fn in fns:
                        if fn.lower().endswith(".exe"):
                            if exe_hint and exe_hint in fn.lower():
                                found_exe = os.path.join(r, fn)
                                break
                            if not found_exe:
                                found_exe = os.path.join(r, fn)
                    if found_exe and exe_hint and exe_hint in os.path.basename(found_exe).lower():
                        break
                if found_exe:
                    log(f"  [RUN] Launching {os.path.basename(found_exe)} ...")
                    subprocess.Popen([found_exe], cwd=os.path.dirname(found_exe))
                    return True, f"Extracted and started {os.path.basename(found_exe)}!"
                os.startfile(out_dir)
            return True, f"Extracted to {out_dir}"
        except Exception as e:
            log(f"  [WARN] Download failed ({e}).")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"Download failed ({e}). Opened official page."

    if mode == "direct_exe":
        dest = os.path.join(cache_dir, item["filename"])
        try:
            log(f"  [NET] Downloading {item['filename']} straight from Microsoft...")
            download_file_stream(item["url"], dest, log_cb=log, progress_cb=progress_cb)
            return _launch_downloaded_package(dest, item.get("install_args", []), log_cb=log, auto_launch=auto_launch)
        except Exception as e:
            log(f"  [WARN] Download hit an error: {e}")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"Direct download failed ({e}). Opened official Microsoft page."

    if mode == "direct_dx":
        dest = os.path.join(cache_dir, item["filename"])
        extract_dir = os.path.join(cache_dir, "DirectX_June2010_Extracted")
        try:
            log("  [NET] Downloading official Microsoft DirectX June 2010 pack...")
            download_file_stream(item["url"], dest, log_cb=log, progress_cb=progress_cb)
            os.makedirs(extract_dir, exist_ok=True)
            if os.name == "nt" and auto_launch:
                log("  [RUN] Unpacking DirectX files...")
                subprocess.run([dest, "/Q", f"/T:{extract_dir}"], timeout=180, creationflags=CREATE_NO_WINDOW)
                dxsetup = os.path.join(extract_dir, "DXSETUP.exe")
                if os.path.isfile(dxsetup):
                    log("  [RUN] Installing DirectX automatically...")
                    res = subprocess.run([dxsetup, "/silent"], timeout=300, creationflags=CREATE_NO_WINDOW)
                    if res.returncode == 0:
                        return True, "DirectX June 2010 Pack installed cleanly!"
                    return False, f"DirectX installer returned code {res.returncode}."
                subprocess.Popen([dest], cwd=cache_dir)
                return True, f"Started {os.path.basename(dest)}."
            return True, f"Downloaded to {dest}"
        except Exception as e:
            log(f"  [WARN] DirectX auto-install error: {e}")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"DirectX download failed ({e}). Opened official Microsoft page."

    if mode == "direct_arch_exe":
        x64 = is_os_64bit()
        urls = item["urls_x64"] if x64 else item["urls_x86"]
        fname = item["filename_x64"] if x64 else item["filename_x86"]
        dest = os.path.join(cache_dir, fname)
        last_err = None
        for u in urls:
            try:
                log(f"  [NET] Downloading {fname} ({'64-bit' if x64 else '32-bit'})...")
                download_file_stream(u, dest, log_cb=log, progress_cb=progress_cb)
                return _launch_downloaded_package(dest, item.get("install_args", []), log_cb=log, auto_launch=auto_launch, wait_exe=True)
            except Exception as e:
                last_err = e
                log(f"  [WARN] Download attempt failed ({e}), trying fallback...")
        if item.get("fallback_url"):
            webbrowser.open(item["fallback_url"])
        return False, f"Direct download failed ({last_err}). Opened official archive page instead."

    if mode == "direct_msu":
        x64 = is_os_64bit()
        kb = item["kb"]
        arch_hint = "x64" if x64 else "x86"
        static_urls = list(item["urls_x64"] if x64 else item["urls_x86"])
        dest = os.path.join(cache_dir, f"Windows6.1-{kb}-{arch_hint}.msu")
        downloaded_ok = False
        last_err = None

        # 1. Try verified catalog.s.download.windowsupdate.com CDN links first
        for u in static_urls:
            try:
                log(f"  [NET] Downloading official Microsoft {kb} ({arch_hint}) directly...")
                download_file_stream(u, dest, log_cb=log, progress_cb=progress_cb)
                downloaded_ok = True
                break
            except Exception as e:
                last_err = e
                log(f"  [WARN] Direct mirror skipped ({e}); resolving live Microsoft Update Catalog link...")

        # 2. Live Microsoft Update Catalog dynamic lookup (eliminates 404s!)
        if not downloaded_ok:
            kbs_to_try = [kb] + list(item.get("fallback_kbs", []))
            for try_kb in kbs_to_try:
                live_urls = resolve_ms_catalog_msu_urls(try_kb, x64, log_cb=log)
                for u in live_urls:
                    try:
                        dest = os.path.join(cache_dir, f"Windows6.1-{try_kb}-{arch_hint}.msu")
                        log(f"  [NET] Downloading {try_kb} ({arch_hint}) from live Microsoft catalog...")
                        download_file_stream(u, dest, log_cb=log, progress_cb=progress_cb)
                        downloaded_ok = True
                        break
                    except Exception as e:
                        last_err = e
                        log(f"  [WARN] Mirror failed ({e}), trying next...")
                if downloaded_ok:
                    break

        if downloaded_ok:
            return install_msu_file(dest, log_cb=log)

        # 3. Last-resort fallback: recommend Legacy Update + open Microsoft Update Catalog
        url = f"https://www.catalog.update.microsoft.com/Search.aspx?q={kb}+Windows+7+{arch_hint}"
        log(f"  [WARN] Could not auto-fetch {kb} ({last_err}). Opening Microsoft Update Catalog (or run Legacy Update #1).")
        webbrowser.open(url)
        return False, f"Could not auto-fetch {kb}. Run Legacy Update (#1) or download from the opened catalog tab."

    if mode == "ms_catalog":
        kb = item["kb"]
        arch_hint = "x64" if is_os_64bit() else "x86"
        url = f"https://www.catalog.update.microsoft.com/Search.aspx?q={kb}+Windows+7+{arch_hint}"
        log(f"  [WEB] Opening Microsoft Update Catalog for {kb} ({arch_hint})...")
        webbrowser.open(url)
        return True, f"Opened Microsoft Update Catalog for {kb} ({arch_hint})."

    if mode == "direct_zip_tool":
        dest = os.path.join(cache_dir, item["filename"])
        out_dir = os.path.join(cache_dir, item.get("tool_folder", "Tool"))
        try:
            log(f"  [NET] Downloading {item['filename']} ...")
            download_file_stream(item["url"], dest, log_cb=log, progress_cb=progress_cb)
            os.makedirs(out_dir, exist_ok=True)
            log(f"  [ZIP] Extracting to {out_dir} ...")
            with zipfile.ZipFile(dest, "r") as zf:
                zf.extractall(out_dir)
            hint = item.get("main_exe", "")
            exe_p = os.path.join(out_dir, hint) if hint else ""
            if os.name == "nt" and auto_launch:
                if not (exe_p and os.path.isfile(exe_p)):
                    # Search extracted subfolders for matching .exe (handles versioned names like WinaeroTweaker-1.66.exe)
                    found_any = None
                    for r, _, fns in os.walk(out_dir):
                        for fn in sorted(fns):
                            if fn.lower().endswith(".exe"):
                                if hint and hint.lower() in fn.lower():
                                    exe_p = os.path.join(r, fn)
                                    break
                                if not found_any:
                                    found_any = os.path.join(r, fn)
                        if exe_p and os.path.isfile(exe_p):
                            break
                    if not (exe_p and os.path.isfile(exe_p)) and found_any:
                        exe_p = found_any
                if exe_p and os.path.isfile(exe_p):
                    log(f"  [RUN] Launching {os.path.basename(exe_p)} ...")
                    subprocess.Popen([exe_p], cwd=os.path.dirname(exe_p))
                    return True, f"Extracted and started {os.path.basename(exe_p)}!"
                os.startfile(out_dir)
            return True, f"Extracted to {out_dir}"
        except Exception as e:
            log(f"  [WARN] Download failed ({e}).")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"Download failed ({e}). Opened official page."

    if mode == "xbox_drv_patch":
        x64 = is_os_64bit()
        drv_dir = os.path.join(cache_dir, "XboxController_Win7_Driver")
        os.makedirs(drv_dir, exist_ok=True)
        # Fetch official Microsoft Xbox One Controller driver CAB from Microsoft Update Catalog
        cands = resolve_ms_catalog_cab_urls("Microsoft Xbox One Controller", x64, log_cb=log)
        cab_dest = os.path.join(cache_dir, "microsoft_xbox_one_controller_win7.cab")
        downloaded_cab = False
        for title, u in cands:
            try:
                log(f"  [NET] Downloading official driver ({title})...")
                download_file_stream(u, cab_dest, log_cb=log, progress_cb=progress_cb)
                downloaded_cab = True
                break
            except Exception as e:
                log(f"  [WARN] Mirror skipped ({e})")
        if not downloaded_cab:
            url = "https://www.catalog.update.microsoft.com/Search.aspx?q=Microsoft+Xbox+One+Controller"
            log("  [WARN] Could not auto-download driver CAB. Opening Microsoft Update Catalog...")
            webbrowser.open(url)
            return False, "Opened Microsoft Update Catalog for Microsoft Xbox One Controller."

        # Unpack CAB & patch xb1usb.inf for Series X|S support
        windir = os.environ.get("WINDIR", r"C:\Windows")
        expand_exe = os.path.join(windir, "System32", "expand.exe")
        if os.name == "nt":
            log("  [RUN] Unpacking official Microsoft Xbox Controller driver...")
            _run_streamed_cmd([expand_exe, "-F:*", cab_dest, drv_dir], log_cb=None, timeout=120)
            ok_p, res_p = patch_xbox_inf_folder(drv_dir, log_cb=log)
            if ok_p:
                log("  [TIP] Opening patched driver folder + Device Manager!")
                log("  [TIP] Plug in your Xbox controller -> Right-click it in Device Manager -> Update Driver Software -> Browse to this folder!")
            try:
                os.startfile(drv_dir)
                subprocess.Popen(["mmc.exe", "devmgmt.msc"])
            except Exception:
                pass
            return True, f"Official Xbox One + Series X|S driver ready in:\n{drv_dir}\n\nIn Device Manager, update the Xbox Controller driver and browse to that folder!"
        return True, f"Downloaded to {cab_dest}"

    if mode == "browser_guide":
        webbrowser.open(item["url"])
        return True, f"Opened {item['url']}"

    return False, f"Unsupported mode: {mode}"


def _no_window_flags():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


def _run_streamed_cmd(cmd, log_cb=None, timeout=600):
    """Run a Windows CLI tool (DISM / expand) hidden and stream real-time lines to Activity Feed."""
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        errors="replace",
        creationflags=_no_window_flags(),
    )
    out_lines = []
    start_t = time.time()
    for raw_line in iter(proc.stdout.readline, ""):
        clean = raw_line.replace("\r", "").strip()
        if clean:
            out_lines.append(clean)
            if callable(log_cb) and not clean.startswith("Deployment Image Servicing"):
                log_cb(f"    {clean}")
        if time.time() - start_t > timeout:
            proc.kill()
            return -1, "\n".join(out_lines) + "\nTimed out."
    proc.stdout.close()
    rc = proc.wait()
    return rc, "\n".join(out_lines)


def _launch_downloaded_package(file_path, install_args, log_cb=None, auto_launch=True, wait_exe=False):
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if not auto_launch or os.name != "nt":
        return True, f"Saved to: {file_path}"

    low = file_path.lower()
    if low.endswith(".zip"):
        extract_dir = file_path[:-4] + "_extracted"
        os.makedirs(extract_dir, exist_ok=True)
        log(f"  [ZIP] Unpacking {os.path.basename(file_path)} ...")
        with zipfile.ZipFile(file_path, "r") as zf:
            zf.extractall(extract_dir)
        exe_found = None
        for r, _, fns in os.walk(extract_dir):
            for fn in fns:
                if fn.lower().endswith(".exe"):
                    exe_found = os.path.join(r, fn)
                    break
            if exe_found:
                break
        if exe_found:
            cmd = [exe_found] + list(install_args or [])
            log(f"  [RUN] Starting setup automatically: {os.path.basename(exe_found)}")
            subprocess.Popen(cmd, cwd=os.path.dirname(exe_found))
            return True, f"Unpacked and started {os.path.basename(exe_found)}!"
        os.startfile(extract_dir)
        return True, f"Unpacked to {extract_dir}."

    if low.endswith(".msu"):
        return install_msu_file(file_path, log_cb=log)

    if low.endswith(".cab"):
        return install_cab_file(file_path, log_cb=log)

    if low.endswith(".msi"):
        log(f"  [RUN] Starting MSI Installer: {os.path.basename(file_path)}")
        subprocess.Popen(["msiexec.exe", "/i", file_path], cwd=os.path.dirname(file_path))
        return True, f"Opened MSI installer for {os.path.basename(file_path)}!"

    if low.endswith((".cmd", ".bat")):
        log(f"  [RUN] Launching interactive script: {os.path.basename(file_path)}")
        subprocess.Popen(["cmd.exe", "/c", file_path], cwd=os.path.dirname(file_path))
        return True, f"Started {os.path.basename(file_path)}!"

    if low.endswith(".exe"):
        cmd = [file_path] + list(install_args or [])
        log(f"  [RUN] Installing {os.path.basename(file_path)} ...")
        if wait_exe and install_args:
            res = subprocess.run(cmd, cwd=os.path.dirname(file_path), timeout=420, creationflags=CREATE_NO_WINDOW)
            if res.returncode in (0, 3010):
                return True, f"Installed {os.path.basename(file_path)} cleanly!"
            log(f"  [INFO] Silent installer returned code {res.returncode}; opening interactive installer...")
            subprocess.Popen([file_path], cwd=os.path.dirname(file_path))
            return True, f"Opened {os.path.basename(file_path)} installer window."
        subprocess.Popen(cmd, cwd=os.path.dirname(file_path))
        return True, f"Started {os.path.basename(file_path)}!"

    os.startfile(file_path)
    return True, f"Opened {os.path.basename(file_path)}."


def install_cab_file(cab_path, log_cb=None):
    """
    Smart Windows 7 .CAB installer:
    - If it's a Windows Update CBS package (contains update.mum) -> installs via DISM with live progress.
    - If it's a Microsoft Edge WebView2 Fixed Version .CAB -> explains clearly and installs WebView2 v109 .EXE!
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "CAB installation only runs on Windows."
    if not is_admin():
        return False, "Administrator permission is required to install .CAB updates."

    fname = os.path.basename(cab_path)
    windir = os.environ.get("WINDIR", r"C:\Windows")
    expand_exe = os.path.join(windir, "System32", "expand.exe")
    dism_exe = os.path.join(windir, "System32", "dism.exe")

    # Peek inside CAB file list to distinguish Windows Update CBS CAB vs WebView2 Fixed Runtime CAB
    is_webview_cab = "webview2" in fname.lower() or "edge" in fname.lower()
    has_mum = False
    try:
        peek = subprocess.run(
            [expand_exe, "-D", cab_path],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
            creationflags=_no_window_flags(),
        )
        listing = (peek.stdout or "").lower()
        if "update.mum" in listing:
            has_mum = True
        if "msedgewebview2.exe" in listing or "webview2" in listing:
            is_webview_cab = True
    except Exception:
        pass

    if is_webview_cab and not has_mum:
        log(f"  [INFO] {fname} is a WebView2 Fixed-Version archive (not a standard Windows Update CAB).")
        log("  [RUN] Automatically switching to the official Windows 7 WebView2 v109 .EXE installer instead...")
        return run_patch_action("webview2_win7", log_cb=log)

    log(f"  [DISM] Installing Windows Update package: {fname} ...")
    rc, output = _run_streamed_cmd(
        [dism_exe, "/Online", "/Add-Package", f"/PackagePath:{cab_path}", "/NoRestart"],
        log_cb=log,
        timeout=600,
    )
    if rc == 0:
        return True, f"Installed {fname} cleanly!"
    if rc == 3010:
        return True, f"Installed {fname} (restart Windows 7 when finished)."
    if "already installed" in output.lower() or rc == 0x800F081E:
        return True, f"{fname} is already installed or superseded on this PC."
    return False, f"DISM returned code {rc} for {fname}. Check the Activity Feed above for details."


def install_msu_file(msu_path, log_cb=None):
    r"""
    Bulletproof Windows 7 .MSU installer:
    1. Unpacks the inner .CAB via expand.exe and installs with DISM (/Online /Add-Package)
       — works even when Windows Update service (wuauserv) is broken/stopped, with live % progress!
    2. Falls back to C:\Windows\System32\wusa.exe interactively if DISM doesn't apply.
    """
    import tempfile

    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "Microsoft Update installation only runs on Windows."
    if not is_admin():
        return False, "Administrator permission is required. Right-click the patcher and Run as Administrator."

    fname = os.path.basename(msu_path)
    windir = os.environ.get("WINDIR", r"C:\Windows")
    expand_exe = os.path.join(windir, "System32", "expand.exe")
    dism_exe = os.path.join(windir, "System32", "dism.exe")
    wusa_exe = os.path.join(windir, "System32", "wusa.exe")

    log(f"  [UPDATE] Unpacking {fname} to install directly via Windows DISM (bypasses stuck Windows Update)...")
    tmp_dir = tempfile.mkdtemp(prefix="rabbit_msu_")
    try:
        rc_exp, _ = _run_streamed_cmd([expand_exe, "-F:*", msu_path, tmp_dir], log_cb=None, timeout=180)
        cabs = []
        if rc_exp == 0:
            for fn in sorted(os.listdir(tmp_dir)):
                low = fn.lower()
                if low.endswith(".cab") and "wsusscan" not in low:
                    cabs.append(os.path.join(tmp_dir, fn))

        if cabs:
            all_ok = True
            needs_reboot = False
            for cab in cabs:
                log(f"  [DISM] Applying {os.path.basename(cab)} ...")
                rc_d, out_d = _run_streamed_cmd(
                    [dism_exe, "/Online", "/Add-Package", f"/PackagePath:{cab}", "/NoRestart"],
                    log_cb=log,
                    timeout=600,
                )
                if rc_d == 3010:
                    needs_reboot = True
                elif rc_d != 0:
                    if "not applicable" in out_d.lower() or "already installed" in out_d.lower():
                        log(f"  [INFO] {os.path.basename(cab)} is already installed or superseded.")
                    else:
                        all_ok = False
                        log(f"  [WARN] DISM code {rc_d} on {os.path.basename(cab)} — trying wusa.exe fallback...")
            if all_ok:
                msg = f"Installed {fname} cleanly!" + (" (Restart Windows 7 when ready.)" if needs_reboot else "")
                log(f"  [OK] {msg}")
                return True, msg
    except Exception as e:
        log(f"  [WARN] DISM unpack error ({e}) — switching to Windows Update Standalone Installer...")
    finally:
        try:
            shutil.rmtree(tmp_dir, ignore_errors=True)
        except Exception:
            pass

    # Fallback: launch real visible wusa.exe so the user sees the official Windows Update popup
    try:
        log(f"  [WUSA] Launching Windows Update Standalone Installer for {fname}...")
        subprocess.Popen([wusa_exe, msu_path, "/norestart"])
        return True, f"Opened Windows Update Installer window for {fname} — follow the on-screen prompt."
    except Exception as e:
        return False, f"Could not launch wusa.exe: {e}"


def inject_stub_dll(target_exe_path, dll_name, is_64bit, log_cb=None):
    """
    Pulls the compiled stub_shim_x64.dll / stub_shim_x86.dll directly from INSIDE
    the single EXE (bundled at stubs/) and places it safely next to the broken app.
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    stub_file = "stub_shim_x64.dll" if is_64bit else "stub_shim_x86.dll"
    src_stub = _find_bundled_file("stubs", stub_file) or _find_bundled_file("build_stubs", stub_file)

    if not src_stub:
        return False, f"Built-in {stub_file} was not found inside this package."

    app_dir = os.path.dirname(os.path.abspath(target_exe_path))
    dest_path = os.path.join(app_dir, dll_name)
    if os.path.isfile(dest_path):
        bak = dest_path + ".win7bak"
        if not os.path.isfile(bak):
            shutil.copy2(dest_path, bak)
            log(f"  [BACKUP] Saved original {dll_name} as {os.path.basename(bak)}")

    shutil.copy2(src_stub, dest_path)
    log(f"  [OK] Placed compatibility file {dll_name} next to your app.")
    return True, f"Added Windows 7 compatibility file ({dll_name}) into:\n{app_dir}"


class DownloadsWatcher:
    """Watches Downloads for newly finished Microsoft .msu updates and triggers auto-install confirmation."""

    def __init__(self, on_msu_detected, log_cb=None):
        self.on_msu_detected = on_msu_detected
        self.log_cb = log_cb
        self._stop_event = threading.Event()
        self._thread = None
        self._seen = set()

    @property
    def is_running(self):
        return self._thread is not None and self._thread.is_alive()

    def start(self):
        if self.is_running:
            return
        self._stop_event.clear()
        dl_dir = get_downloads_dir()
        self._seen = set(os.listdir(dl_dir)) if os.path.isdir(dl_dir) else set()
        self._thread = threading.Thread(target=self._loop, args=(dl_dir,), daemon=True)
        self._thread.start()
        if callable(self.log_cb):
            self.log_cb(f"[WATCH] Watching {dl_dir} — any Microsoft .msu or .cab update you download will install automatically!")

    def stop(self):
        self._stop_event.set()
        if callable(self.log_cb):
            self.log_cb("[WATCH] Stopped watching Downloads folder.")

    def _loop(self, dl_dir):
        while not self._stop_event.is_set():
            try:
                if os.path.isdir(dl_dir):
                    current = set(os.listdir(dl_dir))
                    for fn in sorted(current - self._seen):
                        low = fn.lower()
                        if (low.endswith(".msu") or low.endswith(".cab")) and not low.endswith(".part") and not low.endswith(".crdownload"):
                            full = os.path.join(dl_dir, fn)
                            if self._wait_until_ready(full):
                                self._seen.add(fn)
                                if callable(self.on_msu_detected):
                                    self.on_msu_detected(full)
                        else:
                            self._seen.add(fn)
            except Exception:
                pass
            self._stop_event.wait(2.0)

    def _wait_until_ready(self, path):
        last_size = -1
        for _ in range(15):
            if self._stop_event.is_set() or not os.path.isfile(path):
                return False
            sz = os.path.getsize(path)
            if sz > 0 and sz == last_size:
                return True
            last_size = sz
            time.sleep(0.7)
        return os.path.isfile(path) and os.path.getsize(path) > 0
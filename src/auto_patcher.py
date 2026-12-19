"""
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
import time
import shutil
import zipfile
import threading
import subprocess
import webbrowser
# Disable OpenSSL 1.1.1 AVX/AVX2 paths that can crash older Windows 7 CPUs (0xc000001d)
os.environ.setdefault("OPENSSL_ia32cap", "~0x200000200000000")


def _get_http_libs():
    """Lazy-import requests & certifi only when downloading, so the app GUI always opens cleanly."""
    import requests
    import certifi
    return requests, certifi

from win7_health import (
    is_admin,
    is_os_64bit,
    apply_tls12_registry_fix,
    update_root_certificates,
    create_restore_point,
)

USER_AGENT = "Rabbits-Win7-Universal-Revival-Patcher/4.0"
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
        "tech_desc": "Runs certutil -generateSSTFromWU and imports trusted roots into Cert:\LocalMachine\Root.",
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
        "title": "VxKex Engine (Lets Windows 10 & 11 Apps Run on Windows 7)",
        "category": "Windows 10/11 Compatibility",
        "mode": "github_release",
        "repo": "i486/VxKex",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["source", "src", "pdb", "7z"],
        "install_args": [],
        "fallback_url": "https://github.com/i486/VxKex/releases",
        "plain_desc": (
            "Installs or updates the VxKex compatibility engine so modern apps and installers "
            "made for Windows 10 or 11 can run smoothly on Windows 7."
        ),
        "tech_desc": "Downloads latest official VxKex installer from github.com/i486/VxKex/releases and starts setup.",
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
    "kb4490628": {
        "id": "kb4490628",
        "title": "Windows Update Helper Patch (Microsoft KB4490628)",
        "category": "Microsoft Update",
        "mode": "ms_catalog",
        "kb": "KB4490628",
        "plain_desc": "Prepares Windows 7 so newer security & app-trust updates install cleanly.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4490628 (matching x64/x86) and auto-installs the .msu once downloaded.",
    },
    "kb4474419": {
        "id": "kb4474419",
        "title": "Modern Installer & Driver Trust Patch (Microsoft KB4474419)",
        "category": "Microsoft Update",
        "mode": "ms_catalog",
        "kb": "KB4474419",
        "plain_desc": "Lets Windows 7 accept modern SHA-256 signed setups, drivers, and updates without signature errors.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4474419 (SHA-2) and auto-installs the .msu once downloaded.",
    },
    "kb3063858": {
        "id": "kb3063858",
        "title": "Modern App Loader Patch (Microsoft KB3063858)",
        "category": "Microsoft Update",
        "mode": "ms_catalog",
        "kb": "KB3063858",
        "plain_desc": "Fixes 'The parameter is incorrect' (Error 87) and lets modern apps and VxKex load DLLs cleanly.",
        "tech_desc": "Opens Microsoft Update Catalog for KB3063858 (fallback KB3126587) and auto-installs the .msu once downloaded.",
    },
    "kb4019990": {
        "id": "kb4019990",
        "title": "Modern Graphics Shader Patch (Microsoft KB4019990)",
        "category": "Microsoft Update",
        "mode": "ms_catalog",
        "kb": "KB4019990",
        "plain_desc": "Installs official d3dcompiler_47.dll needed by modern browsers, Electron apps, OBS, and games.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4019990 and auto-installs the .msu once downloaded.",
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
    """Turn a deep system scan into a clean, prioritized list of fixes needed."""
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
                subprocess.run([dest, "/Q", f"/T:{extract_dir}"], timeout=180)
                dxsetup = os.path.join(extract_dir, "DXSETUP.exe")
                if os.path.isfile(dxsetup):
                    log("  [RUN] Installing DirectX automatically...")
                    res = subprocess.run([dxsetup, "/silent"], timeout=300)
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

    if mode == "ms_catalog":
        kb = item["kb"]
        arch_hint = "x64" if is_os_64bit() else "x86"
        url = f"https://www.catalog.update.microsoft.com/Search.aspx?q={kb}+Windows+7+{arch_hint}"
        log(f"  [WEB] Opening Microsoft Update Catalog for {kb} ({arch_hint})...")
        log(f"  [TIP] Click Download for Windows 7 ({arch_hint}). We're watching Downloads and will auto-install it once it finishes!")
        webbrowser.open(url)
        return True, f"Opened Microsoft Update Catalog for {kb} ({arch_hint})."

    if mode == "browser_guide":
        webbrowser.open(item["url"])
        return True, f"Opened {item['url']}"

    return False, f"Unsupported mode: {mode}"


def _launch_downloaded_package(file_path, install_args, log_cb=None, auto_launch=True):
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

    if low.endswith(".exe"):
        cmd = [file_path] + list(install_args or [])
        log(f"  [RUN] Starting installer automatically: {os.path.basename(file_path)}")
        subprocess.Popen(cmd, cwd=os.path.dirname(file_path))
        return True, f"Started {os.path.basename(file_path)}!"

    os.startfile(file_path)
    return True, f"Opened {os.path.basename(file_path)}."


def install_msu_file(msu_path, log_cb=None):
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "wusa.exe only runs on Windows."
    if not is_admin():
        return False, "Administrator permission is required to install Microsoft updates."

    log(f"  [UPDATE] Installing Microsoft Update: {os.path.basename(msu_path)} ...")
    try:
        res = subprocess.run(["wusa.exe", msu_path, "/norestart"], timeout=600)
        if res.returncode == 0:
            log(f"  [OK] {os.path.basename(msu_path)} installed!")
            return True, f"Installed {os.path.basename(msu_path)}!"
        if res.returncode == 3010:
            log(f"  [OK] {os.path.basename(msu_path)} installed (restart when ready).")
            return True, f"Installed {os.path.basename(msu_path)} (restart needed)."
        if res.returncode == 2359302:
            log(f"  [INFO] {os.path.basename(msu_path)} is already installed on this PC.")
            return True, f"{os.path.basename(msu_path)} is already installed."
        return False, f"Windows Update Installer returned code {res.returncode} (may already be replaced by a newer update)."
    except Exception as e:
        return False, f"Could not run Windows Update Installer: {e}"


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
            self.log_cb(f"[WATCH] Watching {dl_dir} — any Microsoft .msu patch you download will install automatically!")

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
                        if low.endswith(".msu") and not low.endswith(".part") and not low.endswith(".crdownload"):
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
"""
Automated Windows 7 Revival Patcher Engine (Python 3.7 compatible).
Downloads official packages over modern TLS (requests + certifi), verifies them,
runs installers/scripts automatically after user confirmation, watches Downloads
for Microsoft .msu patches, and safely injects micro-shim DLLs when confirmed.
"""
import os
import sys
import time
import shutil
import zipfile
import threading
import subprocess
import webbrowser
import requests
import certifi

from win7_health import (
    is_admin,
    is_os_64bit,
    apply_tls12_registry_fix,
    update_root_certificates,
    create_restore_point,
)

USER_AGENT = "Rabbits-Win7-Universal-Revival-Patcher/3.0"


def get_downloads_dir():
    home = os.path.expanduser("~")
    dl = os.path.join(home, "Downloads")
    if os.path.isdir(dl):
        return dl
    return home


def get_patch_cache_dir():
    cache = os.path.join(get_downloads_dir(), "RabbitsWin7Patches")
    os.makedirs(cache, exist_ok=True)
    return cache


def get_toolkit_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


# Catalog of every automated patch, runtime, and companion app
PATCH_CATALOG = {
    "reg_tls12": {
        "id": "reg_tls12",
        "title": "Enable Modern Internet Security (TLS 1.1 & TLS 1.2 Registry Fix)",
        "category": "Registry Patch",
        "mode": "builtin",
        "plain_desc": (
            "Turns on TLS 1.2 in Windows 7 WinHTTP, SChannel, and .NET Framework so "
            "installers, game launchers, and apps stop failing secure HTTPS downloads."
        ),
        "tech_desc": "Writes Official Microsoft Easy Fix 51044 keys (DefaultSecureProtocols=0xA00, SChannel TLS 1.2, SchUseStrongCrypto=1).",
    },
    "root_certs": {
        "id": "root_certs",
        "title": "Update Windows 7 Trusted Root Certificates",
        "category": "System Patch",
        "mode": "builtin",
        "plain_desc": (
            "Downloads fresh security certificates directly from Microsoft so Windows 7 "
            "recognizes modern websites and new app signatures."
        ),
        "tech_desc": "Runs certutil -generateSSTFromWU and imports trusted roots into Cert:\LocalMachine\Root.",
    },
    "legacy_update": {
        "id": "legacy_update",
        "title": "Legacy Update (Restores Windows 7 Official Updates & KBs)",
        "category": "Windows 7 Core",
        "mode": "github_release",
        "repo": "LegacyUpdate/LegacyUpdate",
        "asset_keywords": [".exe"],
        "exclude_keywords": ["arm", "pdb", "symbols"],
        "install_args": [],
        "fallback_url": "https://legacyupdate.net/",
        "plain_desc": (
            "Fixes Windows Update on Windows 7 and automatically installs missing Microsoft "
            "SHA-2, Servicing Stack, and security patches."
        ),
        "tech_desc": "Downloads latest official LegacyUpdate setup .exe from github.com/LegacyUpdate/LegacyUpdate and launches it.",
    },
    "vcredist_aio": {
        "id": "vcredist_aio",
        "title": "Visual C++ All-in-One Pack (2005-2022 + Universal CRT)",
        "category": "App Runtimes",
        "mode": "github_release",
        "repo": "abbodi1406/vcredist",
        "asset_keywords": ["x86_x64", ".zip"],
        "alt_keywords": ["x86_x64", ".exe"],
        "exclude_keywords": ["arm64", "x86.zip"],
        "install_args": ["/y"],
        "fallback_url": "https://github.com/abbodi1406/vcredist/releases",
        "plain_desc": (
            "Installs every Visual C++ library (both 32-bit and 64-bit) plus Universal CRT in one shot. "
            "Fixes missing VCRUNTIME140.dll, MSVCP140.dll, and api-ms-win-crt errors."
        ),
        "tech_desc": "Fetches abbodi1406 VisualCppRedist_AIO_x86_x64, extracts if zipped, and runs with /y passive mode.",
    },
    "vxkex_latest": {
        "id": "vxkex_latest",
        "title": "VxKex Latest Release (Windows 10/11 App Compatibility Engine)",
        "category": "Compatibility Engine",
        "mode": "github_release",
        "repo": "i486/VxKex",
        "asset_keywords": ["setup", ".exe"],
        "alt_keywords": [".exe"],
        "exclude_keywords": ["source", "src", "pdb", "7z"],
        "install_args": [],
        "fallback_url": "https://github.com/i486/VxKex/releases",
        "plain_desc": (
            "Installs or updates VxKex so Windows 10/11 apps, browsers, and installers can run on Windows 7."
        ),
        "tech_desc": "Fetches latest official VxKex installer from github.com/i486/VxKex/releases and launches setup.",
    },
    "dotnet_48": {
        "id": "dotnet_48",
        "title": "Microsoft .NET Framework 4.8 (Offline Installer)",
        "category": "App Runtimes",
        "mode": "direct_exe",
        "url": "https://go.microsoft.com/fwlink/?LinkId=2088631",
        "filename": "ndp48-x86-x64-allos-enu.exe",
        "install_args": ["/passive", "/norestart"],
        "fallback_url": "https://support.microsoft.com/en-us/topic/microsoft-net-framework-4-8-offline-installer-for-windows-9d23f658-3b97-68ab-d013-aa3c3e7495e0",
        "plain_desc": (
            "Installs Microsoft's .NET Framework 4.8 offline so modern utilities and installers stop throwing 0xc0000135."
        ),
        "tech_desc": "Downloads official ndp48-x86-x64-allos-enu.exe from Microsoft and runs with /passive /norestart.",
    },
    "directx_2010": {
        "id": "directx_2010",
        "title": "Microsoft DirectX End-User Runtimes (June 2010)",
        "category": "Graphics & Games",
        "mode": "direct_dx",
        "url": "https://download.microsoft.com/download/8/4/A/84A35BF1-DAFE-4AE8-82AF-AD2AE20B6B14/directx_Jun2010_redist.exe",
        "filename": "directx_Jun2010_redist.exe",
        "fallback_url": "https://www.microsoft.com/en-us/download/details.aspx?id=8109",
        "plain_desc": (
            "Installs classic DirectX 9/10/11 DLLs (d3dx9_43.dll, xinput1_3.dll) needed by games and graphics apps."
        ),
        "tech_desc": "Downloads official directx_Jun2010_redist.exe, extracts to a temp folder, and runs DXSETUP.exe /silent.",
    },
    "supermium_browser": {
        "id": "supermium_browser",
        "title": "Supermium Modern Browser (Chrome Engine Built for Win7)",
        "category": "Modern Browsers",
        "mode": "github_release",
        "repo": "win32ss/supermium",
        "asset_keywords": ["setup", ".exe"],
        "arch_aware": True,
        "exclude_keywords": ["mini", "pdb", "symbols", ".7z"],
        "install_args": [],
        "fallback_url": "https://github.com/win32ss/supermium/releases",
        "plain_desc": (
            "Modern, up-to-date Chromium web browser maintained specifically for Windows 7 (supports modern websites & Chrome extensions)."
        ),
        "tech_desc": "Fetches latest matching x64/x86 Supermium setup .exe from github.com/win32ss/supermium.",
    },
    "r3dfox_browser": {
        "id": "r3dfox_browser",
        "title": "r3dfox Modern Browser (Firefox Engine Built for Win7)",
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
            "Modern Firefox-based web browser built specifically for Windows 7 with full TLS 1.3 and extension support."
        ),
        "tech_desc": "Fetches latest matching x64/x86 r3dfox installer .exe from github.com/Eclipse-Community/r3dfox.",
    },
    "kb4490628": {
        "id": "kb4490628",
        "title": "Microsoft KB4490628 — Servicing Stack Update (.msu)",
        "category": "Windows 7 KB Patch",
        "mode": "ms_catalog",
        "kb": "KB4490628",
        "plain_desc": "Required foundation update so Windows 7 can install newer SHA-2 and security patches.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4490628 (matching x64/x86) and auto-installs the .msu once downloaded.",
    },
    "kb4474419": {
        "id": "kb4474419",
        "title": "Microsoft KB4474419 — SHA-2 Code Signing Support (.msu)",
        "category": "Windows 7 KB Patch",
        "mode": "ms_catalog",
        "kb": "KB4474419",
        "plain_desc": "Lets Windows 7 trust modern SHA-256 signed installers, updates, and hardware drivers.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4474419 (matching x64/x86) and auto-installs the .msu once downloaded.",
    },
    "kb3063858": {
        "id": "kb3063858",
        "title": "Microsoft KB3063858 — Safe DLL Loading / AddDllDirectory (.msu)",
        "category": "Windows 7 KB Patch",
        "mode": "ms_catalog",
        "kb": "KB3063858",
        "plain_desc": "Fixes Error 87 ('The parameter is incorrect') and adds AddDllDirectory needed by VxKex & modern apps.",
        "tech_desc": "Opens Microsoft Update Catalog for KB3063858 (fallback KB3126587) and auto-installs the .msu once downloaded.",
    },
    "kb4019990": {
        "id": "kb4019990",
        "title": "Microsoft KB4019990 — DirectX Shader Compiler d3dcompiler_47.dll (.msu)",
        "category": "Windows 7 KB Patch",
        "mode": "ms_catalog",
        "kb": "KB4019990",
        "plain_desc": "Installs official d3dcompiler_47.dll needed by modern browsers, Electron apps, OBS & games.",
        "tech_desc": "Opens Microsoft Update Catalog for KB4019990 and auto-installs the .msu once downloaded.",
    },
    "media_pack": {
        "id": "media_pack",
        "title": "Microsoft Media Feature Pack for Windows 7 N / KN (KB968211)",
        "category": "Windows 7 KB Patch",
        "mode": "browser_guide",
        "url": "https://www.microsoft.com/en-us/download/details.aspx?id=16546",
        "plain_desc": "Restores missing Windows Media Foundation DLLs (mfplat.dll) on Windows 7 N / KN editions.",
        "tech_desc": "Opens official Microsoft Download page for KB968211 Media Feature Pack.",
    },
}


def build_patch_plan(health_results):
    """Turn a deep system scan into an ordered, deduplicated list of needed patch actions."""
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

    # Always recommend Root Certs if TLS 1.2 or SHA-2 failed
    need_certs = False
    for row in health_results:
        status = row.get("status", "")
        aid = row.get("action_id")
        if status in ("FAIL", "WARN") and aid:
            prio = "CRITICAL" if status == "FAIL" else "Recommended"
            add_action(aid, row.get("detail", ""), priority=prio)
            if row.get("id") in ("tls12", "kb4474419"):
                need_certs = True

    if need_certs:
        add_action("root_certs", "Keeps HTTPS websites & modern app certificates trusted.", priority="Recommended")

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
            if any(tok in low for tok in arch_bad) and not ("x86_x64" in low):
                score -= 10
        if low.endswith(".exe"):
            score += 3
        if score > best_score:
            best_score = score
            best = a
    return best


def download_file_stream(url, dest_path, log_cb=None, progress_cb=None):
    """Stream-download a file over modern TLS (requests + certifi) with live MB progress."""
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
        log_cb(f"  [OK] Downloaded {os.path.basename(dest_path)} ({mb:.2f} MB)")
    return dest_path


def run_patch_action(action_id, log_cb=None, progress_cb=None, auto_launch=True):
    """Execute a single patch action safely with live status logging."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    item = PATCH_CATALOG.get(action_id)
    if not item:
        return False, f"Unknown patch action: {action_id}"

    mode = item["mode"]
    log(f"\n>>> Running: {item['title']}")

    if mode == "builtin":
        if action_id == "reg_tls12":
            return apply_tls12_registry_fix(log_cb=log)
        if action_id == "root_certs":
            return update_root_certificates(log_cb=log)
        return False, "Unsupported builtin action."

    cache_dir = get_patch_cache_dir()

    if mode == "github_release":
        repo = item["repo"]
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        log(f"  [NET] Checking latest official release from github.com/{repo}...")
        try:
            resp = requests.get(api_url, headers={"User-Agent": USER_AGENT}, verify=certifi.where(), timeout=20)
            resp.raise_for_status()
            rel = resp.json()
            tag = rel.get("tag_name", "latest")
            assets = rel.get("assets", [])
            log(f"  [NET] Found official release: {tag} ({len(assets)} file(s))")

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
                log(f"  [INFO] No direct .exe/.zip asset matched automatically. Opening official release page: {url}")
                webbrowser.open(url)
                return True, f"Opened official release page for {item['title']}."

            dl_url = asset["browser_download_url"]
            dest = os.path.join(cache_dir, asset["name"])
            log(f"  [NET] Downloading {asset['name']} ...")
            download_file_stream(dl_url, dest, log_cb=log, progress_cb=progress_cb)

            return _launch_downloaded_package(dest, item.get("install_args", []), log_cb=log, auto_launch=auto_launch)
        except Exception as e:
            fb = item.get("fallback_url")
            log(f"  [WARN] Direct GitHub download hit an error: {e}")
            if fb:
                log(f"  [INFO] Opening official download page in your browser: {fb}")
                webbrowser.open(fb)
            return False, f"Could not auto-download ({e}). Opened official page instead."

    if mode == "direct_exe":
        dest = os.path.join(cache_dir, item["filename"])
        try:
            log(f"  [NET] Downloading {item['filename']} from Microsoft...")
            download_file_stream(item["url"], dest, log_cb=log, progress_cb=progress_cb)
            return _launch_downloaded_package(dest, item.get("install_args", []), log_cb=log, auto_launch=auto_launch)
        except Exception as e:
            log(f"  [WARN] Direct download failed: {e}")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"Direct download failed ({e}). Opened official Microsoft page."

    if mode == "direct_dx":
        dest = os.path.join(cache_dir, item["filename"])
        extract_dir = os.path.join(cache_dir, "DirectX_June2010_Extracted")
        try:
            log(f"  [NET] Downloading official DirectX June 2010 package from Microsoft...")
            download_file_stream(item["url"], dest, log_cb=log, progress_cb=progress_cb)
            os.makedirs(extract_dir, exist_ok=True)
            if os.name == "nt" and auto_launch:
                log("  [RUN] Extracting DirectX package...")
                subprocess.run([dest, f"/Q", f"/T:{extract_dir}"], timeout=180)
                dxsetup = os.path.join(extract_dir, "DXSETUP.exe")
                if os.path.isfile(dxsetup):
                    log("  [RUN] Launching DXSETUP.exe /silent ...")
                    res = subprocess.run([dxsetup, "/silent"], timeout=300)
                    if res.returncode == 0:
                        return True, "DirectX June 2010 Runtimes installed cleanly!"
                    return False, f"DXSETUP.exe returned exit code {res.returncode}."
                subprocess.Popen([dest], cwd=cache_dir)
                return True, f"Launched {os.path.basename(dest)}."
            return True, f"Downloaded to {dest}"
        except Exception as e:
            log(f"  [WARN] DirectX auto-install failed: {e}")
            if item.get("fallback_url"):
                webbrowser.open(item["fallback_url"])
            return False, f"DirectX download failed ({e}). Opened official Microsoft page."

    if mode == "ms_catalog":
        kb = item["kb"]
        arch_hint = "x64" if is_os_64bit() else "x86"
        url = f"https://www.catalog.update.microsoft.com/Search.aspx?q={kb}+Windows+7+{arch_hint}"
        log(f"  [WEB] Opening Microsoft Update Catalog for {kb} ({arch_hint})...")
        log(f"  [TIP] Click Download on the Windows 7 ({arch_hint}) row. If Auto-Watch is ON, it will install automatically!")
        webbrowser.open(url)
        return True, f"Opened Microsoft Update Catalog for {kb} ({arch_hint})."

    if mode == "browser_guide":
        url = item["url"]
        log(f"  [WEB] Opening official download page: {url}")
        webbrowser.open(url)
        return True, f"Opened {url}"

    return False, f"Unsupported mode: {mode}"


def _launch_downloaded_package(file_path, install_args, log_cb=None, auto_launch=True):
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if not auto_launch or os.name != "nt":
        return True, f"Downloaded cleanly to: {file_path}"

    low = file_path.lower()
    if low.endswith(".zip"):
        extract_dir = file_path[:-4] + "_extracted"
        os.makedirs(extract_dir, exist_ok=True)
        log(f"  [ZIP] Extracting {os.path.basename(file_path)} ...")
        with zipfile.ZipFile(file_path, "r") as zf:
            zf.extractall(extract_dir)
        # Find setup .exe inside extracted folder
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
            log(f"  [RUN] Starting installer: {' '.join(cmd)}")
            subprocess.Popen(cmd, cwd=os.path.dirname(exe_found))
            return True, f"Extracted and started {os.path.basename(exe_found)}!"
        os.startfile(extract_dir)
        return True, f"Extracted to {extract_dir} and opened folder."

    if low.endswith(".msu"):
        return install_msu_file(file_path, log_cb=log)

    if low.endswith(".exe"):
        cmd = [file_path] + list(install_args or [])
        log(f"  [RUN] Launching installer: {' '.join(cmd)}")
        subprocess.Popen(cmd, cwd=os.path.dirname(file_path))
        return True, f"Launched {os.path.basename(file_path)}!"

    os.startfile(file_path)
    return True, f"Opened {os.path.basename(file_path)}."


def install_msu_file(msu_path, log_cb=None):
    """Install a Microsoft .msu patch using Windows Update Standalone Installer (wusa.exe)."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "wusa.exe only runs on Windows."
    if not is_admin():
        return False, "Administrator privileges are required to install .msu patches."

    log(f"  [WUSA] Installing Microsoft Update: {os.path.basename(msu_path)} ...")
    try:
        res = subprocess.run(["wusa.exe", msu_path, "/norestart"], timeout=600)
        # 0 = success, 3010 = success (reboot needed), 2359302 = already installed
        if res.returncode == 0:
            log(f"  [OK] {os.path.basename(msu_path)} installed!")
            return True, f"Installed {os.path.basename(msu_path)} cleanly!"
        if res.returncode == 3010:
            log(f"  [OK] {os.path.basename(msu_path)} installed (restart needed when finished).")
            return True, f"Installed {os.path.basename(msu_path)} (reboot needed)."
        if res.returncode == 2359302:
            log(f"  [INFO] {os.path.basename(msu_path)} is already installed on this PC.")
            return True, f"{os.path.basename(msu_path)} is already installed."
        return False, f"wusa.exe finished with code {res.returncode} (may be superseded or already installed)."
    except Exception as e:
        return False, f"Error launching wusa.exe: {e}"


def inject_stub_dll(target_exe_path, dll_name, is_64bit, log_cb=None):
    """
    Safely copy our compiled stub_shim_x64.dll or stub_shim_x86.dll into the
    target app's directory ONLY after user confirmation, backing up any existing file.
    """
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    stub_file = "stub_shim_x64.dll" if is_64bit else "stub_shim_x86.dll"
    search_roots = [get_toolkit_dir(), os.getcwd()]
    if hasattr(sys, "_MEIPASS"):
        search_roots.append(sys._MEIPASS)

    src_stub = None
    for folder in search_roots:
        cand = os.path.join(folder, stub_file)
        if os.path.isfile(cand):
            src_stub = cand
            break

    if not src_stub:
        return False, (
            f"Could not find {stub_file} next to the patcher.\n"
            "Make sure you extracted the full toolkit folder (including stub_shim_x64.dll & stub_shim_x86.dll)."
        )

    app_dir = os.path.dirname(os.path.abspath(target_exe_path))
    dest_path = os.path.join(app_dir, dll_name)
    if os.path.isfile(dest_path):
        bak = dest_path + ".win7bak"
        if not os.path.isfile(bak):
            shutil.copy2(dest_path, bak)
            log(f"  [BACKUP] Saved existing {dll_name} -> {os.path.basename(bak)}")

    shutil.copy2(src_stub, dest_path)
    log(f"  [INJECT] Placed {stub_file} as {dest_path}")
    return True, f"Injected {stub_file} as {dll_name} in:\n{app_dir}"


class DownloadsWatcher:
    """Watches the user's Downloads folder for new Microsoft .msu updates and notifies the GUI."""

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
            self.log_cb(f"[WATCH] Watching {dl_dir} for finished .msu downloads...")

    def stop(self):
        self._stop_event.set()
        if callable(self.log_cb):
            self.log_cb("[WATCH] Stopped watching Downloads folder.")

    def _loop(self, dl_dir):
        while not self._stop_event.is_set():
            try:
                if os.path.isdir(dl_dir):
                    current = set(os.listdir(dl_dir))
                    new_files = current - self._seen
                    for fn in sorted(new_files):
                        low = fn.lower()
                        if low.endswith(".msu") and not low.endswith(".part") and not low.endswith(".crdownload"):
                            full = os.path.join(dl_dir, fn)
                            # Wait briefly until file size stops growing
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

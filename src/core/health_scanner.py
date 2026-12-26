import os
import sys
import ctypes
import platform
import subprocess

CREATE_NO_WINDOW = 0x08000000 if os.name == 'nt' else 0
import tempfile
import datetime

try:
    import winreg
except ImportError:
    winreg = None

VXKEX_REG_PATH = r"SOFTWARE\VXsoft\VxKex"
NT_CURVER_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"


def is_admin():
    if os.name != "nt":
        return False
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def is_os_64bit():
    return (
        os.environ.get("PROCESSOR_ARCHITEW6432") is not None
        or "64" in platform.machine()
        or os.path.isdir(os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "SysWOW64"))
    )


def _get_file_version(path):
    """Read Windows file version tuple (major, minor, build, rev) via version.dll."""
    if os.name != "nt" or not os.path.isfile(path):
        return None
    try:
        version_dll = ctypes.windll.version
        size = version_dll.GetFileVersionInfoSizeW(path, None)
        if not size:
            return None
        buf = ctypes.create_string_buffer(size)
        if not version_dll.GetFileVersionInfoW(path, 0, size, buf):
            return None

        class VS_FIXEDFILEINFO(ctypes.Structure):
            _fields_ = [
                ("dwSignature", ctypes.c_uint32),
                ("dwStrucVersion", ctypes.c_uint32),
                ("dwFileVersionMS", ctypes.c_uint32),
                ("dwFileVersionLS", ctypes.c_uint32),
                ("dwProductVersionMS", ctypes.c_uint32),
                ("dwProductVersionLS", ctypes.c_uint32),
                ("dwFileFlagsMask", ctypes.c_uint32),
                ("dwFileFlags", ctypes.c_uint32),
                ("dwFileOS", ctypes.c_uint32),
                ("dwFileType", ctypes.c_uint32),
                ("dwFileSubtype", ctypes.c_uint32),
                ("dwFileDateMS", ctypes.c_uint32),
                ("dwFileDateLS", ctypes.c_uint32),
            ]

        ptr = ctypes.c_void_p()
        length = ctypes.c_uint()
        if not version_dll.VerQueryValueW(buf, "\\", ctypes.byref(ptr), ctypes.byref(length)):
            return None
        info = ctypes.cast(ptr, ctypes.POINTER(VS_FIXEDFILEINFO)).contents
        return (
            info.dwFileVersionMS >> 16,
            info.dwFileVersionMS & 0xFFFF,
            info.dwFileVersionLS >> 16,
            info.dwFileVersionLS & 0xFFFF,
        )
    except Exception:
        return None


def _reg_read_dword(root, path, name, default=None):
    if not winreg:
        return default
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, name)
            return int(val)
    except OSError:
        return default


def _reg_read_str(root, path, name, default=""):
    if not winreg:
        return default
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, name)
            return str(val)
    except OSError:
        return default


def _has_cbs_kb(kb_number):
    """Check if a Windows Update KB is installed in Component Based Servicing."""
    if not winreg:
        return False
    kb_low = kb_number.lower()
    cbs_path = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Component Based Servicing\Packages"
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, cbs_path, 0, winreg.KEY_READ) as k:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(k, i)
                    i += 1
                except OSError:
                    break
                if kb_low in sub.lower():
                    state = _reg_read_dword(winreg.HKEY_LOCAL_MACHINE, f"{cbs_path}\\{sub}", "CurrentState", 0)
                    if state in (112, 0x70, 96, 80):
                        return True
    except OSError:
        pass
    return False


def get_vxkex_dir():
    if not winreg:
        return None
    for root_key in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            with winreg.OpenKey(root_key, VXKEX_REG_PATH, 0, winreg.KEY_READ) as k:
                val, _ = winreg.QueryValueEx(k, "KexDir")
                if val and os.path.isdir(val):
                    return val
        except OSError:
            continue
    return None


def get_vxkex_version():
    kex_dir = get_vxkex_dir()
    if not kex_dir:
        return None
    for candidate in ("KexDll.dll", os.path.join("Kex64", "KexDll.dll"), os.path.join("Kex86", "KexDll.dll"), "KexCfg.exe"):
        full = os.path.join(kex_dir, candidate)
        ver = _get_file_version(full)
        if ver:
            return ".".join(str(x) for x in ver)
    return None


def detect_modern_browsers():
    """Detect installed Windows 7 modern community browsers (r3dfox / Supermium)."""
    found = []
    candidates = [
        ("r3dfox", [
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "r3dfox", "r3dfox.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "r3dfox", "r3dfox.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "r3dfox", "r3dfox.exe"),
        ]),
        ("Supermium", [
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Supermium", "chrome.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "Supermium", "chrome.exe"),
            os.path.join(os.environ.get("LOCALAPPDATA", ""), "Supermium", "Application", "chrome.exe"),
        ]),
    ]
    for name, paths in candidates:
        for p in paths:
            if p and os.path.isfile(p):
                found.append(name)
                break
    return found


def get_system_profile():
    """Detect exact Windows 7 edition, build, service pack, architecture, and N/KN status."""
    x64 = is_os_64bit()
    arch_label = "64-bit (x64)" if x64 else "32-bit (x86)"
    if os.name != "nt":
        return {
            "is_windows": False,
            "product_name": platform.system(),
            "edition_id": "Unknown",
            "build": 0,
            "service_pack": "",
            "is_win7": False,
            "is_sp1": False,
            "is_n_edition": False,
            "is_64bit": x64,
            "arch_label": arch_label,
            "summary": f"{platform.system()} ({arch_label})",
        }

    product = _reg_read_str(winreg.HKEY_LOCAL_MACHINE, NT_CURVER_PATH, "ProductName", "Windows")
    edition = _reg_read_str(winreg.HKEY_LOCAL_MACHINE, NT_CURVER_PATH, "EditionID", "")
    csd = _reg_read_str(winreg.HKEY_LOCAL_MACHINE, NT_CURVER_PATH, "CSDVersion", "")
    build_str = _reg_read_str(winreg.HKEY_LOCAL_MACHINE, NT_CURVER_PATH, "CurrentBuildNumber", "0")
    try:
        build_num = int(build_str)
    except ValueError:
        build_num = 0

    ver = sys.getwindowsversion()
    if build_num == 0:
        build_num = ver.build
    is_win7 = ("windows 7" in product.lower()) or (ver.major == 6 and ver.minor == 1)
    is_sp1 = (build_num >= 7601) or ("service pack 1" in csd.lower())
    is_n = (
        product.upper().endswith(" N")
        or product.upper().endswith(" KN")
        or " N " in product.upper()
        or " KN " in product.upper()
        or edition.upper().endswith("N")
    )

    sp_display = csd if csd else ("SP1" if is_sp1 else "No Service Pack (RTM)")
    summary = f"{product} | {sp_display} (Build {build_num}) | {arch_label}"
    return {
        "is_windows": True,
        "product_name": product,
        "edition_id": edition,
        "build": build_num,
        "service_pack": sp_display,
        "is_win7": is_win7,
        "is_sp1": is_sp1,
        "is_n_edition": is_n,
        "is_64bit": x64,
        "arch_label": arch_label,
        "summary": summary,
    }


def run_health_checks(log_cb=None):
    """Deep-scan ANY Windows 7 installation and return plain-English + technical status rows."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    profile = get_system_profile()
    windir = os.environ.get("WINDIR", r"C:\Windows")
    sys32 = os.path.join(windir, "System32")
    syswow64 = os.path.join(windir, "SysWOW64")
    x64 = profile["is_64bit"]
    results = []

    log(f"Detected OS: {profile['summary']}")

    # 1. Windows 7 Edition & Service Pack 1
    if not profile["is_windows"]:
        results.append({
            "id": "os_sp1",
            "name": "Windows 7 Edition & Service Pack 1",
            "plain_name": "Windows 7 Base System",
            "status": "INFO",
            "detail": f"Running on {profile['summary']} — live Windows checks skipped.",
            "fix_id": None,
            "action_id": None,
        })
        return results

    if profile["is_sp1"]:
        results.append({
            "id": "os_sp1",
            "name": "Windows 7 Edition & Service Pack 1",
            "plain_name": "Windows 7 Service Pack 1 (Base Requirement)",
            "status": "PASS",
            "detail": profile["summary"],
            "fix_id": None,
            "action_id": None,
        })
    else:
        results.append({
            "id": "os_sp1",
            "name": "Windows 7 Edition & Service Pack 1",
            "plain_name": "Windows 7 Service Pack 1 (Base Requirement)",
            "status": "FAIL",
            "detail": f"{profile['summary']} — Install SP1 (KB976932) or run Legacy Update first.",
            "fix_id": "legacy_update_general",
            "action_id": "legacy_update",
        })

    # 2. Servicing Stack Update (KB4490628)
    ssu_ok = _has_cbs_kb("KB4490628") or _has_cbs_kb("KB4536952") or _has_cbs_kb("KB5017397")
    results.append({
        "id": "kb4490628",
        "name": "Servicing Stack Update (KB4490628)",
        "plain_name": "Windows Update Engine Patch (Lets new updates install)",
        "status": "PASS" if ssu_ok else "WARN",
        "detail": (
            "Modern Servicing Stack Update installed."
            if ssu_ok
            else "Missing KB4490628 — needed before installing SHA-2 and newer updates."
        ),
        "fix_id": None if ssu_ok else "kb4474419_sha2",
        "action_id": None if ssu_ok else "kb4490628",
    })

    # 3. SHA-2 Code Signing (KB4474419)
    wintrust_ver = _get_file_version(os.path.join(sys32, "wintrust.dll"))
    sha2_ok = _has_cbs_kb("KB4474419") or (wintrust_ver is not None and wintrust_ver >= (6, 1, 7601, 24499))
    results.append({
        "id": "kb4474419",
        "name": "SHA-2 Code Signing (KB4474419)",
        "plain_name": "Modern Installer & Driver Trust Patch (SHA-2)",
        "status": "PASS" if sha2_ok else "FAIL",
        "detail": (
            f"Installed (wintrust.dll {'.'.join(map(str, wintrust_ver))})"
            if sha2_ok and wintrust_ver
            else ("Installed." if sha2_ok else "Missing! Modern setups & drivers will fail signature checks.")
        ),
        "fix_id": None if sha2_ok else "kb4474419_sha2",
        "action_id": None if sha2_ok else "kb4474419",
    })

    # 4. Safe DLL Loading / AddDllDirectory (KB2533623 / KB3063858 / KB3126587)
    try:
        has_add_dll_dir = hasattr(ctypes.windll.kernel32, "AddDllDirectory")
    except Exception:
        has_add_dll_dir = False
    results.append({
        "id": "kb3063858",
        "name": "Safe DLL Loading / AddDllDirectory (KB3063858)",
        "plain_name": "Modern App Loader Patch (Fixes Error 87 & VxKex)",
        "status": "PASS" if has_add_dll_dir else "FAIL",
        "detail": (
            "kernel32!AddDllDirectory is active."
            if has_add_dll_dir
            else "Missing! Causes Error 87 ('The parameter is incorrect') in Python 3.8+, Electron & VxKex."
        ),
        "fix_id": None if has_add_dll_dir else "kb3063858_adddlldir",
        "action_id": None if has_add_dll_dir else "kb3063858",
    })

    # 5. Universal C Runtime (KB2999226 / KB3118401)
    ucrt64 = os.path.isfile(os.path.join(sys32, "ucrtbase.dll"))
    ucrt32 = (not x64) or os.path.isfile(os.path.join(syswow64, "ucrtbase.dll"))
    ucrt_ok = ucrt64 and ucrt32
    results.append({
        "id": "kb2999226",
        "name": "Universal C Runtime (ucrtbase.dll / KB2999226)",
        "plain_name": "Core Modern App Runtime (Fixes api-ms-win-crt errors)",
        "status": "PASS" if ucrt_ok else "FAIL",
        "detail": (
            "ucrtbase.dll present in System32" + (" & SysWOW64." if x64 else ".")
            if ucrt_ok
            else "Missing ucrtbase.dll! Auto-fixed by Visual C++ All-in-One or KB2999226."
        ),
        "fix_id": None if ucrt_ok else "kb2999226_ucrt",
        "action_id": None if ucrt_ok else "vcredist_aio",
    })

    # 6. DirectX Shader Compiler (KB4019990 / d3dcompiler_47.dll)
    d3d64 = os.path.isfile(os.path.join(sys32, "d3dcompiler_47.dll"))
    d3d32 = (not x64) or os.path.isfile(os.path.join(syswow64, "d3dcompiler_47.dll"))
    d3d_ok = d3d64 and d3d32
    results.append({
        "id": "kb4019990",
        "name": "DirectX Shader Compiler (d3dcompiler_47.dll / KB4019990)",
        "plain_name": "Modern Graphics & Browser Shader Pack",
        "status": "PASS" if d3d_ok else "WARN",
        "detail": (
            "d3dcompiler_47.dll installed."
            if d3d_ok
            else "Missing d3dcompiler_47.dll (required by Electron apps, browsers, Qt & games)."
        ),
        "fix_id": None if d3d_ok else "kb4019990_d3dcompiler",
        "action_id": None if d3d_ok else "kb4019990",
    })

    # 7. DirectX June 2010 Runtimes (d3dx9_43.dll & xinput1_3.dll)
    dx9_dir = syswow64 if x64 else sys32
    dx_ok = os.path.isfile(os.path.join(dx9_dir, "d3dx9_43.dll")) and os.path.isfile(os.path.join(dx9_dir, "xinput1_3.dll"))
    results.append({
        "id": "directx2010",
        "name": "DirectX 9/10/11 Runtime Pack (June 2010)",
        "plain_name": "Classic Game & Graphics DLL Pack (DirectX)",
        "status": "PASS" if dx_ok else "WARN",
        "detail": (
            "d3dx9_43.dll and xinput1_3.dll installed."
            if dx_ok
            else "Missing DirectX June 2010 DLLs (needed by many games and media tools)."
        ),
        "fix_id": None if dx_ok else "directx_june_2010",
        "action_id": None if dx_ok else "directx_2010",
    })

    # 8. Visual C++ 2015-2022 Runtime (x64 & x86)
    vc64 = os.path.isfile(os.path.join(sys32, "vcruntime140.dll"))
    vc32 = (not x64) or os.path.isfile(os.path.join(syswow64, "vcruntime140.dll"))
    vc1 = os.path.isfile(os.path.join(sys32, "vcruntime140_1.dll"))
    vc_ok = vc64 and vc32 and vc1
    results.append({
        "id": "vcredist",
        "name": "Visual C++ 2005-2022 Runtimes (x64 & x86)",
        "plain_name": "Visual C++ App Libraries (Required by 90% of Apps)",
        "status": "PASS" if vc_ok else "FAIL",
        "detail": (
            "vcruntime140.dll & vcruntime140_1.dll present."
            if vc_ok
            else "Missing or incomplete! 1-click Visual C++ All-in-One installs 2005-2022 + UCRT."
        ),
        "fix_id": None if vc_ok else "vcredist_2015_2022",
        "action_id": None if vc_ok else "vcredist_aio",
    })

    # 9. .NET Framework 4.8
    ndp_rel = _reg_read_dword(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\NET Framework Setup\NDP\v4\Full",
        "Release",
        0,
    )
    dotnet_ok = (ndp_rel or 0) >= 528040
    results.append({
        "id": "dotnet48",
        "name": ".NET Framework 4.8",
        "plain_name": "Microsoft .NET 4.8 App Framework",
        "status": "PASS" if dotnet_ok else "WARN",
        "detail": (
            f".NET 4.8 installed (Release {ndp_rel})."
            if dotnet_ok
            else f"Not installed (Release={ndp_rel}). Needed by many modern Windows programs."
        ),
        "fix_id": None if dotnet_ok else "dotnet_framework_48",
        "action_id": None if dotnet_ok else "dotnet_48",
    })

    # 10. TLS 1.2 Registry & WinHTTP Fix
    winhttp_proto = _reg_read_dword(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\WinHttp",
        "DefaultSecureProtocols",
        0,
    )
    tls12_client_dis = _reg_read_dword(
        winreg.HKEY_LOCAL_MACHINE,
        r"SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols\TLS 1.2\Client",
        "DisabledByDefault",
        1,
    )
    tls12_ok = bool((winhttp_proto or 0) & 0x800) and (tls12_client_dis == 0)
    results.append({
        "id": "tls12",
        "name": "TLS 1.2 Enabled (WinHTTP, SChannel & .NET)",
        "plain_name": "Modern Secure Internet Fix (Registry TLS 1.2)",
        "status": "PASS" if tls12_ok else "FAIL",
        "detail": (
            "TLS 1.2 is enabled as default for Windows & .NET apps."
            if tls12_ok
            else "TLS 1.2 is OFF! Built-in downloads/installers will fail HTTPS until patched."
        ),
        "fix_id": None if tls12_ok else "tls12_win7",
        "action_id": None if tls12_ok else "reg_tls12",
    })

    # 11. VxKex Windows 10/11 API Compatibility Layer
    kex_dir = get_vxkex_dir()
    kex_ver = get_vxkex_version()
    kex_ok = bool(kex_dir and os.path.isdir(kex_dir))
    results.append({
        "id": "vxkex",
        "name": "VxKex Windows 10/11 API Layer",
        "plain_name": "VxKex Engine (Lets Windows 10/11 Apps Run on Win7)",
        "status": "PASS" if kex_ok else "FAIL",
        "detail": (
            f"Installed at {kex_dir}" + (f" (v{kex_ver})" if kex_ver else "")
            if kex_ok
            else "Not installed! Click to auto-download the latest VxKex release from GitHub."
        ),
        "fix_id": None if kex_ok else "win10_kernel_apis",
        "action_id": None if kex_ok else "vxkex_latest",
    })

    # 11b. Modern Root Certificates Check (checks if ISRG Root X1 / DigiCert G2 trusted)
    roots_ok = True
    try:
        ps_chk = (
            r"$r = Get-ChildItem Cert:\LocalMachine\Root | "
            "Where-Object { $_.Subject -like '*ISRG Root X1*' -or $_.Subject -like '*DigiCert Global Root G2*' }; "
            "if ($r) { 'OK' } else { 'MISSING' }"
        )
        r_out = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_chk],
            capture_output=True,
            text=True,
            timeout=15,
        )
        if "MISSING" in (r_out.stdout or ""):
            roots_ok = False
    except Exception:
        roots_ok = True

    results.append({
        "id": "root_certs",
        "name": "Trusted Root Security Certificates",
        "plain_name": "Modern Website & Installer Security Certificates",
        "status": "PASS" if roots_ok else "WARN",
        "detail": (
            "Modern root certificates (ISRG / DigiCert G2) are trusted."
            if roots_ok
            else "Outdated Windows 7 certificates! Click Fix to pull fresh certificates straight from Microsoft."
        ),
        "fix_id": None if roots_ok else "tls12_win7",
        "action_id": None if roots_ok else "root_certs",
    })

    # 11c. Microsoft Edge WebView2 Runtime (Needed for Epic Games Launcher & modern apps)
    wv2_ver = ""
    wv2_keys = [
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
        (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
        (winreg.HKEY_CURRENT_USER, r"SOFTWARE\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"),
    ]
    for rk, kp in wv2_keys:
        v = _reg_read_str(rk, kp, "pv", "")
        if v and v != "0.0.0.0":
            wv2_ver = v
            break
    wv2_ok = bool(wv2_ver)
    results.append({
        "id": "webview2",
        "name": "Microsoft Edge WebView2 Runtime (Win7 v109)",
        "plain_name": "WebView2 Runtime (Needed for Epic Games Launcher & Modern Apps)",
        "status": "PASS" if wv2_ok else "FAIL",
        "detail": (
            f"Installed (v{wv2_ver})."
            if wv2_ok
            else "Missing! Required by Epic Games Launcher & modern apps (auto-installs Win7 v109 .exe — no CAB needed)."
        ),
        "fix_id": None if wv2_ok else "webview2_win7",
        "action_id": None if wv2_ok else "webview2_win7",
    })

    # 12. Media Feature Pack (only flagged if N/KN or mfplat.dll missing)
    mfplat_ok = os.path.isfile(os.path.join(sys32, "mfplat.dll"))
    if profile["is_n_edition"] or not mfplat_ok:
        results.append({
            "id": "media_pack",
            "name": "Windows Media Feature Pack (mfplat.dll)",
            "plain_name": "Video & Audio Codec Pack (Windows 7 N / KN)",
            "status": "PASS" if mfplat_ok else "WARN",
            "detail": (
                "mfplat.dll present."
                if mfplat_ok
                else "Missing mfplat.dll (common on Windows 7 N/KN). Needed for video, browsers & games."
            ),
            "fix_id": None if mfplat_ok else "media_feature_pack",
            "action_id": None if mfplat_ok else "media_pack",
        })

    # 13. Modern Windows 7 Web Browser Check
    browsers = detect_modern_browsers()
    results.append({
        "id": "browser",
        "name": "Modern Windows 7 Browser (r3dfox / Supermium)",
        "plain_name": "Up-to-Date Web Browser for Windows 7",
        "status": "PASS" if browsers else "INFO",
        "detail": (
            f"Detected: {', '.join(browsers)}"
            if browsers
            else "Optional: Install Supermium (Chromium) or r3dfox (Firefox) in Tab 6 for modern web browsing."
        ),
        "fix_id": None,
        "action_id": None if browsers else "supermium_browser",
    })

    log(f"Deep scan complete: {len(results)} system checks evaluated.")
    return results


def apply_tls12_registry_fix(log_cb=None):
    """Apply Official Microsoft Easy Fix 51044 TLS 1.1/1.2 + .NET Strong Crypto registry keys."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt" or not winreg:
        return False, "This action only runs on Windows."
    if not is_admin():
        return False, "Administrator privileges are required. Right-click and Run as Administrator."

    paths_winhttp = [
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Internet Settings\WinHttp",
    ]
    if is_os_64bit():
        paths_winhttp.append(
            r"SOFTWARE\Wow6432Node\Microsoft\Windows\CurrentVersion\Internet Settings\WinHttp"
        )

    schannel_protocols = [
        r"SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols\TLS 1.1\Client",
        r"SYSTEM\CurrentControlSet\Control\SecurityProviders\SCHANNEL\Protocols\TLS 1.2\Client",
    ]

    try:
        for p in paths_winhttp:
            log(f"  [REG] Setting DefaultSecureProtocols=0xA00 in HKLM\\{p}")
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DefaultSecureProtocols", 0, winreg.REG_DWORD, 0x00000A00)

        for p in schannel_protocols:
            log(f"  [REG] Enabling SChannel client protocol in HKLM\\{p}")
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DisabledByDefault", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(k, "Enabled", 0, winreg.REG_DWORD, 1)

        dotnet_paths = [
            r"SOFTWARE\Microsoft\.NETFramework\v4.0.30319",
        ]
        if is_os_64bit():
            dotnet_paths.append(r"SOFTWARE\Wow6432Node\Microsoft\.NETFramework\v4.0.30319")
        for p in dotnet_paths:
            log(f"  [REG] Enabling .NET Strong Crypto in HKLM\\{p}")
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "SchUseStrongCrypto", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(k, "SystemDefaultTlsVersions", 0, winreg.REG_DWORD, 1)

        return True, "TLS 1.1/1.2 + .NET Strong Crypto registry keys applied! Restart Windows 7 for full effect."
    except Exception as e:
        return False, f"Failed to write TLS 1.2 keys: {e}"


def update_root_certificates(log_cb=None):
    """Fetch fresh Microsoft Trusted Root Certificates via certutil and install into LocalMachine Root store."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "Root certificate update only runs on Windows."
    if not is_admin():
        return False, "Administrator privileges are required to update Windows Root Certificates."

    sst_path = os.path.join(tempfile.gettempdir(), "win7_roots_update.sst")
    try:
        if os.path.isfile(sst_path):
            os.remove(sst_path)

        log("  [CERT] Downloading latest Microsoft Trusted Root list via certutil...")
        gen = subprocess.run(
            ["certutil", "-generateSSTFromWU", sst_path],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if gen.returncode != 0 or not os.path.isfile(sst_path):
            return (
                False,
                "Windows Update root fetch failed (check internet or install Legacy Update first).\n"
                + (gen.stdout or "") + (gen.stderr or ""),
            )

        log("  [CERT] Importing fresh root certificates into Windows LocalMachine\\Root store...")
        ps_cmd = (
            f"$sst = (Get-ChildItem -Path '{sst_path}'); "
            r"$sst | Import-Certificate -CertStoreLocation Cert:\LocalMachine\Root"
        )
        imp = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if imp.returncode == 0:
            return True, "Windows 7 Trusted Root Certificates updated successfully!"

        imp2 = subprocess.run(
            ["certutil", "-addstore", "-f", "root", sst_path],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if imp2.returncode == 0:
            return True, "Windows 7 Trusted Root Certificates updated via certutil!"
        return False, f"Downloaded roots.sst but import failed: {imp.stderr or imp2.stderr}"
    except Exception as e:
        return False, f"Error updating root certificates: {e}"
    finally:
        try:
            if os.path.isfile(sst_path):
                os.remove(sst_path)
        except OSError:
            pass


def create_restore_point(label=None, log_cb=None):
    """Create a Windows 7 System Restore point safely before patching."""
    def log(msg):
        if callable(log_cb):
            log_cb(msg)

    if os.name != "nt":
        return False, "System Restore points only work on Windows."
    if not is_admin():
        return False, "Administrator privileges are required to create a System Restore point."
    desc = label or f"Rabbits Win7 Revival Backup {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
    log(f"  [BACKUP] Creating Windows System Restore Point: {desc}")
    try:
        ps = f'Checkpoint-Computer -Description "{desc}" -RestorePointType "MODIFY_SETTINGS"'
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if res.returncode == 0:
            return True, f"System Restore Point created: {desc}"
        return False, f"Could not create restore point (System Protection may be turned off for C:):\n{res.stderr}"
    except Exception as e:
        return False, f"Restore point error: {e}"
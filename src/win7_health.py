import os
import sys
import ctypes
import platform
import subprocess
import tempfile
import datetime

try:
    import winreg
except ImportError:
    winreg = None

VXKEX_REG_PATH = r"SOFTWARE\VXsoft\VxKex"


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


def _has_cbs_kb(kb_number):
    """Fast check for an installed Windows KB inside CBS Packages registry."""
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
                    # 112 (0x70) = Installed, 80 (0x50) = Staged/Superseded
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


def run_health_checks():
    """Run all core Windows 7 readiness checks and return structured status items."""
    windir = os.environ.get("WINDIR", r"C:\Windows")
    sys32 = os.path.join(windir, "System32")
    syswow64 = os.path.join(windir, "SysWOW64")
    x64 = is_os_64bit()

    results = []

    # 1. OS & Service Pack
    if os.name == "nt":
        ver = sys.getwindowsversion()
        sp = getattr(ver, "service_pack", "")
        is_win7_sp1 = (ver.major == 6 and ver.minor == 1 and ver.build >= 7601)
        if is_win7_sp1:
            results.append({
                "id": "os_sp1",
                "name": "Windows 7 Service Pack 1",
                "status": "PASS",
                "detail": f"Windows {ver.major}.{ver.minor}.{ver.build} {sp} ({'64-bit' if x64 else '32-bit'})",
                "fix_id": None,
            })
        elif ver.major > 6 or (ver.major == 6 and ver.minor > 1):
            results.append({
                "id": "os_sp1",
                "name": "Windows Version",
                "status": "INFO",
                "detail": f"Running Windows {ver.major}.{ver.minor}.{ver.build} (newer than Win7, or spoofed)",
                "fix_id": None,
            })
        else:
            results.append({
                "id": "os_sp1",
                "name": "Windows 7 Service Pack 1",
                "status": "FAIL",
                "detail": f"Windows {ver.major}.{ver.minor}.{ver.build} — SP1 (7601) is required for modern patches & VxKex.",
                "fix_id": "legacy_update_general",
            })
    else:
        results.append({
            "id": "os_sp1",
            "name": "Windows 7 Service Pack 1",
            "status": "INFO",
            "detail": f"Non-Windows environment ({platform.system()}) — live registry checks skipped.",
            "fix_id": None,
        })
        return results

    # 2. KB4474419 (SHA-2 Code Signing)
    wintrust_ver = _get_file_version(os.path.join(sys32, "wintrust.dll"))
    sha2_ok = _has_cbs_kb("KB4474419") or (wintrust_ver is not None and wintrust_ver >= (6, 1, 7601, 24499))
    results.append({
        "id": "kb4474419",
        "name": "SHA-2 Code Signing (KB4474419)",
        "status": "PASS" if sha2_ok else "FAIL",
        "detail": (
            f"Installed (wintrust.dll {'.'.join(map(str, wintrust_ver))})"
            if sha2_ok and wintrust_ver
            else ("Installed" if sha2_ok else "Missing! Modern installers & drivers will fail signature checks.")
        ),
        "fix_id": None if sha2_ok else "kb4474419_sha2",
    })

    # 3. KB3063858 / KB2533623 (AddDllDirectory)
    try:
        has_add_dll_dir = hasattr(ctypes.windll.kernel32, "AddDllDirectory")
    except Exception:
        has_add_dll_dir = False
    results.append({
        "id": "kb3063858",
        "name": "Safe DLL Loading / AddDllDirectory (KB3063858)",
        "status": "PASS" if has_add_dll_dir else "FAIL",
        "detail": (
            "kernel32!AddDllDirectory is present."
            if has_add_dll_dir
            else "Missing! Required by VxKex, Python, Electron, and modern apps."
        ),
        "fix_id": None if has_add_dll_dir else "kb3063858_adddlldir",
    })

    # 4. KB2999226 (Universal C Runtime)
    ucrt64 = os.path.isfile(os.path.join(sys32, "ucrtbase.dll"))
    ucrt32 = (not x64) or os.path.isfile(os.path.join(syswow64, "ucrtbase.dll"))
    ucrt_ok = ucrt64 and ucrt32
    results.append({
        "id": "kb2999226",
        "name": "Universal C Runtime (KB2999226 / ucrtbase.dll)",
        "status": "PASS" if ucrt_ok else "FAIL",
        "detail": (
            "ucrtbase.dll found in System32" + (" and SysWOW64." if x64 else ".")
            if ucrt_ok
            else "Missing ucrtbase.dll! Fixes api-ms-win-crt-runtime-l1-1-0.dll errors."
        ),
        "fix_id": None if ucrt_ok else "kb2999226_ucrt",
    })

    # 5. KB4019990 (d3dcompiler_47.dll)
    d3d64 = os.path.isfile(os.path.join(sys32, "d3dcompiler_47.dll"))
    d3d32 = (not x64) or os.path.isfile(os.path.join(syswow64, "d3dcompiler_47.dll"))
    d3d_ok = d3d64 and d3d32
    results.append({
        "id": "kb4019990",
        "name": "DirectX Shader Compiler (KB4019990 / d3dcompiler_47.dll)",
        "status": "PASS" if d3d_ok else "WARN",
        "detail": (
            "d3dcompiler_47.dll installed."
            if d3d_ok
            else "Missing d3dcompiler_47.dll (needed by Electron, browsers, Qt, games)."
        ),
        "fix_id": None if d3d_ok else "kb4019990_d3dcompiler",
    })

    # 6. Visual C++ 2015-2022 Redistributable
    vc64 = os.path.isfile(os.path.join(sys32, "vcruntime140.dll"))
    vc32 = (not x64) or os.path.isfile(os.path.join(syswow64, "vcruntime140.dll"))
    vc1_64 = os.path.isfile(os.path.join(sys32, "vcruntime140_1.dll"))
    vc_ok = vc64 and vc32 and vc1_64
    results.append({
        "id": "vcredist",
        "name": "Visual C++ 2015-2022 Runtime (x64 & x86)",
        "status": "PASS" if vc_ok else "WARN",
        "detail": (
            "vcruntime140.dll & vcruntime140_1.dll present."
            if vc_ok
            else "Incomplete or missing (x64 or x86 VC++ 2015-2022 runtime recommended)."
        ),
        "fix_id": None if vc_ok else "vcredist_2015_2022",
    })

    # 7. .NET Framework 4.8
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
        "status": "PASS" if dotnet_ok else "WARN",
        "detail": (
            f".NET 4.8+ installed (Release {ndp_rel})."
            if dotnet_ok
            else f"Not detected (current Release={ndp_rel}). Needed for many modern Windows tools."
        ),
        "fix_id": None if dotnet_ok else "dotnet_framework_48",
    })

    # 8. TLS 1.2 in WinHTTP & SChannel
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
        "name": "TLS 1.2 Enabled (WinHTTP & SChannel)",
        "status": "PASS" if tls12_ok else "FAIL",
        "detail": (
            "TLS 1.2 is enabled as default for WinHTTP and SChannel."
            if tls12_ok
            else "TLS 1.2 not enabled! Use 'Apply TLS 1.2 Fix' button below (requires Admin + reboot)."
        ),
        "fix_id": None if tls12_ok else "tls12_win7",
    })

    # 9. VxKex Installation
    kex_dir = get_vxkex_dir()
    kex_ok = bool(kex_dir and os.path.isdir(kex_dir))
    results.append({
        "id": "vxkex",
        "name": "VxKex API Compatibility Layer",
        "status": "PASS" if kex_ok else "FAIL",
        "detail": (
            f"Installed at {kex_dir}"
            if kex_ok
            else "VxKex not detected in registry (HKLM\SOFTWARE\VXsoft\VxKex)."
        ),
        "fix_id": None if kex_ok else "win10_kernel_apis",
    })

    return results


def apply_tls12_registry_fix():
    """Apply Microsoft Easy Fix 51044 TLS 1.1/1.2 registry settings safely on Windows 7."""
    if os.name != "nt" or not winreg:
        return False, "This action only runs on Windows."
    if not is_admin():
        return False, "Administrator privileges are required. Right-click and Run as Administrator."

    # 0xA00 = TLS 1.1 (0x200) + TLS 1.2 (0x800)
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
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DefaultSecureProtocols", 0, winreg.REG_DWORD, 0x00000A00)

        for p in schannel_protocols:
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DisabledByDefault", 0, winreg.REG_DWORD, 0)
                winreg.SetValueEx(k, "Enabled", 0, winreg.REG_DWORD, 1)

        # Also enable strong crypto for .NET Framework 4.x so .NET apps use TLS 1.2 automatically
        dotnet_paths = [
            r"SOFTWARE\Microsoft\.NETFramework\v4.0.30319",
        ]
        if is_os_64bit():
            dotnet_paths.append(r"SOFTWARE\Wow6432Node\Microsoft\.NETFramework\v4.0.30319")
        for p in dotnet_paths:
            with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, p, 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "SchUseStrongCrypto", 0, winreg.REG_DWORD, 1)
                winreg.SetValueEx(k, "SystemDefaultTlsVersions", 0, winreg.REG_DWORD, 1)

        return True, "TLS 1.1/1.2 + .NET Strong Crypto registry keys applied! Restart Windows 7 for full effect."
    except Exception as e:
        return False, f"Failed to write TLS 1.2 keys: {e}"


def update_root_certificates():
    """Fetch fresh Microsoft Trusted Root Certificates via certutil and install into LocalMachine Root store."""
    if os.name != "nt":
        return False, "Root certificate update only runs on Windows."
    if not is_admin():
        return False, "Administrator privileges are required to update Windows Root Certificates."

    sst_path = os.path.join(tempfile.gettempdir(), "win7_roots_update.sst")
    try:
        if os.path.isfile(sst_path):
            os.remove(sst_path)

        gen = subprocess.run(
            ["certutil", "-generateSSTFromWU", sst_path],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if gen.returncode != 0 or not os.path.isfile(sst_path):
            return (
                False,
                "Windows Update root fetch failed (check internet connection or install Legacy Update).\n"
                + (gen.stdout or "") + (gen.stderr or ""),
            )

        # Import SST into LocalMachine Root store via PowerShell (built into Win7)
        ps_cmd = (
            f"$sst = (Get-ChildItem -Path '{sst_path}'); "
            "$sst | Import-Certificate -CertStoreLocation Cert:\LocalMachine\Root"
        )
        imp = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_cmd],
            capture_output=True,
            text=True,
            timeout=90,
        )
        if imp.returncode == 0:
            return True, "Windows 7 Trusted Root Certificates updated successfully from Microsoft!"

        # Fallback: certutil -addstore -f root (older Win7 PowerShell 2.0 compatibility)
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


def create_restore_point(label=None):
    """Create a Windows 7 System Restore point safely before patching."""
    if os.name != "nt":
        return False, "System Restore points only work on Windows."
    if not is_admin():
        return False, "Administrator privileges are required to create a System Restore point."
    desc = label or f"Win7 VxKex Toolkit Backup {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}"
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
        return False, f"Could not create restore point (System Protection may be disabled on C:):\n{res.stderr}"
    except Exception as e:
        return False, f"Restore point error: {e}"

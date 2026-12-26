"""
VxKex IFEO Registry & Windows 7 Services Manager (v6.0).
Includes full IFEO profile management + save_vxkex_profile compatibility alias
used by VideoGamePatchesPanel.
"""

import os
import subprocess

from src.core.logger import hidden_subprocess_kwargs

try:
    import winreg
except ImportError:
    winreg = None

IFEO_ROOT = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
SERVICES_ROOT = r"SYSTEM\CurrentControlSet\Services"

INTERNAL_KEYS = {
    "{vxkexpropagationvirtualkey}",
    "vxkexpropagationvirtualkey",
}

WIN_VERSIONS = [
    ("WIN10", "Windows 10 (Recommended)"),
    ("WIN11", "Windows 11"),
    ("WIN81", "Windows 8.1"),
    ("WIN8", "Windows 8"),
    ("WIN7", "Windows 7 (Default)"),
]

SPOOF_INT_MAP = {
    0: "WIN7",
    1: "WIN7",
    2: "WIN8",
    3: "WIN81",
    4: "WIN10",
    5: "WIN11",
}

START_MODES = {0: "Boot", 1: "System", 2: "Automatic", 3: "Manual", 4: "Disabled"}


def is_vxkex_installed():
    if not winreg:
        return False
    for path in (r"SOFTWARE\VXsoft\VxKex", r"SOFTWARE\WOW6432Node\VXsoft\VxKex"):
        try:
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path):
                return True
        except Exception:
            pass
    for p in (
        r"C:\Program Files\VxKex\Kex64\kxnt.dll",
        r"C:\Program Files\VxKex\Kex86\kxnt.dll",
        r"C:\Program Files (x86)\VxKex\Kex86\kxnt.dll",
    ):
        if os.path.isfile(p):
            return True
    return False


def get_vxkex_install_dir():
    if winreg:
        for path in (r"SOFTWARE\VXsoft\VxKex", r"SOFTWARE\WOW6432Node\VXsoft\VxKex"):
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, path) as k:
                    val, _ = winreg.QueryValueEx(k, "KexDir")
                    if val and os.path.isdir(val):
                        return val
            except Exception:
                pass
    for p in (r"C:\Program Files\VxKex", r"C:\Program Files (x86)\VxKex"):
        if os.path.isdir(p):
            return p
    return r"C:\Program Files\VxKex"


def _read_val(key, name, default=None):
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return val
    except Exception:
        return default


def list_vxkex_entries(include_internal=False):
    entries = []
    if not winreg:
        return entries
    access = winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, IFEO_ROOT, 0, access)
    except Exception:
        return entries

    with root:
        i = 0
        while True:
            try:
                subname = winreg.EnumKey(root, i)
                i += 1
            except OSError:
                break
            low = subname.lower()
            is_internal = (low in INTERNAL_KEYS) or subname.startswith("{")
            if is_internal and not include_internal:
                continue
            try:
                with winreg.OpenKey(root, subname, 0, access) as sk:
                    enabled = _read_val(sk, "EnableVxKex", None)
                    spoof = _read_val(sk, "WinVerSpoof", "")
                    strong = _read_val(sk, "StrongVersionSpoof", 0)
                    disable_child = _read_val(sk, "DisableForChild", 0)
                    disable_app = _read_val(sk, "DisableAppSpecific", 0)
                    if enabled is not None or spoof or strong or disable_child or is_internal:
                        entries.append({
                            "exe": subname,
                            "enabled": bool(enabled),
                            "win_ver": str(spoof or "WIN10"),
                            "strong_spoof": bool(strong),
                            "disable_for_child": bool(disable_child),
                            "disable_app_specific": bool(disable_app),
                            "is_internal": is_internal,
                        })
            except Exception:
                continue
    entries.sort(key=lambda e: (e["is_internal"], e["exe"].lower()))
    return entries


def set_vxkex_profile(exe_name, enabled=True, win_ver="WIN10", strong_spoof=True,
                      disable_for_child=False, disable_app_specific=False):
    if not winreg:
        return False, "Registry access is only available on Windows."
    exe_clean = os.path.basename(str(exe_name).strip())
    if not exe_clean:
        return False, "Executable name cannot be empty."
    if isinstance(win_ver, int):
        win_ver = SPOOF_INT_MAP.get(win_ver, "WIN10")
    access = winreg.KEY_WRITE | winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
    try:
        key_path = IFEO_ROOT + "\\" + exe_clean
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, key_path, 0, access) as k:
            winreg.SetValueEx(k, "EnableVxKex", 0, winreg.REG_DWORD, 1 if enabled else 0)
            winreg.SetValueEx(k, "WinVerSpoof", 0, winreg.REG_SZ, str(win_ver or "WIN10"))
            winreg.SetValueEx(k, "StrongVersionSpoof", 0, winreg.REG_DWORD, 1 if strong_spoof else 0)
            winreg.SetValueEx(k, "DisableForChild", 0, winreg.REG_DWORD, 1 if disable_for_child else 0)
            winreg.SetValueEx(k, "DisableAppSpecific", 0, winreg.REG_DWORD, 1 if disable_app_specific else 0)
        return True, "Saved Windows 10/11 compatibility profile for %s." % exe_clean
    except PermissionError:
        return False, "Administrator privileges are required to edit VxKex settings."
    except Exception as exc:
        return False, "Registry update failed: %s" % exc


def save_vxkex_profile(exe_name, spoof=4, strong=True, no_child=False, no_ash=False,
                       filter_path=None, enable=True, **_extra):
    """Compatibility wrapper matching VideoGamePatchesPanel's signature."""
    target = os.path.basename(filter_path) if filter_path else exe_name
    ver_str = SPOOF_INT_MAP.get(spoof, str(spoof or "WIN10")) if isinstance(spoof, int) else str(spoof or "WIN10")
    return set_vxkex_profile(
        target,
        enabled=enable,
        win_ver=ver_str,
        strong_spoof=strong,
        disable_for_child=no_child,
        disable_app_specific=no_ash,
    )


def remove_vxkex_profile(exe_name):
    if not winreg:
        return False, "Windows Registry not available."
    exe_clean = os.path.basename(str(exe_name).strip())
    access = winreg.KEY_WRITE | winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0)
    try:
        key_path = IFEO_ROOT + "\\" + exe_clean
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, access) as k:
            for vname in (
                "EnableVxKex", "WinVerSpoof", "StrongVersionSpoof",
                "DisableForChild", "DisableAppSpecific", "KexDllDir",
            ):
                try:
                    winreg.DeleteValue(k, vname)
                except OSError:
                    pass
        try:
            winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, key_path)
        except OSError:
            pass
        return True, "Removed VxKex profile for %s." % exe_clean
    except PermissionError:
        return False, "Administrator privileges required."
    except Exception as exc:
        return False, "Could not remove profile: %s" % exc


def list_windows_services(filter_text=""):
    services = []
    if not winreg:
        return services
    q = (filter_text or "").strip().lower()
    try:
        root = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SERVICES_ROOT, 0, winreg.KEY_READ)
    except Exception:
        return services
    with root:
        i = 0
        while True:
            try:
                svc = winreg.EnumKey(root, i)
                i += 1
            except OSError:
                break
            try:
                with winreg.OpenKey(root, svc, 0, winreg.KEY_READ) as sk:
                    stype = _read_val(sk, "Type", 0)
                    if not isinstance(stype, int) or not (stype & 0x30):
                        continue
                    display = str(_read_val(sk, "DisplayName", svc) or svc)
                    start_code = _read_val(sk, "Start", 3)
                    img = str(_read_val(sk, "ImagePath", "") or "")
                    if q and (q not in svc.lower() and q not in display.lower() and q not in img.lower()):
                        continue
                    services.append({
                        "name": svc, "display": display,
                        "start": START_MODES.get(start_code, str(start_code)),
                        "image": img,
                    })
            except Exception:
                continue
    services.sort(key=lambda s: s["name"].lower())
    return services


def control_service(service_name, action):
    if os.name != "nt":
        return False, "Windows services control is only available on Windows."
    action = action.lower().strip()
    cmds = {
        "start": ["sc", "start", service_name],
        "stop": ["sc", "stop", service_name],
        "auto": ["sc", "config", service_name, "start=", "auto"],
        "manual": ["sc", "config", service_name, "start=", "demand"],
        "disabled": ["sc", "config", service_name, "start=", "disabled"],
    }
    if action not in cmds:
        return False, "Unsupported service action: %s" % action
    try:
        res = subprocess.run(cmds[action], capture_output=True, text=True, timeout=20, **hidden_subprocess_kwargs())
        out = ((res.stdout or "") + " " + (res.stderr or "")).strip()
        if res.returncode == 0 or "already running" in out.lower() or "not been started" in out.lower():
            return True, out or ("Service '%s' updated (%s)." % (service_name, action))
        return False, out or ("sc.exe exited with code %s" % res.returncode)
    except Exception as exc:
        return False, str(exc)

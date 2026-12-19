import os
import json
import subprocess

try:
    import winreg
except ImportError:
    winreg = None

IFEO_PATH = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Image File Execution Options"
SERVICES_PATH = r"SYSTEM\CurrentControlSet\Services"

WINVER_MAP = {
    "None (Win7)": 0,
    "Windows 8": 2,
    "Windows 8.1": 3,
    "Windows 10": 4,
    "Windows 11": 5,
}
WINVER_REV = {v: k for k, v in WINVER_MAP.items()}


def _get_dword(key, name, default=0):
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return int(val)
    except OSError:
        return default


def _get_str(key, name, default=""):
    try:
        val, _ = winreg.QueryValueEx(key, name)
        return str(val)
    except OSError:
        return default


def _read_kex_entry(reg_key, exe_name, subkey_name=None):
    verifier = _get_str(reg_key, "VerifierDlls")
    if "kexdll" not in verifier.lower():
        return None
    return {
        "exe": exe_name,
        "subkey": subkey_name,
        "filter_path": _get_str(reg_key, "FilterFullPath", "(Any path)"),
        "spoof": _get_dword(reg_key, "KEX_WinVerSpoof", 0),
        "strong": bool(_get_dword(reg_key, "KEX_StrongVersionSpoof", 0)),
        "no_child": bool(_get_dword(reg_key, "KEX_DisableForChild", 0)),
        "no_ash": bool(_get_dword(reg_key, "KEX_DisableAppSpecific", 0)),
    }


def list_vxkex_profiles():
    if not winreg:
        return []
    entries = []
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, IFEO_PATH, 0, winreg.KEY_READ) as ifeo:
        i = 0
        while True:
            try:
                exe_name = winreg.EnumKey(ifeo, i)
                i += 1
            except OSError:
                break
            try:
                with winreg.OpenKey(ifeo, exe_name, 0, winreg.KEY_READ) as appkey:
                    direct = _read_kex_entry(appkey, exe_name, None)
                    if direct:
                        entries.append(direct)
                    j = 0
                    while True:
                        try:
                            sub = winreg.EnumKey(appkey, j)
                            j += 1
                        except OSError:
                            break
                        try:
                            with winreg.OpenKey(appkey, sub, 0, winreg.KEY_READ) as subk:
                                nested = _read_kex_entry(subk, exe_name, sub)
                                if nested:
                                    entries.append(nested)
                        except OSError:
                            continue
            except OSError:
                continue
    return entries


def save_vxkex_profile(exe_name, spoof=4, strong=True, no_child=False, no_ash=False, filter_path=None, subkey=None):
    if not winreg:
        raise RuntimeError("Windows Registry not available.")
    base_path = f"{IFEO_PATH}\\{exe_name}"
    use_filter = bool(filter_path and filter_path != "(Any path)")
    if use_filter:
        with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, base_path, 0, winreg.KEY_SET_VALUE) as parent:
            winreg.SetValueEx(parent, "UseFilter", 0, winreg.REG_DWORD, 1)
        sub_name = subkey if subkey is not None else _find_next_filter_subkey(base_path, filter_path)
        target_path = f"{base_path}\\{sub_name}"
    else:
        target_path = base_path

    with winreg.CreateKeyEx(winreg.HKEY_LOCAL_MACHINE, target_path, 0, winreg.KEY_SET_VALUE) as key:
        if use_filter:
            winreg.SetValueEx(key, "FilterFullPath", 0, winreg.REG_SZ, os.path.normpath(filter_path))
        winreg.SetValueEx(key, "VerifierDlls", 0, winreg.REG_SZ, "KexDll.dll")
        winreg.SetValueEx(key, "GlobalFlag", 0, winreg.REG_DWORD, 0x100)
        winreg.SetValueEx(key, "KEX_WinVerSpoof", 0, winreg.REG_DWORD, int(spoof))
        winreg.SetValueEx(key, "KEX_StrongVersionSpoof", 0, winreg.REG_DWORD, int(bool(strong)))
        winreg.SetValueEx(key, "KEX_DisableForChild", 0, winreg.REG_DWORD, int(bool(no_child)))
        winreg.SetValueEx(key, "KEX_DisableAppSpecific", 0, winreg.REG_DWORD, int(bool(no_ash)))


def _find_next_filter_subkey(base_path, filter_path):
    norm_target = os.path.normpath(filter_path).lower()
    existing_nums = set()
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, base_path, 0, winreg.KEY_READ) as parent:
            i = 0
            while True:
                try:
                    sub = winreg.EnumKey(parent, i)
                    i += 1
                except OSError:
                    break
                if sub.isdigit():
                    existing_nums.add(int(sub))
                try:
                    with winreg.OpenKey(parent, sub, 0, winreg.KEY_READ) as subk:
                        fp = _get_str(subk, "FilterFullPath")
                        if fp and os.path.normpath(fp).lower() == norm_target:
                            return sub
                except OSError:
                    continue
    except OSError:
        pass
    n = 0
    while n in existing_nums:
        n += 1
    return str(n)


def delete_vxkex_profile(exe_name, subkey=None):
    if not winreg:
        raise RuntimeError("Windows Registry not available.")
    target_path = f"{IFEO_PATH}\\{exe_name}"
    if subkey:
        target_path += f"\\{subkey}"

    kex_values = (
        "VerifierDlls",
        "GlobalFlag",
        "KEX_WinVerSpoof",
        "KEX_StrongVersionSpoof",
        "KEX_DisableForChild",
        "KEX_DisableAppSpecific",
        "FilterFullPath",
    )
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, target_path, 0, winreg.KEY_ALL_ACCESS) as key:
        for val_name in kex_values:
            try:
                winreg.DeleteValue(key, val_name)
            except FileNotFoundError:
                pass
        num_subkeys, num_values, _ = winreg.QueryInfoKey(key)
    if num_subkeys == 0 and num_values == 0:
        winreg.DeleteKey(winreg.HKEY_LOCAL_MACHINE, target_path)


def export_profiles_json(file_path):
    profiles = list_vxkex_profiles()
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump({"vxkex_profiles": profiles}, f, indent=2)
    return len(profiles)


def import_profiles_json(file_path):
    with open(file_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    profiles = data.get("vxkex_profiles", [])
    count = 0
    for p in profiles:
        save_vxkex_profile(
            exe_name=p["exe"],
            spoof=p.get("spoof", 4),
            strong=p.get("strong", True),
            no_child=p.get("no_child", False),
            no_ash=p.get("no_ash", False),
            filter_path=None if p.get("filter_path") == "(Any path)" else p.get("filter_path"),
            subkey=p.get("subkey"),
        )
        count += 1
    return count


def sync_folder_updates(root_folder, exe_name, spoof=4, strong=True, no_child=False, no_ash=False):
    """
    Scan a folder (e.g. %LOCALAPPDATA%\SomeElectronApp) for any versioned subfolders
    containing exe_name and ensure VxKex UseFilter profiles are applied to all copies.
    """
    applied = []
    target_low = exe_name.lower()
    for dirpath, _, filenames in os.walk(root_folder):
        for fn in filenames:
            if fn.lower() == target_low:
                full = os.path.normpath(os.path.join(dirpath, fn))
                save_vxkex_profile(
                    exe_name=fn,
                    spoof=spoof,
                    strong=strong,
                    no_child=no_child,
                    no_ash=no_ash,
                    filter_path=full,
                )
                applied.append(full)
    return applied


def list_third_party_services():
    """List installed Windows background services with non-System32 executables."""
    if not winreg:
        return []
    windir = os.environ.get("WINDIR", r"C:\Windows").lower()
    services = []
    try:
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, SERVICES_PATH, 0, winreg.KEY_READ) as root:
            i = 0
            while True:
                try:
                    svc_name = winreg.EnumKey(root, i)
                    i += 1
                except OSError:
                    break
                try:
                    with winreg.OpenKey(root, svc_name, 0, winreg.KEY_READ) as sk:
                        img = _get_str(sk, "ImagePath")
                        svc_type = _get_dword(sk, "Type", 0)
                        display = _get_str(sk, "DisplayName", svc_name)
                        # Only user-mode services (0x10 Own Process, 0x20 Share Process)
                        if not img or not (svc_type & 0x30):
                            continue
                        exe_path = _extract_exe_path(img)
                        if not exe_path or not os.path.isfile(exe_path):
                            continue
                        if exe_path.lower().startswith(windir):
                            continue
                        services.append({
                            "service": svc_name,
                            "display": display,
                            "exe_path": exe_path,
                            "exe_name": os.path.basename(exe_path),
                        })
                except OSError:
                    continue
    except OSError:
        pass
    services.sort(key=lambda s: s["display"].lower())
    return services


def _extract_exe_path(image_path):
    raw = os.path.expandvars(image_path.strip())
    if raw.startswith('"'):
        parts = raw.split('"')
        if len(parts) >= 2:
            return parts[1]
    lower = raw.lower()
    idx = lower.find(".exe")
    if idx != -1:
        return raw[: idx + 4].strip()
    return raw.split()[0] if raw else ""


def launch_stubborn_installer(installer_path, spoof=4, strong=True):
    """Apply Win10 VxKex profile to a stubborn setup.exe and launch it."""
    exe_name = os.path.basename(installer_path)
    save_vxkex_profile(
        exe_name=exe_name,
        spoof=spoof,
        strong=strong,
        no_child=False,
        no_ash=False,
        filter_path=os.path.normpath(installer_path),
    )
    subprocess.Popen([installer_path], cwd=os.path.dirname(os.path.abspath(installer_path)))
    return exe_name

"""
Built-In 1-Click Windows 7 Power Mods & System Tweaks (Python 3.7 compatible).
Zero external downloads — every tweak runs locally, shows live ON/OFF status,
asks user confirmation in the GUI, and can be cleanly undone with one click!
"""
import os
import subprocess

try:
    import winreg
except ImportError:
    winreg = None

from src.core.health_scanner import is_admin


def _no_win():
    return getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000) if os.name == "nt" else 0


def _reg_key_exists(root, path):
    if not winreg:
        return False
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ):
            return True
    except OSError:
        return False


def _reg_read_val(root, path, name, default=None):
    if not winreg:
        return default
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, name)
            return val
    except OSError:
        return default


def _reg_delete_tree(root, path):
    if not winreg:
        return
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_ALL_ACCESS) as k:
            while True:
                try:
                    sub = winreg.EnumKey(k, 0)
                    _reg_delete_tree(root, f"{path}\\{sub}")
                except OSError:
                    break
        winreg.DeleteKey(root, path)
    except OSError:
        pass


def _reg_set(root, path, name, value, reg_type):
    with winreg.CreateKeyEx(root, path, 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, name, 0, reg_type, value)


def _reg_del_val(root, path, name):
    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, name)
    except OSError:
        pass


# ------------------------------------------------------------------
# 1. Take Ownership (Right-Click Menu for Files & Folders)
# ------------------------------------------------------------------
def check_take_ownership():
    return _reg_key_exists(winreg.HKEY_CLASSES_ROOT, r"*\shell\runas") if winreg else False


def apply_take_ownership(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    paths = [r"*\shell\runas", r"Directory\shell\runas"]
    if not enable:
        for p in paths:
            _reg_delete_tree(winreg.HKEY_CLASSES_ROOT, p)
        return True, "Removed 'Take Ownership' from your right-click menu."

    file_cmd = 'cmd.exe /c takeown /f "%1" && icacls "%1" /grant administrators:F'
    dir_cmd = 'cmd.exe /c takeown /f "%1" /r /d y && icacls "%1" /grant administrators:F /t'
    for p, cmd in ((paths[0], file_cmd), (paths[1], dir_cmd)):
        _reg_set(winreg.HKEY_CLASSES_ROOT, p, "", "Take Ownership", winreg.REG_SZ)
        _reg_set(winreg.HKEY_CLASSES_ROOT, p, "NoWorkingDirectory", "", winreg.REG_SZ)
        _reg_set(winreg.HKEY_CLASSES_ROOT, f"{p}\\command", "", cmd, winreg.REG_SZ)
        _reg_set(winreg.HKEY_CLASSES_ROOT, f"{p}\\command", "IsolatedCommand", cmd, winreg.REG_SZ)
    return True, "Added 'Take Ownership' to your right-click menu for files and folders!"


# ------------------------------------------------------------------
# 2. God Mode Folder on Desktop
# ------------------------------------------------------------------
def _god_mode_path():
    return os.path.join(os.path.expanduser("~"), "Desktop", "GodMode.{ED7BA470-8E54-465E-825C-99712043E01C}")


def check_god_mode():
    return os.path.isdir(_god_mode_path())


def apply_god_mode(enable=True):
    path = _god_mode_path()
    if enable:
        os.makedirs(path, exist_ok=True)
        return True, "Created the 'GodMode' master Control Panel folder right on your Desktop!"
    if os.path.isdir(path):
        try:
            os.rmdir(path)
            return True, "Removed the GodMode folder from your Desktop."
        except Exception as e:
            return False, f"Could not remove GodMode folder: {e}"
    return True, "GodMode folder is already removed."


# ------------------------------------------------------------------
# 3. Open Admin Command Prompt Here (Right-Click Menu)
# ------------------------------------------------------------------
def check_admin_cmd():
    return _reg_key_exists(winreg.HKEY_CLASSES_ROOT, r"Directory\Background\shell\RabbitAdminCmd") if winreg else False


def apply_admin_cmd(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    targets = [
        (r"Directory\shell\RabbitAdminCmd", 'cmd.exe /s /k pushd "%V"'),
        (r"Directory\Background\shell\RabbitAdminCmd", 'cmd.exe /s /k pushd "%V"'),
    ]
    if not enable:
        for p, _ in targets:
            _reg_delete_tree(winreg.HKEY_CLASSES_ROOT, p)
        return True, "Removed 'Open Admin Command Prompt Here' from right-click menu."
    for p, cmd in targets:
        _reg_set(winreg.HKEY_CLASSES_ROOT, p, "", "Open Admin Command Prompt Here", winreg.REG_SZ)
        _reg_set(winreg.HKEY_CLASSES_ROOT, p, "HasLUAShield", "", winreg.REG_SZ)
        _reg_set(winreg.HKEY_CLASSES_ROOT, f"{p}\\command", "", cmd, winreg.REG_SZ)
    return True, "Added 'Open Admin Command Prompt Here' to every folder's right-click menu!"


# ------------------------------------------------------------------
# 4. Kill Windows 7 Telemetry, GWX & End-of-Support Nag Popups
# ------------------------------------------------------------------
def check_kill_telemetry():
    if not winreg:
        return False
    eos = _reg_read_val(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\EOSNotify", "DiscontinueEOS", 0)
    gwx = _reg_read_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\Gwx", "DisableGwx", 0)
    return bool(eos == 1 and gwx == 1)


def apply_kill_telemetry(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    val = 1 if enable else 0
    _reg_set(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\EOSNotify", "DiscontinueEOS", val, winreg.REG_DWORD)
    _reg_set(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\Gwx", "DisableGwx", val, winreg.REG_DWORD)
    _reg_set(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate", "DisableOSUpgrade", val, winreg.REG_DWORD)
    _reg_set(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\Windows\DataCollection", "AllowTelemetry", 0 if enable else 1, winreg.REG_DWORD)
    _reg_set(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Policies\Microsoft\SQMClient\Windows", "CEIPEnable", 0 if enable else 1, winreg.REG_DWORD)
    # Disable DiagTrack service if installed via old Win7 telemetry KBs
    start_mode = "disabled" if enable else "demand"
    for svc in ("DiagTrack", "dmwappushservice"):
        subprocess.run(["sc", "config", svc, f"start={start_mode}"], capture_output=True, creationflags=_no_win())
        if enable:
            subprocess.run(["sc", "stop", svc], capture_output=True, creationflags=_no_win())
    if enable:
        return True, "Killed Windows 7 Telemetry (DiagTrack), Win10 upgrade nags (GWX), and End-of-Support popups!"
    return True, "Restored default Windows 7 telemetry and notification flags."


# ------------------------------------------------------------------
# 5. Show File Extensions & Hidden Files in Windows Explorer
# ------------------------------------------------------------------
def check_show_ext_hidden():
    if not winreg:
        return False
    p = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
    hide_ext = _reg_read_val(winreg.HKEY_CURRENT_USER, p, "HideFileExt", 1)
    hidden = _reg_read_val(winreg.HKEY_CURRENT_USER, p, "Hidden", 2)
    return hide_ext == 0 and hidden == 1


def apply_show_ext_hidden(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    p = r"Software\Microsoft\Windows\CurrentVersion\Explorer\Advanced"
    _reg_set(winreg.HKEY_CURRENT_USER, p, "HideFileExt", 0 if enable else 1, winreg.REG_DWORD)
    _reg_set(winreg.HKEY_CURRENT_USER, p, "Hidden", 1 if enable else 2, winreg.REG_DWORD)
    if enable:
        return True, "File extensions (.exe, .dll, .bat) and hidden folders are now visible in Explorer! (Press F5 in open folders.)"
    return True, "Reverted Explorer back to hiding extensions and hidden files."


# ------------------------------------------------------------------
# 6. Remove Desktop Shortcut Arrows
# ------------------------------------------------------------------
def check_no_shortcut_arrow():
    if not winreg:
        return False
    val = _reg_read_val(
        winreg.HKEY_LOCAL_MACHINE,
        r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Icons",
        "29",
        "",
    )
    return bool(val)


def apply_no_shortcut_arrow(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    p = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Explorer\Shell Icons"
    if enable:
        # Built-in transparent icon #50 inside shell32.dll (cleanest Win7 trick, no black squares!)
        _reg_set(winreg.HKEY_LOCAL_MACHINE, p, "29", r"%windir%\System32\shell32.dll,-50", winreg.REG_SZ)
        return True, "Removed Desktop shortcut arrows! Sign out or restart Explorer to see the clean icons."
    _reg_del_val(winreg.HKEY_LOCAL_MACHINE, p, "29")
    return True, "Restored classic Windows 7 shortcut arrows (takes effect after sign-out/reboot)."


# ------------------------------------------------------------------
# 7. Disable Hibernation (Frees 4-8 GB on C: drive)
# ------------------------------------------------------------------
def check_disable_hibernation():
    sys_drive = os.environ.get("SystemDrive", "C:")
    return not os.path.isfile(os.path.join(sys_drive + os.sep, "hiberfil.sys"))


def apply_disable_hibernation(enable=True):
    if os.name != "nt":
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    arg = "off" if enable else "on"
    res = subprocess.run(["powercfg", "-h", arg], capture_output=True, text=True, creationflags=_no_win())
    if res.returncode == 0:
        if enable:
            return True, "Disabled Hibernation and deleted hiberfil.sys — freed several GB on your C: drive!"
        return True, "Re-enabled Windows 7 Hibernation."
    return False, f"powercfg returned code {res.returncode}: {res.stderr}"


# ------------------------------------------------------------------
# 8. High Performance Power Plan & Unpark All CPU Cores
# ------------------------------------------------------------------
def check_unpark_cpu():
    if os.name != "nt":
        return False
    try:
        res = subprocess.run(["powercfg", "/getactivescheme"], capture_output=True, text=True, creationflags=_no_win())
        return "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c" in (res.stdout or "").lower()
    except Exception:
        return False


def apply_unpark_cpu(enable=True):
    if os.name != "nt":
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    HIGH_PERF = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
    BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
    SUB_PROC = "54533251-82be-4824-96c1-47b60b740d00"
    CORE_MIN = "0cc5b647-c1df-4637-891a-dec35c318583"
    if enable:
        subprocess.run(["powercfg", "/setactive", HIGH_PERF], capture_output=True, creationflags=_no_win())
        subprocess.run(["powercfg", "/setacvalueindex", HIGH_PERF, SUB_PROC, CORE_MIN, "100"], capture_output=True, creationflags=_no_win())
        subprocess.run(["powercfg", "/setactive", HIGH_PERF], capture_output=True, creationflags=_no_win())
        return True, "Activated High Performance Power Plan and unparked 100% of CPU cores for faster gaming & app response!"
    subprocess.run(["powercfg", "/setactive", BALANCED], capture_output=True, creationflags=_no_win())
    return True, "Switched back to Windows 7 Balanced Power Plan."


# ------------------------------------------------------------------
# 9. Verbose Boot & Shutdown Status Messages
# ------------------------------------------------------------------
def check_verbose_boot():
    if not winreg:
        return False
    val = _reg_read_val(winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System", "VerboseStatus", 0)
    return val == 1


def apply_verbose_boot(enable=True):
    if os.name != "nt" or not winreg:
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    p = r"SOFTWARE\Microsoft\Windows\CurrentVersion\Policies\System"
    _reg_set(winreg.HKEY_LOCAL_MACHINE, p, "VerboseStatus", 1 if enable else 0, winreg.REG_DWORD)
    if enable:
        return True, "Enabled Verbose Boot & Shutdown messages — Windows 7 will show exact service status on startup/shutdown!"
    return True, "Disabled Verbose Boot & Shutdown messages."


# ------------------------------------------------------------------
# 10. Fast Privacy DNS Switcher (Cloudflare 1.1.1.1 + Quad9 9.9.9.9)
# ------------------------------------------------------------------
def _get_connected_net_interfaces():
    if os.name != "nt":
        return []
    names = []
    try:
        res = subprocess.run(["netsh", "interface", "show", "interface"], capture_output=True, text=True, creationflags=_no_win())
        for line in (res.stdout or "").splitlines():
            if "Connected" in line:
                parts = line.split()
                if len(parts) >= 4:
                    names.append(" ".join(parts[3:]))
    except Exception:
        pass
    return names


def check_fast_dns():
    if os.name != "nt":
        return False
    try:
        res = subprocess.run(["netsh", "interface", "ip", "show", "dns"], capture_output=True, text=True, creationflags=_no_win())
        out = res.stdout or ""
        return "1.1.1.1" in out or "9.9.9.9" in out
    except Exception:
        return False


def apply_fast_dns(enable=True):
    if os.name != "nt":
        return False, "Only runs on Windows."
    if not is_admin():
        return False, "Run Rabbit's Patcher as Administrator first."
    ifaces = _get_connected_net_interfaces()
    if not ifaces:
        return False, "No active network adapters detected."
    for iface in ifaces:
        if enable:
            subprocess.run(["netsh", "interface", "ip", "set", "dns", f'name="{iface}"', "static", "1.1.1.1"], capture_output=True, creationflags=_no_win())
            subprocess.run(["netsh", "interface", "ip", "add", "dns", f'name="{iface}"', "9.9.9.9", "index=2"], capture_output=True, creationflags=_no_win())
        else:
            subprocess.run(["netsh", "interface", "ip", "set", "dns", f'name="{iface}"', "dhcp"], capture_output=True, creationflags=_no_win())
    subprocess.run(["ipconfig", "/flushdns"], capture_output=True, creationflags=_no_win())
    if enable:
        return True, f"Switched DNS to Cloudflare (1.1.1.1) + Quad9 Security (9.9.9.9) on {', '.join(ifaces)} and flushed DNS cache!"
    return True, f"Reset DNS back to automatic (DHCP) on {', '.join(ifaces)}."


# Registry of all 10 built-in 1-click offline mods
BUILTIN_MODS = [
    {
        "id": "mod_take_ownership",
        "group": "1-Click System Tweaks",
        "title": "Take Ownership (Right-Click Menu Mod)",
        "desc": "Adds 'Take Ownership' to your right-click menu on any file or folder so you can bypass 'TrustedInstaller' locks instantly.",
        "check": check_take_ownership,
        "apply": apply_take_ownership,
    },
    {
        "id": "mod_god_mode",
        "group": "1-Click System Tweaks",
        "title": "God Mode Master Control Folder (Desktop)",
        "desc": "Creates a single searchable 'GodMode' folder on your Desktop containing every hidden Windows 7 setting and admin tool.",
        "check": check_god_mode,
        "apply": apply_god_mode,
    },
    {
        "id": "mod_admin_cmd",
        "group": "1-Click System Tweaks",
        "title": "Open Admin Command Prompt Here (Right-Click)",
        "desc": "Adds an Administrator Command Prompt shortcut directly inside every folder's right-click menu.",
        "check": check_admin_cmd,
        "apply": apply_admin_cmd,
    },
    {
        "id": "mod_kill_telemetry",
        "group": "1-Click System Tweaks",
        "title": "Kill Win7 Telemetry & End-of-Support Nag Popups",
        "desc": "Stops Microsoft's DiagTrack telemetry service, blocks Win10 GWX upgrade prompts, and silences Win7 End-of-Support full-screen nags.",
        "check": check_kill_telemetry,
        "apply": apply_kill_telemetry,
    },
    {
        "id": "mod_unpark_cpu",
        "group": "1-Click System Tweaks",
        "title": "High Performance & Unpark All CPU Cores",
        "desc": "Turns on High Performance power mode and stops Windows 7 from putting CPU cores to sleep — snappier desktop and smoother games.",
        "check": check_unpark_cpu,
        "apply": apply_unpark_cpu,
    },
    {
        "id": "mod_disable_hibernation",
        "group": "1-Click System Tweaks",
        "title": "Disable Hibernation (Free 4-8 GB on C: Drive)",
        "desc": "Deletes the huge hidden hiberfil.sys file on desktop PCs to instantly reclaim gigabytes of hard drive space.",
        "check": check_disable_hibernation,
        "apply": apply_disable_hibernation,
    },
    {
        "id": "mod_fast_dns",
        "group": "1-Click System Tweaks",
        "title": "Fast Privacy DNS (Cloudflare 1.1.1.1 + Quad9)",
        "desc": "Switches your active network adapter to fast, malware-blocking DNS (1.1.1.1 & 9.9.9.9) and flushes old DNS cache.",
        "check": check_fast_dns,
        "apply": apply_fast_dns,
    },
    {
        "id": "mod_show_ext_hidden",
        "group": "1-Click System Tweaks",
        "title": "Show File Extensions & Hidden Folders",
        "desc": "Makes Windows 7 Explorer always show real file endings (.exe, .dll, .zip) and hidden AppData folders cleanly.",
        "check": check_show_ext_hidden,
        "apply": apply_show_ext_hidden,
    },
    {
        "id": "mod_no_shortcut_arrow",
        "group": "1-Click System Tweaks",
        "title": "Remove Desktop Shortcut Arrows",
        "desc": "Removes the little curved shortcut arrow overlay on Desktop icons for a cleaner custom look.",
        "check": check_no_shortcut_arrow,
        "apply": apply_no_shortcut_arrow,
    },
    {
        "id": "mod_verbose_boot",
        "group": "1-Click System Tweaks",
        "title": "Verbose Startup & Shutdown Status Messages",
        "desc": "Shows exactly which Windows 7 service or driver is loading during startup and shutdown instead of generic 'Welcome' text.",
        "check": check_verbose_boot,
        "apply": apply_verbose_boot,
    },
]

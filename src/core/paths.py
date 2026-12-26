"""
Centralized path resolution for Rabbit's Windows 7 Universal Revival Patcher v6.0.
Works identically in source mode (`python main.py`) and frozen PyInstaller `--onefile` EXEs.
"""

import os
import sys

APP_VERSION = "6.0"
APP_NAME = "Rabbit's Windows 7 Universal Revival Patcher"
APP_EXE_NAME = "RabbitsWin7UniversalRevivalPatcher.exe"


def is_frozen():
    return bool(getattr(sys, "frozen", False))


def get_bundle_dir():
    """Directory containing bundled read-only data/assets/stubs."""
    if is_frozen() and hasattr(sys, "_MEIPASS"):
        return sys._MEIPASS
    # src/core/paths.py -> repo root is 2 levels up from src/core
    return os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def get_exe_dir():
    """Directory containing the running EXE (or repo root when run from source)."""
    if is_frozen():
        return os.path.dirname(os.path.abspath(sys.executable))
    return get_bundle_dir()


def get_asset_path(*parts):
    """Locate a file inside bundled or local assets/."""
    candidates = [
        os.path.join(get_bundle_dir(), "assets", *parts),
        os.path.join(get_exe_dir(), "assets", *parts),
        os.path.join(get_bundle_dir(), *parts),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def get_data_path(filename="fix_database.json"):
    """Locate a data file (such as fix_database.json)."""
    candidates = [
        os.path.join(get_bundle_dir(), "data", filename),
        os.path.join(get_exe_dir(), "data", filename),
        os.path.join(get_bundle_dir(), filename),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def get_stub_dll_path(is_64bit=True):
    """Locate bundled stub_shim_x64.dll or stub_shim_x86.dll."""
    fname = "stub_shim_x64.dll" if is_64bit else "stub_shim_x86.dll"
    candidates = [
        os.path.join(get_bundle_dir(), "stubs", fname),
        os.path.join(get_bundle_dir(), fname),
        os.path.join(get_exe_dir(), "stubs", fname),
        os.path.join(get_exe_dir(), fname),
        os.path.join(get_bundle_dir(), "dist", fname),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def get_downloads_dir():
    """User-visible folder where patches/installers are stored (never %TEMP%)."""
    home = os.path.expanduser("~")
    dl = os.path.join(home, "Downloads", "RabbitsWin7Patches")
    try:
        os.makedirs(dl, exist_ok=True)
        return dl
    except Exception:
        fallback = os.path.join(os.environ.get("TEMP", home), "RabbitsWin7Patches")
        os.makedirs(fallback, exist_ok=True)
        return fallback


def get_config_dir():
    """Per-user config folder under %APPDATA%."""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    cfg = os.path.join(base, "RabbitsWin7Revival")
    try:
        os.makedirs(cfg, exist_ok=True)
    except Exception:
        pass
    return cfg


def get_install_dir():
    """Default installation folder on Windows 7."""
    pf = os.environ.get("ProgramFiles", r"C:\Program Files")
    return os.path.join(pf, "RabbitsWin7Revival")


def get_startup_log_path():
    return os.path.join(
        os.environ.get("TEMP", os.path.expanduser("~")),
        "RabbitsWin7Patcher_startup.log",
    )

"""
Crash-safe startup logger, OpenSSL Win7 compatibility guard, and silent subprocess helpers.
"""

import faulthandler
import os
import sys
import traceback
from datetime import datetime

from src.core.paths import APP_VERSION, get_startup_log_path

CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_FAULT_FILE = None


def configure_win7_openssl_guard():
    """
    Disable OpenSSL AVX/AVX2 CPU instruction paths that can trigger
    0xc000001d (Illegal Instruction) crashes on older Windows 7 SP1 CPUs.
    Must be called BEFORE importing ssl or requests.
    """
    os.environ.setdefault("OPENSSL_ia32cap", "~0x200000200000000")


def init_startup_logging():
    """Enable faulthandler + crash-safe file log in %TEMP%."""
    global _FAULT_FILE
    log_path = get_startup_log_path()
    try:
        _FAULT_FILE = open(log_path, "a", encoding="utf-8", errors="replace")
        _FAULT_FILE.write("\n" + "=" * 64 + "\n")
        _FAULT_FILE.write(
            "[%s] Starting Rabbit's Win7 Universal Revival Patcher v%s\n"
            % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), APP_VERSION)
        )
        _FAULT_FILE.write("Python: %s | Frozen: %s\n" % (sys.version.replace("\n", " "), getattr(sys, "frozen", False)))
        _FAULT_FILE.write("Executable: %s\n" % sys.executable)
        _FAULT_FILE.flush()
        faulthandler.enable(file=_FAULT_FILE, all_threads=True)
    except Exception:
        pass
    return log_path


def log_info(msg):
    try:
        if _FAULT_FILE and not _FAULT_FILE.closed:
            _FAULT_FILE.write("[%s] INFO: %s\n" % (datetime.now().strftime("%H:%M:%S"), msg))
            _FAULT_FILE.flush()
    except Exception:
        pass


def log_error(context, exc=None):
    try:
        if _FAULT_FILE and not _FAULT_FILE.closed:
            _FAULT_FILE.write("[%s] ERROR (%s): %s\n" % (datetime.now().strftime("%H:%M:%S"), context, exc or ""))
            if exc is not None:
                _FAULT_FILE.write(traceback.format_exc() + "\n")
            _FAULT_FILE.flush()
    except Exception:
        pass


def hidden_subprocess_kwargs():
    """Return kwargs dict that prevents black CMD/PowerShell console flashes on Windows."""
    if os.name == "nt":
        return {"creationflags": CREATE_NO_WINDOW}
    return {}


def ps_escape_single_quoted(text):
    """Safely escape a string for PowerShell single-quoted literals."""
    return str(text or "").replace("'", "''")

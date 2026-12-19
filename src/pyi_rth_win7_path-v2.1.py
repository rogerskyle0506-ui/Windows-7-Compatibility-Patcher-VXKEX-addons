"""PyInstaller runtime hook: ensure _MEIPASS is at the front of PATH on Windows 7."""
import os
import sys

if os.name == "nt" and hasattr(sys, "_MEIPASS"):
    meipass = sys._MEIPASS
    cur_path = os.environ.get("PATH", "")
    if meipass and meipass.lower() not in cur_path.lower():
        os.environ["PATH"] = meipass + os.pathsep + cur_path

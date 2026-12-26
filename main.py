"""Rabbit's Windows 7 Universal Revival Patcher v6.0 — Obsidian Forge Edition."""

import os
import sys

_ROOT = os.path.dirname(os.path.abspath(__file__))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from src.core.logger import configure_win7_openssl_guard

configure_win7_openssl_guard()

from src.ui.app_shell import main

if __name__ == "__main__":
    main()

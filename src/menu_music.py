"""
Native Windows 7 Background Menu Music Player (Python 3.7 compatible).
Uses built-in Windows winmm.dll (mciSendStringW) — zero extra DLLs or pip installs.
Plays bundled assets/menu_music.mp3 (or .wav) automatically on loop at a fixed,
clear, non-startling volume (35% / MCI 350) across Setup & Main screens.
"""
import os
import sys
import ctypes
from rabbit_theme import find_asset_path

MCI_ALIAS = "rabbit_menu_bgm"
FIXED_VOLUME_PCT = 35  # Clear vocals without startling users (350 / 1000 MCI)


def _find_music_file():
    """Find bundled soundtrack inside assets/ (prefers standardized menu_music.mp3)."""
    for name in ("menu_music.mp3", "menu_music.wav"):
        found = find_asset_path(os.path.join("assets", name))
        if found:
            return found

    search_dirs = []
    if hasattr(sys, "_MEIPASS"):
        search_dirs.append(os.path.join(sys._MEIPASS, "assets"))
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    search_dirs.append(os.path.join(base, "assets"))
    search_dirs.append(os.path.join(os.getcwd(), "assets"))

    for folder in search_dirs:
        if os.path.isdir(folder):
            for fn in sorted(os.listdir(folder)):
                if fn.lower().endswith((".mp3", ".wav")):
                    return os.path.join(folder, fn)
    return None


def _to_short_path(path):
    """Convert path to Windows 8.3 short path so MCI never chokes on spaces or apostrophes."""
    if os.name != "nt":
        return path
    try:
        buf = ctypes.create_unicode_buffer(512)
        n = ctypes.windll.kernel32.GetShortPathNameW(path, buf, len(buf))
        if 0 < n < len(buf):
            return buf.value
    except Exception:
        pass
    return path


class MenuMusicPlayer:
    """Windows MCI background music loop player at a fixed comfortable level."""

    def __init__(self, volume_pct=FIXED_VOLUME_PCT):
        self.volume = max(1, min(100, int(volume_pct)))
        self.is_open = False
        self.is_playing = False
        self.music_path = _find_music_file()
        self.last_error = ""

    @property
    def available(self):
        return os.name == "nt" and bool(self.music_path and os.path.isfile(self.music_path))

    def _mci(self, command):
        if os.name != "nt":
            return 0
        try:
            err = ctypes.windll.winmm.mciSendStringW(command, None, 0, 0)
            if err != 0:
                self.last_error = f"MCI code {err} on: {command}"
            return err
        except Exception as e:
            self.last_error = str(e)
            return -1

    def start(self):
        """Open and start looping background music cleanly (call on Tk main thread)."""
        if not self.available:
            return False
        if self.is_playing:
            return True
        try:
            self.stop()
            safe_path = _to_short_path(self.music_path)
            err = self._mci(f'open "{safe_path}" type mpegvideo alias {MCI_ALIAS}')
            if err != 0 and safe_path.lower().endswith(".wav"):
                err = self._mci(f'open "{safe_path}" type waveaudio alias {MCI_ALIAS}')
            if err != 0:
                return False
            self.is_open = True
            self._mci(f"setaudio {MCI_ALIAS} volume to {int(self.volume * 10)}")
            err = self._mci(f"play {MCI_ALIAS} repeat")
            if err != 0:
                err = self._mci(f"play {MCI_ALIAS}")
            self.is_playing = (err == 0)
            return self.is_playing
        except Exception as e:
            self.last_error = str(e)
            return False

    def stop(self):
        if self.is_open:
            self._mci(f"stop {MCI_ALIAS}")
            self._mci(f"close {MCI_ALIAS}")
        self.is_open = False
        self.is_playing = False

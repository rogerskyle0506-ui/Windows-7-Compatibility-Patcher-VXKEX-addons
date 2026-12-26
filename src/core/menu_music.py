"""
Bulletproof Windows 7 Background Menu Music Player (Python 3.7 compatible).
1. Primary: Plays bundled assets/menu_music.wav via Python's built-in winsound.PlaySound
   (volume 50% pre-baked at build time — zero codec bugs, zero MCI failures, zero mute button).
2. Fallback: If only assets/menu_music.mp3 is present, strips any ID3v2.4 header that
   breaks Windows 7 MCI and plays via winmm.dll mciSendStringW at 50% volume.
"""
import os
import sys
import ctypes
import tempfile
from src.core.paths import get_asset_path as find_asset_path

try:
    import winsound
except ImportError:
    winsound = None

MCI_ALIAS = "rabbit_menu_bgm"
FIXED_VOLUME_PCT = 50


def _find_music_file():
    """Prefer built-in menu_music.wav (100% native Win7 winsound), then menu_music.mp3."""
    for name in ("menu_music.wav", "menu_music.mp3"):
        found = find_asset_path(os.path.join("assets", name))
        if found:
            return found

    search_dirs = []
    if hasattr(sys, "_MEIPASS"):
        search_dirs.append(os.path.join(sys._MEIPASS, "assets"))
    base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    search_dirs.append(os.path.join(base, "assets"))
    search_dirs.append(os.path.join(os.getcwd(), "assets"))

    for ext in (".wav", ".mp3"):
        for folder in search_dirs:
            if os.path.isdir(folder):
                for fn in sorted(os.listdir(folder)):
                    if fn.lower().endswith(ext):
                        return os.path.join(folder, fn)
    return None


def _strip_id3v2_to_temp(mp3_path):
    """Strip ID3v2 tags (especially ID3v2.4 + cover art) that break Windows 7 MCI mpegvideo."""
    try:
        with open(mp3_path, "rb") as f:
            head = f.read(10)
            if len(head) == 10 and head[:3] == b"ID3":
                tag_size = (
                    ((head[6] & 0x7F) << 21)
                    | ((head[7] & 0x7F) << 14)
                    | ((head[8] & 0x7F) << 7)
                    | (head[9] & 0x7F)
                )
                offset = 10 + tag_size
                if head[5] & 0x10:  # optional footer
                    offset += 10
                f.seek(offset)
                clean_bytes = f.read()
                out_path = os.path.join(tempfile.gettempdir(), "rabbit_bgm_clean.mp3")
                with open(out_path, "wb") as out_f:
                    out_f.write(clean_bytes)
                return out_path
    except Exception:
        pass
    return mp3_path


def _to_short_path(path):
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
    """Automatic looping background music player at a fixed clear vocal level (no mute button)."""

    def __init__(self, volume_pct=FIXED_VOLUME_PCT, log_cb=None):
        self.volume = max(1, min(100, int(volume_pct)))
        self.log_cb = log_cb
        self.mode = None  # "winsound" or "mci"
        self.is_playing = False
        self.music_path = _find_music_file()
        self.last_error = ""

    def _log(self, msg):
        if callable(self.log_cb):
            try:
                self.log_cb(msg)
            except Exception:
                pass

    @property
    def available(self):
        return os.name == "nt" and bool(self.music_path and os.path.isfile(self.music_path))

    def _mci(self, command):
        if os.name != "nt":
            return 0
        try:
            fn = ctypes.windll.winmm.mciSendStringW
            fn.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint, ctypes.c_void_p]
            fn.restype = ctypes.c_uint
            err = fn(command, None, 0, 0)
            if err != 0:
                self.last_error = f"MCI error {err} on: {command}"
            return err
        except Exception as e:
            self.last_error = str(e)
            return -1

    def start(self):
        """Start looping background soundtrack on Windows 7."""
        if not self.available:
            self._log("[AUDIO] No bundled menu soundtrack found.")
            return False
        if self.is_playing:
            return True

        # Path 1: Native Windows 7 PCM WAV via winsound (100% reliable, volume pre-baked at 50%)
        if self.music_path.lower().endswith(".wav") and winsound is not None:
            try:
                winsound.PlaySound(
                    self.music_path,
                    winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_LOOP,
                )
                self.mode = "winsound"
                self.is_playing = True
                self._log(f"[AUDIO] Playing background soundtrack ({os.path.basename(self.music_path)})")
                return True
            except Exception as e:
                self.last_error = f"winsound failed: {e}"
                self._log(f"[AUDIO] winsound fallback: {e}")

        # Path 2: Fallback to MCI with ID3v2 stripped
        try:
            self.stop()
            play_path = self.music_path
            if play_path.lower().endswith(".mp3"):
                play_path = _strip_id3v2_to_temp(play_path)
            safe_path = _to_short_path(play_path)
            err = self._mci(f'open "{safe_path}" type mpegvideo alias {MCI_ALIAS}')
            if err != 0 and safe_path.lower().endswith(".wav"):
                err = self._mci(f'open "{safe_path}" type waveaudio alias {MCI_ALIAS}')
            if err != 0:
                self._log(f"[AUDIO] Could not start soundtrack: {self.last_error}")
                return False
            self.mode = "mci"
            self._mci(f"setaudio {MCI_ALIAS} volume to {int(self.volume * 10)}")
            err = self._mci(f"play {MCI_ALIAS} repeat")
            if err != 0:
                err = self._mci(f"play {MCI_ALIAS}")
            self.is_playing = (err == 0)
            if self.is_playing:
                self._log(f"[AUDIO] Playing background soundtrack via MCI ({os.path.basename(play_path)})")
            else:
                self._log(f"[AUDIO] Playback error: {self.last_error}")
            return self.is_playing
        except Exception as e:
            self.last_error = str(e)
            self._log(f"[AUDIO] Playback exception: {e}")
            return False

    def stop(self):
        if self.mode == "winsound" and winsound is not None:
            try:
                winsound.PlaySound(None, 0)
            except Exception:
                pass
        elif self.mode == "mci":
            self._mci(f"stop {MCI_ALIAS}")
            self._mci(f"close {MCI_ALIAS}")
        self.mode = None
        self.is_playing = False

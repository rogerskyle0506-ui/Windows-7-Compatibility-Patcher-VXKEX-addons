import os
import sys
import json
import re
import urllib.parse


def get_resource_path(rel_path):
    """Resolve resource paths whether running from source or PyInstaller onefile EXE."""
    if hasattr(sys, "_MEIPASS"):
        candidate = os.path.join(sys._MEIPASS, rel_path)
        if os.path.isfile(candidate):
            return candidate
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidate = os.path.join(base_dir, rel_path)
    if os.path.isfile(candidate):
        return candidate
    cwd_candidate = os.path.join(os.getcwd(), rel_path)
    if os.path.isfile(cwd_candidate):
        return cwd_candidate
    return candidate


class FixEngine:
    def __init__(self, db_path=None):
        self.db_path = db_path or get_resource_path(os.path.join("data", "fix_database.json"))
        self.entries = []
        self.load()

    def load(self):
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.entries = data.get("entries", [])
        except Exception:
            self.entries = []

    def get_by_id(self, entry_id):
        for e in self.entries:
            if e.get("id") == entry_id:
                return e
        return None

    def match_dll(self, dll_name):
        low = dll_name.strip().lower()
        hits = []
        for e in self.entries:
            dlls = [d.lower() for d in e.get("match_dlls", [])]
            if low in dlls:
                hits.append(e)
            elif low.startswith("api-ms-win-crt-") and e.get("id") == "kb2999226_ucrt":
                hits.append(e)
            elif low.startswith("d3dx9_") and e.get("id") == "directx_june_2010":
                hits.append(e)
        return self._dedupe(hits)

    def match_function(self, dll_name, func_name):
        fn_low = func_name.strip().lower()
        dll_low = dll_name.strip().lower()
        hits = []
        for e in self.entries:
            funcs = [f.lower() for f in e.get("match_funcs", [])]
            if fn_low in funcs:
                hits.append(e)
        if not hits:
            hits.extend(self.match_dll(dll_name))
        if not hits and dll_low in ("kernel32.dll", "kernelbase.dll", "ntdll.dll"):
            e = self.get_by_id("win10_kernel_apis")
            if e:
                hits.append(e)
        if not hits and dll_low in ("user32.dll", "shcore.dll"):
            e = self.get_by_id("win10_dpi_shcore")
            if e:
                hits.append(e)
        return self._dedupe(hits)

    def lookup_error_text(self, query):
        """Match any user-pasted error popup, hex code, DLL name, or function name."""
        raw = (query or "").strip()
        if not raw:
            return []
        low = raw.lower()
        scored = []

        # Extract potential DLL names & hex codes from pasted text
        dll_tokens = set(re.findall(r"[a-z0-9_\-]+\.dll", low))
        hex_tokens = set(re.findall(r"0x[0-9a-f]{6,8}", low))

        for e in self.entries:
            score = 0
            for d in e.get("match_dlls", []):
                dl = d.lower()
                if dl in dll_tokens or dl in low:
                    score += 10
            for fn in e.get("match_funcs", []):
                if fn.lower() in low:
                    score += 10
            for err in e.get("match_errors", []):
                el = err.lower()
                if el in hex_tokens:
                    score += 12
                elif el in low:
                    score += 8
            if e.get("title", "").lower() in low:
                score += 6
            # Handle api-ms-win-crt wildcard
            if any(t.startswith("api-ms-win-crt-") for t in dll_tokens) and e.get("id") == "kb2999226_ucrt":
                score += 10
            if score > 0:
                scored.append((score, e))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [e for _, e in scored]

    def build_online_search_links(self, query):
        """Return safe, targeted online fix search URLs (never shady DLL download sites)."""
        clean = (query or "").strip()
        if not clean:
            return []
        q_general = urllib.parse.quote_plus(f'"Windows 7" {clean} fix')
        q_vxkex = urllib.parse.quote_plus(f'site:github.com/i486/VxKex {clean}')
        q_ms = urllib.parse.quote_plus(f'site:learn.microsoft.com OR site:answers.microsoft.com "Windows 7" {clean}')
        q_su = urllib.parse.quote_plus(f'site:superuser.com OR site:reddit.com/r/windows7 {clean}')
        return [
            {"label": "Search Windows 7 Fixes (Google)", "url": f"https://www.google.com/search?q={q_general}"},
            {"label": "Search VxKex GitHub Issues", "url": f"https://www.google.com/search?q={q_vxkex}"},
            {"label": "Search Microsoft Docs & Q&A", "url": f"https://www.google.com/search?q={q_ms}"},
            {"label": "Search SuperUser & r/windows7", "url": f"https://www.google.com/search?q={q_su}"},
        ]

    @staticmethod
    def _dedupe(entries):
        seen = set()
        out = []
        for e in entries:
            eid = e.get("id")
            if eid not in seen:
                seen.add(eid)
                out.append(e)
        return out

    @staticmethod
    def format_entry_text(entry):
        lines = []
        lines.append(f"[{entry.get('category', 'Fix')}] {entry.get('title', '')}")
        lines.append("-" * 68)
        lines.append(f"Why this happens: {entry.get('summary', '')}")
        lines.append("")
        lines.append("Step-by-Step Fix:")
        for step in entry.get("steps", []):
            lines.append(f"  {step}")
        if entry.get("links"):
            lines.append("")
            lines.append("Official Links:")
            for lnk in entry["links"]:
                lines.append(f"  * {lnk['label']}: {lnk['url']}")
        return "\n".join(lines)

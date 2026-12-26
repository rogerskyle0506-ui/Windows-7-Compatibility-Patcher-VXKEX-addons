"""Plain-English Windows 7 Error & DLL Fix Lookup Engine (v6.0)."""

import json
import os

from src.core.paths import get_data_path


class FixEngine:
    def __init__(self, db_path=None):
        self.db_path = db_path or get_data_path("fix_database.json")
        self.entries = []
        self.version = "6.0"
        self.reload()

    def reload(self):
        self.entries = []
        if not os.path.isfile(self.db_path):
            return
        try:
            with open(self.db_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.version = str(data.get("version", "6.0"))
                self.entries = list(data.get("entries", []))
            elif isinstance(data, list):
                self.entries = data
        except Exception:
            self.entries = []

    def search(self, query_text, max_results=10):
        raw = (query_text or "").strip().lower()
        if not raw:
            return self.entries[:max_results]
        tokens = [t for t in raw.replace("(", " ").replace(")", " ").replace(":", " ").replace("!", " ").split() if len(t) >= 2]
        scored = []
        for entry in self.entries:
            score = 0
            all_sigs = [str(x).lower() for x in (entry.get("match_dlls", []) + entry.get("match_funcs", []) + entry.get("match_errors", []))]
            title = str(entry.get("title", "")).lower()
            cat = str(entry.get("category", "")).lower()
            summary = str(entry.get("summary", "")).lower()
            steps_txt = " ".join(str(s) for s in entry.get("steps", [])).lower()
            for sig in all_sigs:
                if sig and sig in raw:
                    score += 60 + min(len(sig), 30)
                elif sig and raw in sig:
                    score += 30
            if raw in title:
                score += 45
            for tok in tokens:
                if any(tok in s for s in all_sigs):
                    score += 18
                if tok in title:
                    score += 12
                if tok in cat:
                    score += 6
                if tok in summary:
                    score += 5
                if tok in steps_txt:
                    score += 3
            if score > 0:
                scored.append((score, entry))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [e for _, e in scored[:max_results]]

    def format_entry_plain(self, entry, pro_mode=False):
        lines = ["=" * 72]
        sev = str(entry.get("severity", "")).upper()
        cat = entry.get("category", "Windows 7 Fix")
        lines.append("  %s" % entry.get("title", "Windows 7 Fix"))
        lines.append("  Category: %s%s" % (cat, ("  |  Priority: " + sev) if sev else ""))
        lines.append("=" * 72)
        if entry.get("summary"):
            lines.append("\nWHAT THIS MEANS (Plain English):\n  %s" % entry["summary"])
        steps = entry.get("steps") or []
        if steps:
            lines.append("\nHOW TO FIX IT STEP-BY-STEP:")
            for st in steps:
                lines.append("  %s" % st)
        links = entry.get("links") or []
        if links:
            lines.append("\nOFFICIAL REFERENCES:")
            for lk in links:
                if isinstance(lk, dict):
                    lines.append("  • %s: %s" % (lk.get("label", "Link"), lk.get("url", "")))
        if pro_mode:
            sigs = (entry.get("match_dlls") or []) + (entry.get("match_funcs") or [])
            if sigs:
                lines.append("\n[PRO] Matched DLLs / Functions: %s" % ", ".join(sigs[:12]))
            if entry.get("id"):
                lines.append("[PRO] Rule ID: %s" % entry["id"])
        lines.append("")
        return "\n".join(lines)

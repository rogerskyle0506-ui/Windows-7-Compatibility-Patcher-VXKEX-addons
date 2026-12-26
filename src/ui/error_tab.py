"""Section 3: Plain-English Error Message Translator (Obsidian Forge v6.0)."""

import tkinter as tk
from tkinter import ttk

from src.engines.fix_engine import FixEngine
from src.ui.theme import (
    BG_CARD, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CYAN, FONT_BODY,
    FONT_MONO_SM, FONT_SMALL, TEXT_PRIMARY, TEXT_SECONDARY, make_button,
    make_card, make_section_banner,
)

QUICK_PILLS = [
    ("Epic kxnt", "NtFlushBuffersFileEx kxnt"),
    ("Error 87", "error 87"),
    ("0xc000007b", "0xc000007b"),
    ("api-ms-win-crt", "api-ms-win-crt"),
    ("Steam CEF", "steamwebhelper"),
    ("WebView2", "webview2"),
]


class ErrorLookupTab(tk.Frame):
    def __init__(self, parent, pro_var, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.pro_var = pro_var
        self.status_cb = status_cb
        self.engine = FixEngine()
        self.query_var = tk.StringVar(value="")
        self._build_ui()
        self._do_search()

    def _build_ui(self):
        make_section_banner(
            self,
            "Plain-English Error Message Translator",
            "Paste any Windows 7 popup error, missing DLL, or hex code (like 0xc000007b or kxnt) for instant offline fix steps.",
            emblem_key="errors",
        )

        search_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=12, pady=10)
        search_card.pack(fill="x", padx=12, pady=(0, 8))
        sb = search_card.body

        row = tk.Frame(sb, bg=BG_CARD)
        row.pack(fill="x")
        ent = tk.Entry(row, textvariable=self.query_var, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY)
        ent.pack(side="left", fill="x", expand=True, ipady=6, padx=(0, 8))
        ent.bind("<Return>", lambda _e: self._do_search())
        make_button(row, "Translate & Fix", self._do_search, kind="primary", size="md").pack(side="left", padx=(0, 6))
        make_button(row, "Show All", self._clear, kind="secondary", size="sm").pack(side="left")

        pills = tk.Frame(sb, bg=BG_CARD)
        pills.pack(fill="x", pady=(8, 0))
        tk.Label(pills, text="Quick Lookup:", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL).pack(side="left", padx=(0, 6))
        for label, q in QUICK_PILLS:
            make_button(pills, label, lambda val=q: self._quick(val), kind="secondary", size="sm").pack(side="left", padx=2)

        out_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        out_card.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        ob = out_card.body

        self.txt = tk.Text(ob, bg=BG_INPUT, fg=TEXT_PRIMARY, font=FONT_MONO_SM, relief="flat", bd=0, wrap="word", state="disabled")
        sc = ttk.Scrollbar(ob, orient="vertical", command=self.txt.yview)
        self.txt.configure(yscrollcommand=sc.set)
        self.txt.pack(side="left", fill="both", expand=True)
        sc.pack(side="right", fill="y")

    def _quick(self, q):
        self.query_var.set(q)
        self._do_search()

    def _clear(self):
        self.query_var.set("")
        self._do_search()

    def refresh_pro_mode(self):
        self._do_search()

    def _do_search(self):
        q = self.query_var.get().strip()
        matches = self.engine.search(q, max_results=10 if q else 12)
        pro = bool(self.pro_var.get())
        self.txt.configure(state="normal")
        self.txt.delete("1.0", "end")
        if not matches:
            self.txt.insert("end", "No exact offline match found for: %s\n\nTry searching just the DLL filename (e.g. 'kxnt', 'vcruntime140') or hex code (e.g. '0xc000007b').\n" % q)
        else:
            for entry in matches:
                self.txt.insert("end", self.engine.format_entry_plain(entry, pro_mode=pro) + "\n")
        self.txt.configure(state="disabled")
        self.status_cb("Error Lookup: %d match(es) loaded offline." % len(matches))

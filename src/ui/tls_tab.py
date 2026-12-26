"""Section 5: Modern Internet Bridge (Local TLS 1.3 Sidekick Proxy, v6.0)."""

import tkinter as tk
from tkinter import messagebox, ttk

from src.engines.tls_sidekick import TLSSidekickServer
from src.ui.theme import (
    BG_CARD, BG_INPUT, BG_PANEL, BORDER_SUBTLE, CYAN, FONT_BODY, FONT_BODY_B,
    FONT_MONO_SM, FONT_SMALL, OK_GREEN, TEXT_PRIMARY, TEXT_SECONDARY,
    WARN_AMBER, make_button, make_card, make_section_banner,
)


class TlsBridgeTab(tk.Frame):
    def __init__(self, parent, status_cb):
        super().__init__(parent, bg=BG_PANEL)
        self.status_cb = status_cb
        self.server = None
        self.port_var = tk.StringVar(value="8899")
        self._build_ui()

    def _build_ui(self):
        make_section_banner(
            self,
            "Modern Internet Bridge (TLS 1.3 Sidekick)",
            "Runs a local encrypted OpenSSL TLS 1.2/1.3 bridge on 127.0.0.1 so legacy Windows 7 apps can connect to modern HTTPS servers.",
            emblem_key="tls",
        )

        ctrl = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=14, pady=12)
        ctrl.pack(fill="x", padx=12, pady=(0, 8))
        cb = ctrl.body

        row = tk.Frame(cb, bg=BG_CARD)
        row.pack(fill="x")
        tk.Label(row, text="Local Port:", bg=BG_CARD, fg=CYAN, font=FONT_BODY_B).pack(side="left", padx=(0, 6))
        tk.Entry(row, textvariable=self.port_var, width=8, bg=BG_INPUT, fg=TEXT_PRIMARY, insertbackground=CYAN, relief="flat", font=FONT_BODY).pack(side="left", ipady=4, padx=(0, 12))
        self.btn_start = make_button(row, "Start Bridge", self.start_bridge, kind="cyan", size="sm")
        self.btn_start.pack(side="left", padx=(0, 8))
        self.btn_stop = make_button(row, "Stop Bridge", self.stop_bridge, kind="primary", size="sm")
        self.btn_stop.configure(state="disabled")
        self.btn_stop.pack(side="left", padx=(0, 12))
        self.lbl_state = tk.Label(row, text="STOPPED", bg=BG_CARD, fg=WARN_AMBER, font=FONT_BODY_B)
        self.lbl_state.pack(side="right")

        tk.Label(cb, text="Point any older app's HTTP/HTTPS proxy setting to  127.0.0.1  on the port above while the bridge is running.", bg=BG_CARD, fg=TEXT_SECONDARY, font=FONT_SMALL, anchor="w").pack(fill="x", pady=(8, 0))

        log_card = make_card(self, bg=BG_CARD, border=BORDER_SUBTLE, padx=10, pady=10)
        log_card.pack(fill="both", expand=True, padx=12, pady=(0, 10))
        lb = log_card.body
        self.log_box = tk.Text(lb, bg=BG_INPUT, fg=TEXT_PRIMARY, font=FONT_MONO_SM, relief="flat", bd=0, wrap="word", state="disabled")
        sc = ttk.Scrollbar(lb, orient="vertical", command=self.log_box.yview)
        self.log_box.configure(yscrollcommand=sc.set)
        self.log_box.pack(side="left", fill="both", expand=True)
        sc.pack(side="right", fill="y")
        self._log("Ready. Click 'Start Bridge' to launch local TLS 1.3 proxy.")

    def _log(self, msg):
        def _do():
            try:
                self.log_box.configure(state="normal")
                self.log_box.insert("end", str(msg) + "\n")
                self.log_box.see("end")
                self.log_box.configure(state="disabled")
            except Exception:
                pass
        self.after(0, _do)

    def start_bridge(self):
        if self.server is not None:
            return
        try:
            port = int(self.port_var.get().strip())
        except ValueError:
            messagebox.showwarning("Invalid Port", "Enter a valid port number such as 8899.", parent=self)
            return
        try:
            self.server = TLSSidekickServer(host="127.0.0.1", port=port, log_callback=self._log)
            self.server.start()
            self.btn_start.configure(state="disabled")
            self.btn_stop.configure(state="normal")
            self.lbl_state.configure(text="RUNNING ON 127.0.0.1:%d" % port, fg=OK_GREEN)
            self.status_cb("Modern Internet Bridge running on 127.0.0.1:%d" % port)
        except Exception as exc:
            self.server = None
            self._log("[ERR] Could not start bridge: %s" % exc)
            messagebox.showwarning("Bridge Error", str(exc), parent=self)

    def stop_bridge(self):
        if self.server is not None:
            try:
                self.server.stop()
            except Exception:
                pass
            self.server = None
        self.btn_start.configure(state="normal")
        self.btn_stop.configure(state="disabled")
        self.lbl_state.configure(text="STOPPED", fg=WARN_AMBER)
        self.status_cb("Modern Internet Bridge stopped.")
        self._log("[INFO] Bridge stopped.")

    def shutdown(self):
        self.stop_bridge()

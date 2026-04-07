"""
Connection sidebar — form + saved sessions list.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from os_ssh.core.config import load_sessions, save_sessions
from os_ssh.ui.theme import get_palette


class Sidebar(ttk.Frame):
    """Left panel: connection form and saved-session list."""

    def __init__(self, parent, *, settings: dict | None = None,
                 on_connect: callable | None = None) -> None:
        super().__init__(parent, width=300)
        self.settings = settings or {}
        self.palette = get_palette(self.settings.get("theme", "dark"))
        self.sessions = load_sessions()
        self.on_connect = on_connect  # callback(host, port, user, pw, key)

        self._build()

    # ------------------------------------------------------------------

    def _build(self) -> None:
        c = self.palette

        # ---- Title ----
        title_frame = ttk.Frame(self)
        title_frame.pack(fill="x", padx=12, pady=(14, 6))
        ttk.Label(title_frame, text="🔒 OS SSH",
                  font=("Segoe UI", 16, "bold"),
                  foreground=c["accent"]).pack(anchor="w")
        ttk.Label(title_frame, text="Open Source SSH Client  v2.0",
                  font=("Segoe UI", 9),
                  foreground=c["fg_dim"]).pack(anchor="w")
        ttk.Label(title_frame, text="Built by QCVTeam",
                  font=("Segoe UI", 8),
                  foreground=c["accent"]).pack(anchor="w")

        # ---- Connection form ----
        conn_frame = ttk.LabelFrame(self, text="  New Connection  ")
        conn_frame.pack(fill="x", padx=10, pady=6)

        fields = [
            ("Host:",     "host_var",  ""),
            ("Port:",     "port_var",  str(self.settings.get("default_port", 22))),
            ("Username:", "user_var",  ""),
        ]
        for label_text, var_name, default in fields:
            row = ttk.Frame(conn_frame)
            row.pack(fill="x", padx=8, pady=3)
            ttk.Label(row, text=label_text, width=10).pack(side="left")
            var = tk.StringVar(value=default)
            setattr(self, var_name, var)
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)

        # Password
        row = ttk.Frame(conn_frame)
        row.pack(fill="x", padx=8, pady=3)
        ttk.Label(row, text="Password:", width=10).pack(side="left")
        self.pass_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.pass_var, show="•").pack(
            side="left", fill="x", expand=True)

        # Key file
        row = ttk.Frame(conn_frame)
        row.pack(fill="x", padx=8, pady=3)
        ttk.Label(row, text="Key File:", width=10).pack(side="left")
        self.key_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.key_var).pack(
            side="left", fill="x", expand=True)
        ttk.Button(row, text="…", width=3,
                    command=self._browse_key).pack(side="left", padx=(4, 0))

        # Buttons
        btn_row = ttk.Frame(conn_frame)
        btn_row.pack(fill="x", padx=8, pady=(6, 10))
        ttk.Button(btn_row, text="Connect", style="Accent.TButton",
                    command=self._do_connect).pack(side="left", fill="x", expand=True)
        ttk.Button(btn_row, text="Save", command=self._save_session).pack(
            side="left", padx=(6, 0))

        # ---- Saved sessions ----
        sess_frame = ttk.LabelFrame(self, text="  Saved Sessions  ")
        sess_frame.pack(fill="both", expand=True, padx=10, pady=6)

        self.sess_list = tk.Listbox(
            sess_frame, bg=c["bg_secondary"], fg=c["fg"],
            selectbackground=c["accent"], selectforeground=c["bg"],
            font=("Consolas", 10), borderwidth=0, highlightthickness=0,
        )
        self.sess_list.pack(fill="both", expand=True, padx=4, pady=4)
        self.sess_list.bind("<Double-1>", self._load_session)

        sess_btn_row = ttk.Frame(sess_frame)
        sess_btn_row.pack(fill="x", padx=4, pady=(0, 6))
        ttk.Button(sess_btn_row, text="Load",
                    command=lambda: self._load_session(None)).pack(
            side="left", fill="x", expand=True)
        ttk.Button(sess_btn_row, text="Delete",
                    command=self._delete_session).pack(side="left", padx=(4, 0))

        self._refresh_list()

    # ------------------------------------------------------------------
    # Session helpers
    # ------------------------------------------------------------------

    def _refresh_list(self) -> None:
        self.sess_list.delete(0, "end")
        for s in self.sessions:
            label = f"  {s.get('username', '')}@{s.get('host', '')}:{s.get('port', 22)}"
            self.sess_list.insert("end", label)

    def _save_session(self) -> None:
        entry = {
            "host":     self.host_var.get().strip(),
            "port":     self.port_var.get().strip(),
            "username": self.user_var.get().strip(),
            "key_path": self.key_var.get().strip(),
        }
        if not entry["host"]:
            messagebox.showwarning("OS SSH", "Host is required.")
            return
        self.sessions.append(entry)
        save_sessions(self.sessions)
        self._refresh_list()

    def _load_session(self, _event) -> None:
        sel = self.sess_list.curselection()
        if not sel:
            return
        s = self.sessions[sel[0]]
        self.host_var.set(s.get("host", ""))
        self.port_var.set(str(s.get("port", "22")))
        self.user_var.set(s.get("username", ""))
        self.key_var.set(s.get("key_path", ""))
        self.pass_var.set("")

    def _delete_session(self) -> None:
        sel = self.sess_list.curselection()
        if not sel:
            return
        del self.sessions[sel[0]]
        save_sessions(self.sessions)
        self._refresh_list()

    def _browse_key(self) -> None:
        path = filedialog.askopenfilename(
            title="Select SSH Key",
            filetypes=[("All files", "*.*")])
        if path:
            self.key_var.set(path)

    # ------------------------------------------------------------------
    # Connect
    # ------------------------------------------------------------------

    def _do_connect(self) -> None:
        host = self.host_var.get().strip()
        username = self.user_var.get().strip()
        port_str = self.port_var.get().strip()
        password = self.pass_var.get()
        key_path = self.key_var.get().strip()

        if not host or not username:
            messagebox.showwarning("OS SSH", "Host and Username are required.")
            return
        try:
            port = int(port_str)
        except ValueError:
            messagebox.showwarning("OS SSH", "Port must be a number.")
            return

        if self.on_connect:
            self.on_connect(host, port, username, password, key_path)

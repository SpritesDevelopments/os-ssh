"""
Main application window — ties all modules together.
"""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk, messagebox

from os_ssh import __version__
from os_ssh.core.config import load_settings, save_settings
from os_ssh.core.connection import SSHConnection
from os_ssh.core.logger import get_logger
from os_ssh.core.tunnel import TunnelManager
from os_ssh.ui.dialogs import (
    KeyGenDialog,
    PortForwardDialog,
    QuickCommandDialog,
    SettingsDialog,
)
from os_ssh.ui.sftp import SFTPTab
from os_ssh.ui.sidebar import Sidebar
from os_ssh.ui.snippets import SnippetManager
from os_ssh.ui.terminal import TerminalTab
from os_ssh.ui.theme import apply_theme, get_palette

log = get_logger(__name__)


class OSSSHApp(tk.Tk):
    """Root application window."""

    def __init__(self) -> None:
        super().__init__()

        self.settings = load_settings()
        self.palette = get_palette(self.settings.get("theme", "dark"))

        self.title("OS SSH — Open Source SSH Client")
        self.geometry("1200x760")
        self.minsize(900, 550)
        self.configure(bg=self.palette["bg"])

        self.connections: list[SSHConnection] = []
        self.tunnel_managers: dict[SSHConnection, TunnelManager] = {}

        apply_theme(self, self.palette)
        self._build_menu()
        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        log.info("OS SSH v%s started", __version__)

    # ------------------------------------------------------------------
    # Active connection helper
    # ------------------------------------------------------------------

    def _active_conn(self) -> SSHConnection | None:
        conns = [c for c in self.connections if c.connected]
        return conns[-1] if conns else None

    # ------------------------------------------------------------------
    # Menu bar
    # ------------------------------------------------------------------

    def _build_menu(self) -> None:
        c = self.palette
        menu_cfg = dict(bg=c["bg_secondary"], fg=c["fg"],
                        activebackground=c["accent"], activeforeground=c["bg"],
                        borderwidth=0)
        menubar = tk.Menu(self, **menu_cfg)
        self.config(menu=menubar)

        # File
        file_m = tk.Menu(menubar, tearoff=0, **menu_cfg)
        file_m.add_command(label="New Connection…",
                           command=self._focus_sidebar, accelerator="Ctrl+N")
        file_m.add_command(label="Disconnect All",
                           command=self._disconnect_all)
        file_m.add_separator()
        file_m.add_command(label="Settings…", command=self._open_settings)
        file_m.add_separator()
        file_m.add_command(label="Exit", command=self._on_close)
        menubar.add_cascade(label="File", menu=file_m)

        # Tools
        tools_m = tk.Menu(menubar, tearoff=0, **menu_cfg)
        tools_m.add_command(label="Quick Command…",
                            command=self._open_quick_command)
        tools_m.add_command(label="Port Forwarding…",
                            command=self._open_port_forward)
        tools_m.add_command(label="SSH Key Generator…",
                            command=self._open_keygen)
        menubar.add_cascade(label="Tools", menu=tools_m)

        # View
        view_m = tk.Menu(menubar, tearoff=0, **menu_cfg)
        view_m.add_command(label="Snippet Manager",
                           command=self._show_snippet_tab)
        view_m.add_command(label="Close Current Tab",
                           command=self._close_current_tab, accelerator="Ctrl+W")
        menubar.add_cascade(label="View", menu=view_m)

        # Help
        help_m = tk.Menu(menubar, tearoff=0, **menu_cfg)
        help_m.add_command(label="About", command=self._show_about)
        menubar.add_cascade(label="Help", menu=help_m)

        # Global shortcuts
        self.bind_all("<Control-n>", lambda _: self._focus_sidebar())
        self.bind_all("<Control-w>", lambda _: self._close_current_tab())

    # ------------------------------------------------------------------
    # Main layout
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        main_pane = ttk.PanedWindow(self, orient="horizontal")
        main_pane.pack(fill="both", expand=True)

        # Sidebar
        self.sidebar = Sidebar(main_pane, settings=self.settings,
                                on_connect=self._connect)
        main_pane.add(self.sidebar, weight=0)

        # Tabs
        self.tabs = ttk.Notebook(main_pane)
        main_pane.add(self.tabs, weight=1)

        # Welcome tab
        welcome = ttk.Frame(self.tabs)
        self.tabs.add(welcome, text="  Welcome  ")
        self._build_welcome(welcome)

        # Status bar
        self.status_var = tk.StringVar(value="  Ready — No active connections")
        ttk.Label(self, textvariable=self.status_var,
                  style="Status.TLabel").pack(fill="x", side="bottom")

    def _build_welcome(self, parent: ttk.Frame) -> None:
        c = self.palette
        center = ttk.Frame(parent)
        center.place(relx=0.5, rely=0.38, anchor="center")

        ttk.Label(center, text="🔒 OS SSH",
                  font=("Segoe UI", 32, "bold"),
                  foreground=c["accent"]).pack()
        ttk.Label(center, text=f"Open Source SSH Client  v{__version__}",
                  font=("Segoe UI", 12),
                  foreground=c["fg_dim"]).pack(pady=(2, 6))
        ttk.Label(center, text="Built by QCVTeam  —  quantumcodevault.com",
                  font=("Segoe UI", 10),
                  foreground=c["accent"]).pack(pady=(0, 20))

        features = [
            "• Interactive terminal with session logging & search",
            "• SFTP browser — upload, download, rename, delete, mkdir",
            "• Port forwarding (local tunnels)",
            "• SSH key generator (Ed25519 / RSA)",
            "• Reusable command snippets",
            "• Quick command execution with export",
            "• Configurable dark & light themes",
            "• Cross-platform — Windows, macOS, Linux",
        ]
        for line in features:
            ttk.Label(center, text=line, font=("Segoe UI", 10),
                      foreground=c["fg"]).pack(anchor="w", pady=1)

        ttk.Label(center,
                  text="\nFill in the sidebar and click Connect to begin.",
                  font=("Segoe UI", 10, "italic"),
                  foreground=c["fg_dim"]).pack(pady=(12, 0))

        # Keyboard shortcuts reference
        sc_frame = ttk.LabelFrame(center, text="  Keyboard Shortcuts  ")
        sc_frame.pack(fill="x", pady=(16, 0))
        shortcuts = [
            ("Ctrl+N", "Focus new connection"),
            ("Ctrl+W", "Close current tab"),
            ("Ctrl+F", "Find in terminal"),
            ("Ctrl+C", "Send interrupt"),
            ("Ctrl+D", "Send EOF"),
            ("Ctrl+L", "Clear terminal"),
            ("Tab",    "Shell auto-complete"),
        ]
        for key, desc in shortcuts:
            row = ttk.Frame(sc_frame)
            row.pack(fill="x", padx=8, pady=1)
            ttk.Label(row, text=key, width=12,
                      font=("Consolas", 9, "bold"),
                      foreground=c["accent"]).pack(side="left")
            ttk.Label(row, text=desc,
                      font=("Segoe UI", 9),
                      foreground=c["fg_dim"]).pack(side="left")

    # ------------------------------------------------------------------
    # Connection
    # ------------------------------------------------------------------

    def _connect(self, host: str, port: int, username: str,
                 password: str, key_path: str) -> None:
        self.status_var.set(f"  Connecting to {username}@{host}:{port}…")
        self.update()

        def do():
            conn = SSHConnection()
            try:
                conn.connect(
                    host, port, username,
                    password=password or None,
                    key_path=key_path or None,
                )
                self.connections.append(conn)
                # Create a tunnel manager for this connection
                if conn.client:
                    transport = conn.client.get_transport()
                    if transport:
                        self.tunnel_managers[conn] = TunnelManager(transport)
                self.after(0, lambda: self._add_tabs(conn))
                self.after(0, self._update_status)
            except Exception as e:
                self.after(0, lambda: messagebox.showerror(
                    "Connection Failed", str(e)))
                self.after(0, lambda: self.status_var.set("  Connection failed"))

        threading.Thread(target=do, daemon=True).start()

    def _add_tabs(self, conn: SSHConnection) -> None:
        label = f"  {conn.label}  "

        # Terminal
        term = TerminalTab(self.tabs, conn,
                           {"host": conn.host, "port": conn.port,
                            "username": conn.username},
                           settings=self.settings)
        self.tabs.add(term, text=label)
        self.tabs.select(term)

        # SFTP
        sftp = SFTPTab(self.tabs, conn, settings=self.settings)
        self.tabs.add(sftp, text=f"  📁 SFTP ({conn.host})  ")

    def _disconnect_all(self) -> None:
        for conn in self.connections:
            conn.disconnect()
        for mgr in self.tunnel_managers.values():
            mgr.stop_all()
        self._update_status()

    def _update_status(self) -> None:
        active = sum(1 for c in self.connections if c.connected)
        if active:
            self.status_var.set(f"  Connected — {active} active session(s)")
        else:
            self.status_var.set("  Ready — No active connections")

    # ------------------------------------------------------------------
    # Menu actions
    # ------------------------------------------------------------------

    def _focus_sidebar(self) -> None:
        pass  # sidebar is always visible

    def _close_current_tab(self) -> None:
        current = self.tabs.select()
        if current:
            idx = self.tabs.index(current)
            if idx > 0:  # don't close Welcome
                self.tabs.forget(current)

    def _open_quick_command(self) -> None:
        conn = self._active_conn()
        if not conn:
            messagebox.showinfo("OS SSH", "No active connections.")
            return
        QuickCommandDialog(self, conn)

    def _open_port_forward(self) -> None:
        conn = self._active_conn()
        if not conn:
            messagebox.showinfo("OS SSH", "No active connections.")
            return
        mgr = self.tunnel_managers.get(conn)
        if not mgr:
            messagebox.showinfo("OS SSH", "Tunnel manager not available.")
            return
        PortForwardDialog(self, mgr)

    def _open_keygen(self) -> None:
        KeyGenDialog(self)

    def _open_settings(self) -> None:
        def _on_save(new_settings: dict):
            self.settings = new_settings
            save_settings(new_settings)
            messagebox.showinfo("Settings",
                                "Settings saved. Restart for theme changes.")

        SettingsDialog(self, self.settings, _on_save)

    def _show_snippet_tab(self) -> None:
        # Add snippet tab if not already open
        for i in range(self.tabs.index("end")):
            if "Snippets" in (self.tabs.tab(i, "text") or ""):
                self.tabs.select(i)
                return
        snip = SnippetManager(self.tabs, self._active_conn,
                               settings=self.settings)
        self.tabs.add(snip, text="  📋 Snippets  ")
        self.tabs.select(snip)

    def _show_about(self) -> None:
        messagebox.showinfo(
            "About OS SSH",
            f"OS SSH — Open Source SSH Client\n"
            f"Version {__version__}\n\n"
            f"Built by QCVTeam\n"
            f"https://quantumcodevault.com\n\n"
            f"Built with Python, Tkinter & Paramiko\n"
            f"Licensed under the MIT License",
        )

    # ------------------------------------------------------------------
    # Cleanup
    # ------------------------------------------------------------------

    def _on_close(self) -> None:
        self._disconnect_all()
        self.destroy()

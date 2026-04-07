"""
Interactive SSH terminal tab.
"""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from os_ssh.core.ansi import strip_ansi
from os_ssh.core.connection import SSHConnection
from os_ssh.core.logger import SessionTranscript
from os_ssh.ui.theme import get_palette


class TerminalTab(ttk.Frame):
    """One interactive SSH terminal session rendered inside a Notebook tab."""

    def __init__(
        self,
        parent: ttk.Notebook,
        conn: SSHConnection,
        info: dict,
        *,
        settings: dict | None = None,
    ) -> None:
        super().__init__(parent)
        self.conn = conn
        self.info = info
        self.settings = settings or {}

        palette_name = self.settings.get("theme", "dark")
        self.palette = get_palette(palette_name)
        font_family = self.settings.get("font_family", "Consolas")
        font_size = self.settings.get("font_size", 11)
        self._font = (font_family, font_size)

        # Session transcript logging
        self._transcript: SessionTranscript | None = None
        if self.settings.get("log_sessions", True):
            self._transcript = SessionTranscript(conn.host, conn.username)

        self._build_ui()
        self.conn.on_data = self._on_data
        self.conn.on_disconnect = self._on_disconnect

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        c = self.palette

        # Toolbar
        toolbar = ttk.Frame(self)
        toolbar.pack(fill="x")

        self._conn_label = ttk.Label(
            toolbar, text=f"  ● {self.conn.label}  ",
            style="Connected.TLabel",
        )
        self._conn_label.pack(side="left", padx=4, pady=2)

        ttk.Button(toolbar, text="Disconnect", style="Danger.TButton",
                    command=self._disconnect).pack(side="right", padx=4, pady=2)
        ttk.Button(toolbar, text="Clear", command=self._clear).pack(
            side="right", padx=2, pady=2)

        # Find bar (hidden by default)
        self._find_frame = ttk.Frame(self)
        self._find_var = tk.StringVar()
        ttk.Label(self._find_frame, text="Find:").pack(side="left", padx=(6, 2))
        find_entry = ttk.Entry(self._find_frame, textvariable=self._find_var, width=30)
        find_entry.pack(side="left", padx=2)
        find_entry.bind("<Return>", lambda _: self._do_find())
        ttk.Button(self._find_frame, text="Next", command=self._do_find).pack(side="left", padx=2)
        ttk.Button(self._find_frame, text="Close",
                    command=lambda: self._find_frame.pack_forget()).pack(side="left", padx=2)

        # Terminal text widget
        self.terminal = tk.Text(
            self,
            bg=c["terminal_bg"],
            fg=c["terminal_fg"],
            insertbackground=c["accent"],
            selectbackground=c["selection"],
            font=self._font,
            wrap="char",
            borderwidth=0,
            highlightthickness=0,
            padx=6,
            pady=6,
            undo=False,
        )
        self.terminal.pack(fill="both", expand=True)

        # Key bindings
        self.terminal.bind("<Return>", self._on_enter)
        self.terminal.bind("<Key>", self._on_key)
        self.terminal.bind("<BackSpace>", self._on_backspace)
        self.terminal.bind("<Up>", self._on_arrow_up)
        self.terminal.bind("<Down>", self._on_arrow_down)
        self.terminal.bind("<Left>", self._on_arrow_left)
        self.terminal.bind("<Right>", self._on_arrow_right)
        self.terminal.bind("<Tab>", self._on_tab)
        self.terminal.bind("<Control-c>", self._on_ctrl_c)
        self.terminal.bind("<Control-l>", self._on_ctrl_l)
        self.terminal.bind("<Control-d>", self._on_ctrl_d)
        self.terminal.bind("<Control-z>", self._on_ctrl_z)
        self.terminal.bind("<Control-f>", self._on_ctrl_f)
        self.terminal.bind("<Home>", self._on_home)
        self.terminal.bind("<End>", self._on_end)

        self.terminal.focus_set()

    # ------------------------------------------------------------------
    # Key handlers → send bytes over the channel
    # ------------------------------------------------------------------

    def _on_key(self, event):
        if event.char and ord(event.char) >= 32:
            self.conn.send(event.char)
        return "break"

    def _on_enter(self, _e):
        self.conn.send("\n")
        return "break"

    def _on_backspace(self, _e):
        self.conn.send("\x7f")
        return "break"

    def _on_tab(self, _e):
        self.conn.send("\t")
        return "break"

    def _on_ctrl_c(self, _e):
        self.conn.send("\x03")
        return "break"

    def _on_ctrl_l(self, _e):
        self.conn.send("\x0c")
        return "break"

    def _on_ctrl_d(self, _e):
        self.conn.send("\x04")
        return "break"

    def _on_ctrl_z(self, _e):
        self.conn.send("\x1a")
        return "break"

    def _on_arrow_up(self, _e):
        self.conn.send("\x1b[A")
        return "break"

    def _on_arrow_down(self, _e):
        self.conn.send("\x1b[B")
        return "break"

    def _on_arrow_right(self, _e):
        self.conn.send("\x1b[C")
        return "break"

    def _on_arrow_left(self, _e):
        self.conn.send("\x1b[D")
        return "break"

    def _on_home(self, _e):
        self.conn.send("\x01")  # Ctrl-A
        return "break"

    def _on_end(self, _e):
        self.conn.send("\x05")  # Ctrl-E
        return "break"

    def _on_ctrl_f(self, _e):
        self._find_frame.pack(fill="x", before=self.terminal)
        return "break"

    # ------------------------------------------------------------------
    # Output rendering
    # ------------------------------------------------------------------

    def _on_data(self, data: str) -> None:
        if self._transcript:
            self._transcript.write(data)
        cleaned = strip_ansi(data)
        self.terminal.after(0, self._append_text, cleaned)

    def _append_text(self, text: str) -> None:
        self.terminal.configure(state="normal")
        self.terminal.insert("end", text)
        # Enforce scrollback limit
        max_lines = self.settings.get("terminal_scrollback", 10000)
        current_lines = int(self.terminal.index("end-1c").split(".")[0])
        if current_lines > max_lines:
            self.terminal.delete("1.0", f"{current_lines - max_lines}.0")
        self.terminal.see("end")

    def _on_disconnect(self) -> None:
        self.terminal.after(0, self._show_disconnected)

    def _show_disconnected(self) -> None:
        self.terminal.configure(state="normal")
        self.terminal.insert("end", "\n\n*** Connection closed ***\n")
        self.terminal.see("end")
        self._conn_label.configure(
            text=f"  ○ {self.conn.label} (disconnected)  ",
            style="Status.TLabel",
        )
        if self._transcript:
            self._transcript.close()

    # ------------------------------------------------------------------
    # Toolbar actions
    # ------------------------------------------------------------------

    def _clear(self) -> None:
        self.terminal.configure(state="normal")
        self.terminal.delete("1.0", "end")

    def _disconnect(self) -> None:
        self.conn.disconnect()

    def _do_find(self) -> None:
        query = self._find_var.get()
        if not query:
            return
        self.terminal.tag_remove("found", "1.0", "end")
        start = "1.0"
        while True:
            pos = self.terminal.search(query, start, nocase=True, stopindex="end")
            if not pos:
                break
            end_pos = f"{pos}+{len(query)}c"
            self.terminal.tag_add("found", pos, end_pos)
            start = end_pos
        self.terminal.tag_config("found",
                                  background=self.palette["yellow"],
                                  foreground=self.palette["bg"])

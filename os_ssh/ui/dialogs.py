"""
Dialog windows — Quick Command, Port Forward, Key Generator, Settings,
and utility functions (ask_string).
"""

from __future__ import annotations

import os
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox

from os_ssh.core.connection import SSHConnection
from os_ssh.core.keygen import generate_keypair
from os_ssh.core.tunnel import TunnelManager
from os_ssh.ui.theme import get_palette


# ------------------------------------------------------------------
# Small utility: ask for a single string value
# ------------------------------------------------------------------

def ask_string(parent, title: str, prompt: str, *, initial: str = "") -> str | None:
    """Modal dialog that returns a string (or None if cancelled)."""
    result: list[str | None] = [None]
    palette = get_palette()

    dlg = tk.Toplevel(parent)
    dlg.title(title)
    dlg.geometry("400x140")
    dlg.configure(bg=palette["bg"])
    dlg.transient(parent)
    dlg.grab_set()

    ttk.Label(dlg, text=prompt).pack(anchor="w", padx=12, pady=(12, 4))
    var = tk.StringVar(value=initial)
    entry = ttk.Entry(dlg, textvariable=var, font=("Consolas", 11))
    entry.pack(fill="x", padx=12)
    entry.focus_set()
    entry.select_range(0, "end")

    def _ok():
        result[0] = var.get()
        dlg.destroy()

    entry.bind("<Return>", lambda _: _ok())
    btn_row = ttk.Frame(dlg)
    btn_row.pack(fill="x", padx=12, pady=10)
    ttk.Button(btn_row, text="OK", style="Accent.TButton", command=_ok).pack(side="left")
    ttk.Button(btn_row, text="Cancel", command=dlg.destroy).pack(side="left", padx=6)

    dlg.wait_window()
    return result[0]


# ------------------------------------------------------------------
# Quick Command Dialog
# ------------------------------------------------------------------

class QuickCommandDialog(tk.Toplevel):
    """Run one-off commands and view output."""

    def __init__(self, parent, conn: SSHConnection) -> None:
        palette = get_palette()
        super().__init__(parent)
        self.conn = conn
        self.title("Quick Command")
        self.geometry("750x500")
        self.configure(bg=palette["bg"])
        self.transient(parent)

        ttk.Label(self, text="Command:").pack(anchor="w", padx=10, pady=(10, 2))

        top = ttk.Frame(self)
        top.pack(fill="x", padx=10)

        self.cmd_var = tk.StringVar()
        self._history: list[str] = []
        self._hist_idx = -1
        entry = ttk.Entry(top, textvariable=self.cmd_var, font=("Consolas", 11))
        entry.pack(side="left", fill="x", expand=True)
        entry.bind("<Return>", lambda _: self._run())
        entry.bind("<Up>", self._hist_prev)
        entry.bind("<Down>", self._hist_next)
        entry.focus_set()

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill="x", padx=10, pady=4)
        ttk.Button(btn_frame, text="Run", command=self._run,
                    style="Accent.TButton").pack(side="left")
        ttk.Button(btn_frame, text="Clear", command=self._clear).pack(side="left", padx=4)
        ttk.Button(btn_frame, text="Export", command=self._export).pack(side="left", padx=4)

        self.output = scrolledtext.ScrolledText(
            self, bg=palette["terminal_bg"], fg=palette["terminal_fg"],
            font=("Consolas", 10), state="disabled", wrap="word",
        )
        self.output.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def _run(self) -> None:
        cmd = self.cmd_var.get().strip()
        if not cmd or not self.conn.connected:
            return
        self._history.append(cmd)
        self._hist_idx = -1
        self._append(f"$ {cmd}\n")

        def do():
            try:
                out, err, code = self.conn.exec_command(cmd)
                result = out + err
                status = f"[exit {code}]\n"
                self.after(0, lambda: self._append(result + status))
            except Exception as e:
                self.after(0, lambda: self._append(f"Error: {e}\n"))

        threading.Thread(target=do, daemon=True).start()

    def _hist_prev(self, _e):
        if not self._history:
            return
        if self._hist_idx == -1:
            self._hist_idx = len(self._history) - 1
        elif self._hist_idx > 0:
            self._hist_idx -= 1
        self.cmd_var.set(self._history[self._hist_idx])

    def _hist_next(self, _e):
        if not self._history or self._hist_idx == -1:
            return
        if self._hist_idx < len(self._history) - 1:
            self._hist_idx += 1
            self.cmd_var.set(self._history[self._hist_idx])
        else:
            self._hist_idx = -1
            self.cmd_var.set("")

    def _append(self, text: str) -> None:
        self.output.configure(state="normal")
        self.output.insert("end", text)
        self.output.see("end")
        self.output.configure(state="disabled")

    def _clear(self) -> None:
        self.output.configure(state="normal")
        self.output.delete("1.0", "end")
        self.output.configure(state="disabled")

    def _export(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Export output", defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        content = self.output.get("1.0", "end")
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
        messagebox.showinfo("Export", f"Saved to {path}")


# ------------------------------------------------------------------
# Port Forward Dialog
# ------------------------------------------------------------------

class PortForwardDialog(tk.Toplevel):
    """Add / remove local port forwards."""

    def __init__(self, parent, tunnel_mgr: TunnelManager) -> None:
        palette = get_palette()
        super().__init__(parent)
        self.tunnel_mgr = tunnel_mgr
        self.title("Port Forwarding")
        self.geometry("550x400")
        self.configure(bg=palette["bg"])
        self.transient(parent)

        frame = ttk.LabelFrame(self, text="  New Tunnel  ")
        frame.pack(fill="x", padx=10, pady=8)

        for label, attr, default in [
            ("Local Port:",  "local_port_var",  "8080"),
            ("Remote Host:", "remote_host_var", "127.0.0.1"),
            ("Remote Port:", "remote_port_var", "80"),
        ]:
            row = ttk.Frame(frame)
            row.pack(fill="x", padx=8, pady=3)
            ttk.Label(row, text=label, width=14).pack(side="left")
            var = tk.StringVar(value=default)
            setattr(self, attr, var)
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)

        ttk.Button(frame, text="Add Tunnel", style="Accent.TButton",
                    command=self._add).pack(padx=8, pady=6, anchor="w")

        # Active tunnels list
        ttk.Label(self, text="Active Tunnels:").pack(anchor="w", padx=10, pady=(6, 2))
        self.tunnel_list = tk.Listbox(
            self, bg=palette["bg_secondary"], fg=palette["fg"],
            selectbackground=palette["accent"], font=("Consolas", 10),
            borderwidth=0, highlightthickness=0,
        )
        self.tunnel_list.pack(fill="both", expand=True, padx=10, pady=(0, 4))

        ttk.Button(self, text="Remove Selected", style="Danger.TButton",
                    command=self._remove).pack(padx=10, pady=(0, 10), anchor="w")

        self._refresh_list()

    def _add(self) -> None:
        try:
            lp = int(self.local_port_var.get())
            rh = self.remote_host_var.get().strip()
            rp = int(self.remote_port_var.get())
        except ValueError:
            messagebox.showwarning("Port Forward", "Ports must be numbers.")
            return
        try:
            self.tunnel_mgr.add_local(lp, rh, rp)
            self._refresh_list()
        except Exception as e:
            messagebox.showerror("Port Forward", str(e))

    def _remove(self) -> None:
        sel = self.tunnel_list.curselection()
        if not sel:
            return
        t = self.tunnel_mgr.tunnels[sel[0]]
        self.tunnel_mgr.remove(t)
        self._refresh_list()

    def _refresh_list(self) -> None:
        self.tunnel_list.delete(0, "end")
        for t in self.tunnel_mgr.tunnels:
            self.tunnel_list.insert("end", f"  {t.label}")


# ------------------------------------------------------------------
# Key Generator Dialog
# ------------------------------------------------------------------

class KeyGenDialog(tk.Toplevel):
    """Generate an SSH key pair."""

    def __init__(self, parent) -> None:
        palette = get_palette()
        super().__init__(parent)
        self.title("SSH Key Generator")
        self.geometry("500x350")
        self.configure(bg=palette["bg"])
        self.transient(parent)

        frame = ttk.LabelFrame(self, text="  Key Parameters  ")
        frame.pack(fill="x", padx=10, pady=10)

        # Key type
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="Type:", width=14).pack(side="left")
        self.type_var = tk.StringVar(value="ed25519")
        ttk.Combobox(row, textvariable=self.type_var,
                      values=["ed25519", "rsa"], state="readonly",
                      width=15).pack(side="left")

        # RSA bits
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="RSA Bits:", width=14).pack(side="left")
        self.bits_var = tk.StringVar(value="4096")
        ttk.Combobox(row, textvariable=self.bits_var,
                      values=["2048", "4096"], state="readonly",
                      width=15).pack(side="left")

        # Output path
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="Save to:", width=14).pack(side="left")
        self.path_var = tk.StringVar(
            value=os.path.join(os.path.expanduser("~"), ".ssh", "id_ed25519"))
        ttk.Entry(row, textvariable=self.path_var).pack(side="left", fill="x", expand=True)
        ttk.Button(row, text="…", width=3,
                    command=self._browse).pack(side="left", padx=(4, 0))

        # Passphrase
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="Passphrase:", width=14).pack(side="left")
        self.pass_var = tk.StringVar()
        ttk.Entry(row, textvariable=self.pass_var, show="•").pack(
            side="left", fill="x", expand=True)

        # Comment
        row = ttk.Frame(frame)
        row.pack(fill="x", padx=8, pady=4)
        ttk.Label(row, text="Comment:", width=14).pack(side="left")
        self.comment_var = tk.StringVar(value="os-ssh-key")
        ttk.Entry(row, textvariable=self.comment_var).pack(
            side="left", fill="x", expand=True)

        ttk.Button(self, text="Generate Key Pair", style="Accent.TButton",
                    command=self._generate).pack(padx=10, pady=10, anchor="w")

        self.result_var = tk.StringVar()
        ttk.Label(self, textvariable=self.result_var, wraplength=460).pack(
            fill="x", padx=10)

    def _browse(self) -> None:
        path = filedialog.asksaveasfilename(title="Save key as")
        if path:
            self.path_var.set(path)

    def _generate(self) -> None:
        key_type = self.type_var.get()
        bits = int(self.bits_var.get())
        passphrase = self.pass_var.get() or None
        filepath = self.path_var.get().strip()
        comment = self.comment_var.get().strip()

        try:
            priv, pub = generate_keypair(
                key_type=key_type, bits=bits,
                passphrase=passphrase, filepath=filepath,
                comment=comment,
            )
            self.result_var.set(f"✅ Private: {priv}\n✅ Public:  {pub}")
        except Exception as e:
            self.result_var.set(f"❌ Error: {e}")


# ------------------------------------------------------------------
# Settings Dialog
# ------------------------------------------------------------------

class SettingsDialog(tk.Toplevel):
    """Edit application settings."""

    def __init__(self, parent, settings: dict, on_save) -> None:
        palette = get_palette(settings.get("theme", "dark"))
        super().__init__(parent)
        self.settings = dict(settings)
        self.on_save = on_save
        self.title("Settings")
        self.geometry("480x420")
        self.configure(bg=palette["bg"])
        self.transient(parent)

        frame = ttk.LabelFrame(self, text="  Preferences  ")
        frame.pack(fill="both", expand=True, padx=10, pady=10)

        # Theme
        self._add_combo(frame, "Theme:", "theme", ["dark", "light"])

        # Font
        self._add_entry(frame, "Font Family:", "font_family")
        self._add_spin(frame, "Font Size:", "font_size", 8, 24)

        # Scrollback
        self._add_spin(frame, "Scrollback Lines:", "terminal_scrollback", 1000, 100000)

        # Default port
        self._add_spin(frame, "Default Port:", "default_port", 1, 65535)

        # Checkboxes
        for label, key in [
            ("Confirm before disconnect", "confirm_disconnect"),
            ("Log session transcripts", "log_sessions"),
            ("Show hidden files in SFTP", "sftp_show_hidden"),
        ]:
            self._add_check(frame, label, key)

        btn_row = ttk.Frame(self)
        btn_row.pack(fill="x", padx=10, pady=10)
        ttk.Button(btn_row, text="Save", style="Accent.TButton",
                    command=self._save).pack(side="left")
        ttk.Button(btn_row, text="Cancel", command=self.destroy).pack(
            side="left", padx=6)

    def _add_entry(self, parent, label, key):
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=8, pady=3)
        ttk.Label(row, text=label, width=20).pack(side="left")
        var = tk.StringVar(value=str(self.settings.get(key, "")))
        ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
        setattr(self, f"_var_{key}", var)

    def _add_spin(self, parent, label, key, lo, hi):
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=8, pady=3)
        ttk.Label(row, text=label, width=20).pack(side="left")
        var = tk.IntVar(value=int(self.settings.get(key, lo)))
        ttk.Spinbox(row, textvariable=var, from_=lo, to=hi, width=10).pack(side="left")
        setattr(self, f"_var_{key}", var)

    def _add_combo(self, parent, label, key, values):
        row = ttk.Frame(parent)
        row.pack(fill="x", padx=8, pady=3)
        ttk.Label(row, text=label, width=20).pack(side="left")
        var = tk.StringVar(value=str(self.settings.get(key, values[0])))
        ttk.Combobox(row, textvariable=var, values=values,
                      state="readonly", width=15).pack(side="left")
        setattr(self, f"_var_{key}", var)

    def _add_check(self, parent, label, key):
        var = tk.BooleanVar(value=bool(self.settings.get(key, False)))
        ttk.Checkbutton(parent, text=label, variable=var).pack(
            anchor="w", padx=8, pady=2)
        setattr(self, f"_var_{key}", var)

    def _save(self) -> None:
        for key in self.settings:
            var = getattr(self, f"_var_{key}", None)
            if var is not None:
                self.settings[key] = var.get()
        self.on_save(self.settings)
        self.destroy()

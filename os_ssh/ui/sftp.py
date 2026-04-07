"""
SFTP file-browser tab.
"""

from __future__ import annotations

import os
import stat
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from os_ssh.core.connection import SSHConnection
from os_ssh.ui.theme import get_palette


class SFTPTab(ttk.Frame):
    """Browse, upload, download, rename, and delete files over SFTP."""

    def __init__(self, parent: ttk.Notebook, conn: SSHConnection,
                 *, settings: dict | None = None) -> None:
        super().__init__(parent)
        self.conn = conn
        self.settings = settings or {}
        self.current_path = "/"
        self.palette = get_palette(self.settings.get("theme", "dark"))
        self._build_ui()
        self._refresh()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        c = self.palette

        # Top bar
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=6, pady=4)

        ttk.Button(bar, text="⬆ Up", command=self._go_up,
                    style="Accent.TButton").pack(side="left", padx=2)

        self.path_var = tk.StringVar(value=self.current_path)
        path_entry = ttk.Entry(bar, textvariable=self.path_var,
                                font=("Consolas", 10))
        path_entry.pack(side="left", fill="x", expand=True, padx=4)
        path_entry.bind("<Return>", lambda _: self._navigate(self.path_var.get()))

        for label, cmd in [
            ("Go",       lambda: self._navigate(self.path_var.get())),
            ("Upload",   self._upload),
            ("Download", self._download),
            ("New Dir",  self._mkdir),
            ("Rename",   self._rename),
            ("Delete",   self._delete_file),
            ("Refresh",  self._refresh),
        ]:
            ttk.Button(bar, text=label, command=cmd,
                        style="Accent.TButton").pack(side="left", padx=2)

        # Show hidden toggle
        self._show_hidden = tk.BooleanVar(
            value=self.settings.get("sftp_show_hidden", False))
        ttk.Checkbutton(bar, text="Hidden", variable=self._show_hidden,
                         command=self._refresh).pack(side="left", padx=6)

        # File tree
        cols = ("name", "perms", "size", "modified")
        self.tree = ttk.Treeview(self, columns=cols, show="headings",
                                  selectmode="browse")
        self.tree.heading("name", text="Name")
        self.tree.heading("perms", text="Permissions")
        self.tree.heading("size", text="Size")
        self.tree.heading("modified", text="Modified")
        self.tree.column("name", width=320)
        self.tree.column("perms", width=100)
        self.tree.column("size", width=90, anchor="e")
        self.tree.column("modified", width=170)
        self.tree.pack(fill="both", expand=True, padx=6, pady=(0, 6))
        self.tree.bind("<Double-1>", self._on_double_click)

        # Progress bar + status
        self.progress = ttk.Progressbar(self, mode="determinate",
                                         style="Horizontal.TProgressbar")
        self.progress.pack(fill="x", padx=6, pady=(0, 2))

        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self, textvariable=self.status_var).pack(fill="x", padx=6, pady=2)

    # ------------------------------------------------------------------
    # Listing
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        if not self.conn.connected:
            self.status_var.set("Not connected")
            return
        threading.Thread(target=self._do_list, daemon=True).start()

    def _do_list(self) -> None:
        try:
            entries = self.conn.sftp_listdir(self.current_path)
            self.after(0, self._populate, entries)
        except Exception as e:
            self.after(0, lambda: self.status_var.set(f"Error: {e}"))

    def _populate(self, entries) -> None:
        self.tree.delete(*self.tree.get_children())
        show_hidden = self._show_hidden.get()

        dirs, files = [], []
        for e in entries:
            if not show_hidden and e.filename.startswith("."):
                continue
            if e.st_mode and (e.st_mode & 0o40000):
                dirs.append(e)
            else:
                files.append(e)

        dirs.sort(key=lambda e: e.filename.lower())
        files.sort(key=lambda e: e.filename.lower())

        for entry in dirs + files:
            is_dir = entry.st_mode and (entry.st_mode & 0o40000)
            icon = "📁" if is_dir else "📄"
            name = f"{icon} {entry.filename}"
            perms = stat.filemode(entry.st_mode) if entry.st_mode else ""
            size = "" if is_dir else self._fmt_size(entry.st_size or 0)
            mtime = (time.strftime("%Y-%m-%d %H:%M:%S",
                                    time.localtime(entry.st_mtime))
                     if entry.st_mtime else "")
            self.tree.insert("", "end", values=(name, perms, size, mtime),
                              tags=("dir" if is_dir else "file",))

        self.path_var.set(self.current_path)
        total = len(dirs) + len(files)
        self.status_var.set(f"{total} items  ({len(dirs)} dirs, {len(files)} files)")

    # ------------------------------------------------------------------
    # Navigation
    # ------------------------------------------------------------------

    def _on_double_click(self, _event) -> None:
        sel = self.tree.selection()
        if not sel:
            return
        values = self.tree.item(sel[0], "values")
        clean = values[0].lstrip("📁📄 ").strip()
        tags = self.tree.item(sel[0], "tags")
        if "dir" in tags:
            new_path = os.path.join(self.current_path, clean).replace("\\", "/")
            self._navigate(new_path)

    def _go_up(self) -> None:
        parent = os.path.dirname(self.current_path.rstrip("/"))
        self._navigate(parent if parent else "/")

    def _navigate(self, path: str) -> None:
        self.current_path = path if path else "/"
        self._refresh()

    # ------------------------------------------------------------------
    # File operations
    # ------------------------------------------------------------------

    def _selected_name(self) -> str | None:
        sel = self.tree.selection()
        if not sel:
            messagebox.showinfo("SFTP", "Select a file or directory first.")
            return None
        return self.tree.item(sel[0], "values")[0].lstrip("📁📄 ").strip()

    def _selected_is_dir(self) -> bool:
        sel = self.tree.selection()
        if not sel:
            return False
        return "dir" in self.tree.item(sel[0], "tags")

    def _upload(self) -> None:
        local = filedialog.askopenfilename(title="Select file to upload")
        if not local:
            return
        remote = os.path.join(self.current_path,
                               os.path.basename(local)).replace("\\", "/")
        local_size = os.path.getsize(local)
        self.status_var.set(f"Uploading {os.path.basename(local)}…")
        self.progress["value"] = 0
        self.progress["maximum"] = local_size or 1

        def _cb(transferred, _total):
            self.after(0, lambda: self.progress.configure(value=transferred))

        def do():
            try:
                self.conn.sftp_upload(local, remote, callback=_cb)
                self.after(0, lambda: self.status_var.set("Upload complete"))
                self.after(0, self._refresh)
            except Exception as e:
                self.after(0, lambda: self.status_var.set(f"Upload error: {e}"))

        threading.Thread(target=do, daemon=True).start()

    def _download(self) -> None:
        name = self._selected_name()
        if not name:
            return
        if self._selected_is_dir():
            messagebox.showinfo("SFTP", "Cannot download directories directly.")
            return
        remote = os.path.join(self.current_path, name).replace("\\", "/")
        local = filedialog.asksaveasfilename(title="Save as", initialfile=name)
        if not local:
            return

        try:
            remote_stat = self.conn.sftp_stat(remote)
            remote_size = remote_stat.st_size or 1
        except Exception:
            remote_size = 1

        self.status_var.set(f"Downloading {name}…")
        self.progress["value"] = 0
        self.progress["maximum"] = remote_size

        def _cb(transferred, _total):
            self.after(0, lambda: self.progress.configure(value=transferred))

        def do():
            try:
                self.conn.sftp_download(remote, local, callback=_cb)
                self.after(0, lambda: self.status_var.set("Download complete"))
            except Exception as e:
                self.after(0, lambda: self.status_var.set(f"Download error: {e}"))

        threading.Thread(target=do, daemon=True).start()

    def _mkdir(self) -> None:
        from os_ssh.ui.dialogs import ask_string
        name = ask_string(self, "New Directory", "Directory name:")
        if not name:
            return
        path = os.path.join(self.current_path, name).replace("\\", "/")
        try:
            self.conn.sftp_mkdir(path)
            self._refresh()
        except Exception as e:
            messagebox.showerror("SFTP", f"mkdir failed: {e}")

    def _rename(self) -> None:
        name = self._selected_name()
        if not name:
            return
        from os_ssh.ui.dialogs import ask_string
        new_name = ask_string(self, "Rename", "New name:", initial=name)
        if not new_name or new_name == name:
            return
        old = os.path.join(self.current_path, name).replace("\\", "/")
        new = os.path.join(self.current_path, new_name).replace("\\", "/")
        try:
            self.conn.sftp_rename(old, new)
            self._refresh()
        except Exception as e:
            messagebox.showerror("SFTP", f"Rename failed: {e}")

    def _delete_file(self) -> None:
        name = self._selected_name()
        if not name:
            return
        remote = os.path.join(self.current_path, name).replace("\\", "/")
        if not messagebox.askyesno("SFTP", f"Delete '{name}'?"):
            return
        try:
            self.conn.sftp_remove(remote)
            self._refresh()
        except Exception as e:
            messagebox.showerror("SFTP", f"Delete failed: {e}")

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _fmt_size(size: int) -> str:
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024:
                return f"{size:.1f} {unit}"
            size /= 1024
        return f"{size:.1f} PB"

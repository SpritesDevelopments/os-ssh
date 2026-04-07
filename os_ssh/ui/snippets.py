"""
Snippet Manager tab — save and execute reusable command snippets.
"""

from __future__ import annotations

import threading
import tkinter as tk
from tkinter import ttk, messagebox

from os_ssh.core.config import load_snippets, save_snippets
from os_ssh.core.connection import SSHConnection
from os_ssh.ui.theme import get_palette


class SnippetManager(ttk.Frame):
    """A tab that lets users save, edit, and run command snippets."""

    def __init__(self, parent, conn_provider: callable, *,
                 settings: dict | None = None) -> None:
        """
        Parameters
        ----------
        conn_provider : callable
            A callable that returns the currently-active SSHConnection (or None).
        """
        super().__init__(parent)
        self.conn_provider = conn_provider
        self.settings = settings or {}
        self.palette = get_palette(self.settings.get("theme", "dark"))
        self.snippets = load_snippets()

        self._build_ui()
        self._refresh()

    # ------------------------------------------------------------------
    # UI
    # ------------------------------------------------------------------

    def _build_ui(self) -> None:
        c = self.palette

        # Top bar
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=8, pady=6)
        ttk.Label(bar, text="Command Snippets",
                  font=("Segoe UI", 12, "bold"),
                  foreground=c["accent"]).pack(side="left")
        ttk.Button(bar, text="+ New", style="Accent.TButton",
                    command=self._new).pack(side="right", padx=2)

        pane = ttk.PanedWindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=8, pady=(0, 8))

        # Left: snippet list
        left = ttk.Frame(pane)
        pane.add(left, weight=1)

        self.tree = ttk.Treeview(left, columns=("name", "cmd"), show="headings",
                                  selectmode="browse")
        self.tree.heading("name", text="Name")
        self.tree.heading("cmd", text="Command")
        self.tree.column("name", width=160)
        self.tree.column("cmd", width=300)
        self.tree.pack(fill="both", expand=True)
        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        btn_row = ttk.Frame(left)
        btn_row.pack(fill="x", pady=4)
        ttk.Button(btn_row, text="Run", style="Accent.TButton",
                    command=self._run).pack(side="left", padx=2)
        ttk.Button(btn_row, text="Edit", command=self._edit).pack(
            side="left", padx=2)
        ttk.Button(btn_row, text="Delete", style="Danger.TButton",
                    command=self._delete).pack(side="left", padx=2)

        # Right: detail / output
        right = ttk.Frame(pane)
        pane.add(right, weight=2)

        ttk.Label(right, text="Description:").pack(anchor="w", padx=4, pady=(4, 0))
        self.desc_label = ttk.Label(right, text="", wraplength=350,
                                     foreground=c["fg_dim"])
        self.desc_label.pack(anchor="w", padx=4)

        ttk.Label(right, text="Output:").pack(anchor="w", padx=4, pady=(8, 0))
        self.output = tk.Text(
            right, bg=c["terminal_bg"], fg=c["terminal_fg"],
            font=("Consolas", 10), wrap="word", height=12,
            borderwidth=0, highlightthickness=0,
        )
        self.output.pack(fill="both", expand=True, padx=4, pady=4)

    # ------------------------------------------------------------------
    # Data
    # ------------------------------------------------------------------

    def _refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        for s in self.snippets:
            self.tree.insert("", "end", values=(s["name"], s["command"]))

    def _on_select(self, _e) -> None:
        idx = self._selected_idx()
        if idx is None:
            return
        self.desc_label.configure(text=self.snippets[idx].get("description", ""))

    def _selected_idx(self) -> int | None:
        sel = self.tree.selection()
        if not sel:
            return None
        return self.tree.index(sel[0])

    # ------------------------------------------------------------------
    # Actions
    # ------------------------------------------------------------------

    def _new(self) -> None:
        self._snippet_dialog("New Snippet", {}, self._do_add)

    def _edit(self) -> None:
        idx = self._selected_idx()
        if idx is None:
            messagebox.showinfo("Snippets", "Select a snippet first.")
            return
        self._snippet_dialog("Edit Snippet", self.snippets[idx],
                              lambda s: self._do_update(idx, s))

    def _do_add(self, data: dict) -> None:
        self.snippets.append(data)
        save_snippets(self.snippets)
        self._refresh()

    def _do_update(self, idx: int, data: dict) -> None:
        self.snippets[idx] = data
        save_snippets(self.snippets)
        self._refresh()

    def _delete(self) -> None:
        idx = self._selected_idx()
        if idx is None:
            return
        if not messagebox.askyesno("Snippets",
                                    f"Delete '{self.snippets[idx]['name']}'?"):
            return
        del self.snippets[idx]
        save_snippets(self.snippets)
        self._refresh()

    def _run(self) -> None:
        idx = self._selected_idx()
        if idx is None:
            messagebox.showinfo("Snippets", "Select a snippet first.")
            return
        conn: SSHConnection | None = self.conn_provider()
        if not conn or not conn.connected:
            messagebox.showinfo("Snippets", "No active connection.")
            return
        cmd = self.snippets[idx]["command"]
        self.output.delete("1.0", "end")
        self.output.insert("end", f"$ {cmd}\n")

        def do():
            try:
                out, err, code = conn.exec_command(cmd)
                result = out + err + f"\n[exit {code}]\n"
                self.after(0, lambda: self.output.insert("end", result))
            except Exception as e:
                self.after(0, lambda: self.output.insert("end", f"Error: {e}\n"))

        threading.Thread(target=do, daemon=True).start()

    # ------------------------------------------------------------------
    # Snippet editor dialog
    # ------------------------------------------------------------------

    def _snippet_dialog(self, title: str, data: dict, on_ok: callable) -> None:
        c = self.palette
        dlg = tk.Toplevel(self)
        dlg.title(title)
        dlg.geometry("450x280")
        dlg.configure(bg=c["bg"])
        dlg.transient(self.winfo_toplevel())
        dlg.grab_set()

        fields: dict[str, tk.StringVar] = {}
        for label, key, default in [
            ("Name:",        "name",        data.get("name", "")),
            ("Command:",     "command",     data.get("command", "")),
            ("Description:", "description", data.get("description", "")),
        ]:
            row = ttk.Frame(dlg)
            row.pack(fill="x", padx=10, pady=4)
            ttk.Label(row, text=label, width=12).pack(side="left")
            var = tk.StringVar(value=default)
            ttk.Entry(row, textvariable=var).pack(side="left", fill="x", expand=True)
            fields[key] = var

        def _ok():
            name = fields["name"].get().strip()
            command = fields["command"].get().strip()
            if not name or not command:
                messagebox.showwarning("Snippet", "Name and Command required.")
                return
            on_ok({
                "name": name,
                "command": command,
                "description": fields["description"].get().strip(),
            })
            dlg.destroy()

        btn_row = ttk.Frame(dlg)
        btn_row.pack(fill="x", padx=10, pady=10)
        ttk.Button(btn_row, text="Save", style="Accent.TButton",
                    command=_ok).pack(side="left")
        ttk.Button(btn_row, text="Cancel", command=dlg.destroy).pack(
            side="left", padx=6)

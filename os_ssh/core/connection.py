"""
SSH connection management.

Provides SSHConnection — a wrapper around Paramiko that manages
interactive shell channels, SFTP, and command execution.
"""

from __future__ import annotations

import os
import socket
import threading
import time

import paramiko

from os_ssh.core.logger import get_logger

log = get_logger(__name__)


class SSHConnection:
    """Manages a single SSH connection with interactive shell + SFTP."""

    def __init__(self) -> None:
        self.client: paramiko.SSHClient | None = None
        self.channel: paramiko.Channel | None = None
        self.sftp: paramiko.SFTPClient | None = None
        self.connected = False

        self._reader_thread: threading.Thread | None = None
        self._stop_event = threading.Event()

        # Callbacks (set by the UI layer)
        self.on_data: callable | None = None        # on_data(data: str)
        self.on_disconnect: callable | None = None   # on_disconnect()

        # Connection metadata (populated after connect)
        self.host: str = ""
        self.port: int = 22
        self.username: str = ""

    # ------------------------------------------------------------------
    # Connection lifecycle
    # ------------------------------------------------------------------

    def connect(
        self,
        host: str,
        port: int,
        username: str,
        password: str | None = None,
        key_path: str | None = None,
        passphrase: str | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.username = username

        self.client = paramiko.SSHClient()
        self.client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        kwargs: dict = {
            "hostname": host,
            "port": port,
            "username": username,
            "timeout": 10,
            "allow_agent": False,
            "look_for_keys": False,
        }

        if key_path and os.path.isfile(key_path):
            kwargs["key_filename"] = key_path
            if passphrase:
                kwargs["passphrase"] = passphrase
        elif password:
            kwargs["password"] = password
        else:
            raise ValueError("Provide a password or a valid SSH key path.")

        log.info("Connecting to %s@%s:%d …", username, host, port)
        self.client.connect(**kwargs)

        self.channel = self.client.invoke_shell(term="xterm", width=120, height=40)
        self.channel.settimeout(0.1)
        self.connected = True
        log.info("Connected to %s@%s:%d", username, host, port)

        self._stop_event.clear()
        self._reader_thread = threading.Thread(target=self._read_loop, daemon=True)
        self._reader_thread.start()

    def disconnect(self) -> None:
        self._stop_event.set()
        self.connected = False
        for resource in (self.sftp, self.channel, self.client):
            if resource:
                try:
                    resource.close()
                except Exception:
                    pass
        log.info("Disconnected from %s@%s:%d", self.username, self.host, self.port)

    # ------------------------------------------------------------------
    # Interactive shell I/O
    # ------------------------------------------------------------------

    def _read_loop(self) -> None:
        while not self._stop_event.is_set():
            try:
                if self.channel and self.channel.recv_ready():
                    data = self.channel.recv(4096).decode("utf-8", errors="replace")
                    if self.on_data:
                        self.on_data(data)
                elif self.channel and self.channel.exit_status_ready():
                    break
                else:
                    time.sleep(0.05)
            except socket.timeout:
                continue
            except Exception:
                break
        self.connected = False
        if self.on_disconnect:
            self.on_disconnect()

    def send(self, data: str) -> None:
        if self.channel and self.connected:
            self.channel.send(data.encode("utf-8"))

    def resize(self, width: int, height: int) -> None:
        if self.channel and self.connected:
            try:
                self.channel.resize_pty(width=width, height=height)
            except Exception:
                pass

    # ------------------------------------------------------------------
    # One-shot command execution
    # ------------------------------------------------------------------

    def exec_command(self, command: str, timeout: int = 30) -> tuple[str, str, int]:
        """Execute *command* and return (stdout, stderr, exit_code)."""
        if not self.client or not self.connected:
            raise RuntimeError("Not connected")
        stdin, stdout, stderr = self.client.exec_command(command, timeout=timeout)
        out = stdout.read().decode("utf-8", errors="replace")
        err = stderr.read().decode("utf-8", errors="replace")
        exit_code = stdout.channel.recv_exit_status()
        log.debug("exec_command(%r) → exit %d", command, exit_code)
        return out, err, exit_code

    # ------------------------------------------------------------------
    # SFTP helpers
    # ------------------------------------------------------------------

    def open_sftp(self) -> None:
        if self.client and self.connected:
            self.sftp = self.client.open_sftp()

    def _ensure_sftp(self) -> None:
        if not self.sftp:
            self.open_sftp()

    def sftp_listdir(self, path: str):
        self._ensure_sftp()
        return self.sftp.listdir_attr(path)

    def sftp_download(self, remote_path: str, local_path: str,
                      callback: callable | None = None) -> None:
        self._ensure_sftp()
        self.sftp.get(remote_path, local_path, callback=callback)

    def sftp_upload(self, local_path: str, remote_path: str,
                    callback: callable | None = None) -> None:
        self._ensure_sftp()
        self.sftp.put(local_path, remote_path, callback=callback)

    def sftp_stat(self, path: str):
        self._ensure_sftp()
        return self.sftp.stat(path)

    def sftp_mkdir(self, path: str) -> None:
        self._ensure_sftp()
        self.sftp.mkdir(path)

    def sftp_remove(self, path: str) -> None:
        self._ensure_sftp()
        self.sftp.remove(path)

    def sftp_rename(self, old: str, new: str) -> None:
        self._ensure_sftp()
        self.sftp.rename(old, new)

    # ------------------------------------------------------------------
    # Display helpers
    # ------------------------------------------------------------------

    @property
    def label(self) -> str:
        return f"{self.username}@{self.host}:{self.port}"

    def __repr__(self) -> str:
        state = "connected" if self.connected else "disconnected"
        return f"<SSHConnection {self.label} ({state})>"

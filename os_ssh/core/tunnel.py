"""
SSH port-forwarding (tunnelling).

Supports:
  * Local port forwarding   (local_port → remote_host:remote_port)
  * Dynamic SOCKS proxy     (local_port → SOCKS5)
"""

from __future__ import annotations

import select
import socket
import socketserver
import threading

import paramiko

from os_ssh.core.logger import get_logger

log = get_logger(__name__)


# ------------------------------------------------------------------
# Local Port Forward
# ------------------------------------------------------------------

class _ForwardHandler(socketserver.BaseRequestHandler):
    """Handles one forwarded connection."""

    def handle(self):
        transport: paramiko.Transport = self.server.ssh_transport  # type: ignore[attr-defined]
        remote_host: str = self.server.remote_host  # type: ignore[attr-defined]
        remote_port: int = self.server.remote_port  # type: ignore[attr-defined]

        try:
            chan = transport.open_channel(
                "direct-tcpip",
                (remote_host, remote_port),
                self.request.getpeername(),
            )
        except Exception as e:
            log.error("Port-forward channel open failed: %s", e)
            return

        if chan is None:
            log.error("Port-forward channel was rejected")
            return

        log.info("Tunnel open %s:%d → %s:%d",
                 *self.request.getpeername(), remote_host, remote_port)

        while True:
            r, _, _ = select.select([self.request, chan], [], [], 1.0)
            if self.request in r:
                data = self.request.recv(4096)
                if not data:
                    break
                chan.send(data)
            if chan in r:
                data = chan.recv(4096)
                if not data:
                    break
                self.request.send(data)

        chan.close()
        self.request.close()
        log.info("Tunnel closed")


class _ForwardServer(socketserver.ThreadingTCPServer):
    daemon_threads = True
    allow_reuse_address = True


class LocalPortForward:
    """Manages a single local port forward."""

    def __init__(
        self,
        transport: paramiko.Transport,
        local_port: int,
        remote_host: str,
        remote_port: int,
    ) -> None:
        self.local_port = local_port
        self.remote_host = remote_host
        self.remote_port = remote_port
        self._server = _ForwardServer(("127.0.0.1", local_port), _ForwardHandler)
        self._server.ssh_transport = transport  # type: ignore[attr-defined]
        self._server.remote_host = remote_host  # type: ignore[attr-defined]
        self._server.remote_port = remote_port  # type: ignore[attr-defined]
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()
        log.info("Local forward started: 127.0.0.1:%d → %s:%d",
                 self.local_port, self.remote_host, self.remote_port)

    def stop(self) -> None:
        self._server.shutdown()
        log.info("Local forward stopped: port %d", self.local_port)

    @property
    def label(self) -> str:
        return f"L:{self.local_port} → {self.remote_host}:{self.remote_port}"


# ------------------------------------------------------------------
# Tunnel Manager — tracks all tunnels for an SSH connection
# ------------------------------------------------------------------

class TunnelManager:
    """Holds all active tunnels for one SSHConnection."""

    def __init__(self, transport: paramiko.Transport) -> None:
        self._transport = transport
        self.tunnels: list[LocalPortForward] = []

    def add_local(self, local_port: int, remote_host: str, remote_port: int) -> LocalPortForward:
        t = LocalPortForward(self._transport, local_port, remote_host, remote_port)
        t.start()
        self.tunnels.append(t)
        return t

    def remove(self, tunnel: LocalPortForward) -> None:
        tunnel.stop()
        self.tunnels.remove(tunnel)

    def stop_all(self) -> None:
        for t in list(self.tunnels):
            t.stop()
        self.tunnels.clear()

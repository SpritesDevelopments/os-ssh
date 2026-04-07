"""
Logging system for OS SSH.

* Console logging (INFO level) for developer visibility.
* File logging (DEBUG level) in ``~/.os_ssh/logs/``, rotated daily.
* Session transcript logging — raw terminal output saved per connection.
"""

from __future__ import annotations

import logging
import sys
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path

from os_ssh.core.config import LOG_DIR, ensure_dirs

_INITIALIZED = False


def _setup_root_logger() -> None:
    global _INITIALIZED
    if _INITIALIZED:
        return
    _INITIALIZED = True

    ensure_dirs()
    root = logging.getLogger("os_ssh")
    root.setLevel(logging.DEBUG)

    # Console handler
    console = logging.StreamHandler(sys.stdout)
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
        datefmt="%H:%M:%S",
    ))
    root.addHandler(console)

    # File handler (rotating, 5 MB × 3)
    log_file = LOG_DIR / "os_ssh.log"
    file_h = RotatingFileHandler(log_file, maxBytes=5_000_000, backupCount=3,
                                 encoding="utf-8")
    file_h.setLevel(logging.DEBUG)
    file_h.setFormatter(logging.Formatter(
        "%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    ))
    root.addHandler(file_h)


def get_logger(name: str) -> logging.Logger:
    _setup_root_logger()
    return logging.getLogger(name)


class SessionTranscript:
    """Writes raw terminal output to a timestamped log file."""

    def __init__(self, host: str, username: str) -> None:
        ensure_dirs()
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        safe_host = host.replace(":", "_")
        self.path = LOG_DIR / f"session_{username}@{safe_host}_{ts}.log"
        self._fh = open(self.path, "a", encoding="utf-8")
        self._fh.write(f"# Session started {ts}  {username}@{host}\n")

    def write(self, data: str) -> None:
        if self._fh and not self._fh.closed:
            self._fh.write(data)
            self._fh.flush()

    def close(self) -> None:
        if self._fh and not self._fh.closed:
            self._fh.write("\n# Session ended\n")
            self._fh.close()

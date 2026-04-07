"""
Configuration & session persistence.

Sessions are stored as JSON in ``~/.os_ssh/sessions.json``.
App settings live in ``~/.os_ssh/settings.json``.
Snippets live in ``~/.os_ssh/snippets.json``.
Logs are written to ``~/.os_ssh/logs/``.
"""

from __future__ import annotations

import json
from pathlib import Path

CONFIG_DIR = Path.home() / ".os_ssh"
SESSIONS_FILE = CONFIG_DIR / "sessions.json"
SETTINGS_FILE = CONFIG_DIR / "settings.json"
SNIPPETS_FILE = CONFIG_DIR / "snippets.json"
LOG_DIR = CONFIG_DIR / "logs"

DEFAULT_SETTINGS: dict = {
    "theme": "dark",
    "font_family": "Consolas",
    "font_size": 11,
    "terminal_scrollback": 10000,
    "confirm_disconnect": True,
    "auto_reconnect": False,
    "log_sessions": True,
    "sftp_show_hidden": False,
    "default_port": 22,
}


def ensure_dirs() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)


# ------------------------------------------------------------------
# Generic JSON helpers
# ------------------------------------------------------------------

def _load_json(path: Path, default):
    ensure_dirs()
    if path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    return default


def _save_json(path: Path, data) -> None:
    ensure_dirs()
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ------------------------------------------------------------------
# Sessions  (list[dict])
# ------------------------------------------------------------------

def load_sessions() -> list[dict]:
    return _load_json(SESSIONS_FILE, [])


def save_sessions(sessions: list[dict]) -> None:
    _save_json(SESSIONS_FILE, sessions)


# ------------------------------------------------------------------
# Settings  (dict)
# ------------------------------------------------------------------

def load_settings() -> dict:
    stored = _load_json(SETTINGS_FILE, {})
    merged = {**DEFAULT_SETTINGS, **stored}
    return merged


def save_settings(settings: dict) -> None:
    _save_json(SETTINGS_FILE, settings)


# ------------------------------------------------------------------
# Snippets  (list[dict])  — reusable command snippets
# ------------------------------------------------------------------

def load_snippets() -> list[dict]:
    """Each snippet: {"name": str, "command": str, "description": str}"""
    return _load_json(SNIPPETS_FILE, [])


def save_snippets(snippets: list[dict]) -> None:
    _save_json(SNIPPETS_FILE, snippets)

"""
ANSI escape code utilities.
"""

from __future__ import annotations

import re

_ANSI_RE = re.compile(
    r"\x1b\[[0-9;]*[A-Za-z]"       # CSI sequences
    r"|\x1b\][^\x07]*\x07"          # OSC sequences
    r"|\x1b[()][A-B012]"            # Character set selection
    r"|\x1b\[[\?]?[0-9;]*[hl]"     # Mode set/reset
)


def strip_ansi(text: str) -> str:
    """Remove all ANSI escape codes from *text*."""
    return _ANSI_RE.sub("", text)

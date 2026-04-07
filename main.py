#!/usr/bin/env python3
"""
OS SSH — Open Source SSH Client
Entry point.  Run:  python main.py
"""

from os_ssh.ui.app import OSSSHApp


def main() -> None:
    app = OSSSHApp()
    app.mainloop()


if __name__ == "__main__":
    main()

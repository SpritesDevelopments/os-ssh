"""Allow running as ``python -m os_ssh``."""

from os_ssh.ui.app import OSSSHApp

if __name__ == "__main__":
    app = OSSSHApp()
    app.mainloop()

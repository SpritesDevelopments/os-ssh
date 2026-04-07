"""
SSH key-pair generation utility.

Generates RSA or Ed25519 key pairs and saves them to disk.
"""

from __future__ import annotations

import os

import paramiko

from os_ssh.core.logger import get_logger

log = get_logger(__name__)


def generate_keypair(
    key_type: str = "ed25519",
    bits: int = 4096,
    passphrase: str | None = None,
    filepath: str | None = None,
    comment: str = "",
) -> tuple[str, str]:
    """Generate an SSH key pair and return (private_path, public_path).

    Parameters
    ----------
    key_type : str
        ``"rsa"`` or ``"ed25519"``.
    bits : int
        Bit length for RSA keys (ignored for Ed25519).
    passphrase : str or None
        Optional passphrase to encrypt the private key.
    filepath : str or None
        Base path for the key files.  Defaults to ``~/.ssh/id_{key_type}``.
    comment : str
        Comment appended to the public key.
    """
    if filepath is None:
        ssh_dir = os.path.join(os.path.expanduser("~"), ".ssh")
        os.makedirs(ssh_dir, exist_ok=True)
        filepath = os.path.join(ssh_dir, f"id_{key_type}")

    priv_path = filepath
    pub_path = filepath + ".pub"

    if key_type == "rsa":
        key = paramiko.RSAKey.generate(bits)
    elif key_type == "ed25519":
        key = paramiko.Ed25519Key.generate()
    else:
        raise ValueError(f"Unsupported key type: {key_type}")

    key.write_private_key_file(priv_path, password=passphrase)
    log.info("Private key written to %s", priv_path)

    # Write public key
    pub_line = f"{key.get_name()} {key.get_base64()}"
    if comment:
        pub_line += f" {comment}"
    pub_line += "\n"
    with open(pub_path, "w", encoding="utf-8") as f:
        f.write(pub_line)
    log.info("Public key written to %s", pub_path)

    return priv_path, pub_path

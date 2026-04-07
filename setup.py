"""OS SSH — packaging configuration."""

from setuptools import setup, find_packages

setup(
    name="os-ssh",
    version="2.0.0",
    description="Open Source SSH Client — a cross-platform GUI SSH client",
    long_description=open("README.md", encoding="utf-8").read(),
    long_description_content_type="text/markdown",
    author="OS SSH Contributors",
    license="MIT",
    url="https://github.com/os-ssh/os-ssh",
    packages=find_packages(),
    python_requires=">=3.10",
    install_requires=[
        "paramiko>=3.0.0",
    ],
    entry_points={
        "console_scripts": [
            "os-ssh=os_ssh.ui.app:OSSSHApp",
        ],
    },
    classifiers=[
        "Development Status :: 4 - Beta",
        "Environment :: X11 Applications",
        "Environment :: Win32 (MS Windows)",
        "Intended Audience :: Developers",
        "Intended Audience :: System Administrators",
        "License :: OSI Approved :: MIT License",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Programming Language :: Python :: 3.12",
        "Programming Language :: Python :: 3.13",
        "Topic :: System :: Networking",
        "Topic :: System :: Systems Administration",
    ],
)

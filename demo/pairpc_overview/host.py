"""Use the presenter's existing SSH configuration, without storing credentials."""
import os
import re
import subprocess

HOST = os.environ.get("DEMO_SSH", "")
SSH = ["ssh", "-T", "-o", "BatchMode=yes", "-o", "ForwardAgent=no",
       "-o", "StrictHostKeyChecking=yes", "-o", "UpdateHostKeys=no",
       "-o", "ConnectTimeout=8", "-o", "ServerAliveInterval=8", "-o", "ServerAliveCountMax=2"]


def check_alias():
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", HOST):
        raise ValueError("Set DEMO_SSH to your compute node alias in ~/.ssh/config")


def remote(command, timeout=30):
    check_alias()
    result = subprocess.run(SSH + [HOST, command], capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError((result.stderr + result.stdout)[-5000:].decode(errors="replace"))
    return result.stdout

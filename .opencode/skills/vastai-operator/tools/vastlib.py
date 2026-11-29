"""Shared helpers for the Vast.ai operator skill.

Pure standard library. Works on Windows, Linux/macOS, and Termux.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import socket
import subprocess
import sys
import sysconfig
from pathlib import Path


# --------------------------------------------------------------------------- #
# Vast.ai CLI discovery
# --------------------------------------------------------------------------- #

def _cli_candidates():
    env = os.environ.get("VASTAI_BIN")
    if env:
        yield Path(env).expanduser()

    found = shutil.which("vastai")
    if found:
        yield Path(found)

    exe = "vastai.exe" if os.name == "nt" else "vastai"

    try:
        yield Path(sysconfig.get_path("scripts")) / exe
    except Exception:
        pass

    try:
        import site

        yield Path(site.getuserbase()) / "Scripts" / exe
        yield Path(site.getuserbase()) / "bin" / "vastai"
        yield Path(site.getusersitepackages()).parent / "Scripts" / exe
    except Exception:
        pass

    yield Path.home() / ".local" / "bin" / "vastai"

    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            for version in ("Python314", "Python313", "Python312", "Python311", "Python310"):
                yield Path(appdata) / "Python" / version / "Scripts" / exe


def vastai_bin() -> str:
    """Return the path to the vastai executable, or exit with a clear error."""
    seen = set()
    for candidate in _cli_candidates():
        key = str(candidate)
        if key in seen:
            continue
        seen.add(key)
        if candidate.exists():
            return key
    raise SystemExit(
        "vastai CLI not found. Install it with `python -m pip install --user vastai` "
        "or set VASTAI_BIN to the executable path."
    )


# --------------------------------------------------------------------------- #
# CLI wrappers
# --------------------------------------------------------------------------- #

def run(args, check: bool = False):
    proc = subprocess.run(
        [vastai_bin(), *args],
        capture_output=True,
        text=True,
    )
    if check and proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip())
    return proc


def raw(args):
    """Run a CLI command with --raw and return parsed JSON."""
    proc = run([*args, "--raw"])
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip())
    text = proc.stdout.strip()
    if not text:
        return None
    return json.loads(text)


def show_user():
    return raw(["show", "user"])


def show_instance(instance_id):
    data = raw(["show", "instance", str(instance_id)])
    if isinstance(data, dict) and "instances" in data:
        inner = data.get("instances")
        if isinstance(inner, list):
            return inner[0] if inner else None
        return inner
    return data


def show_instances():
    return raw(["show", "instances"])


def show_connections():
    return raw(["show", "connections"])


def drive_connections():
    """Return cloud connections that look like Google Drive."""
    try:
        connections = show_connections() or []
    except Exception:
        return []
    kinds = {"drive", "google_drive", "gdrive", "google-drive"}
    return [c for c in connections if str(c.get("cloud_type", "")).lower() in kinds]


# --------------------------------------------------------------------------- #
# SSH
# --------------------------------------------------------------------------- #

def ssh_endpoint(inst):
    """Return (host, port, kind) from an instance record, or None."""
    if inst.get("ssh_host") and inst.get("ssh_port"):
        return inst["ssh_host"], int(inst["ssh_port"]), "proxy"
    if inst.get("public_ipaddr") and inst.get("machine_dir_ssh_port"):
        return inst["public_ipaddr"], int(inst["machine_dir_ssh_port"]), "direct"
    if inst.get("public_ipaddr"):
        return inst["public_ipaddr"], 22, "host22"
    return None


def port_open(host, port, timeout: float = 3.0) -> bool:
    sock = socket.socket()
    sock.settimeout(timeout)
    try:
        return sock.connect_ex((host, int(port))) == 0
    except OSError:
        return False
    finally:
        sock.close()


def ssh_argv(host, port, command, user="root", key=None, timeout=20):
    key = key or str(Path.home() / ".ssh" / "id_ed25519")
    return [
        "ssh",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", f"ConnectTimeout={timeout}",
        "-o", "IdentitiesOnly=yes",
        "-i", key,
        "-p", str(port),
        f"{user}@{host}",
        command,
    ]


def ssh_run(inst, command, user="root", key=None, timeout=20):
    endpoint = ssh_endpoint(inst)
    if not endpoint:
        raise RuntimeError("instance has no SSH endpoint yet")
    host, port, _ = endpoint
    return subprocess.run(
        ssh_argv(host, port, command, user=user, key=key, timeout=timeout),
        capture_output=True,
        text=True,
    )


def remote_progress_token(inst, path, key=None):
    """Return a token that changes when a remote file/dir changes, or None."""
    quoted = shlex.quote(path)
    command = (
        f"if [ -d {quoted} ]; then "
        f"find {quoted} -type f -printf '%T@ %s\\n' 2>/dev/null | sort -n | tail -1; "
        f"else stat -c '%Y %s' {quoted} 2>/dev/null || stat -f '%m %z' {quoted} 2>/dev/null; "
        f"fi"
    )

    candidates = []
    if inst.get("ssh_host") and inst.get("ssh_port"):
        candidates.append((inst["ssh_host"], int(inst["ssh_port"])))
    if inst.get("public_ipaddr") and inst.get("machine_dir_ssh_port"):
        candidates.append((inst["public_ipaddr"], int(inst["machine_dir_ssh_port"])))
    if inst.get("public_ipaddr"):
        candidates.append((inst["public_ipaddr"], 22))

    for host, port in candidates:
        if not port_open(host, port):
            continue
        try:
            proc = subprocess.run(
                ssh_argv(host, port, command, key=key, timeout=15),
                capture_output=True,
                text=True,
            )
        except Exception:
            continue
        if proc.returncode == 0:
            return (proc.stdout or "").strip() or None
    return None


# --------------------------------------------------------------------------- #
# Formatting
# --------------------------------------------------------------------------- #

def money(value, places: int = 4) -> str:
    try:
        return f"${float(value):.{places}f}"
    except (TypeError, ValueError):
        return "?"

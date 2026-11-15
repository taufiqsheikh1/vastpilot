#!/usr/bin/env python3
import argparse
import json
import socket
import subprocess
import sys
from pathlib import Path


def raw(args):
    p = subprocess.run(args + ["--raw"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip())
    return json.loads(p.stdout)


def port_open(host, port, timeout=3):
    s = socket.socket()
    s.settimeout(timeout)
    try:
        return s.connect_ex((host, int(port))) == 0
    except Exception:
        return False
    finally:
        s.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instance_id", type=int)
    ap.add_argument("--command", default="echo SSH_OK; hostname; date -u")
    ap.add_argument("--user", default="root")
    ap.add_argument("--key", default=str(Path.home() / ".ssh" / "id_ed25519"))
    ap.add_argument("--timeout", type=int, default=20)
    args = ap.parse_args()

    inst = raw(["vastai", "show", "instance", str(args.instance_id)])
    candidates = []
    if inst.get("ssh_host") and inst.get("ssh_port"):
        candidates.append((inst["ssh_host"], inst["ssh_port"], "proxy"))
    if inst.get("public_ipaddr") and inst.get("machine_dir_ssh_port"):
        candidates.append((inst["public_ipaddr"], inst["machine_dir_ssh_port"], "direct"))
    if inst.get("public_ipaddr"):
        candidates.append((inst["public_ipaddr"], 22, "host22"))

    chosen = None
    for host, port, kind in candidates:
        ok = port_open(host, port)
        print(f"{kind} {host}:{port} {'open' if ok else 'closed'}")
        if ok and chosen is None:
            chosen = (host, port, kind)

    if not chosen:
        print("No reachable SSH endpoint. Attach the key or relaunch.", file=sys.stderr)
        return 2

    host, port, kind = chosen
    if kind != "proxy":
        print("Warning: using a non-proxy endpoint; it may be host SSH, not the container.", file=sys.stderr)

    cmd = [
        "ssh",
        "-o", "StrictHostKeyChecking=no",
        "-o", "UserKnownHostsFile=/dev/null",
        "-o", f"ConnectTimeout={args.timeout}",
        "-o", "IdentitiesOnly=yes",
        "-i", args.key,
        "-p", str(port),
        f"{args.user}@{host}",
        args.command,
    ]
    p = subprocess.run(cmd, text=True)
    if p.returncode == 255:
        print("SSH failed. Try: vastai attach ssh <id> ~/.ssh/id_ed25519.pub; wait 30s; retry.", file=sys.stderr)
    return p.returncode


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""Resolve and test the SSH endpoint of a Vast.ai instance.

Examples:
    python tools/vast_ssh.py 123456 --command 'nvidia-smi; df -h /workspace'
    python tools/vast_ssh.py 123456 --put ./inputs /workspace/inputs
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

import vastlib


def candidates(inst):
    result = []
    if inst.get("ssh_host") and inst.get("ssh_port"):
        result.append((inst["ssh_host"], int(inst["ssh_port"]), "proxy"))
    if inst.get("public_ipaddr") and inst.get("machine_dir_ssh_port"):
        result.append((inst["public_ipaddr"], int(inst["machine_dir_ssh_port"]), "direct"))
    if inst.get("public_ipaddr"):
        result.append((inst["public_ipaddr"], 22, "host22"))
    return result


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance_id", type=int)
    ap.add_argument("--command", default="echo SSH_OK; hostname; date -u")
    ap.add_argument("--put", nargs=2, metavar=("LOCAL", "REMOTE"), help="upload a local file or directory")
    ap.add_argument("--user", default="root")
    ap.add_argument("--key", default=str(Path.home() / ".ssh" / "id_ed25519"))
    ap.add_argument("--timeout", type=int, default=20)
    args = ap.parse_args()

    inst = vastlib.show_instance(args.instance_id)
    if not inst:
        print(f"instance {args.instance_id} not found", file=sys.stderr)
        return 2

    chosen = None
    for host, port, kind in candidates(inst):
        ok = vastlib.port_open(host, port)
        print(f"{kind} {host}:{port} {'open' if ok else 'closed'}")
        if ok and chosen is None:
            chosen = (host, port, kind)

    if not chosen:
        print("No reachable SSH endpoint. Attach the key or relaunch.", file=sys.stderr)
        return 2

    host, port, kind = chosen
    if kind != "proxy":
        print("Warning: using a non-proxy endpoint; it may be host SSH, not the container.", file=sys.stderr)

    if args.put:
        local, remote = args.put
        cmd = [
            "scp",
            "-P", str(port),
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", f"ConnectTimeout={args.timeout}",
            "-o", "IdentitiesOnly=yes",
            "-i", args.key,
        ]
        if Path(local).is_dir():
            cmd.append("-r")
        cmd.extend([local, f"{args.user}@{host}:{remote}"])
        return subprocess.call(cmd)

    cmd = vastlib.ssh_argv(host, port, args.command, user=args.user, key=args.key, timeout=args.timeout)
    proc = subprocess.run(cmd, text=True)
    if proc.returncode == 255:
        print(
            "SSH failed. Try: vastai attach ssh <id> ~/.ssh/id_ed25519.pub; wait 30s; retry.",
            file=sys.stderr,
        )
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())

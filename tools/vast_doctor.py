#!/usr/bin/env python3
import json
import os
import shutil
import socket
import subprocess
import sys
from pathlib import Path

KEY = Path.home() / ".ssh" / "id_ed25519"
PUB = Path.home() / ".ssh" / "id_ed25519.pub"


def run(args):
    return subprocess.run(args, capture_output=True, text=True)


def raw(args):
    p = run(args + ["--raw"])
    if p.returncode != 0:
        return None, (p.stderr or p.stdout).strip()
    try:
        return json.loads(p.stdout), None
    except Exception as exc:
        return None, f"JSON parse failed: {exc}"


def key_body(text):
    parts = text.strip().split()
    return " ".join(parts[:2]) if len(parts) >= 2 else text.strip()


def main():
    failures = []
    warnings = []

    print("== Vast.ai doctor ==")

    p = run(["vastai", "--version"])
    if p.returncode == 0:
        print("CLI:", (p.stdout or p.stderr).strip())
    else:
        failures.append("vastai CLI not runnable")
        print("CLI: FAIL")

    for tool in ["ssh", "scp", "ssh-keygen"]:
        if shutil.which(tool):
            print(f"{tool}: OK")
        else:
            failures.append(f"{tool} missing")
            print(f"{tool}: FAIL")

    try:
        socket.gethostbyname("console.vast.ai")
        print("DNS console.vast.ai: OK")
    except Exception as exc:
        failures.append(f"DNS failed: {exc}")
        print("DNS console.vast.ai: FAIL")

    user, err = raw(["vastai", "show", "user"])
    if user:
        credit = user.get("credit")
        print("Credit:", credit)
        if credit is not None and float(credit) <= 0:
            failures.append("no credit")
    else:
        failures.append(f"show user failed: {err}")
        print("Credit: FAIL")

    instances, err = raw(["vastai", "show", "instances"])
    if instances is not None:
        print("Running instances:", len(instances))
        for inst in instances:
            print("  ", inst.get("id"), inst.get("actual_status"), inst.get("label"))
    else:
        warnings.append(f"show instances failed: {err}")

    keys, err = raw(["vastai", "show", "ssh-keys"])
    if keys is None:
        failures.append(f"show ssh-keys failed: {err}")
        print("SSH keys: FAIL")
    else:
        print("Registered SSH keys:", len(keys))
        if not KEY.exists() or not PUB.exists():
            failures.append("local SSH key missing")
            print("Local key: FAIL")
        else:
            local = key_body(PUB.read_text())
            match = False
            for item in keys:
                value = item.get("public_key") or ""
                if value.startswith("/") and Path(value).exists():
                    value = Path(value).read_text()
                if key_body(value) == local:
                    match = True
                    break
            if match:
                print("Local key registered: OK")
            else:
                failures.append("local key not registered")
                print("Local key registered: FAIL")

    if warnings:
        print("\nWarnings:")
        for item in warnings:
            print(" -", item)
    if failures:
        print("\nFailures:")
        for item in failures:
            print(" -", item)
        return 1
    print("\nPreflight: OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())

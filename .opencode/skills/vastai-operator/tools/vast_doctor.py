#!/usr/bin/env python3
"""Preflight check for the Vast.ai operator skill.

Checks the CLI, credit, running instances, SSH key registration, DNS,
local SSH tools, and the Google Drive cloud connection.

Exit code 0 when there are no failures, 1 otherwise.
"""

from __future__ import annotations

import shutil
import socket
import sys
from pathlib import Path

import vastlib

KEY = Path.home() / ".ssh" / "id_ed25519"
PUB = Path.home() / ".ssh" / "id_ed25519.pub"


def key_body(text: str) -> str:
    parts = text.strip().split()
    return " ".join(parts[:2]) if len(parts) >= 2 else text.strip()


def main() -> int:
    failures: list[str] = []
    warnings: list[str] = []

    print("== Vast.ai doctor ==")

    try:
        cli = vastlib.vastai_bin()
        print("CLI:", cli)
    except SystemExit as exc:
        print("CLI: FAIL -", exc)
        return 1

    try:
        version = vastlib.run(["--version"]).stdout.strip()
        print("Version:", version or "unknown")
    except Exception as exc:
        warnings.append(f"version check failed: {exc}")

    for tool in ("ssh", "scp", "ssh-keygen"):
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

    try:
        user = vastlib.show_user()
        credit = user.get("credit") if user else None
        print("Credit:", credit)
        if credit is not None and float(credit) <= 0:
            failures.append("no credit")
    except Exception as exc:
        failures.append(f"show user failed: {exc}")
        print("Credit: FAIL")

    try:
        instances = vastlib.show_instances()
        if instances is None:
            warnings.append("show instances returned no data")
        else:
            print("Running instances:", len(instances))
            for inst in instances:
                print("  ", inst.get("id"), inst.get("actual_status"), inst.get("label"))
    except Exception as exc:
        warnings.append(f"show instances failed: {exc}")

    try:
        keys = vastlib.raw(["show", "ssh-keys"])
        if keys is None:
            failures.append("show ssh-keys returned no data")
            print("SSH keys: FAIL")
        else:
            print("Registered SSH keys:", len(keys))
            if not KEY.exists() or not PUB.exists():
                failures.append("local SSH key missing")
                print("Local key: FAIL")
            else:
                local = key_body(PUB.read_text(encoding="utf-8", errors="ignore"))
                match = False
                for item in keys:
                    value = item.get("public_key") or ""
                    if value.startswith("/") and Path(value).exists():
                        value = Path(value).read_text(encoding="utf-8", errors="ignore")
                    if key_body(value) == local:
                        match = True
                        break
                if match:
                    print("Local key registered: OK")
                else:
                    failures.append("local key not registered")
                    print("Local key registered: FAIL")
    except Exception as exc:
        failures.append(f"show ssh-keys failed: {exc}")
        print("SSH keys: FAIL")

    try:
        drives = vastlib.drive_connections()
        if drives:
            for conn in drives:
                print("Drive connection:", conn.get("id"), conn.get("name"))
        else:
            warnings.append("no Google Drive connection found; add one in the Vast.ai console")
            print("Drive connection: none")
    except Exception as exc:
        warnings.append(f"show connections failed: {exc}")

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

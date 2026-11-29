#!/usr/bin/env python3
"""Install the vastai-operator skill into the opencode global skills directory.

Usage:
    python install.py
    python install.py --force
    python install.py --dest ~/.config/opencode/skills
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument(
        "--dest",
        default=str(Path.home() / ".config" / "opencode" / "skills"),
        help="global skills directory (default: ~/.config/opencode/skills)",
    )
    ap.add_argument("--force", action="store_true", help="replace an existing install")
    args = ap.parse_args()

    src = Path(__file__).resolve().parent / ".opencode" / "skills" / "vastai-operator"
    if not src.is_dir():
        print(f"source not found: {src}", file=sys.stderr)
        return 1

    dest_root = Path(args.dest).expanduser()
    dest = dest_root / "vastai-operator"

    if dest.exists():
        if not args.force:
            print(f"{dest} already exists; re-run with --force to replace it", file=sys.stderr)
            return 1
        shutil.rmtree(dest)

    dest_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(src, dest, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))

    print(f"installed {dest}")
    print("restart opencode if the skill does not appear in the skill list")
    return 0


if __name__ == "__main__":
    sys.exit(main())

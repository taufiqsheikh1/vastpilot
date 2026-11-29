#!/usr/bin/env python3
"""Run the vastai CLI without requiring it on PATH.

Examples:
    python tools/vast_cli.py --version
    python tools/vast_cli.py show user --raw
    python tools/vast_cli.py search offers -i --raw "rentable=true verified=true"
"""

import subprocess
import sys

from vastlib import vastai_bin


def main() -> int:
    return subprocess.call([vastai_bin(), *sys.argv[1:]])


if __name__ == "__main__":
    sys.exit(main())

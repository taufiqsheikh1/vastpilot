#!/usr/bin/env python3
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone


def raw(args):
    p = subprocess.run(args + ["--raw"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip())
    return json.loads(p.stdout)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("instance_id", type=int)
    ap.add_argument("--interval", type=int, default=10)
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--estimate-min", type=float, default=0)
    args = ap.parse_args()

    started = time.time()
    user = raw(["vastai", "show", "user"])
    print("credit_start", user.get("credit"), flush=True)

    while True:
        try:
            inst = raw(["vastai", "show", "instance", str(args.instance_id)])
        except Exception as exc:
            print("poll_error", exc, flush=True)
            time.sleep(args.interval)
            if time.time() - started > args.timeout:
                return 3
            continue

        status = inst.get("actual_status")
        msg = (inst.get("status_msg") or "").replace("\n", " ")[-180:]
        start_date = inst.get("start_date") or started
        elapsed = max(0, time.time() - float(start_date))
        dph = float(inst.get("dph_total") or 0)
        projected = elapsed / 3600.0 * dph
        estimate = f"{elapsed/60:.1f}/{args.estimate_min:.0f}m" if args.estimate_min else f"{elapsed/60:.1f}m"
        print(
            datetime.now(timezone.utc).strftime("%H:%M:%S"),
            status,
            estimate,
            f"${projected:.4f}",
            f"{inst.get('ssh_host')}:{inst.get('ssh_port')}",
            msg,
            flush=True,
        )

        if status == "running":
            print("state running", flush=True)
            return 0
        if status in {"exited", "offline", "unknown", "stopped"}:
            print("state terminal", status, flush=True)
            return 2
        if time.time() - started > args.timeout:
            print("state timeout", flush=True)
            return 3
        time.sleep(args.interval)


if __name__ == "__main__":
    sys.exit(main())

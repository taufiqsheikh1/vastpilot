#!/usr/bin/env python3
"""Watch a Vast.ai instance, with an optional time/spend/stall guard.

Provisioning mode (default):
    Wait until the instance is running, terminal, or the timeout expires.

Monitor mode (--monitor):
    Keep polling a running instance. Enforce --max-minutes, --max-spend, and
    --stall-minutes, and optionally stop or destroy the instance on breach.

One-shot mode (--once):
    Print a single status line and exit. Use this from an agent poll loop.

Exit codes:
    0  running / target reached
    2  terminal state (exited, offline, unknown, stopped)
    3  provisioning timeout
    4  stall breach
    5  time or spend breach
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from datetime import datetime, timezone

import vastlib

TERMINAL = {"exited", "offline", "unknown", "stopped"}


def snapshot(instance_id: int, estimate_min: float, key: str | None):
    inst = vastlib.show_instance(instance_id)
    if not inst:
        raise RuntimeError(f"instance {instance_id} not found")

    now = time.time()
    start_date = inst.get("start_date") or now
    elapsed = max(0.0, now - float(start_date))
    dph = float(inst.get("dph_total") or 0)
    projected = elapsed / 3600.0 * dph

    try:
        credit = vastlib.show_user().get("credit")
    except Exception:
        credit = None

    endpoint = vastlib.ssh_endpoint(inst)
    endpoint_text = f"{endpoint[0]}:{endpoint[1]}" if endpoint else "-"
    estimate = f"{elapsed / 60:.1f}/{estimate_min:.0f}m" if estimate_min else f"{elapsed / 60:.1f}m"

    return {
        "time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
        "status": inst.get("actual_status"),
        "elapsed_min": round(elapsed / 60.0, 2),
        "estimate_min": estimate_min or None,
        "projected_spend": round(projected, 6),
        "dph": dph,
        "credit": credit,
        "endpoint": endpoint_text,
        "message": (inst.get("status_msg") or "").replace("\n", " ")[-180:],
        "label": inst.get("label"),
        "_instance": inst,
        "_estimate": estimate,
    }


def emit(snap, as_json: bool):
    if as_json:
        clean = {k: v for k, v in snap.items() if not k.startswith("_")}
        print(json.dumps(clean), flush=True)
        return
    print(
        snap["time"],
        snap["status"],
        snap["_estimate"],
        vastlib.money(snap["projected_spend"]),
        f"credit {snap['credit']}",
        snap["endpoint"],
        snap["message"],
        flush=True,
    )


def breach(instance_id: int, action: str):
    if action == "none":
        return
    if action == "stop":
        print(f"guard: stopping instance {instance_id}", flush=True)
        vastlib.run(["stop", "instance", str(instance_id)])
    elif action == "destroy":
        print(f"guard: destroying instance {instance_id}", flush=True)
        vastlib.run(["destroy", "instance", str(instance_id), "-y"])


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("instance_id", type=int)
    ap.add_argument("--interval", type=int, default=10, help="seconds between polls (default 10)")
    ap.add_argument("--timeout", type=int, default=900, help="provisioning timeout in seconds (default 900)")
    ap.add_argument("--estimate-min", type=float, default=0, help="expected runtime in minutes, for drift display")
    ap.add_argument("--monitor", action="store_true", help="keep polling a running instance")
    ap.add_argument("--once", action="store_true", help="print one status line and exit")
    ap.add_argument("--max-minutes", type=float, default=0, help="destroy/stop after this runtime (monitor)")
    ap.add_argument("--max-spend", type=float, default=0, help="destroy/stop after this projected spend (monitor)")
    ap.add_argument("--stall-minutes", type=float, default=0, help="breach when the progress file is unchanged this long")
    ap.add_argument("--log-path", default="", help="remote file or directory to use as the progress signal")
    ap.add_argument("--on-breach", choices=("none", "stop", "destroy"), default="none")
    ap.add_argument("--key", default=None, help="SSH private key path")
    ap.add_argument("--json", action="store_true", help="emit one JSON object per poll")
    args = ap.parse_args()

    started = time.time()

    if args.once:
        try:
            snap = snapshot(args.instance_id, args.estimate_min, args.key)
        except Exception as exc:
            print("error", exc, file=sys.stderr)
            return 1
        emit(snap, args.json)
        return 2 if snap["status"] in TERMINAL else 0

    if not args.monitor:
        while True:
            try:
                snap = snapshot(args.instance_id, args.estimate_min, args.key)
            except Exception as exc:
                print("poll_error", exc, flush=True)
                if time.time() - started > args.timeout:
                    return 3
                time.sleep(args.interval)
                continue

            emit(snap, args.json)
            if snap["status"] == "running":
                return 0
            if snap["status"] in TERMINAL:
                return 2
            if time.time() - started > args.timeout:
                return 3
            time.sleep(args.interval)

    last_token = None
    last_progress = time.time()

    while True:
        try:
            snap = snapshot(args.instance_id, args.estimate_min, args.key)
        except Exception as exc:
            print("poll_error", exc, flush=True)
            time.sleep(args.interval)
            continue

        emit(snap, args.json)
        status = snap["status"]

        if status in TERMINAL:
            return 2

        if args.log_path and args.stall_minutes > 0:
            token = vastlib.remote_progress_token(snap["_instance"], args.log_path, key=args.key)
            if token is not None:
                if token != last_token:
                    last_token = token
                    last_progress = time.time()
                elif time.time() - last_progress >= args.stall_minutes * 60:
                    print(f"state stall: no progress in {args.stall_minutes:g}m", flush=True)
                    breach(args.instance_id, args.on_breach)
                    return 4

        if args.max_minutes > 0 and snap["elapsed_min"] >= args.max_minutes:
            print(f"state time_breach: {snap['elapsed_min']:g}m >= {args.max_minutes:g}m", flush=True)
            breach(args.instance_id, args.on_breach)
            return 5

        if args.max_spend > 0 and snap["projected_spend"] >= args.max_spend:
            print(
                f"state spend_breach: {vastlib.money(snap['projected_spend'])} >= {vastlib.money(args.max_spend)}",
                flush=True,
            )
            breach(args.instance_id, args.on_breach)
            return 5

        time.sleep(args.interval)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)

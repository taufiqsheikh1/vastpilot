#!/usr/bin/env python3
"""Summarize actual Vast.ai charges from invoices.

Uses `show invoices-v1 --charges` when available and falls back to the older
`show invoices` command. Reports totals by category and by instance, plus the
current credit.

Examples:
    python tools/vast_cost.py
    python tools/vast_cost.py --days 7
    python tools/vast_cost.py --instance 123456
    python tools/vast_cost.py --json
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date, timedelta

import vastlib

CATEGORY = {
    "gpu": "gpu",
    "disk": "storage",
    "bwd": "download",
    "bwu": "upload",
    "cpu": "cpu",
}


def fetch_charges(start: str | None, end: str | None) -> list[dict]:
    base = ["show", "invoices-v1", "--charges", "--raw", "--limit", "100"]
    if start:
        base += ["--start-date", start]
    if end:
        base += ["--end-date", end]

    results: list[dict] = []
    token = None
    try:
        while True:
            args = list(base)
            if token:
                args += ["--next-token", token]
            data = vastlib.raw(args)
            if isinstance(data, dict):
                results.extend(data.get("results") or [])
                token = data.get("next_token")
                if not token:
                    break
            else:
                results.extend(data or [])
                break
        return results
    except Exception:
        pass

    args = ["show", "invoices", "--raw"]
    data = vastlib.raw(args)
    return data or []


def instance_id(charge: dict) -> str:
    source = str(charge.get("source") or "")
    match = re.search(r"(\d{3,})", source)
    if match:
        return match.group(1)
    match = re.search(r"[Ii]nstance\s+(\d+)", str(charge.get("description") or ""))
    return match.group(1) if match else "account"


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--days", type=int, default=30, help="look back this many days (default 30)")
    ap.add_argument("--start-date", default=None, help="YYYY-MM-DD (overrides --days)")
    ap.add_argument("--end-date", default=None, help="YYYY-MM-DD (default today)")
    ap.add_argument("--instance", default=None, help="only this instance id")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    args = ap.parse_args()

    end = args.end_date or date.today().isoformat()
    start = args.start_date or (date.today() - timedelta(days=args.days)).isoformat()

    charges = fetch_charges(start, end)

    total = 0.0
    by_instance = defaultdict(float)
    by_category = defaultdict(float)

    for charge in charges:
        iid = instance_id(charge)
        if args.instance and iid != str(args.instance):
            continue
        amount = float(charge.get("amount") or 0)
        total += amount
        by_instance[iid] += amount

        items = charge.get("items") or []
        if items:
            for item in items:
                kind = str(item.get("type") or "").lower()
                by_category[CATEGORY.get(kind, kind or "other")] += float(item.get("amount") or 0)
        else:
            by_category["other"] += amount

    try:
        credit = vastlib.show_user().get("credit")
    except Exception:
        credit = None

    if args.json:
        print(
            json.dumps(
                {
                    "credit": credit,
                    "start": start,
                    "end": end,
                    "total_charges": round(total, 6),
                    "by_category": {k: round(v, 6) for k, v in sorted(by_category.items())},
                    "by_instance": {k: round(v, 6) for k, v in sorted(by_instance.items())},
                }
            )
        )
        return 0

    print("credit", credit)
    print("window", start, "to", end)
    print("total_charges", round(total, 6))
    print("by_category")
    for key, value in sorted(by_category.items()):
        print(f"  {key}: {value:.6f}")
    print("by_instance")
    for key, value in sorted(by_instance.items(), key=lambda kv: kv[1], reverse=True):
        print(f"  {key}: {value:.6f}")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print("error", exc, file=sys.stderr)
        sys.exit(1)

#!/usr/bin/env python3
import json
import subprocess
import sys
from collections import defaultdict


def raw(args):
    p = subprocess.run(args + ["--raw"], capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError((p.stderr or p.stdout).strip())
    return json.loads(p.stdout)


def category(desc):
    d = (desc or "").lower()
    for name in ["gpu", "storage", "download", "upload"]:
        if name in d:
            return name
    return "other"


def main():
    user = raw(["vastai", "show", "user"])
    invoices = raw(["vastai", "show", "invoices"])

    total = 0.0
    by_instance = defaultdict(float)
    by_category = defaultdict(float)
    for item in invoices:
        amount = float(item.get("amount") or 0)
        total += amount
        by_instance[str(item.get("instance_id") or "account")] += amount
        by_category[category(item.get("description"))] += amount

    print("credit", user.get("credit"))
    print("total_charges", round(total, 6))
    print("by_category")
    for key, value in sorted(by_category.items()):
        print(f"  {key}: {value:.6f}")
    print("by_instance")
    for key, value in sorted(by_instance.items(), key=lambda kv: kv[1], reverse=True):
        print(f"  {key}: {value:.6f}")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print("error", exc, file=sys.stderr)
        sys.exit(1)

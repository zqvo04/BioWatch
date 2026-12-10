"""Usage:
  python -m pipeline collect     # stage 1 -> data/pending/events.json; exit 1 if any source failed
  python -m pipeline publish [--dry-run] [--wait-llm] [--run DIR]   # stage 3 (default: data/pending)
"""
import argparse
import os
import sys
from pathlib import Path

from .collect import ROOT, collect
from .publish import publish


def load_env(path=ROOT / ".env"):
    if path.exists():
        for line in path.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["collect", "publish"])
    ap.add_argument("--run")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--wait-llm", action="store_true")
    a = ap.parse_args()
    load_env()
    if a.cmd == "collect":
        status = collect()
        for k, v in status.items():
            print(f"{k}: {v}")
        return 0 if all(v.startswith("ok") for v in status.values()) else 1
    return publish(Path(a.run) if a.run else None, a.dry_run, a.wait_llm)


sys.exit(main())

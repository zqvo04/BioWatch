"""Usage:
  python -m pipeline collect              # stage 1 -> prints run dir
  python -m pipeline publish [--dry-run] [--run DIR]   # stage 3 (default: latest run)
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
    a = ap.parse_args()
    load_env()
    if a.cmd == "collect":
        print(collect())
        return 0
    run_dir = Path(a.run) if a.run else max((ROOT / "data" / "runs").iterdir())
    return publish(run_dir, a.dry_run)


sys.exit(main())

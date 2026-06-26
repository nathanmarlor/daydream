#!/usr/bin/env python3
"""
daydream.py - Run the deterministic prep pipeline (Steps 0-2) in one command.

This chains the three cheap, judgment-free stages so the user (or Claude) doesn't have to
invoke them one at a time: scan -> redact -> extract. It deliberately stops there. Steps 3+
(reflection, reporting, applying) are the model's job and stay in the skill, not in a script --
that division is the whole point of daydream.

Usage:
    python daydream.py prep --days 14                 # scan + redact + extract
    python daydream.py prep --days 14 --project myrepo
    python daydream.py prep --summary                 # just the scope summary, stop early

Anything after the stage flags is forwarded to scan_sessions.py.
"""

import argparse
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def run(script, *script_args):
    cmd = [sys.executable, str(HERE / script), *script_args]
    print(f"\n$ {' '.join(cmd[1:])}", file=sys.stderr)
    return subprocess.run(cmd).returncode


def main():
    ap = argparse.ArgumentParser(description="Daydream deterministic prep pipeline.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    prep = sub.add_parser("prep", help="scan -> redact -> extract")
    prep.add_argument("--days", type=int, default=14)
    prep.add_argument("--project", default="")
    prep.add_argument("--out", default="~/.daydream")
    prep.add_argument("--summary", action="store_true",
                      help="Only run the scan summary, then stop (confirm scope first).")
    args = ap.parse_args()

    scan_args = ["--days", str(args.days), "--out", args.out]
    if args.project:
        scan_args += ["--project", args.project]

    if args.summary:
        return run("scan_sessions.py", "--summary", *scan_args)

    if run("scan_sessions.py", *scan_args):
        return 1
    if run("redact.py", "--out", args.out):
        return 1
    if run("extract_signals.py", "--out", args.out):
        return 1

    print("\nPrep complete. Signals are ready -- reflection (Steps 3+) is the model's job.",
          file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

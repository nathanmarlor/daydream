#!/usr/bin/env python3
"""
update_learnings.py - Append a run record to ~/.daydream/learnings.json, atomically.

Step 6 of the loop records what was proposed/accepted/declined so the next run is smarter.
The learnings-loop reference asks for an atomic write (temp file + rename) so an interrupted
run can't corrupt history -- that's mechanical, so a script does it rather than the model
hand-editing JSON.

Pass the run record as JSON on stdin or via --record-file. It is validated, stamped with the
friction counts from signals.json (unless already present), and appended.

Usage:
    python update_learnings.py --date 2026-06-26 --window-days 14 < run.json
    python update_learnings.py --record-file run.json --date 2026-06-26

`run.json` shape (proposals list; counts auto-filled from signals.json if omitted):
    {
      "proposals": [
        {"id": "rule-abs-imports", "type": "RULE",
         "title": "Use absolute imports", "status": "accepted", "evidence_count": 6}
      ]
    }
"""

import argparse
import json
import os
import sys
from pathlib import Path

VALID_STATUS = {"proposed", "accepted", "declined", "superseded"}


def load(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def friction_from_signals(out):
    counts = load(out / "signals.json", {"counts": {}}).get("counts", {})
    return {
        "corrections": counts.get("corrections", 0),
        "redo_loops": counts.get("redo_loops", 0),
        "abandoned": counts.get("abandoned_sessions", 0),
        "repeated_instruction_patterns": counts.get("repeated_instruction_patterns", 0),
        "recurring_tool_sequences": counts.get("recurring_tool_sequences", 0),
    }


def main():
    ap = argparse.ArgumentParser(description="Append a daydream run to the learnings record.")
    ap.add_argument("--out", default="~/.daydream")
    ap.add_argument("--date", required=True, help="Run date, e.g. 2026-06-26.")
    ap.add_argument("--window-days", type=int, default=14)
    ap.add_argument("--record-file", help="Read the run record JSON from this file (else stdin).")
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    raw = Path(args.record_file).read_text() if args.record_file else sys.stdin.read()
    try:
        record = json.loads(raw) if raw.strip() else {}
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"invalid run record JSON: {e}"}))
        return 1

    proposals = record.get("proposals", [])
    for p in proposals:
        if not p.get("id"):
            print(json.dumps({"error": "every proposal needs a stable 'id'"}))
            return 1
        if p.get("status") not in VALID_STATUS:
            print(json.dumps({"error": f"proposal {p.get('id')!r} has bad status "
                                       f"{p.get('status')!r}; want one of {sorted(VALID_STATUS)}"}))
            return 1

    run = {
        "date": args.date,
        "window_days": record.get("window_days", args.window_days),
        "friction_counts": record.get("friction_counts") or friction_from_signals(out),
        "proposals": proposals,
    }

    learnings = load(out / "learnings.json", {"runs": []})
    learnings.setdefault("runs", []).append(run)

    out.mkdir(parents=True, exist_ok=True)
    final = out / "learnings.json"
    tmp = out / "learnings.json.tmp"
    tmp.write_text(json.dumps(learnings, indent=2))
    os.replace(tmp, final)  # atomic on POSIX

    print(json.dumps({
        "ok": True,
        "appended_run": args.date,
        "total_runs": len(learnings["runs"]),
        "proposals_recorded": len(proposals),
        "path": str(final),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

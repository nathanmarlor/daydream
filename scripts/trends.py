#!/usr/bin/env python3
"""
trends.py - Deterministic trend line for the reflection report (Step 4).

Comparing this run's friction counts against prior runs is pure arithmetic, so the model
should not be eyeballing it. This reads ~/.daydream/learnings.json plus the freshly written
signals.json and emits the one-line trend the report opens with, plus per-category deltas and
the carry-over set (declined/superseded ids) the model must avoid re-proposing.

Usage:
    python trends.py                       # human-readable summary
    python trends.py --json                # machine-readable for the model to lift verbatim
    python trends.py --out ~/.daydream
"""

import argparse
import json
from pathlib import Path

CATEGORIES = ["corrections", "redo_loops", "abandoned",
              "repeated_instruction_patterns", "recurring_tool_sequences"]


def load_json(path, default):
    try:
        return json.loads(Path(path).read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return default


def current_counts(signals):
    counts = signals.get("counts", {})
    # learnings stores 'abandoned'; signals stores 'abandoned_sessions' -- normalize.
    return {
        "corrections": counts.get("corrections", 0),
        "redo_loops": counts.get("redo_loops", 0),
        "abandoned": counts.get("abandoned_sessions", 0),
        "repeated_instruction_patterns": counts.get("repeated_instruction_patterns", 0),
        "recurring_tool_sequences": counts.get("recurring_tool_sequences", 0),
    }


def main():
    ap = argparse.ArgumentParser(description="Compute the daydream trend line.")
    ap.add_argument("--out", default="~/.daydream")
    ap.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    learnings = load_json(out / "learnings.json", {"runs": []})
    signals = load_json(out / "signals.json", {"counts": {}})

    runs = learnings.get("runs", [])
    now = current_counts(signals)
    prev = runs[-1]["friction_counts"] if runs else None

    deltas = {}
    for cat in CATEGORIES:
        cur = now.get(cat, 0)
        was = (prev or {}).get(cat)
        deltas[cat] = {"now": cur, "prev": was,
                       "delta": (cur - was) if isinstance(was, int) else None}

    # Ids the model must not re-propose unless evidence is materially stronger.
    carry_over = []
    for run in runs:
        for p in run.get("proposals", []):
            if p.get("status") in ("declined", "superseded"):
                carry_over.append({"id": p.get("id"), "title": p.get("title"),
                                   "status": p.get("status"),
                                   "reason": p.get("decline_reason", "")})
    # De-dup by id, keep the most recent decision.
    seen, deduped = set(), []
    for c in reversed(carry_over):
        if c["id"] and c["id"] not in seen:
            seen.add(c["id"])
            deduped.append(c)
    deduped.reverse()

    if prev:
        moved = [f"{c} {d['prev']} → {d['now']}"
                 for c, d in deltas.items()
                 if d["delta"] is not None and d["delta"] != 0]
        trend_line = "Trend since last run: " + ("; ".join(moved) if moved else "no change")
    else:
        trend_line = "First run -- no trend yet."

    result = {
        "trend_line": trend_line,
        "is_first_run": not runs,
        "prior_runs": len(runs),
        "deltas": deltas,
        "do_not_repropose": deduped,
    }

    if args.json:
        print(json.dumps(result, indent=2))
        return 0

    print(trend_line)
    if deduped:
        print("\nDo NOT re-propose (declined/superseded earlier):")
        for c in deduped:
            extra = f" -- {c['reason']}" if c["reason"] else ""
            print(f"  - [{c['status']}] {c['id']}: {c['title']}{extra}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

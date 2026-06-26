#!/usr/bin/env python3
"""
scan_sessions.py - Discover and normalize Claude Code session transcripts.

This is the cheap, deterministic first pass. It scans ~/.claude/projects/*.jsonl,
applies filters (date range, project, size), writes a normalized cache, and prints a
corpus summary so the user can confirm scope BEFORE any expensive model reflection.

The scan is incremental: a session whose file is unchanged since the last run is reused
from the index instead of being re-parsed. Per-session tool/error tallies are cached in
the index too, so the corpus summary stays accurate even when most sessions are reused.

Usage:
    python scan_sessions.py --summary                 # corpus stats only (dry run)
    python scan_sessions.py --days 14                  # normalize last 14 days
    python scan_sessions.py --project myrepo --days 30
    python scan_sessions.py --projects-dir /custom/path

Outputs (under --out, default ~/.daydream):
    cache/normalized/<session>.json   one normalized session each
    cache/index.json                  index + per-session meta (incremental)
    corpus_summary.json               rollup stats for the selected window
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _transcript import parse_session, to_epoch  # noqa: E402


def discover(projects_dir):
    root = Path(projects_dir).expanduser()
    if not root.exists():
        return []
    return sorted(root.rglob("*.jsonl"))


def load_index(index_path):
    if index_path.exists():
        try:
            return json.loads(index_path.read_text())
        except json.JSONDecodeError:
            pass
    return {"sessions": {}}


def tally(messages):
    """Per-session tool-call counts and error count (cached so summaries stay cheap)."""
    counts, errors = {}, 0
    for m in messages:
        for tu in m["tool_uses"]:
            counts[tu["name"]] = counts.get(tu["name"], 0) + 1
        errors += sum(1 for r in m["tool_results"] if r["is_error"])
    return counts, errors


def main():
    ap = argparse.ArgumentParser(description="Scan Claude Code session transcripts.")
    ap.add_argument("--projects-dir", default="~/.claude/projects",
                    help="Where Claude Code stores sessions.")
    ap.add_argument("--out", default="~/.daydream", help="Daydream working directory.")
    ap.add_argument("--days", type=int, default=30,
                    help="Only include sessions whose last activity is within N days.")
    ap.add_argument("--project", default="",
                    help="Substring filter on the session cwd / project path.")
    ap.add_argument("--min-messages", type=int, default=4,
                    help="Skip trivially short sessions below this message count.")
    ap.add_argument("--summary", action="store_true",
                    help="Print corpus stats and exit without writing the cache.")
    args = ap.parse_args()

    out = Path(args.out).expanduser()
    cache_dir = out / "cache" / "normalized"
    index_path = out / "cache" / "index.json"
    cutoff = time.time() - args.days * 86400

    files = discover(args.projects_dir)
    if not files:
        print(json.dumps({"error": "no sessions found",
                          "looked_in": str(Path(args.projects_dir).expanduser())}))
        return 1

    index = load_index(index_path)
    selected, skipped_old, skipped_small, skipped_project = [], 0, 0, 0
    tool_totals, error_total = {}, 0

    for path in files:
        stat = path.stat()
        key = str(path)
        cached = index["sessions"].get(key)
        # Incremental: reuse cache when file is unchanged AND tallies were stored.
        reusable = (
            cached
            and cached.get("mtime") == stat.st_mtime
            and cached.get("size") == stat.st_size
            and "tool_counts" in cached.get("meta", {})
        )
        if reusable:
            meta = cached["meta"]
            messages = None  # already normalized on a previous run
        else:
            messages, meta = parse_session(path)
            meta["mtime"], meta["size"] = stat.st_mtime, stat.st_size
            tc, ne = tally(messages)
            meta["tool_counts"], meta["n_errors"] = tc, ne

        last_epoch = to_epoch(meta.get("last_ts")) or stat.st_mtime
        if last_epoch < cutoff:
            skipped_old += 1
            continue
        if meta.get("n_messages", 0) < args.min_messages:
            skipped_small += 1
            continue
        if args.project and args.project.lower() not in (meta.get("cwd", "").lower() + key.lower()):
            skipped_project += 1
            continue

        # Roll up from the (cached or fresh) per-session tallies — always accurate, never
        # forces a re-parse just to count.
        for name, n in meta.get("tool_counts", {}).items():
            tool_totals[name] = tool_totals.get(name, 0) + n
        error_total += meta.get("n_errors", 0)

        selected.append((key, meta, messages, stat))

    summary = {
        "projects_dir": str(Path(args.projects_dir).expanduser()),
        "window_days": args.days,
        "project_filter": args.project or None,
        "sessions_found": len(files),
        "sessions_selected": len(selected),
        "skipped_old": skipped_old,
        "skipped_small": skipped_small,
        "skipped_project_filter": skipped_project,
        "total_tool_calls": sum(tool_totals.values()),
        "tool_breakdown": dict(sorted(tool_totals.items(), key=lambda kv: -kv[1])),
        "tool_errors": error_total,
    }

    if args.summary:
        print(json.dumps(summary, indent=2))
        return 0

    cache_dir.mkdir(parents=True, exist_ok=True)
    for key, meta, messages, stat in selected:
        # Only (re)write sessions parsed this run. Reused ones (messages is None) already
        # have a normalized file on disk from a prior run -- leaving it avoids needless work
        # and, crucially, preserves any redactions redact.py applied to it in place.
        if messages is not None:
            sid = Path(key).stem
            (cache_dir / f"{sid}.json").write_text(
                json.dumps({"meta": meta, "messages": messages}))
        index["sessions"][key] = {"mtime": stat.st_mtime, "size": stat.st_size, "meta": meta}

    index_path.parent.mkdir(parents=True, exist_ok=True)
    index_path.write_text(json.dumps(index, indent=2))
    (out / "corpus_summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))
    print(f"\nNormalized cache: {cache_dir}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())

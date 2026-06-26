#!/usr/bin/env python3
"""
extract_signals.py - Turn the normalized cache into a structured signals.json.

This is the deterministic heart of daydream: cheap heuristics that surface candidates for
the model to reason about. It does NOT decide what to do -- it points at evidence. The
model reads signals.json plus the reference docs and exercises judgment.

Signals produced:
  - corrections:      user messages that look like a redirect/undo after an assistant action
  - redo_loops:       same file/target edited repeatedly inside one session
  - tool_failures:    tool_results flagged as errors, grouped by tool
  - repeated_instructions: near-duplicate user instructions across sessions (CLAUDE.md fuel)
  - tool_sequences:   ordered tool n-grams that recur across sessions (deterministic-tool fuel)
  - abandoned:        sessions that end shortly after an error or correction with no resolution

Each signal carries session + timestamp so findings can be grounded in dated evidence.

Usage:
    python extract_signals.py                 # read ~/.daydream cache, write signals.json
    python extract_signals.py --out ~/.daydream --top 40
"""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

CORRECTION_RX = re.compile(
    r"^\s*(no[,. ]|not |don'?t |stop|undo|revert|that'?s not|that is not|"
    r"actually[,. ]|wrong|instead|i said|i meant|why did you|you (were|are) (wrong|supposed))",
    re.IGNORECASE,
)


def normalize_instruction(text):
    """Collapse an instruction to a fuzzy key for cross-session dedup."""
    t = text.lower()
    t = re.sub(r"[`'\"]+", "", t)
    t = re.sub(r"\b[0-9a-f]{7,}\b", "", t)        # hashes / ids
    t = re.sub(r"/\S+", " ", t)                     # paths
    t = re.sub(r"\s+", " ", t).strip()
    return t[:160]


def edit_target(tool_use):
    inp = tool_use.get("input", {}) or {}
    for k in ("path", "file_path", "filename", "file"):
        if isinstance(inp.get(k), str):
            return inp[k]
    return None


def load_sessions(cache_dir):
    for f in sorted(cache_dir.glob("*.json")):
        try:
            data = json.loads(f.read_text())
            yield f.stem, data.get("meta", {}), data.get("messages", [])
        except json.JSONDecodeError:
            continue


def main():
    ap = argparse.ArgumentParser(description="Extract friction/repetition signals.")
    ap.add_argument("--out", default="~/.daydream")
    ap.add_argument("--top", type=int, default=30, help="Max items to keep per signal list.")
    ap.add_argument("--seq-len", type=int, default=3, help="Tool-sequence n-gram length.")
    args = ap.parse_args()

    cache_dir = Path(args.out).expanduser() / "cache" / "normalized"
    if not cache_dir.exists():
        print(json.dumps({"error": "no normalized cache; run scan_sessions.py first"}))
        return 1

    corrections = []
    tool_failures = defaultdict(list)
    redo_loops = []
    instruction_index = defaultdict(list)
    seq_counter = Counter()
    seq_examples = {}
    abandoned = []

    for sid, meta, messages in load_sessions(cache_dir):
        edits = Counter()
        tool_stream = []
        # "Has the assistant acted since the user last spoke?" Tool results arrive as user
        # messages with no user text, so they must NOT reset this -- otherwise a correction
        # that lands right after an errored tool result is missed.
        assistant_acted = False

        for i, m in enumerate(messages):
            role, text = m.get("role"), m.get("text", "")

            if role == "user" and text and CORRECTION_RX.search(text) and assistant_acted:
                corrections.append({
                    "session": sid, "ts": m.get("timestamp", ""),
                    "snippet": text[:200],
                })

            if role == "user" and text and len(text) > 25 and not CORRECTION_RX.search(text):
                instruction_index[normalize_instruction(text)].append(
                    {"session": sid, "ts": m.get("timestamp", ""), "snippet": text[:200]})

            for tu in m.get("tool_uses", []):
                assistant_acted = True
                tool_stream.append(tu["name"])
                tgt = edit_target(tu)
                if tgt and tu["name"].lower() in ("edit", "str_replace", "write", "create_file"):
                    edits[tgt] += 1

            # A genuine user utterance consumes the "acted" signal; a bare tool-result
            # message (role user, no text) passes through untouched.
            if role == "user" and text:
                assistant_acted = False

            for r in m.get("tool_results", []):
                if r.get("is_error"):
                    tool_failures[_last_tool(tool_stream)].append({
                        "session": sid, "ts": m.get("timestamp", ""),
                        "snippet": (r.get("text", "") or "")[:200],
                    })

        for tgt, n in edits.items():
            if n >= 3:
                redo_loops.append({"session": sid, "target": tgt, "edits": n,
                                   "last_ts": meta.get("last_ts", "")})

        # Tool-sequence n-grams (collapse immediate repeats first).
        collapsed = [t for j, t in enumerate(tool_stream) if j == 0 or t != tool_stream[j - 1]]
        for j in range(len(collapsed) - args.seq_len + 1):
            ng = tuple(collapsed[j:j + args.seq_len])
            seq_counter[ng] += 1
            seq_examples.setdefault(ng, {"session": sid, "last_ts": meta.get("last_ts", "")})

        # Abandonment heuristic: ends on an error/correction in the last two messages.
        tail = messages[-2:]
        ended_badly = any(
            any(r.get("is_error") for r in t.get("tool_results", [])) or
            (t.get("role") == "user" and CORRECTION_RX.search(t.get("text", "") or ""))
            for t in tail
        )
        if ended_badly and meta.get("n_messages", 0) >= 4:
            abandoned.append({"session": sid, "last_ts": meta.get("last_ts", ""),
                              "n_messages": meta.get("n_messages", 0)})

    repeated_instructions = [
        {"pattern": k, "count": len(v), "examples": v[:3]}
        for k, v in instruction_index.items() if len(v) >= 3
    ]
    repeated_instructions.sort(key=lambda d: -d["count"])

    tool_sequences = [
        {"sequence": list(ng), "count": c, "example": seq_examples[ng]}
        for ng, c in seq_counter.items() if c >= 3
    ]
    tool_sequences.sort(key=lambda d: -d["count"])

    signals = {
        "corrections": corrections[:args.top],
        "redo_loops": sorted(redo_loops, key=lambda d: -d["edits"])[:args.top],
        "tool_failures": {k: v[:args.top] for k, v in tool_failures.items() if k},
        "repeated_instructions": repeated_instructions[:args.top],
        "tool_sequences": tool_sequences[:args.top],
        "abandoned": abandoned[:args.top],
        "counts": {
            "corrections": len(corrections),
            "redo_loops": len(redo_loops),
            "repeated_instruction_patterns": len(repeated_instructions),
            "recurring_tool_sequences": len(tool_sequences),
            "abandoned_sessions": len(abandoned),
        },
    }

    out_path = Path(args.out).expanduser() / "signals.json"
    out_path.write_text(json.dumps(signals, indent=2))
    print(json.dumps(signals["counts"], indent=2))
    print(f"\nFull signals: {out_path}")
    return 0


def _last_tool(stream):
    return stream[-1] if stream else "unknown"


if __name__ == "__main__":
    raise SystemExit(main())

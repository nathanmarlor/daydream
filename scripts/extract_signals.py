#!/usr/bin/env python3
"""
extract_signals.py - Turn the normalized cache into a structured signals.json.

This is the deterministic heart of daydream: cheap heuristics that surface candidates for
the model to reason about. It does NOT decide what to do -- it points at evidence. The
model reads signals.json plus the reference docs and exercises judgment.

Signals produced:
  - corrections:      user messages that look like a redirect/undo after an assistant action
  - redo_loops:       the same spot in a file re-edited repeatedly inside one session --
                      edits that circle back onto text a previous edit just wrote. Edits
                      dispersed across a file (authoring a large file over a long session)
                      are NOT a redo loop, however many there are.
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

from _transcript import to_epoch  # noqa: E402

# A redo loop is flagged only when at least this fraction of a file's edits circle back
# onto text a previous edit just wrote. Authoring a large file moves forward (low ratio);
# thrashing one spot re-works the same text (high ratio). Measured on real sessions:
# sustained authoring landed ~0.17, value-thrash ~0.75.
REVISIT_GATE = 0.4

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


def _norm_slice(s):
    """Coarse fingerprint of an edit's text, for matching a revisit to a prior write."""
    return re.sub(r"\s+", " ", s or "").strip().lower()[:50]


def _edit_timing(timestamps):
    """(span in minutes, max edits within any rolling 5-minute window) over valid stamps."""
    secs = sorted(e for e in (to_epoch(t) for t in timestamps) if e is not None)
    if len(secs) < 2:
        return 0.0, len(secs)
    span_min = round((secs[-1] - secs[0]) / 60.0, 1)
    burst, lo = 1, 0
    for hi in range(len(secs)):
        while secs[hi] - secs[lo] > 300:
            lo += 1
        burst = max(burst, hi - lo + 1)
    return span_min, burst


def detect_redo_loops(sid, messages, meta):
    """Find files re-edited in circles within one session.

    A redo loop is the same spot re-worked repeatedly -- an edit whose target text matches
    text a previous edit just wrote. Edits that move across a file (authoring) don't count,
    so a large file built up over a long session no longer trips the signal just on volume.
    """
    events = defaultdict(list)  # target -> [(ts, old_slice, new_slice)]
    for m in messages:
        for tu in m.get("tool_uses", []):
            if tu.get("name", "").lower() not in ("edit", "str_replace", "write", "create_file"):
                continue
            tgt = edit_target(tu)
            if not tgt:
                continue
            inp = tu.get("input", {}) or {}
            old = next((inp[k] for k in ("old_string", "old_str") if isinstance(inp.get(k), str)), "")
            new = next((inp[k] for k in ("new_string", "new_str", "content") if isinstance(inp.get(k), str)), "")
            events[tgt].append((m.get("timestamp", ""), _norm_slice(old), _norm_slice(new)))

    loops = []
    for tgt, evs in events.items():
        n = len(evs)
        if n < 3:
            continue
        chain = [(o, nw) for _, o, nw in evs if o]   # ops that target existing text
        if len(chain) < 3:
            continue
        prior, revisits = set(), 0
        for o, nw in chain:
            if o in prior:
                revisits += 1
            if nw:
                prior.add(nw)
        ratio = revisits / len(chain)
        if ratio < REVISIT_GATE:
            continue
        span_min, burst = _edit_timing([t for t, _, _ in evs])
        loops.append({
            "session": sid, "target": tgt, "edits": n,
            "revisits": revisits, "revisit_ratio": round(ratio, 2),
            "distinct_regions": len({o for _, o, _ in evs if o}),
            "span_minutes": span_min, "max_burst_5min": burst,
            "last_ts": meta.get("last_ts", ""),
        })
    return loops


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

        redo_loops.extend(detect_redo_loops(sid, messages, meta))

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
        "redo_loops": sorted(redo_loops, key=lambda d: (-d["revisit_ratio"], -d["edits"]))[:args.top],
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

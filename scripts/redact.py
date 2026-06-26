#!/usr/bin/env python3
"""
redact.py - Scrub likely secrets from the normalized cache before any reflection.

Daydream never reasons over raw secrets and never copies them into reports, skills, or
rules. This runs over cache/normalized/*.json (produced by scan_sessions.py) and replaces
common credential shapes in place. It is a safety net, not a guarantee: review proposed
artifacts before applying them.

Usage:
    python redact.py                 # redact the default cache
    python redact.py --out ~/.daydream
    python redact.py --report-only   # count matches without rewriting files
"""

import argparse
import json
import re
from pathlib import Path

PATTERNS = [
    ("aws_access_key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("aws_secret", re.compile(r"(?i)aws_secret_access_key\s*[=:]\s*\S+")),
    ("bearer_token", re.compile(r"(?i)bearer\s+[A-Za-z0-9._\-]{20,}")),
    ("api_key_kv", re.compile(r"(?i)(api[_-]?key|secret|token|password|passwd|pwd)\s*[=:]\s*['\"]?[A-Za-z0-9._\-]{12,}['\"]?")),
    ("anthropic_key", re.compile(r"sk-ant-[A-Za-z0-9\-]{20,}")),
    ("openai_key", re.compile(r"sk-[A-Za-z0-9]{20,}")),
    ("github_token", re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}")),
    ("github_pat", re.compile(r"github_pat_[A-Za-z0-9_]{20,}")),
    ("slack_token", re.compile(r"xox[baprs]-[A-Za-z0-9\-]{10,}")),
    ("google_api_key", re.compile(r"AIza[0-9A-Za-z\-_]{20,}")),
    ("npm_token", re.compile(r"npm_[A-Za-z0-9]{20,}")),
    ("private_key_block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("jwt", re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}")),
    ("email", re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")),
]


def redact_text(text, counts):
    for name, pat in PATTERNS:
        def _sub(m):
            counts[name] = counts.get(name, 0) + 1
            return f"[REDACTED:{name}]"
        text = pat.sub(_sub, text)
    return text


def walk(obj, counts):
    if isinstance(obj, str):
        return redact_text(obj, counts)
    if isinstance(obj, list):
        return [walk(x, counts) for x in obj]
    if isinstance(obj, dict):
        return {k: walk(v, counts) for k, v in obj.items()}
    return obj


def main():
    ap = argparse.ArgumentParser(description="Redact secrets from the daydream cache.")
    ap.add_argument("--out", default="~/.daydream")
    ap.add_argument("--report-only", action="store_true")
    args = ap.parse_args()

    cache_dir = Path(args.out).expanduser() / "cache" / "normalized"
    if not cache_dir.exists():
        print(json.dumps({"error": "no normalized cache; run scan_sessions.py first"}))
        return 1

    counts = {}
    files = list(cache_dir.glob("*.json"))
    for f in files:
        data = json.loads(f.read_text())
        cleaned = walk(data, counts)
        if not args.report_only:
            f.write_text(json.dumps(cleaned))

    print(json.dumps({
        "files_scanned": len(files),
        "redactions_by_type": dict(sorted(counts.items(), key=lambda kv: -kv[1])),
        "total_redactions": sum(counts.values()),
        "mode": "report-only" if args.report_only else "rewritten",
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

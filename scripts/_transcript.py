"""
Shared, defensive parser for Claude Code session transcripts.

Claude Code stores sessions as JSONL under ~/.claude/projects/<project>/<session>.jsonl,
one JSON object per line. The exact schema drifts between Claude Code versions, so this
parser is deliberately permissive: it looks for fields where they commonly live and falls
back gracefully instead of assuming one fixed shape.

A normalized message looks like:
    {
      "role": "user" | "assistant" | "system" | "summary",
      "text": "<concatenated text blocks>",
      "tool_uses": [{"name": str, "input": dict}],
      "tool_results": [{"text": str, "is_error": bool}],
      "timestamp": "<iso8601 or ''>",
    }
"""

import json
from datetime import datetime


def _coerce_content(content):
    """Return (text, tool_uses, tool_results) from a message 'content' field.

    content may be a plain string or a list of typed blocks.
    """
    text_parts, tool_uses, tool_results = [], [], []

    if isinstance(content, str):
        return content, tool_uses, tool_results

    if isinstance(content, list):
        for block in content:
            if not isinstance(block, dict):
                if isinstance(block, str):
                    text_parts.append(block)
                continue
            btype = block.get("type")
            if btype == "text":
                text_parts.append(block.get("text", ""))
            elif btype == "tool_use":
                tool_uses.append({
                    "name": block.get("name", "unknown"),
                    "input": block.get("input", {}),
                })
            elif btype == "tool_result":
                rc = block.get("content", "")
                if isinstance(rc, list):
                    rc = " ".join(
                        b.get("text", "") for b in rc
                        if isinstance(b, dict) and b.get("type") == "text"
                    )
                tool_results.append({
                    "text": rc if isinstance(rc, str) else json.dumps(rc)[:2000],
                    "is_error": bool(block.get("is_error", False)),
                })
            elif btype in ("thinking", "redacted_thinking"):
                # Ignore internal reasoning blocks for signal extraction.
                continue
            else:
                # Unknown block: keep any stray text so we don't lose context.
                if isinstance(block.get("text"), str):
                    text_parts.append(block["text"])

    return "\n".join(p for p in text_parts if p), tool_uses, tool_results


def parse_line(raw):
    """Parse one JSONL line into a normalized message, or None if not a message."""
    try:
        obj = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(obj, dict):
        return None

    # Role/type can live in a few places depending on version.
    msg = obj.get("message") if isinstance(obj.get("message"), dict) else {}
    role = (
        msg.get("role")
        or obj.get("role")
        or obj.get("type")
        or "unknown"
    )

    content = msg.get("content", obj.get("content", ""))
    text, tool_uses, tool_results = _coerce_content(content)

    # Some versions stash a tool result at the top level.
    if "toolUseResult" in obj and not tool_results:
        tur = obj["toolUseResult"]
        tool_results.append({
            "text": tur if isinstance(tur, str) else json.dumps(tur)[:2000],
            "is_error": bool(obj.get("isError", False)),
        })

    timestamp = obj.get("timestamp") or obj.get("ts") or ""

    return {
        "role": role,
        "text": text,
        "tool_uses": tool_uses,
        "tool_results": tool_results,
        "timestamp": timestamp,
    }


def parse_session(path):
    """Parse a session .jsonl file into (messages, meta)."""
    messages = []
    cwd = ""
    with open(path, "r", errors="replace") as fh:
        for raw in fh:
            raw = raw.strip()
            if not raw:
                continue
            try:
                top = json.loads(raw)
                if isinstance(top, dict) and not cwd:
                    cwd = top.get("cwd", "") or top.get("workingDirectory", "")
            except json.JSONDecodeError:
                pass
            m = parse_line(raw)
            if m:
                messages.append(m)

    timestamps = [m["timestamp"] for m in messages if m["timestamp"]]
    meta = {
        "path": str(path),
        "cwd": cwd,
        "n_messages": len(messages),
        "n_user": sum(1 for m in messages if m["role"] == "user"),
        "n_assistant": sum(1 for m in messages if m["role"] == "assistant"),
        "first_ts": min(timestamps) if timestamps else "",
        "last_ts": max(timestamps) if timestamps else "",
    }
    return messages, meta


def to_epoch(ts):
    """Best-effort ISO8601 -> epoch seconds; returns None on failure."""
    if not ts:
        return None
    try:
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()
    except (ValueError, AttributeError):
        return None

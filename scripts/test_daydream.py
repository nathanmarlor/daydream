#!/usr/bin/env python3
"""
test_daydream.py - Stdlib-only tests for the deterministic stages.

No third-party dependencies: just `python scripts/test_daydream.py`. These cover the parts
that must stay correct because they run unsupervised -- transcript parsing, secret redaction,
signal extraction, trend math, and the atomic learnings append.
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import _transcript  # noqa: E402
import redact  # noqa: E402


def jline(obj):
    return json.dumps(obj)


SAMPLE_SESSION = [
    {"type": "user", "cwd": "/home/u/myrepo",
     "message": {"role": "user", "content": "Always use absolute imports in this project."},
     "timestamp": "2026-06-20T10:00:00Z"},
    {"type": "assistant", "message": {"role": "assistant", "content": [
        {"type": "text", "text": "Sure."},
        {"type": "tool_use", "name": "Edit", "input": {"file_path": "src/app.ts"}}]},
     "timestamp": "2026-06-20T10:00:05Z"},
    {"type": "user", "message": {"role": "user", "content": [
        {"type": "tool_result", "content": "error: type mismatch", "is_error": True}]},
     "timestamp": "2026-06-20T10:00:06Z"},
    {"type": "user", "message": {"role": "user",
     "content": "No, that's wrong -- revert that change."},
     "timestamp": "2026-06-20T10:00:10Z"},
]


class TestTranscript(unittest.TestCase):
    def test_parse_blocks_and_meta(self):
        with tempfile.NamedTemporaryFile("w", suffix=".jsonl", delete=False) as f:
            for obj in SAMPLE_SESSION:
                f.write(jline(obj) + "\n")
            path = f.name
        try:
            messages, meta = _transcript.parse_session(path)
        finally:
            os.unlink(path)
        self.assertEqual(meta["cwd"], "/home/u/myrepo")
        self.assertEqual(meta["n_messages"], 4)
        # The assistant message carries one tool_use...
        tool_uses = [tu for m in messages for tu in m["tool_uses"]]
        self.assertEqual(tool_uses[0]["name"], "Edit")
        # ...and the following user message carries an errored tool_result.
        errs = [r for m in messages for r in m["tool_results"] if r["is_error"]]
        self.assertEqual(len(errs), 1)

    def test_to_epoch(self):
        self.assertIsNone(_transcript.to_epoch(""))
        self.assertIsNotNone(_transcript.to_epoch("2026-06-20T10:00:00Z"))


class TestRedact(unittest.TestCase):
    def test_common_secret_shapes(self):
        # Built from parts so no full credential-shaped literal lives in the source file
        # (keeps these test fixtures from tripping secret scanners) while still exercising
        # each regex against a string of the right shape.
        cases = {
            "anthropic_key": "sk-ant-" + "api03" + "0" * 30,
            "github_token": "ghp_" + "0" * 36,
            "aws_access_key": "AKIA" + "Z" * 16,
            "email": "someone" + "@" + "example.com",
            "slack_token": "xoxb-" + "0" * 12 + "-" + "0" * 16,
        }
        for label, secret in cases.items():
            counts = {}
            out = redact.redact_text(f"value is {secret} here", counts)
            self.assertNotIn(secret, out, f"{label} leaked through redaction")
            self.assertIn("[REDACTED:", out, f"{label} not redacted")

    def test_plain_text_untouched(self):
        counts = {}
        text = "just run the tests and commit the change"
        self.assertEqual(redact.redact_text(text, counts), text)
        self.assertEqual(sum(counts.values()), 0)


class TestPipelineEndToEnd(unittest.TestCase):
    """Drive scan -> redact -> extract -> trends through the real scripts."""

    def test_full_prep(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            projects = d / "projects" / "myrepo"
            projects.mkdir(parents=True)
            sess = projects / "sess-1.jsonl"
            with sess.open("w") as f:
                for obj in SAMPLE_SESSION:
                    f.write(jline(obj) + "\n")
                # A leaked key to prove redaction runs end to end (assembled from parts so
                # the literal token isn't committed to source).
                leaked = "ghp_" + "0" * 36
                f.write(jline({"type": "user", "message": {"role": "user",
                        "content": "token=" + leaked},
                        "timestamp": "2026-06-20T10:00:11Z"}) + "\n")
            out = d / "out"

            env = {**os.environ}

            def script(name, *a):
                return subprocess.run(
                    [sys.executable, str(HERE / name), "--out", str(out), *a],
                    capture_output=True, text=True, env=env)

            r = subprocess.run(
                [sys.executable, str(HERE / "scan_sessions.py"),
                 "--projects-dir", str(d / "projects"), "--out", str(out),
                 "--days", "100000"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            summary = json.loads(r.stdout)
            self.assertEqual(summary["sessions_selected"], 1)
            self.assertEqual(summary["tool_errors"], 1)
            self.assertIn("Edit", summary["tool_breakdown"])

            self.assertEqual(script("redact.py").returncode, 0)
            # The normalized cache must no longer contain the leaked key.
            blob = (out / "cache" / "normalized" / "sess-1.json").read_text()
            self.assertNotIn(leaked, blob)

            self.assertEqual(script("extract_signals.py").returncode, 0)
            signals = json.loads((out / "signals.json").read_text())
            self.assertGreaterEqual(signals["counts"]["corrections"], 1)

            # Trends on a first run reports no prior data.
            t = script("trends.py", "--json")
            self.assertEqual(t.returncode, 0)
            self.assertTrue(json.loads(t.stdout)["is_first_run"])

            # Record a run, then trends should see one prior run.
            rec = json.dumps({"proposals": [
                {"id": "rule-abs-imports", "type": "RULE", "title": "Absolute imports",
                 "status": "declined", "decline_reason": "doing it by hand"}]})
            u = subprocess.run(
                [sys.executable, str(HERE / "update_learnings.py"),
                 "--out", str(out), "--date", "2026-06-20"],
                input=rec, capture_output=True, text=True)
            self.assertEqual(u.returncode, 0, u.stderr)
            self.assertTrue((out / "learnings.json").exists())

            t2 = json.loads(script("trends.py", "--json").stdout)
            self.assertEqual(t2["prior_runs"], 1)
            ids = [c["id"] for c in t2["do_not_repropose"]]
            self.assertIn("rule-abs-imports", ids)


if __name__ == "__main__":
    unittest.main(verbosity=2)

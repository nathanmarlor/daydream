# Changelog

## Unreleased

- **Fix:** redo-loop detection no longer flags a large file authored over a long session.
  It previously counted every edit to a file and flagged at 3+, so a generator built up
  over a day (47 edits) looked identical to thrashing one spot. The signal now keys on the
  *revisit ratio* — the fraction of edits that circle back onto text a previous edit just
  wrote — gated at 0.4. On one real corpus this cut flagged loops from 219 to 5, all genuine.
  Each entry now also carries `revisits`, `revisit_ratio`, `span_minutes`, and
  `max_burst_5min` so the reflection can judge churn instead of inferring it from a raw count.

## 0.2.0

- **New:** `scripts/daydream.py` — one-command orchestrator for the deterministic prep
  (scan → redact → extract). Stops before reflection, which stays the model's job.
- **New:** `scripts/trends.py` — computes the report's trend line and the
  declined/superseded carry-over set from `learnings.json` (deterministic, was model work).
- **New:** `scripts/update_learnings.py` — atomic (temp-file + rename) append of a run record,
  with status validation and friction counts auto-filled from `signals.json`.
- **New:** `scripts/test_daydream.py` — stdlib-only test suite covering parsing, redaction,
  signal extraction, the trend math, and the end-to-end prep pipeline.
- **New:** `commands/daydream.md` — a `/daydream` slash command wrapper.
- **Fix:** corrections that land immediately after an errored tool result are no longer
  missed. Tool results arrive as user messages, which previously reset the "assistant acted"
  flag and dropped the correction.
- **Fix:** the corpus summary now stays accurate across incremental runs. Per-session tool and
  error tallies are cached in the index, so reused sessions still count toward the rollup
  instead of silently dropping out.
- **Redaction:** added GitHub fine-grained PAT, Slack, Google API key, and npm token shapes.

## 0.1.0

- Initial release: the scan → redact → extract → reflect → report → apply → learn loop, with
  the five reflection lenses and the friction / skill / tool / rule / hook references.

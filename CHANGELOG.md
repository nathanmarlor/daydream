# Changelog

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

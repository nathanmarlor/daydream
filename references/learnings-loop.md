# Learnings loop

Daydream compounds only if it remembers. This file defines the persistent record that makes a
run smarter than the last one. It lives at `~/.daydream/learnings.json`.

## Why it exists

- **Don't repeat declined advice.** If the user said no to a proposal, a declined proposal stays
  declined — re-surfacing it every week is exactly the kind of friction daydream is meant to
  remove. Re-raise only if substantially new evidence appears.
- **Measure progress.** Comparing this run's friction counts against prior runs shows whether
  things are actually getting better. That is the real proof the loop works.
- **Track adoption.** Knowing which accepted skills/tools actually get used tells you what to
  invest in and what to retire.

## Format

```json
{
  "runs": [
    {
      "date": "2026-06-25",
      "window_days": 14,
      "friction_counts": {"corrections": 18, "redo_loops": 7, "abandoned": 3},
      "proposals": [
        {
          "id": "rule-abs-imports",
          "type": "RULE",
          "title": "Use absolute imports with @/ alias",
          "status": "accepted",
          "evidence_count": 6
        },
        {
          "id": "tool-release-notes",
          "type": "TOOL",
          "title": "Generate release notes from git log",
          "status": "declined",
          "decline_reason": "prefers doing this by hand"
        }
      ]
    }
  ]
}
```

`status` is one of: `proposed`, `accepted`, `declined`, `superseded`. Use a stable `id` per
proposal (slug of type + topic) so the same idea is recognizable across runs.

## How each run uses it

1. **At Step 3 (before proposing):** load the most recent run. Build a set of `declined` ids and
   skip equivalents unless new evidence is materially stronger. Note `accepted` items so you can
   check adoption.
2. **At Step 4 (reporting):** if prior runs exist, open the report with a one-line trend — e.g.
   "corrections down 18 → 11 since last run" — so the user sees movement.
3. **At Step 6 (recording):** append this run with its friction counts and the final status of
   every proposal after the user has decided. Write the file atomically (write a temp file, then
   rename) so an interrupted run can't corrupt the history.

## Keep it lean

Store decisions and counts, not transcript contents. The learnings file is metadata about
proposals, never a copy of the user's code or conversations — that stays in the redacted cache
and never leaves the machine.

---
name: daydream
description: >-
  Reflect on past Claude Code sessions to compound improvement over time. Use this skill
  whenever the user wants to look back over their Claude Code history or transcripts, mine
  session logs (~/.claude/projects/*.jsonl), find recurring friction or wasted effort,
  distill repeated workflows into reusable skills, spot deterministic multi-step sequences
  that should become scripts or CLI tools, turn instructions they keep repeating into
  CLAUDE.md rules or hooks, or otherwise learn from experience. Trigger on phrases like
  "daydream", "review my sessions", "reflect on my history", "what keeps going wrong",
  "where am I wasting time with Claude", "turn my workflows into skills", or "what should I
  automate" -- even if the user never says the word "skill". Prefer this over ad-hoc log
  grepping whenever the goal is self-improvement from past sessions.
license: MIT
metadata:
  version: "0.2.0"
---

# Daydream

Daydream is an offline reflection pass over your own Claude Code history. Like sleep
consolidating the day's experience, it reads back over recent sessions, finds what worked
and what kept snagging, and proposes durable improvements: new skills, deterministic tools,
CLAUDE.md rules, and hooks. It compounds — each run reads the last run's record so advice
sharpens and declined suggestions stay declined.

**The skill practices what it preaches.** The expensive, judgment-heavy work (deciding what
matters, drafting artifacts) is done by the model. The cheap, repetitive, deterministic work
(parsing transcripts, counting, pattern-matching, redacting, trend arithmetic) is done by the
bundled scripts. That division is the whole philosophy — so when you spot the same split in the
user's own sessions, that is exactly what Step 3's tool-extraction lens is for.

## Operating principles (read before running)

- **Local only.** Transcripts and code never leave the machine. Don't paste raw transcript
  contents into any external tool or network call.
- **Redact before reasoning.** Always run the redaction pass before reflecting, so secrets
  never reach a report, skill, or rule.
- **Propose, then apply.** Default to a dry run. Never write a skill, script, CLAUDE.md edit,
  or hook without showing it first and getting explicit approval.
- **Patch before you create.** A small edit to an existing skill beats a new one. Only create
  a new artifact when nothing existing fits.
- **Ground every claim in evidence.** Each finding needs at least two dated citations from the
  transcripts (session id + timestamp). No evidence → drop it. Speculative advice erodes trust.
- **Not every abandoned thread is a failure.** Exploration, dead ends, and "good enough" stops
  are legitimate. Flag patterns, not one-offs, and say so when a signal is weak.
- **Back up before editing.** Snapshot any file before modifying it; validate after; roll back
  on failure.

## Cadence

This is a periodic batch reflection, not a per-session reflex. Weekly or biweekly is the sweet
spot. Running it constantly produces noise and cost; the scan is incremental, so only new
sessions are reparsed each time.

## The daydream loop

```
0 Scan      → discover + normalize transcripts, show corpus summary, confirm scope
1 Redact    → scrub secrets from the normalized cache
2 Extract   → deterministic signals.json (friction, repetition, tool sequences)
3 Reflect   → five lenses, each grounded in dated evidence
4 Report    → prioritized, copy-pasteable proposals
5 Apply     → with explicit approval, patch-first, backup + validate
6 Learn     → record what was proposed/accepted/declined for next time
```

Steps 0–2 are deterministic prep. Run them in one shot when you don't need to pause between
each:

```bash
python scripts/daydream.py prep --days 14            # scan → redact → extract
python scripts/daydream.py prep --summary --days 14  # just the scope summary, stop early
```

It stops after extract on purpose. Steps 3+ are the model's job and live below, not in a
script — that division is the whole point. The individual stages are still documented so you
can run them one at a time, scope tightly, or re-run just one.

### Step 0 — Scan

Run the scanner. Start with a summary so the user can confirm scope before anything expensive:

```bash
python scripts/scan_sessions.py --summary --days 14
```

Show the corpus summary (sessions found/selected, tool breakdown, error count). Confirm the
window and any `--project` filter with the user, then normalize the cache:

```bash
python scripts/scan_sessions.py --days 14            # add --project <substr> to scope
```

If no sessions are found, the user may store them elsewhere — ask, and pass `--projects-dir`.
Everything lands under `~/.daydream` by default (override with `--out`).

### Step 1 — Redact

```bash
python scripts/redact.py
```

Report how many secrets were scrubbed. This is a safety net, not a guarantee — stay alert for
sensitive material when reviewing proposals later.

### Step 2 — Extract signals

```bash
python scripts/extract_signals.py
```

This writes `~/.daydream/signals.json`: corrections, redo loops, tool failures, repeated
instructions, recurring tool sequences, and abandoned sessions — each with session + timestamp.
Treat it as a map of where to look, not as conclusions. The model's job starts now.

### Step 3 — Reflect through five lenses

Read the matching reference before working each lens; they hold the detection criteria,
thresholds, and output shapes. Work only from `signals.json` and the normalized cache, and
attach dated citations to everything.

1. **Friction** — what repeatedly costs the user time or trust.
   → read `references/friction-taxonomy.md`
2. **Skill distillation** — recurring workflows worth capturing as a SKILL.md (patch first).
   → read `references/skill-distillation.md`
3. **Deterministic tool extraction** — repeated, judgment-free sequences that should become a
   script or CLI tool. This is daydream's signature lens; don't skip it.
   → read `references/tool-extraction.md`
4. **CLAUDE.md rules** — instructions repeated across sessions, codified once.
   → read `references/output-templates.md`
5. **Hooks** — friction better prevented automatically than remembered (format-on-save,
   test-after-edit, guards against destructive commands).
   → read `references/output-templates.md`

Before proposing anything, read `references/learnings-loop.md` and load the prior run's record
so you don't re-suggest something the user already declined. The deterministic carry-over set
is one command away — don't eyeball it:

```bash
python scripts/trends.py --json    # trend line + the declined/superseded ids to avoid
```

### Step 4 — Report

Assemble findings into a single prioritized report using `assets/report-template.md`. Every
proposal states its evidence, the concrete artifact (or a tight draft), the expected payoff,
and a confidence level. Lead with the highest-leverage, best-evidenced items. Open the report
with the trend line from `scripts/trends.py` (it computes the deltas against prior runs for
you). Write it to `~/.daydream/reflections/<date>.md`.

### Step 5 — Apply (only with approval)

Walk the user through proposals highest-value first. For anything they greenlight:

- **Skills:** draft per `references/skill-distillation.md`; prefer patching an existing skill;
  validate before install (the skill-creator's `quick_validate.py` if available); snapshot the
  target first.
- **Tools:** write the script plus a one-line spec of its intent; keep it small and testable.
- **CLAUDE.md / hooks:** show the exact diff; back up the file; apply only on confirmation.

Never batch-apply silently. The user stays in the loop for every write.

### Step 6 — Learn

Append this run to the learnings record once the user has decided on each proposal. The write
is mechanical, so a script does it atomically (temp file + rename) rather than hand-editing
JSON:

```bash
python scripts/update_learnings.py --date <date> --window-days 14 < run.json
```

`run.json` is `{"proposals": [{"id", "type", "title", "status", ...}]}`; friction counts are
filled in from `signals.json` automatically. `references/learnings-loop.md` explains the format.
Next run reads this to avoid repeats and to measure whether friction is actually trending down.

## Outputs

```
~/.daydream/
├── cache/normalized/<session>.json   normalized, redacted transcripts (incremental)
├── cache/index.json                  per-session meta + tallies for cheap incremental scans
├── corpus_summary.json               scope stats from the last scan
├── signals.json                      deterministic signal map
├── reflections/<date>.md             the reflection report
├── learnings.json                    proposal/acceptance history
└── backups/                          snapshots taken before any edit
```

## Scripts

- `scripts/daydream.py` — orchestrator for the deterministic prep (Steps 0–2) in one command
- `scripts/scan_sessions.py` — discover + normalize transcripts; incremental corpus summary
- `scripts/redact.py` — scrub common credential shapes from the cache before reasoning
- `scripts/extract_signals.py` — turn the cache into a structured `signals.json`
- `scripts/trends.py` — deterministic trend line + the declined-ids carry-over set (Steps 3–4)
- `scripts/update_learnings.py` — atomic append of a run record to `learnings.json` (Step 6)
- `scripts/_transcript.py` — shared, version-tolerant transcript parser
- `scripts/test_daydream.py` — stdlib-only tests for the deterministic stages (`python scripts/test_daydream.py`)

## Reference files

- `references/friction-taxonomy.md` — friction categories, detection thresholds, evidence rules
- `references/skill-distillation.md` — workflow → SKILL.md, patch-first policy, validation
- `references/tool-extraction.md` — heuristics for deterministic-tool candidates
- `references/output-templates.md` — templates for rules, hooks, and proposal entries
- `references/learnings-loop.md` — the persistent memory + telemetry format
- `assets/report-template.md` — the reflection report scaffold

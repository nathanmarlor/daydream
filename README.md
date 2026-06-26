# daydream

A Claude Code skill that reads back over your past sessions and suggests concrete
improvements: workflows worth turning into skills, repetitive sequences worth turning into
scripts, instructions worth moving into CLAUDE.md, and friction worth fixing with a hook.

It runs locally. Your transcripts stay on your machine.

## The idea

Claude Code writes every session to `~/.claude/projects/*.jsonl`. Over a couple of weeks that
adds up to a fairly detailed record of where you and the model spent time, including the parts
that didn't go well: the correction you typed three times, the file you edited six times
because nothing was checking the work, the same sequence of tool calls repeated across a dozen
sessions.

daydream reads that history and turns the recurring patterns into specific, reviewable
suggestions:

- Friction you keep hitting, backed by the sessions and timestamps where it shows up.
- Workflows worth capturing as a skill. It prefers patching an existing skill over adding a new
  one, since every skill costs context on future runs.
- Deterministic tool sequences that would be cheaper and more reliable as a small script than
  as something the model re-improvises each run.
- Instructions you repeat across sessions, collected into CLAUDE.md rules.
- Friction that is better prevented automatically, written up as a hook.

Nothing is written to your setup without you seeing it first.

## How the work is split

The judgment, deciding what matters and drafting the artifacts, is done by the model. The
mechanical parts, parsing transcripts, counting, matching patterns, redacting secrets and
computing trends, are done by small Python scripts that use only the standard library. That is
the same split daydream looks for in your own sessions: anything the model ends up doing the
same way every time is a candidate to become a script.

## Install

Clone it into your Claude Code skills directory:

```bash
git clone https://github.com/nathanmarlor/daydream.git ~/.claude/skills/daydream
```

Or install the packaged bundle from [`dist/daydream.skill`](dist/daydream.skill). For a
`/daydream` slash command, copy [`commands/daydream.md`](commands/daydream.md) into
`~/.claude/commands/`.

Then ask Claude Code to "daydream", "reflect on my recent sessions", or "what keeps going
wrong". The skill triggers on intent, not on the exact word.

## How it works

```
0 Scan      discover and normalize transcripts, show a corpus summary, confirm scope
1 Redact    scrub secrets from the normalized cache
2 Extract   build a deterministic signals.json (friction, repetition, tool sequences)
3 Reflect   five lenses, each grounded in dated evidence
4 Report    a prioritized, copy-pasteable set of suggestions
5 Apply     only with your approval; patch first, with a backup and validation
6 Learn     record what was proposed, accepted, and declined so the next run is smarter
```

Steps 0 to 2 are pure prep and run in one command:

```bash
python scripts/daydream.py prep --summary --days 14   # corpus stats only, to confirm scope
python scripts/daydream.py prep --days 14             # scan, redact, extract
```

It stops there. The reflection in steps 3 onward is the model's job, driven by the skill.

## What you get

A report at `~/.daydream/reflections/<date>.md`, sorted by payoff against effort. Each
suggestion carries its evidence (session id and timestamp), a concrete draft or diff, the
expected payoff, an effort estimate, and a confidence level. Nothing touches your skills,
CLAUDE.md, or hooks until you have seen it and said yes.

## It improves over time

Each run appends to `~/.daydream/learnings.json`: what it proposed, and what you accepted or
declined. The next run reads that first, so it won't re-raise something you have already turned
down, and the report opens with how the friction counts have moved since last time
(`corrections 18 -> 11`). That number is the simplest check on whether any of this is actually
helping.

## Privacy

- Runs locally. Nothing is sent anywhere. The scripts read your transcripts and write under
  `~/.daydream`, which is git-ignored here.
- Redaction runs before the model reads anything, covering common credential shapes: API keys,
  tokens, private keys, JWTs and emails. It is a safety net, not a guarantee, so still review
  suggestions before applying them.
- The learnings log stores decisions and counts, not transcript contents.

## Layout

```
SKILL.md                  the skill itself (instructions for the model)
scripts/                  the deterministic stages, standard library only
  daydream.py             orchestrator for the prep pipeline (steps 0 to 2)
  scan_sessions.py        discover and normalize transcripts, incremental summary
  redact.py               scrub secrets from the cache
  extract_signals.py      cache to structured signals.json
  trends.py               trend line plus the declined-ids carry-over set
  update_learnings.py     atomic append to the learnings log
  _transcript.py          shared, version-tolerant transcript parser
  test_daydream.py        standard-library tests
references/               detection criteria and output shapes for each lens
assets/                   the report template
commands/daydream.md      optional /daydream slash command
dist/daydream.skill       packaged, installable skill bundle
```

## Development

The scripts target Python 3.8+ and use only the standard library. Run the tests with:

```bash
python scripts/test_daydream.py
```

They cover transcript parsing, redaction, signal extraction, the trend math, and the full
scan, redact, extract and trends pipeline end to end.

## License

[MIT](LICENSE).

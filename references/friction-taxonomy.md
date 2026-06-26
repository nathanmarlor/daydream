# Friction taxonomy

Friction is anything that repeatedly costs the user time, tokens, or trust. The goal of this
lens is not to list every annoyance but to find *patterns* worth fixing. Work from
`signals.json` and confirm each pattern against the normalized cache.

## Evidence rule

A finding ships only if it has **at least two dated citations** (session id + timestamp) drawn
from **different sessions** — a single bad session is an anecdote, not a pattern. State a
confidence level (high / medium / low) based on frequency and consistency. When evidence is
thin, say so rather than inflating it.

## Categories

### 1. Correction loops
The user redirects right after the assistant acted ("no, not that", "revert", "I meant…").
Signal source: `corrections`. Look for the *cause* upstream: did the assistant act before
direction was clear? jump to code before a plan? A cluster of corrections in one project often
points to a missing CLAUDE.md rule or a misunderstood convention.

### 2. Redo loops
The same file edited many times in one session (`redo_loops`). Usually means the task wasn't
specified tightly, the assistant guessed, or there was no fast feedback signal (tests, types,
lint) to converge against. Fix candidates: a hook that runs the check automatically, or a rule
that names the convention.

### 3. Tool failures and retries
Errored tool results grouped by tool (`tool_failures`). Recurring failures of the same tool on
the same kind of input point to a missing setup step, a wrong default, or a flaky command that
deserves a wrapper script.

### 4. Repeated context-setting
The user re-explains the same thing across sessions (`repeated_instructions`). This is the
cleanest CLAUDE.md fuel there is — it is wasted typing the user does over and over. Distinguish
*preferences* ("use absolute imports") from *facts* ("the API base is X"); both belong in
CLAUDE.md but read differently.

### 5. Abandonment
Sessions ending on an error or correction with no resolution (`abandoned`). Treat carefully:
exploration and "good enough" stops are healthy. Only flag when abandonment clusters around a
specific task type or tool — that suggests a real capability gap, not normal pruning.

### 6. Approval / permission churn
Repeated permission prompts for the same safe operation. If the same command is approved over
and over, that is a candidate for an allowlist entry or a hook. (Heuristics here are weaker; lean
on the transcript text and label confidence honestly.)

## Output shape per friction finding

```
### <short title>
- Pattern: <one sentence>
- Evidence: <session>@<ts>; <session>@<ts> (+N more)
- Likely cause: <hypothesis>
- Confidence: high | medium | low
- Points to: <which Step-3 lens should produce the fix — rule / hook / skill / tool>
```

Hand each finding to the lens best suited to fix it. Friction analysis diagnoses; the other
lenses prescribe.

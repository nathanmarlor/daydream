# Deterministic tool extraction

This is daydream's signature lens and the one least served by existing tooling. The aim: find
sequences the model performs **the same way every time, with no real judgment**, and collapse
them into a script or small CLI tool. Doing them through the model each session is slow,
costly, error-prone, and non-reproducible. A script is fast, free, deterministic, and testable.

Conceptually this mirrors the "machine tool" idea: rather than improvising disconnected steps
each run, capture the *precise intent and procedure* once as a real tool the agent can call.

## What qualifies as a tool candidate

Use `tool_sequences` (recurring ordered tool n-grams) plus `redo_loops` and `tool_failures` as
leads. A sequence is a strong candidate when **all** of these hold:

- **Recurs** across 3+ sessions or many times within sessions.
- **Deterministic** — same inputs would always produce the same steps; no judgment, taste, or
  branching on fuzzy content.
- **Mechanical** — file moves, format conversions, fixed build/test/lint pipelines, scaffolding,
  data reshaping, repetitive git operations.
- **Verifiable** — success is checkable (exit code, file exists, output matches), so the tool
  can be tested.

If a step needs the model to *interpret* something (rank by relevance, judge tone, decide
which fix is right), keep that part in the model. The best designs are hybrid: a deterministic
script does the mechanical 90%, and a thin model pass handles the fuzzy 10%.

## What does NOT qualify

- One-off sequences, or ones that vary meaningfully each time.
- Anything whose "correct" output depends on context the script can't see.
- Sequences already covered by an existing script/skill — prefer pointing the user there.

## Designing the tool

For each candidate, produce:

1. **Intent spec** — one or two sentences: what it does, its inputs, its outputs, how success is
   defined. This is the durable artifact; the code is replaceable.
2. **Interface** — name, arguments, sensible defaults, a `--dry-run` or `--check` mode where it
   could touch files.
3. **Draft script** — small, single-purpose, dependency-light. Validate inputs, fail loudly,
   exit non-zero on error. Put it where the project expects scripts, or in `~/.daydream/tools/`
   if it's cross-project.
4. **How to invoke it** — note whether it should become a slash command, a hook, or just a
   documented script the user (and Claude) can call. CLI tools cost nothing until called, unlike
   always-loaded context, so favor a callable script over baking the steps into a prompt.

## Output shape per tool proposal

```
### Tool: <name>
- Replaces sequence: [tool, tool, tool] seen <N> times
- Evidence: <session>@<ts>; <session>@<ts>
- Intent: <one-line spec>
- Interface: <name> <args>  [--dry-run]
- Draft: <link to drafted script>
- Hybrid?: <which part, if any, stays in the model>
- Payoff: <time/tokens/reliability gained>
- Confidence: high | medium | low
```

Always show the script and its intent spec before writing it anywhere the project would pick
it up. A wrong "deterministic" tool is worse than none, because it runs unsupervised.

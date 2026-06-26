# Output templates

Templates for the artifacts daydream proposes in Steps 3–4. Keep everything copy-pasteable —
the user should be able to accept a proposal with minimal editing.

## CLAUDE.md rules

Source: `repeated_instructions`. Turn things the user types every session into standing rules.
Group by topic, keep each rule a single imperative line, and cite where it came from.

```markdown
# Suggested CLAUDE.md additions (from daydream <date>)

## Conventions
- Use absolute imports with the @/ alias.        # seen in 6 sessions
- Name files in kebab-case.                       # seen in 4 sessions

## Testing
- Run the test suite after modifying any source file.
- Use vitest, not jest.

## Project facts
- The API base URL is configured in src/config.ts, not hardcoded.
```

Separate **preferences** (style, tooling choices) from **facts** (paths, URLs, architecture).
Both belong in CLAUDE.md but the user reviews them differently. Only include a rule with 3+
occurrences across sessions; one-offs are noise.

## Hooks

Source: friction that is better *prevented automatically* than remembered. Hooks run shell
commands at lifecycle events (e.g. after an edit, before a tool call, at session stop). Good
candidates come straight from redo loops and tool failures.

```
Event: PostToolUse (Edit|Write)
Command: prettier --write "$file" && eslint --fix "$file"
Why: edits repeatedly followed by manual format/lint fixes (redo loops in 5 sessions)
```

```
Event: PreToolUse (Bash)
Command: guard against destructive patterns (rm -rf, force push) -> require confirm
Why: near-miss destructive command observed; cheap insurance
```

For each hook, state the event, the command, and the friction it removes. Show the exact config
the user must add and let them confirm — hooks run automatically, so a wrong one is high-impact.

## Proposal entry (for the report)

Every item in the reflection report, whatever its type, uses this common envelope so the report
reads consistently:

```
### [<TYPE>] <title>
- Evidence: <session>@<ts>; <session>@<ts> (+N more)
- Proposal: <the concrete artifact or a tight draft / diff>
- Payoff: <what it saves — time, tokens, corrections, reliability>
- Effort: trivial | small | moderate
- Confidence: high | medium | low
- Status: proposed
```

`<TYPE>` is one of: RULE, HOOK, SKILL, TOOL, FRICTION (diagnosis only). Sort the report by
payoff-to-effort, best first.

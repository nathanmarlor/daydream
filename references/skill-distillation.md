# Skill distillation

Turn recurring, judgment-bearing workflows into reusable skills. A good skill candidate is a
multi-step task the user has done several times, where *how* to do it well is non-obvious and
involves real decisions (not a fixed mechanical sequence — that is a tool, see
`tool-extraction.md`).

## What qualifies

- Appears across **3+ sessions** (use `repeated_instructions` and `tool_sequences` as leads,
  then confirm in the cache).
- Has a stable shape: recognizable trigger, a method that works, a definition of done.
- Benefits from guidance — there are pitfalls, an order that matters, or conventions to honor.

If a workflow is fully deterministic with no judgment, it is a *tool*, not a skill. If it is a
one-liner the model already does well, it is neither — skip it.

## Patch before you create

This is the most important rule, borrowed from self-improving-skills practice: a new skill is a
last resort. In order of preference:

1. **Patch an existing skill** — extend its instructions or add an example. Cheapest, keeps the
   skill library small.
2. **Add a reference file** to an existing skill rather than bloating its SKILL.md.
3. **Create a new skill** only when no existing one is a reasonable home.

Skill sprawl is its own friction: every skill's description sits in context every session, so a
pile of thin, overlapping skills taxes every future run. Fewer, sharper skills win.

## Drafting a new skill

Follow the skill-creator conventions:

- **Frontmatter:** `name` (kebab-case) and `description` are required. Make the description
  *pushy* and context-rich — list concrete trigger phrases — because skills tend to undertrigger.
  Allowed frontmatter keys: `name`, `description`, `license`, `allowed-tools`, `metadata`,
  `compatibility`.
- **Body:** imperative voice, under ~500 lines. Explain *why* steps matter instead of stacking
  bare "MUST"s. Put deterministic/repetitive work in `scripts/`, docs in `references/`, output
  templates in `assets/`.
- **Provenance:** in `metadata`, note that daydream generated it and from which date's
  reflection, so its origin is traceable.

## Validate before installing

If the skill-creator skill is available, validate with its checker before proposing install:

```bash
python <skill-creator>/scripts/quick_validate.py <path-to-new-skill>
```

It enforces exactly one `SKILL.md` at the root, valid frontmatter, kebab-case name, and only
allowed keys. Fix anything it flags before showing the user.

## Safety on edits

Before modifying an installed skill: snapshot it to `~/.daydream/backups/`, make the change,
re-validate, and roll back automatically if validation fails. Show the user the diff and get a
yes before anything is written to their skills directory.

## Output shape per skill proposal

```
### Skill: <name>  (NEW | PATCH <existing>)
- Workflow: <what recurring task this captures>
- Evidence: <session>@<ts>; <session>@<ts> (+N more)
- Action: patch <file> / create new skill at <path>
- Draft: <link to drafted SKILL.md, or inline diff for a patch>
- Payoff: <what friction this removes>
- Confidence: high | medium | low
```

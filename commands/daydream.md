---
description: Reflect over recent Claude Code sessions and propose durable improvements
argument-hint: "[--days N] [--project substr]"
---

Invoke the **daydream** skill to run an offline reflection pass over my Claude Code history.

Arguments (optional): $ARGUMENTS

Follow the skill's loop:

1. Run the deterministic prep and show me the corpus summary first — confirm scope before
   anything expensive: `python scripts/daydream.py prep --summary $ARGUMENTS`
2. On my OK, normalize, redact, and extract signals: `python scripts/daydream.py prep $ARGUMENTS`
3. Reflect through the five lenses, grounding every finding in at least two dated citations.
4. Give me a prioritized, copy-pasteable report — best payoff-to-effort first.
5. Apply only what I approve, patch-first, with a backup and validation.
6. Record the run to the learnings log so next time is smarter.

Default the window to 14 days if I didn't pass one.

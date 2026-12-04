---
description: Arm whiplash for a long task (plan-driven, won't stop until done)
argument-hint: <goal> [--verify "<test command>"] [--explore]
---

Use the `whiplash` skill for this task.

1. Arm the Stop hook for this project by running:
   `python3 "${CLAUDE_PLUGIN_ROOT}/skills/whiplash/scripts/whiplash.py" init $ARGUMENTS`
   If the user gave no `--verify`, pick the project's real test/build command if one is obvious and re-run `init` with `--verify "<cmd>"`.
   Add `--explore` when the goal is open-ended (research, "find the best approach", optimisation
   with no fixed finish line).
2. Follow the whiplash protocol from the skill: write `.whiplash/PLAN.md`, then work through it without stopping until you can end with `<whiplash>DONE</whiplash>`.

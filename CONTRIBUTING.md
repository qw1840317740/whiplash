# Contributing

Thanks for helping agents finish what they start.

## Ground rules

- **Stdlib only.** `skills/whiplash/scripts/whiplash.py` must stay a single file with no dependencies,
  so people can drop it anywhere.
- **Fail open.** If the hook can't decide, it must let the agent stop, never trap it.
- **Stay compatible with both agents.** Claude Code and Codex share the Stop hook protocol
  (`decision: "block"` + `reason` on stdout, exit 0). Don't depend on fields only one of them sends
  without a fallback.

## Dev loop

```bash
python3 -m unittest discover -s tests -v
```

```bash
claude --plugin-dir . -p "…"
```

Tests drive the real script as a subprocess, the same way the agents call it. Add a test for every
behaviour change.

## Before adding a feature

Show that it changes outcomes. `benchmarks/` has a task with a hidden holdout score. Compare against a plain
prompt, and prefer removing things that make no difference.

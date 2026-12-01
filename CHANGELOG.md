# Changelog

## 0.2.0

Driven by open issues in similar tools (Ralph Loop, Codex early-stop reports, `/goal`):

- **Session isolation**: a task is bound to the agent session that armed it
  (`CLAUDE_CODE_SESSION_ID` / `CODEX_THREAD_ID`). Tasks armed from a terminal are claimed by the
  first session that is actually working on them. Other sessions in the repo are never hijacked.
- **Compaction-proof**: new SessionStart hook (`compact|resume`) re-injects goal, open items and rules
- **Announce-then-stop detection**: "Next, I'll…" endings without a tool call get a specific nudge
  (English and Chinese), as do Chinese permission questions
- **Anti-tamper**: agents can't run `off` or swap an existing `--verify` gate (`--force` is logged and
  reported); deleted test files block DONE until explained in NOTES.md
- **Loud failures**: an unreadable state file or internal error lets the stop through *and* says why
- `--max-minutes` wall-clock budget, `--notify` command on done/blocked/gave-up
- Hook command falls back from `python3` to `python`; Codex `commandWindows` entries
- Guidance to carry on with independent items when one fails

## 0.1.0

- First release: `whiplash` skill, `/whip` command, Stop hook for Claude Code and Codex
- Verified DONE (plan checklist + `--verify` command), concrete-question BLOCKED exit
- Stall detection with "change approach" advice and give-up threshold; nudge cap
- `whiplash.py loop` outer loop for multi-session runs

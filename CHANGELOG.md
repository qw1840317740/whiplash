# Changelog

## 0.4.0

A [benchmark](benchmarks/README.md) showed no benefit from most of whiplash, so most of it is gone. The script went from 1053 to about 420 lines and the skill from 130 to about 25.

### Removed (breaking)
- Explore mode, PLAN.md checklist, NOTES.md directions, the `DONE` marker, `done-check`, `on`, `--notify`, `--no-blocked`, `--session`, `--force`, stall tuning and the deleted-tests check.
- Auto-arming from phrases like "keep trying", and the `WHIPLASH_AUTO*` variables. Use `/whip` or ask for whiplash.

### Changed
- `--verify` is required. Passing it is the only way to finish.
- `BLOCKED` is sent back twice before it is accepted, and is no longer advertised in every message. In tests, agents used it to declare a reachable target impossible.
- A time limit of 180 minutes and a cap of 30 failed checks by default.
- `loop` needs a verify command and runs it itself between sessions.

### Fixed
- Waiting for a background job no longer counts as stopping early.
- The notice that a background job finished no longer counts as a human reply (it reset the limits).

## 0.3.0

Fixes "it still did a bit and stopped" on open-ended tasks.

### Added
- **Auto-arm from your own words.** A `UserPromptSubmit` hook spots "keep trying / don't stop / different directions / until it works" (English and Chinese) and arms whiplash in explore mode for the current session, inside git repos only. `WHIPLASH_AUTO=0` disables it; `WHIPLASH_AUTO_MIN_DIRECTIONS`, `WHIPLASH_AUTO_MIN_MINUTES` and `WHIPLASH_AUTO_MAX_MINUTES` tune the defaults.
- **Explore mode** (`init --explore --min-directions N --min-minutes M`). DONE needs a passing `--verify`, or N directions logged under `## Directions` in NOTES.md plus M minutes of work. Early stops are sent back with suggestions for genuinely different directions.
- `whiplash off` / `停止鞭策` and `whiplash status` typed as chat messages are handled by the hook and never reach the agent.
- A reply from the human resets the nudge and stall counters.
- The previous task's PLAN/NOTES are archived to `.whiplash/archive/` when a new task auto-arms.
- README: cloud session (claude.ai/code) install via the environment setup script, and an "It still stopped early" FAQ.

## 0.2.1

- Codex: installing straight from GitHub (`codex plugin marketplace add qw1840317740/whiplash`,
  `codex plugin add whiplash@whiplash`) verified end to end with Codex CLI 0.172. The Stop hook
  blocks an early stop and accepts a verified DONE; an unrelated session is left alone.
- Fix: an unowned task is claimed only on real evidence of working on it. Codex lists installed
  skill descriptions in every session's prompt, so "whiplash" in a transcript no longer counts.
- README: Codex install section, and a prompt for letting the agent install whiplash itself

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

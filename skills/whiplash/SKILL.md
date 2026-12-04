---
name: whiplash
description: Work protocol for long, hard, or open-ended tasks (building an app or feature end to end, large refactors, migrations, debugging until green, "keep going until it works", "keep trying different directions", 一直尝试/不要停). Use when the user asks you to finish something big autonomously, says you keep stopping early, or invokes /whip. Sets up a checklist in .whiplash/PLAN.md and a Stop hook that refuses to let the turn end until the plan is done and verified, or a real blocker needs the human.
---

# whiplash: finish the job

You tend to stop long tasks too early: after one milestone, after a summary, to ask
"shall I continue?", or when a step gets hard. This protocol removes those exits.
A Stop hook enforces it: while `.whiplash/state.json` is active, any attempt to end
your turn without a valid marker is rejected and you get told what is left.

## 1. Arm it (once per task)

```bash
python3 <plugin-or-skill-dir>/scripts/whiplash.py init "<one-line goal>" --verify "<command that proves it works>"
```

- `<plugin-or-skill-dir>` is `${CLAUDE_PLUGIN_ROOT}/skills/whiplash` when installed as a plugin; otherwise
  this skill's own directory (it contains `scripts/whiplash.py`).
- `--verify` should be the real gate: test suite, build, linter, an e2e script. If the
  project has none, write a small check script as an early plan step and set it later
  with `whiplash.py init --verify "..."` (re-running `init` keeps the plan).
- This creates `.whiplash/PLAN.md`, `.whiplash/NOTES.md`, and adds `.whiplash/` to
  `.git/info/exclude`.

### It may already be armed

If the user's message asked you to keep going ("keep trying", "一直尝试", "different directions"),
the prompt hook has already armed whiplash in **explore mode** and told you so. Don't run `init`
again; start writing the plan.

### Explore mode (open-ended tasks)

For research and "find the best approach" work there is no natural finish line, so a short plan
that you check off is not the end. In explore mode (`init --explore`, or auto-armed):

- Put candidate directions in PLAN.md as `- [ ]` items, and add new ones as you learn.
- Log **every direction you actually tried** as one line under `## Directions` in
  `.whiplash/NOTES.md`: what you did, the result, and your verdict.
- DONE is accepted when a direction passes the `--verify` command, or once you have logged at
  least `min_directions` directions **and** spent `min_minutes`. Until then, finishing a
  write-up just gets you sent back with a request to try something genuinely different.
- When you run low on ideas: invert an assumption, change the data or time window, use a
  different method or metric, attack the strongest objection to your best result, look for the
  mechanism behind it, or test out of sample.

## 2. Write the plan before coding

Edit `.whiplash/PLAN.md`:

- **Definition of done**: concrete, checkable conditions. "Works" is not one; "`npm test`
  passes and `curl localhost:3000/api/todos` returns the seeded items" is.
- **Plan**: small steps, each roughly 15-60 minutes of work, as `- [ ]` items, in order.
  Hard or vague goals especially need decomposing: if you cannot say what the first
  command is, the step is too big - split it.
- Add items whenever you discover work. Never delete an unfinished item to look done;
  mark it `- [x] ~~item~~ (dropped: reason)`.

## 3. Work loop

Repeat until done:

1. Take the first unchecked item.
2. Do it, then check it for real: run the code, the test, the build.
3. Mark it `- [x]` in PLAN.md. Put anything a fresh session would need (decisions, gotchas,
   dead ends, current hypothesis) in `.whiplash/NOTES.md` - keep it short.
4. Move straight on to the next item. No progress reports in between.

Rules:

- **Don't ask permission for routine steps.** Choosing a library, naming, file layout,
  fixing a failing test, adding a missing dependency: decide, note the decision in
  NOTES.md, continue.
- **A summary is not an ending.** Mid-task recaps for the user are unnecessary; the plan
  file is the progress report.
- **Difficulty is not a blocker.** When stuck, change tactics rather than stopping:
  reproduce minimally, read the actual source and logs, add instrumentation, bisect,
  search docs, try a simpler design, or split the item. Record each failed approach in
  NOTES.md so you do not repeat it.
- **One failure doesn't end the task.** If an item fails or is stuck, write what happened in
  NOTES.md, then move on to items that don't depend on it. Come back later with fresh ideas.
- **Say it, then do it in the same turn.** Never end a message with "Next I'll…". Make the
  tool call instead.
- **Keep the gate honest.** Don't delete or weaken tests to get green. If removing a test file
  is genuinely right, list it in NOTES.md under "Removed tests" with the reason. Don't run
  `whiplash.py off` or change an existing `--verify` command. Ask with BLOCKED instead.
- **Context running low?** Make sure PLAN.md and NOTES.md are current. After compaction a
  hook reminds you of the task, and a new session (or `whiplash.py loop`) resumes from those
  files alone.

## 4. Ending the turn - only two legal exits

End your final message with exactly one of:

```
<whiplash>DONE</whiplash>
```
Only when every PLAN item is checked and you have run the verification yourself. The hook
re-checks: unchecked items or a failing `--verify` command reject the stop and send you
back with the failure output.

```
<whiplash>BLOCKED: <the specific question or missing resource></whiplash>
```
Only for things you truly cannot resolve: credentials or access you lack, a product
decision with real trade-offs the user must own, an irreversible or outward-facing action
that needs consent, hardware you cannot reach. State the question so the user can answer
in one line, and list what you already tried. "This is hard" or "should I continue?" is
not a blocker.

Anything else (stopping silently, ending with a question, ending with a summary) gets
blocked, and you will be prompted with the next unchecked items. Repeated stops with no
change to the repo or plan trigger a "change your approach" warning, and eventually the
hook gives up and lets the session end, so spinning in place only wastes time.

## The human's controls

The user can type `whiplash off` (or `停止鞭策`) to disarm and `whiplash status` to check
progress. Those messages are handled by the hook and never reach you.

## Commands

```bash
python3 scripts/whiplash.py status         # progress, nudge counters
python3 scripts/whiplash.py done-check     # would DONE be accepted right now?
python3 scripts/whiplash.py off | on       # human only: disarm / re-arm the hook here
python3 scripts/whiplash.py loop --agent claude|codex --max-rounds 10 -- <agent args>
                                           # outer loop: fresh headless sessions until DONE/BLOCKED
```

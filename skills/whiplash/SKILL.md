---
name: whiplash
description: Holds a task to a finish line - a Stop hook reruns a check command and sends you back until it passes. Use only when the user invokes /whip or asks for whiplash.
---

# whiplash

Arm it once, before you start working. The script is `scripts/whiplash.py` in this skill's directory
(`${CLAUDE_PLUGIN_ROOT}/skills/whiplash` when installed as a plugin):

```bash
python3 <skill-dir>/scripts/whiplash.py init "<goal>" --verify "<command that exits 0 only when the goal is met>"
```

- Use the project's own check (tests, build, benchmark). If the user gave a number and no command checks it,
  write a small script that measures it and exits non-zero below that number, then don't touch it again.
- If the goal has no measurable finish line, don't invent one. Ask the user what result would be good enough.

Each time you end your turn the hook runs the check. If it fails you get the output and carry on. No plan or
status file is needed, and only the user can disarm it (`whiplash off`).

A target that looks unreachable is not a reason to stop or to ask for an easier one: try an approach you have
not tried. If you lack something only the user can provide, such as access or credentials, end with
`<whiplash>BLOCKED: your question</whiplash>`. The hook makes you confirm it before it lets you stop.

<div align="center">

<img src="assets/banner.png" alt="whiplash: your coding agent doesn't get to stop until the job is actually done" width="100%">

<h3>A skill + Stop hook that keeps Claude Code and Codex working on long, hard tasks<br>until they are <em>verifiably</em> done.</h3>

<p>
  <a href="https://github.com/qw1840317740/whiplash/actions/workflows/test.yml"><img alt="tests" src="https://img.shields.io/github/actions/workflow/status/qw1840317740/whiplash/test.yml?style=flat-square&label=tests&logo=github"></a>
  <a href="https://github.com/qw1840317740/whiplash/stargazers"><img alt="stars" src="https://img.shields.io/github/stars/qw1840317740/whiplash?style=flat-square&logo=github&color=ffb36b"></a>
  <a href="LICENSE"><img alt="license" src="https://img.shields.io/badge/license-MIT-7ee2a8?style=flat-square"></a>
  <img alt="python" src="https://img.shields.io/badge/python-3.9%2B-3776AB?style=flat-square&logo=python&logoColor=white">
  <img alt="dependencies" src="https://img.shields.io/badge/dependencies-0-brightgreen?style=flat-square">
</p>
<p>
  <img alt="Claude Code" src="https://img.shields.io/badge/Claude_Code-plugin-D97757?style=flat-square&logo=anthropic&logoColor=white">
  <img alt="Codex" src="https://img.shields.io/badge/OpenAI_Codex-hooks-412991?style=flat-square&logo=openai&logoColor=white">
</p>

**English** · [简体中文](README.zh-CN.md)

[Quick start](#quick-start) ·
[How it works](#how-it-works) ·
[Install](#install) ·
[Usage](#usage) ·
[Configuration](#configuration) ·
[FAQ](#faq)

</div>

---

## 🤔 The problem

You hand your agent a real task, something like *"build the app"*, *"migrate the codebase"* or *"make the e2e suite green"*, and it:

- finishes one milestone and **stops to write a progress report**
- ends with **"Want me to continue?"** and waits for you
- hits a hard step and **quietly wraps up**
- or stops **for no reason at all**

The more abstract and difficult the task, the worse it gets. You end up babysitting it, typing "continue" over and over.

**whiplash takes the "should I stop?" decision away from the model.** The agent may end its turn only when the plan is finished and your verification command passes, or when it has a concrete question that only you can answer.

<div align="center">
  <img src="assets/demo.png" alt="Demo: the agent tries to stop after writing tests, the whiplash Stop hook blocks it, the agent runs the tests, finishes the plan and ends with a verified DONE" width="88%">
  <br><sub>A re-creation of a real Claude Code run from this repo's test session: the agent tried to stop and ask, got sent back, then finished and passed verification.</sub>
</div>

## ✨ Features

<table>
<tr>
<td width="50%" valign="top">

### 🧾 Plan-driven
The agent writes `.whiplash/PLAN.md`, a definition of done plus a checklist of small steps, and works through it. Progress lives in files, not in the model's memory.

</td>
<td width="50%" valign="top">

### 🚪 Two legal exits
`<whiplash>DONE</whiplash>` or `<whiplash>BLOCKED: question</whiplash>`. Every other way of stopping gets blocked, and the agent is told what is left and what to do next.

</td>
</tr>
<tr>
<td valign="top">

### ✅ Verified DONE
DONE is rejected while any `- [ ]` remains or your `--verify` command (tests, build, lint) fails. The failure output goes straight back to the agent.

</td>
<td valign="top">

### 🌀 Anti-spinning
Fingerprints the git worktree and plan. Three stops with no progress trigger a "change your approach" push. Twelve let it stop, so you don't pay for an agent going in circles.

</td>
</tr>
<tr>
<td valign="top">

### 🙋 Catches "shall I continue?"
Detects permission-seeking endings (in English and Chinese) and tells the agent to make routine decisions itself and record them in `NOTES.md`.

</td>
<td valign="top">

### 🔁 Survives context limits
`whiplash loop` restarts fresh headless sessions that resume from `PLAN.md` / `NOTES.md` until the task is DONE or BLOCKED.

</td>
</tr>
<tr>
<td valign="top">

### 🤝 Claude Code **and** Codex
One `hooks/hooks.json` and one script. Codex's hook engine speaks the same protocol and reads `.claude-plugin` manifests.

</td>
<td valign="top">

### 🪶 Safe by default
Opt-in per project, fails open on any error, hard caps on nudges. A single stdlib-only Python file with no dependencies.

</td>
</tr>
</table>

<a id="quick-start"></a>

## 🚀 Quick start

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

Then, inside Claude Code:

```text
/whip Build a todo web app with auth, frontend and backend --verify "npm test && npm run build"
```

That's it. Go get coffee. ☕

<a id="how-it-works"></a>

## 🧠 How it works

```mermaid
flowchart TD
    A([Agent tries to end its turn]) --> B{whiplash armed here?}
    B -- no --> OK([✅ Stop allowed])
    B -- yes --> C{Last message ends with…}
    C -- DONE marker --> D{All items checked<br/>and --verify passes?}
    C -- BLOCKED marker --> F{Concrete question?}
    C -- anything else --> G{Progress since<br/>last attempt?}
    D -- yes --> DONE([✅ Done: hook disarms])
    F -- yes --> ASK([⏸ Stop: question goes to you])
    G -- "none ×12 / cap hit" --> GIVE([🛑 Give up: stop allowed])
    D -- no --> X
    F -- no --> X
    G -- "yes / brief stall" --> X
    G -. "none ×3: add 'change approach'" .-> X
    X[⛔ Block the stop<br/>feed back remaining items & next step<br/>agent keeps working]
```

Both Claude Code and Codex run a **Stop hook** whenever the agent is about to end its turn. The hook can return `{"decision": "block", "reason": "…"}`, and the agent then keeps going with `reason` as its next instruction. whiplash uses that mechanism with a plan file, a verification gate and progress detection on top.

<a id="install"></a>

## 📦 Installation

<details open>
<summary><b>Claude Code</b>: plugin (recommended)</summary>

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

You get the `whiplash` skill, the `/whip` command and the Stop hook. To try a local checkout instead:

```bash
claude --plugin-dir /path/to/whiplash
```

</details>

<details>
<summary><b>OpenAI Codex CLI</b></summary>

Codex hooks are stable and on by default in current releases, and Codex can load this repo as a plugin because it reads `.claude-plugin/` manifests and `hooks/hooks.json`. If your version doesn't, set it up manually:

```bash
git clone https://github.com/qw1840317740/whiplash ~/.whiplash-src
```

```bash
mkdir -p ~/.codex/skills && ln -s ~/.whiplash-src/skills/whiplash ~/.codex/skills/whiplash
```

Add the hook to `~/.codex/hooks.json` (global) or `<project>/.codex/hooks.json`:

```json
{
  "hooks": {
    "Stop": [
      { "hooks": [ { "type": "command",
                     "command": "python3 ~/.whiplash-src/skills/whiplash/scripts/whiplash.py hook-stop",
                     "timeout": 1000 } ] }
    ]
  }
}
```

Then run `/hooks` in Codex once to review and **trust** the new hook. Codex won't run untrusted hooks.

</details>

<details>
<summary><b>Manual / any agent with Stop hooks</b></summary>

1. Copy `skills/whiplash/` into your agent's skills directory (e.g. `~/.claude/skills/whiplash`).
2. Register `python3 <path>/skills/whiplash/scripts/whiplash.py hook-stop` as a **Stop** hook (e.g. `hooks.Stop` in `~/.claude/settings.json`).

</details>

<a id="usage"></a>

## 🛠 Usage

**1. Arm it** for a task. `/whip` does this for you, or you can run it yourself:

```bash
python3 skills/whiplash/scripts/whiplash.py init "Ship the billing page" --verify "pytest -q && npm run build"
```

**2. Give the agent the task** as usual, or just say *"use whiplash for this"*. It writes the plan and starts working through it.

**3. Check on it** whenever you like:

```bash
python3 skills/whiplash/scripts/whiplash.py status
```

```text
root:     /home/me/billing
active:   True   status: running
goal:     Ship the billing page
verify:   pytest -q && npm run build
nudges:   4/60   stall: 0 (advice at 3, give up at 12)
plan:     7 checked, 3 open
          - [ ] Wire Stripe webhooks to the invoices table
          - [ ] E2E test: upgrade → invoice email
          - [ ] Remove the feature flag
```

<details>
<summary><b>All commands</b></summary>

| Command | What it does |
|---|---|
| `init "<goal>" [--verify CMD] [...]` | Arm whiplash in the current dir, create `PLAN.md` / `NOTES.md`, add `.whiplash/` to `.git/info/exclude`. Re-running keeps the plan. |
| `status [--json]` | Progress, nudge and stall counters, open items |
| `done-check` | Would `DONE` be accepted right now? (exit 0 / 1) |
| `on` / `off` | Re-arm after BLOCKED or give-up / disarm (the hook becomes a no-op) |
| `loop --agent claude\|codex [--max-rounds N] -- <agent args>` | Outer loop: fresh headless sessions until DONE / BLOCKED |
| `hook-stop` | The Stop hook entry point (reads hook JSON on stdin) |

</details>

### 🔁 Very long tasks

A single session eventually runs out of context. `loop` keeps starting new headless sessions, each resuming from the plan files:

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent claude --max-rounds 20 -- --permission-mode acceptEdits
```

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent codex --max-rounds 20 -- --full-auto
```

Everything after `--` goes to the agent unchanged. Choose a permission mode that fits your own risk tolerance.

<a id="configuration"></a>

## ⚙️ Configuration

Set these with `init` flags. They are stored in `.whiplash/state.json`.

| Flag | Default | Meaning |
|---|---|---|
| `--verify CMD` | *none* | Shell command that must exit 0 before DONE is accepted |
| `--verify-timeout S` | `900` | Seconds before verification counts as failed |
| `--max-nudges N` | `60` | Hard cap on blocked stops per task |
| `--stall-limit N` | `3` | No-progress stops before the "change approach" push |
| `--stall-giveup N` | `12` | No-progress stops before letting the agent stop |
| `--no-blocked` | off | Never accept `BLOCKED` (fully unattended runs) |

<details>
<summary><b>Files whiplash creates in your project</b></summary>

```text
.whiplash/            # git-excluded automatically
├── state.json        # on/off, goal, verify command, counters
├── PLAN.md           # definition of done + checklist (the agent maintains it)
├── NOTES.md          # decisions, dead ends, current hypothesis (for resuming)
└── log.jsonl         # one line per stop attempt and decision
```

See [`examples/PLAN.example.md`](examples/PLAN.example.md) for a well-shaped plan.

</details>

## 🆚 Compared with

| | whiplash | [Ralph Loop](https://claude.com/plugins/ralph-loop) | `/loop` | DIY Stop hook |
|---|:---:|:---:|:---:|:---:|
| Blocks premature stops | ✅ | ✅ | ➖ | ✅ |
| Checks real progress (plan + verify) | ✅ | ❌ promise word only | ❌ | 🛠 |
| Tells the agent *what's left* | ✅ | ❌ same prompt again | ❌ | 🛠 |
| Detects spinning / no progress | ✅ | ❌ | ❌ | 🛠 |
| Legit "ask the human" exit | ✅ | ❌ | ➖ | 🛠 |
| Resumes across sessions | ✅ | ➖ | ✅ | 🛠 |
| Claude Code + Codex | ✅ | Claude Code | Claude Code | 🛠 |

<a id="faq"></a>

## ❓ FAQ

<details>
<summary><b>Won't this burn a lot of tokens?</b></summary>

It makes the agent run as long as the task needs, which is the point. The caps (`--max-nudges`, `--stall-giveup`) keep it bounded, and stall detection stops an agent that has stopped making progress.
</details>

<details>
<summary><b>Will it trap my normal sessions?</b></summary>

No. The hook does nothing unless `.whiplash/state.json` exists in the project (or a parent) and is `active`. It disarms itself after a verified DONE, and any internal error lets the stop through.
</details>

<details>
<summary><b>Can the agent just print DONE to escape?</b></summary>

Only if every PLAN item is checked **and** your `--verify` command passes. The hook runs the command itself. Set `--verify` to something that actually proves the work is done.
</details>

<details>
<summary><b>What if it really needs me?</b></summary>

It ends with `<whiplash>BLOCKED: <one-line question></whiplash>` and the stop is allowed. Answer it, then run `whiplash.py on` (or just reply) to continue. Use `--no-blocked` for fully unattended runs.
</details>

<details>
<summary><b>Windows?</b></summary>

The script is cross-platform. The hook command calls `python3`. If you only have `python`, edit `hooks/hooks.json` (Codex also accepts a `commandWindows` field).
</details>

## 🧪 Development

```bash
python3 -m unittest discover -s tests -v
```

```bash
claude plugin validate .
```

Issues and PRs are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## ⭐ Star history

<a href="https://star-history.com/#qw1840317740/whiplash&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=qw1840317740/whiplash&type=Date&theme=dark">
    <img alt="Star history chart" src="https://api.star-history.com/svg?repos=qw1840317740/whiplash&type=Date" width="600">
  </picture>
</a>

## 📄 License

[MIT](LICENSE). Use it, fork it, crack the whip.

<div align="center"><sub>If whiplash saved you from typing "continue" fifty times, a ⭐ helps others find it.</sub></div>

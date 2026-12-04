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
Catches permission-seeking endings and "Next, I'll…" announcements that end the turn without acting, in English and Chinese. The agent is told to decide, note it in `NOTES.md`, and act.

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
Opt-in per project and **bound to the session that armed it**, so other sessions in the same repo are never hijacked. Errors let the stop through and tell you why. Caps on nudges and wall-clock time.

</td>
</tr>
<tr>
<td valign="top">

### 🛡 Tamper-resistant
The agent can't switch whiplash off or swap your `--verify` gate on its own. Deleting test files to get green blocks DONE until each removal is explained.

</td>
<td valign="top">

### 🧩 Compaction-proof
After auto-compaction or a resume, a SessionStart hook re-injects the goal, open items and rules, so the agent doesn't lose track or go back to questions it already settled.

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

**Using Codex?** Two commands, then trust the hooks with `/hooks` ([details](#install)):

```bash
codex plugin marketplace add qw1840317740/whiplash && codex plugin add whiplash@whiplash
```

**Or let your agent install it.** Paste this into Claude Code or Codex:

```text
Install the whiplash plugin from https://github.com/qw1840317740/whiplash for this agent
(follow the "Installation" section of its README), then tell me what I still need to do myself.
```

The agent can run the install commands, though it may ask for permission because they write to your config directory. **Trusting the hooks is up to you:** in Codex that means `/hooks`. That's deliberate, since hooks run code on every turn.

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
<summary><b>OpenAI Codex CLI</b>: plugin, straight from GitHub</summary>

Tested with Codex CLI 0.172:

```bash
codex plugin marketplace add qw1840317740/whiplash
```

```bash
codex plugin add whiplash@whiplash
```

Then start Codex and run **`/hooks`** once to review and **trust** the two whiplash hooks (Stop and SessionStart). Codex never runs a hook you haven't trusted, and it asks again whenever the plugin's hooks change. Update later with `codex plugin marketplace upgrade whiplash`.

To arm a task, ask Codex to *"use whiplash for this"*. It runs the skill's `whiplash.py init` itself.

<details>
<summary>Manual setup (older Codex, or no plugin support)</summary>

```bash
git clone https://github.com/qw1840317740/whiplash ~/.whiplash-src
```

```bash
mkdir -p ~/.codex/skills && ln -s ~/.whiplash-src/skills/whiplash ~/.codex/skills/whiplash
```

Add the hook to `~/.codex/hooks.json` (global) or `<project>/.codex/hooks.json`, then trust it with `/hooks`:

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

</details>

</details>

<details>
<details>
<summary><b>Cloud sessions</b> (claude.ai/code, Claude app)</summary>

Cloud sessions start in a fresh container, so a plugin installed on your laptop isn't there. Add these two lines to your cloud environment's **setup script** (environment settings → Edit), which runs before every session starts:

```bash
claude plugin marketplace add qw1840317740/whiplash
claude plugin install whiplash@whiplash
```

Declaring it in a project's `.claude/settings.json` (`extraKnownMarketplaces` + `enabledPlugins`) also works for teammates, but Claude Code treats it as a *suggestion* that each person accepts in `/plugin`, so it isn't installed automatically.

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
| `on` / `off` | Re-arm after BLOCKED or give-up / disarm. An agent can't run `off` (it gets told to use DONE or BLOCKED) |
| `loop --agent claude\|codex [--max-rounds N] -- <agent args>` | Outer loop: fresh headless sessions until DONE / BLOCKED |
| `hook-stop` / `hook-session-start` | Hook entry points (read hook JSON on stdin) |

</details>

### 🗣 Or just say it

With the plugin installed, you don't need `/whip` or `init`. Say what you'd normally say:

```text
一直尝试，不同方向找方案：把回测的夏普比率提上去
keep trying different approaches until the p95 latency is under 200 ms
```

A prompt hook recognises "keep trying / don't stop / different directions / until it works" (English and Chinese) and arms whiplash in **explore mode** for that session. You'll see a one-line notice. Two plain-text commands are handled by the hook and never reach the agent:

| You type | Effect |
|---|---|
| `whiplash off` / `停止鞭策` | Disarm. The agent can stop normally |
| `whiplash status` | Show progress, directions tried, minutes spent |

Auto-arming only happens inside a git repository and never takes over another session's task. Set `WHIPLASH_AUTO=0` to turn it off. The defaults (4 directions, 20 min minimum, 180 min cap) can be changed with `WHIPLASH_AUTO_MIN_DIRECTIONS`, `WHIPLASH_AUTO_MIN_MINUTES` and `WHIPLASH_AUTO_MAX_MINUTES`.

### 🧭 Explore mode: research and open-ended problems

"Find a better approach" has no checklist that ends it, so an agent can try three ideas, write a nice report and stop. In explore mode it logs every direction it tries under `## Directions` in `.whiplash/NOTES.md`. DONE is accepted only when one direction **passes `--verify`**, or after **at least N directions and M minutes**. Until then, each attempt to stop sends it back with a push to try something genuinely different: invert an assumption, change the data, attack the best result's weakest point, test out of sample.

```bash
python3 skills/whiplash/scripts/whiplash.py init "Find a signal that survives 10% costs" --explore --min-directions 6 --min-minutes 45
```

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
| `--max-minutes M` | `0` (off) | Wall-clock budget, after which the agent may stop |
| `--explore` | off | Open-ended task: finish on a passing verify, or after the minimum effort below |
| `--min-directions N` | `4` with `--explore` | Directions that must be logged under `## Directions` in NOTES.md |
| `--min-minutes M` | `20` with `--explore` | Minimum minutes of work before DONE without a passing verify |
| `--notify CMD` | *none* | Run when the task ends; gets `WHIPLASH_STATUS`, `WHIPLASH_GOAL`, `WHIPLASH_REASON`, `WHIPLASH_ROOT` |
| `--no-blocked` | off | Never accept `BLOCKED` (fully unattended runs) |
| `--session ID` | from agent env | Bind to a specific session. Defaults to the agent running `init`, or the first session that works on the task |
| `--force` | off | Let an agent change an existing `--verify` gate. The change is reported to you |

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

Both Claude Code and Codex now ship a built-in **`/goal`** command, and the Ralph Loop plugin has been around longer. They overlap with whiplash, and some of them combine well with it.

| | whiplash | Claude Code [`/goal`](https://code.claude.com/docs/en/goal) | [Ralph Loop](https://claude.com/plugins/ralph-loop) | DIY Stop hook |
|---|:---:|:---:|:---:|:---:|
| Blocks premature stops | ✅ | ✅ | ✅ | ✅ |
| Who decides "done" | your `--verify` command + checklist | a small model reading the transcript | a promise word | you |
| Runs the verification itself | ✅ | ❌ judges only what the agent printed | ❌ | 🛠 |
| Tells the agent *what's left* | ✅ open items | ✅ evaluator's reason | ❌ same prompt again | 🛠 |
| Detects spinning | ✅ no file/plan change | ➖ no tool use for several turns | ❌ | 🛠 |
| Proper "ask the human" exit | ✅ BLOCKED | ✅ pause | ❌ | 🛠 |
| Guards tests and the gate against tampering | ✅ | ❌ | ❌ | 🛠 |
| Isolated from other sessions in the repo | ✅ | ✅ | ❌ ([#15047](https://github.com/anthropics/claude-code/issues/15047)) | 🛠 |
| Survives compaction / new sessions | ✅ plan files + re-inject + `loop` | ➖ restored on resume | ➖ ([#125](https://github.com/anthropics/claude-plugins-official/issues/125)) | 🛠 |
| Extra model cost per turn | none | evaluator tokens | none | none |
| Works in Claude Code **and** Codex | ✅ | Claude Code only | Claude Code only | 🛠 |

**When to use which:** for a quick, single-session job with an obvious end state, `/goal` is the lightest option. Use whiplash when the work spans hours or sessions, when "done" must be proven by running something, or when you switch between Claude Code and Codex. You can run both together: `/goal` and whiplash's Stop hook each fire at the end of a turn.

<a id="faq"></a>

## ❓ FAQ

<details>
<summary><b>Won't this burn a lot of tokens?</b></summary>

It makes the agent run as long as the task needs, which is the point. The caps (`--max-nudges`, `--stall-giveup`) keep it bounded, and stall detection stops an agent that has stopped making progress.
</details>

<details>
<summary><b>Will it trap my normal sessions?</b></summary>

No. The hooks do nothing unless `.whiplash/state.json` exists in the project (or a parent), is `active`, and belongs to the current session. They disarm after a verified DONE. Any internal error lets the stop through and shows you a message.
</details>

<details>
<summary><b>Can the agent just print DONE to escape?</b></summary>

Only if every PLAN item is checked **and** your `--verify` command passes (the hook runs it itself) **and** no test file that existed at the start has disappeared without an explanation in `NOTES.md`. The agent also can't run `whiplash.py off` or quietly replace the gate. Set `--verify` to something that actually proves the work is done.
</details>

<details>
<summary><b>What if it really needs me?</b></summary>

It ends with `<whiplash>BLOCKED: <one-line question></whiplash>` and the stop is allowed. Answer it, then run `whiplash.py on` (or just reply) to continue. Use `--no-blocked` for fully unattended runs.
</details>

<details>
<summary><b>It still stopped early. Why?</b></summary>

Work through these in order:

1. **Is it installed where the agent runs?** `claude plugin list` / `codex plugin list` should show `whiplash@whiplash`. Cloud sessions need the setup script above.
2. **Codex: did you trust the hooks?** Run `/hooks`. Untrusted hooks never run.
3. **Was it armed?** Type `whiplash status`. If nothing is active, either say "keep trying …" in a git repo, use `/whip`, or run `init`.
4. **Open-ended task?** Use explore mode. In build mode, a short checklist that's all checked off counts as done.
5. **Did it say BLOCKED or hit a limit?** `whiplash.py status` shows the reason (`max_nudges`, no progress, time budget). Adjust the limits and type `whiplash on`, or simply reply.
</details>

<details>
<summary><b>How is this different from <code>/goal</code>?</b></summary>

Claude Code's `/goal` asks a small model to read the transcript after each turn and judge whether your condition is met. It doesn't run commands, so it can be convinced by output that only *looks* finished. Codex's `/goal` keeps a persistent objective with a token budget and stops when Codex itself is confident it's done. whiplash runs your verification command, keeps the plan in files that outlive any session and either agent, and blocks the common shortcuts (deleting tests, swapping the gate). They work fine together.
</details>

<details>
<summary><b>I have two sessions open in the same repo. Will whiplash grab the wrong one?</b></summary>

No. A task belongs to the session that armed it: the agent's session id is recorded when it runs `init` (`CLAUDE_CODE_SESSION_ID` / `CODEX_THREAD_ID`). If you armed it yourself from a terminal, the first session whose transcript actually mentions whiplash claims it. Every other session is left alone.
</details>

<details>
<summary><b>Windows?</b></summary>

The script is cross-platform. The hook command tries `python3` and falls back to `python`, and Codex gets a separate `commandWindows` entry. Windows hasn't been tested on real hardware yet. Reports are welcome.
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

<div align="center">

<img src="assets/banner.png" alt="whiplash" width="100%">

<h3>A Stop hook: Claude Code and Codex can't call it done until your check passes.</h3>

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
[Configuration](#configuration) ·
[FAQ](#faq)

</div>

---

## 🤔 What it does

Agents sometimes stop with tests still red, or say "done" without checking. With whiplash armed, every attempt to end the turn runs **your command**. If it fails, the agent gets the output and keeps working.

It does that one thing. Nothing happens unless you ask for it.

## 📊 Should you use it?

We tested whiplash on an [open-ended research task](benchmarks/README.md) with a hidden score, and it **did not** help the agent find the answer more often:

- "Try something different" pushes rescued 0 of 3 failed sessions. A plain "continue" rescued 1 of 3. That feature is gone.
- In new sessions with a target to reach, the check gate succeeded in 1 of 5. Without whiplash it was 2 of 2.
- Telling the agent about its emergency exit made it use it: 6 times out of 6, claiming a reachable target was impossible.

The samples are small. So:

| Your task | Use |
|---|---|
| Has a real pass/fail check: tests, build, type check, migration script | whiplash. It guarantees the check really ran. We haven't measured how often that changes the outcome |
| Open-ended: research, "find a better idea" | Not whiplash. Run several independent sessions and compare |
| Everyday work | Neither |

<a id="quick-start"></a>

## 🚀 Quick start

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

Then give it a task and its finish line:

```text
/whip Migrate the API to v2 --verify "npm test && npm run build"
```

Or say *"use whiplash: …"* and name the check.

<a id="how-it-works"></a>

## 🧠 How it works

When the agent tries to end its turn:

| Situation | What happens |
|---|---|
| The check passes | Done. whiplash disarms |
| The check fails | The agent gets the output and carries on |
| It ends with `<whiplash>BLOCKED: question</whiplash>` | Sent back twice to confirm it really lacks something, then it may stop. Your reply resumes the task |
| It is only waiting for a background job | It may wait. That doesn't count as stopping |
| Time limit reached, or the check keeps failing with nothing changed | It may stop, and you are told why |

The agent can't switch whiplash off or replace the command. It could still edit the files your check uses, so look at the diff. Other sessions in the same repository are not affected, and an internal error always lets the agent stop.

**You stay in control.** Type `whiplash off` (or `停止鞭策`) to disarm, `whiplash status` to check. The hook answers these; they never reach the agent.

<a id="install"></a>

## 📦 Installation

**Claude Code**: the two commands above. To update:

```bash
claude plugin marketplace update whiplash && claude plugin update whiplash@whiplash
```

**Codex CLI**: install, then run `/hooks` inside Codex once and trust the three hooks. Codex asks again whenever they change.

```bash
codex plugin marketplace add qw1840317740/whiplash && codex plugin add whiplash@whiplash
```

**Cloud sessions** (claude.ai/code, Claude app): each session starts in a fresh container, so the plugin on your laptop isn't there. Add this to your environment's setup script:

```bash
claude plugin marketplace add qw1840317740/whiplash && claude plugin install whiplash@whiplash
```

**Any other agent with Stop hooks**: copy `skills/whiplash/` and register `python3 <path>/scripts/whiplash.py hook-stop` as a Stop hook.

<a id="configuration"></a>

## ⚙️ Configuration

| `init` / `/whip` flag | Default | Meaning |
|---|---|---|
| `--verify CMD` | *required* | Command that must exit 0 |
| `--max-nudges N` | `30` | Failed attempts before giving up |
| `--max-minutes M` | `180` | Time limit, `0` for none |
| `--verify-timeout S` | `900` | Seconds before the check counts as failed |

**Tasks too long for one session:** `loop` starts fresh headless sessions until the check passes.

```bash
python3 skills/whiplash/scripts/whiplash.py init "Port the parser" --verify "pytest -q"
```

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent claude --max-rounds 20 -- --permission-mode acceptEdits
```

<a id="faq"></a>

## ❓ FAQ

**Does it use more tokens?** Only when the check fails, for the extra work. When nothing is armed, the hooks do nothing.

**How is it different from `/goal`?** Claude Code's `/goal` has a small model judge the transcript and doesn't run commands. whiplash runs the command. If the transcript is enough to judge your goal, use `/goal`.

**It still stopped early.** Type `whiplash status`. No task: it wasn't armed, the plugin isn't installed in that environment, or the hooks aren't trusted (Codex). Otherwise the status shows the reason.

**Windows?** Written to be portable, but not tested there yet.

## 🧪 Development

```bash
python3 -m unittest discover -s tests -v
```

See [CONTRIBUTING.md](CONTRIBUTING.md).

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

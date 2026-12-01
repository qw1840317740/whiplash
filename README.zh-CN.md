<div align="center">

<img src="assets/banner.png" alt="whiplash：任务没有真正完成，agent 就别想停" width="100%">

<h3>一个 Skill + Stop hook，让 Claude Code 和 Codex 在长任务、难任务上<br>一直干到<em>经过验证</em>的完成。</h3>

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

[English](README.md) · **简体中文**

[快速开始](#quick-start) ·
[工作原理](#how-it-works) ·
[安装](#install) ·
[使用](#usage) ·
[配置](#configuration) ·
[常见问题](#faq)

</div>

---

## 🤔 痛点：抽一鞭子动一下

你给 agent 一个真正的任务，比如“把这个应用做出来”“迁移整个代码库”“把 e2e 测试跑绿”，结果它：

- 完成一个里程碑就**停下来写进度汇报**
- 结尾来一句<b>“需要我继续吗？”</b>，然后干等着你
- 遇到稍难的一步就**悄悄收工**
- 甚至**什么问题都没遇到**也擅自停了

任务越抽象、越难，这种情况越频繁。你只能在旁边盯着，一遍遍打“继续”。

**whiplash 把“要不要停”的决定权从模型手里拿走。** 只有在计划全部完成且验证命令通过，或者遇到只有你能回答的具体问题时，agent 才能结束这一轮。

<div align="center">
  <img src="assets/demo.png" alt="演示：agent 写完测试想停下请示，被 whiplash 拦住，随后自己跑测试、勾完清单，验证通过后才结束" width="88%">
  <br><sub>根据本仓库测试时一次真实的 Claude Code 运行还原：agent 想停下请示，被打回去，最终完成并通过验证。</sub>
</div>

## ✨ 特性

<table>
<tr>
<td width="50%" valign="top">

### 🧾 计划驱动
agent 先写 `.whiplash/PLAN.md`，包括完成定义和小粒度清单，再按清单逐项推进。进度存在文件里，而不是模型的记忆里。

</td>
<td width="50%" valign="top">

### 🚪 只有两个合法出口
`<whiplash>DONE</whiplash>` 或 `<whiplash>BLOCKED: 问题</whiplash>`。其他任何停止方式都会被驳回，同时告诉 agent 还剩什么、下一步做什么。

</td>
</tr>
<tr>
<td valign="top">

### ✅ DONE 需要验收
清单里还有 `- [ ]`，或者 `--verify` 命令（测试、构建、lint）失败，DONE 都会被驳回，失败输出直接回传给 agent。

</td>
<td valign="top">

### 🌀 防原地打转
对 git 工作区和计划文件做指纹。连续 3 次没有进展，强制要求换思路；12 次就放它停下，不为空转买单。

</td>
</tr>
<tr>
<td valign="top">

### 🙋 识别“需要我继续吗？”
能识别中英文的请示式结尾，要求它自己做常规决定并记进 `NOTES.md`，然后继续干。

</td>
<td valign="top">

### 🔁 不怕上下文耗尽
`whiplash loop` 会不断开新的 headless 会话，从 `PLAN.md` / `NOTES.md` 接着干，直到 DONE 或 BLOCKED。

</td>
</tr>
<tr>
<td valign="top">

### 🤝 同时支持 Claude Code **和** Codex
一份 `hooks/hooks.json`，一个脚本。Codex 的 hook 引擎协议相同，也能读 `.claude-plugin` 清单。

</td>
<td valign="top">

### 🪶 默认安全
按项目开启，出任何错误都放行，催促次数有硬上限。整个工具就是一个只用标准库的 Python 文件，零依赖。

</td>
</tr>
</table>

<a id="quick-start"></a>

## 🚀 快速开始

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

然后在 Claude Code 里：

```text
/whip 做一个带登录的 todo web 应用，前后端都要 --verify "npm test && npm run build"
```

就这样。去冲杯咖啡吧。☕

<a id="how-it-works"></a>

## 🧠 工作原理

```mermaid
flowchart TD
    A([Agent 想结束这一轮]) --> B{本项目开启了 whiplash？}
    B -- 否 --> OK([✅ 允许停止])
    B -- 是 --> C{最后一条消息结尾是…}
    C -- DONE 标记 --> D{清单全部勾完<br/>且 --verify 通过？}
    C -- BLOCKED 标记 --> F{是具体的问题？}
    C -- 其他 --> G{距上次尝试有进展？}
    D -- 是 --> DONE([✅ 完成，hook 自动关闭])
    F -- 是 --> ASK([⏸ 停下，把问题交给你])
    G -- "连续 12 次没有 / 达到上限" --> GIVE([🛑 放弃，允许停止])
    D -- 否 --> X
    F -- 否 --> X
    G -- "有进展 / 偶尔卡住" --> X
    G -. "连续 3 次没有：附带“换个思路”" .-> X
    X[⛔ 驳回停止<br/>回传剩余事项和下一步<br/>agent 继续干]
```

Claude Code 和 Codex 在 agent 即将结束一轮时都会执行 **Stop hook**。hook 可以返回 `{"decision": "block", "reason": "…"}`，agent 就会把 `reason` 当作下一条指令继续干。whiplash 在这个机制上加了计划文件、验证门禁和进展检测。

<a id="install"></a>

## 📦 安装

<details open>
<summary><b>Claude Code</b>：插件（推荐）</summary>

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

安装后会得到 `whiplash` skill、`/whip` 命令和 Stop hook。想先试用本地代码：

```bash
claude --plugin-dir /path/to/whiplash
```

</details>

<details>
<summary><b>OpenAI Codex CLI</b></summary>

当前版本的 Codex 中，hooks 已稳定并默认开启。Codex 会读取 `.claude-plugin/` 清单和 `hooks/hooks.json`，所以能把本仓库当插件加载。如果你的版本不支持，可以手动配置：

```bash
git clone https://github.com/qw1840317740/whiplash ~/.whiplash-src
```

```bash
mkdir -p ~/.codex/skills && ln -s ~/.whiplash-src/skills/whiplash ~/.codex/skills/whiplash
```

在 `~/.codex/hooks.json`（全局）或 `<项目>/.codex/hooks.json` 中加入：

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

然后在 Codex 里执行一次 `/hooks`，审核并**信任**这个 hook。Codex 不会执行未被信任的 hook。

</details>

<details>
<summary><b>手动安装 / 其他支持 Stop hook 的 agent</b></summary>

1. 把 `skills/whiplash/` 复制到 agent 的 skills 目录（例如 `~/.claude/skills/whiplash`）。
2. 把 `python3 <路径>/skills/whiplash/scripts/whiplash.py hook-stop` 注册为 **Stop** hook（例如写进 `~/.claude/settings.json` 的 `hooks.Stop`）。

</details>

<a id="usage"></a>

## 🛠 使用

**1. 为任务开启 whiplash。** `/whip` 会自动完成这一步，你也可以手动执行：

```bash
python3 skills/whiplash/scripts/whiplash.py init "上线账单页面" --verify "pytest -q && npm run build"
```

**2. 照常给 agent 布置任务**，或者直接说“用 whiplash 做这个”。它会先写计划，再逐项推进。

**3. 随时查看进度：**

```bash
python3 skills/whiplash/scripts/whiplash.py status
```

```text
root:     /home/me/billing
active:   True   status: running
goal:     上线账单页面
verify:   pytest -q && npm run build
nudges:   4/60   stall: 0 (advice at 3, give up at 12)
plan:     7 checked, 3 open
          - [ ] 把 Stripe webhook 接到 invoices 表
          - [ ] E2E 测试：升级 → 发票邮件
          - [ ] 移除 feature flag
```

<details>
<summary><b>全部命令</b></summary>

| 命令 | 作用 |
|---|---|
| `init "<目标>" [--verify CMD] [...]` | 在当前目录开启，生成 `PLAN.md` / `NOTES.md`，并把 `.whiplash/` 加入 `.git/info/exclude`。重复执行会保留已有计划 |
| `status [--json]` | 查看进度、催促次数、停滞计数和未完成项 |
| `done-check` | 现在说 DONE 会不会被接受（退出码 0 / 1） |
| `on` / `off` | BLOCKED 或放弃后重新开启 / 关闭（关闭后 hook 不做任何事） |
| `loop --agent claude\|codex [--max-rounds N] -- <agent 参数>` | 外层循环：不断开新的 headless 会话，直到 DONE / BLOCKED |
| `hook-stop` | Stop hook 入口（从 stdin 读取 hook JSON） |

</details>

### 🔁 超长任务

单个会话的上下文迟早会用完。`loop` 会不断开新的 headless 会话，每次都从计划文件接着干：

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent claude --max-rounds 20 -- --permission-mode acceptEdits
```

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent codex --max-rounds 20 -- --full-auto
```

`--` 之后的参数会原样传给 agent。权限模式请按你自己能接受的风险选择。

<a id="configuration"></a>

## ⚙️ 配置

通过 `init` 的参数设置，保存在 `.whiplash/state.json`。

| 参数 | 默认值 | 含义 |
|---|---|---|
| `--verify CMD` | 无 | 接受 DONE 之前必须以 0 退出的 shell 命令 |
| `--verify-timeout S` | `900` | 验证超过多少秒算失败 |
| `--max-nudges N` | `60` | 每个任务最多驳回多少次停止 |
| `--stall-limit N` | `3` | 连续多少次无进展后要求换思路 |
| `--stall-giveup N` | `12` | 连续多少次无进展后放它停下 |
| `--no-blocked` | 关 | 永不接受 `BLOCKED`（完全无人值守时使用） |

<details>
<summary><b>whiplash 在项目里生成的文件</b></summary>

```text
.whiplash/            # 自动从 git 中排除
├── state.json        # 开关、目标、验证命令、计数器
├── PLAN.md           # 完成定义 + 清单（由 agent 维护）
├── NOTES.md          # 决策、踩过的坑、当前假设（续跑时使用）
└── log.jsonl         # 每次停止尝试及其判定，一行一条
```

一份写得好的计划可以参考 [`examples/PLAN.example.md`](examples/PLAN.example.md)。

</details>

## 🆚 对比

| | whiplash | [Ralph Loop](https://claude.com/plugins/ralph-loop) | `/loop` | 自己写 Stop hook |
|---|:---:|:---:|:---:|:---:|
| 拦截过早停止 | ✅ | ✅ | ➖ | ✅ |
| 检查真实进度（清单 + 验证） | ✅ | ❌ 只看完成词 | ❌ | 🛠 |
| 告诉 agent *还剩什么* | ✅ | ❌ 重复同一个 prompt | ❌ | 🛠 |
| 检测原地打转 / 无进展 | ✅ | ❌ | ❌ | 🛠 |
| 有正当的“问人”出口 | ✅ | ❌ | ➖ | 🛠 |
| 跨会话续跑 | ✅ | ➖ | ✅ | 🛠 |
| Claude Code + Codex | ✅ | 仅 Claude Code | 仅 Claude Code | 🛠 |

<a id="faq"></a>

## ❓ 常见问题

<details>
<summary><b>会不会很费 token？</b></summary>

它会让 agent 一直干到任务需要的长度，这本来就是目的。上限参数（`--max-nudges`、`--stall-giveup`）控制总量，停滞检测会让已经没有进展的 agent 停下。
</details>

<details>
<summary><b>会不会影响我平时的普通会话？</b></summary>

不会。只有项目（或其上级目录）里存在 `.whiplash/state.json` 且处于开启状态时 hook 才起作用。验证通过的 DONE 之后它会自动关闭，内部出任何错误也都会放行。
</details>

<details>
<summary><b>agent 直接输出 DONE 就能逃掉吗？</b></summary>

只有清单全部勾完、**并且** `--verify` 命令通过才行，这个命令由 hook 亲自执行。所以请把 `--verify` 设成真正能证明完成的命令。
</details>

<details>
<summary><b>它真的需要我拍板怎么办？</b></summary>

它会以 `<whiplash>BLOCKED: <一句话的问题></whiplash>` 结尾，这次停止会被放行。你回答之后，执行 `whiplash.py on`（或直接回复它）就能继续。完全无人值守时可以用 `--no-blocked`。
</details>

<details>
<summary><b>支持 Windows 吗？</b></summary>

脚本本身跨平台。hook 命令调用的是 `python3`，如果你的环境里只有 `python`，请修改 `hooks/hooks.json`（Codex 还支持 `commandWindows` 字段）。
</details>

## 🧪 开发

```bash
python3 -m unittest discover -s tests -v
```

```bash
claude plugin validate .
```

欢迎提 Issue 和 PR，参见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## ⭐ Star 趋势

<a href="https://star-history.com/#qw1840317740/whiplash&Date">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=qw1840317740/whiplash&type=Date&theme=dark">
    <img alt="Star 趋势图" src="https://api.star-history.com/svg?repos=qw1840317740/whiplash&type=Date" width="600">
  </picture>
</a>

## 📄 许可证

[MIT](LICENSE)。随便用，随便 fork，尽情挥鞭。

<div align="center"><sub>如果 whiplash 帮你省掉了五十次“继续”，点个 ⭐ 能让更多人找到它。</sub></div>

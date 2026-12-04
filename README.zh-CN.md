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
能识别中英文的请示式结尾，以及“接下来我会……”这种只说不做就结束的情况。要求它自己做决定、记进 `NOTES.md`，然后马上动手。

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
按项目开启，并且**只绑定开启它的那个会话**，同一个仓库里的其他会话不会被劫持。出错时放行并告诉你原因。催促次数和运行时长都可以设上限。

</td>
</tr>
<tr>
<td valign="top">

### 🛡 防作弊
agent 不能自己关掉 whiplash，也不能偷换你的 `--verify` 验证命令。靠删测试文件来“变绿”时，DONE 会被驳回，直到它逐个说明删除理由。

</td>
<td valign="top">

### 🧩 不怕上下文压缩
自动压缩或恢复会话后，SessionStart hook 会重新注入目标、未完成项和规则，agent 不会丢失任务，也不会回头纠结已经解决的问题。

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

**用 Codex？** 两条命令，再用 `/hooks` 信任 hook 即可（[详情](#install)）：

```bash
codex plugin marketplace add qw1840317740/whiplash && codex plugin add whiplash@whiplash
```

**或者让 agent 自己装。** 把下面这段话发给 Claude Code 或 Codex：

```text
请从 https://github.com/qw1840317740/whiplash 为你自己安装 whiplash 插件
（按它 README 里“安装”一节操作），装完告诉我还有哪些步骤需要我亲自完成。
```

agent 可以自己执行安装命令，不过这些命令要写入你的配置目录，它可能会先请求权限。**信任 hook 这一步必须由你来做**，在 Codex 里就是 `/hooks`。这是有意的设计，因为 hook 每一轮都会执行代码。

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
<summary><b>OpenAI Codex CLI</b>：插件，直接从 GitHub 安装</summary>

已在 Codex CLI 0.172 上实测：

```bash
codex plugin marketplace add qw1840317740/whiplash
```

```bash
codex plugin add whiplash@whiplash
```

然后启动 Codex，执行一次 **`/hooks`**，审核并**信任** whiplash 的两个 hook（Stop 和 SessionStart）。Codex 不会执行未被信任的 hook，插件的 hook 有改动时也会要求重新信任。以后升级用 `codex plugin marketplace upgrade whiplash`。

开启任务时，对 Codex 说“用 whiplash 做这个”，它会自己执行 skill 里的 `whiplash.py init`。

<details>
<summary>手动配置（旧版 Codex 或不支持插件时）</summary>

```bash
git clone https://github.com/qw1840317740/whiplash ~/.whiplash-src
```

```bash
mkdir -p ~/.codex/skills && ln -s ~/.whiplash-src/skills/whiplash ~/.codex/skills/whiplash
```

在 `~/.codex/hooks.json`（全局）或 `<项目>/.codex/hooks.json` 中加入下面的配置，然后用 `/hooks` 信任它：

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
<summary><b>云端会话</b>（claude.ai/code、Claude App）</summary>

云端会话每次都在一个全新的容器里启动，你在本机装的插件那里没有。把下面两行加进云端环境的**初始化脚本**（setup script，在环境设置里点 Edit），它会在每次会话启动前运行：

```bash
claude plugin marketplace add qw1840317740/whiplash
claude plugin install whiplash@whiplash
```

也可以在项目的 `.claude/settings.json` 里用 `extraKnownMarketplaces` + `enabledPlugins` 声明，方便团队成员使用。但 Claude Code 只把它当作“推荐”，每个人要在 `/plugin` 里确认一次，不会自动安装。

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
| `on` / `off` | BLOCKED 或放弃后重新开启 / 关闭。agent 自己不能执行 `off`，会被要求改用 DONE 或 BLOCKED |
| `loop --agent claude\|codex [--max-rounds N] -- <agent 参数>` | 外层循环：不断开新的 headless 会话，直到 DONE / BLOCKED |
| `hook-stop` / `hook-session-start` | 两个 hook 的入口（从 stdin 读取 hook JSON） |

</details>

### 🗣 或者直接说

装好插件后，不需要 `/whip` 也不需要 `init`，平时怎么说就怎么说：

```text
一直尝试，不同方向找方案：把回测的夏普比率提上去
keep trying different approaches until the p95 latency is under 200 ms
```

一个在你发消息时运行的 hook 会识别“一直尝试 / 别停 / 不同方向 / 直到跑通 / keep trying”等说法（中英文都支持），自动为当前会话开启**探索模式**，并显示一行提示。下面两条纯文本命令由 hook 直接处理，不会发给 agent：

| 你输入 | 效果 |
|---|---|
| `whiplash off` / `停止鞭策` | 关闭，agent 可以正常停下 |
| `whiplash status` | 查看进度、已尝试的方向数、已用时间 |

只会在 git 仓库里自动开启，也不会接管其他会话的任务。设置环境变量 `WHIPLASH_AUTO=0` 可以关掉自动开启。默认要求（至少 4 个方向、至少 20 分钟、最长 180 分钟）可以用 `WHIPLASH_AUTO_MIN_DIRECTIONS`、`WHIPLASH_AUTO_MIN_MINUTES`、`WHIPLASH_AUTO_MAX_MINUTES` 调整。

### 🧭 探索模式：研究和开放式问题

“找个更好的方案”没有一张做完就算结束的清单，所以 agent 很容易试三个点子、写份漂亮报告就停了。探索模式下，它要把每个尝试过的方向记在 `.whiplash/NOTES.md` 的 `## Directions` 下面。只有某个方向**通过了 `--verify`**，或者**至少试了 N 个方向、用了 M 分钟**，DONE 才会被接受。在此之前每次想停，都会被打回去，并被要求换一个真正不同的方向：推翻一个假设、换数据、攻击当前最好结果的弱点、做样本外检验。

```bash
python3 skills/whiplash/scripts/whiplash.py init "找到扣除 10% 成本后仍有效的信号" --explore --min-directions 6 --min-minutes 45
```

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
| `--max-minutes M` | `0`（不限） | 运行时长上限，超时后允许停止 |
| `--explore` | 关 | 开放式任务：验证通过，或达到下面的最低投入后才算完成 |
| `--min-directions N` | 配合 `--explore` 时为 `4` | NOTES.md 的 `## Directions` 下至少要记录的方向数 |
| `--min-minutes M` | 配合 `--explore` 时为 `20` | 验证未通过时，DONE 之前至少要投入的分钟数 |
| `--notify CMD` | 无 | 任务结束时执行的命令，可读取环境变量 `WHIPLASH_STATUS`、`WHIPLASH_GOAL`、`WHIPLASH_REASON`、`WHIPLASH_ROOT` |
| `--no-blocked` | 关 | 永不接受 `BLOCKED`（完全无人值守时使用） |
| `--session ID` | 取自 agent 环境 | 绑定到指定会话。默认是执行 `init` 的 agent 会话，或第一个真正处理这个任务的会话 |
| `--force` | 关 | 允许 agent 修改已有的 `--verify` 验证命令，修改会报告给你 |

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

Claude Code 和 Codex 现在都内置了 **`/goal`** 命令，Ralph Loop 插件出现得更早。它们和 whiplash 有重叠，其中一些也可以一起用。

| | whiplash | Claude Code [`/goal`](https://code.claude.com/docs/en/goal) | [Ralph Loop](https://claude.com/plugins/ralph-loop) | 自己写 Stop hook |
|---|:---:|:---:|:---:|:---:|
| 拦截过早停止 | ✅ | ✅ | ✅ | ✅ |
| 由谁判定“完成” | 你的 `--verify` 命令 + 清单 | 一个小模型阅读对话记录 | 一个完成暗号 | 你自己 |
| 亲自运行验证命令 | ✅ | ❌ 只看 agent 输出了什么 | ❌ | 🛠 |
| 告诉 agent *还剩什么* | ✅ 未完成项 | ✅ 评估器给出的理由 | ❌ 重复同一个 prompt | 🛠 |
| 检测原地打转 | ✅ 文件和计划都没变化 | ➖ 连续几轮没有调用工具 | ❌ | 🛠 |
| 有正当的“问人”出口 | ✅ BLOCKED | ✅ 暂停 | ❌ | 🛠 |
| 防止删测试、改验证命令 | ✅ | ❌ | ❌ | 🛠 |
| 不干扰同仓库的其他会话 | ✅ | ✅ | ❌（[#15047](https://github.com/anthropics/claude-code/issues/15047)） | 🛠 |
| 跨过上下文压缩 / 新会话 | ✅ 计划文件 + 重新注入 + `loop` | ➖ 恢复会话时还原 | ➖（[#125](https://github.com/anthropics/claude-plugins-official/issues/125)） | 🛠 |
| 每轮额外的模型开销 | 无 | 评估器的 token | 无 | 无 |
| 同时支持 Claude Code **和** Codex | ✅ | 仅 Claude Code | 仅 Claude Code | 🛠 |

**怎么选：** 单个会话、终点很明确的小任务，`/goal` 最轻便。任务要跨几个小时或多个会话、必须真正跑一遍命令才能证明完成、或者你会在 Claude Code 和 Codex 之间切换时，用 whiplash。两者也可以同时开：`/goal` 和 whiplash 的 Stop hook 都在每轮结束时触发。

<a id="faq"></a>

## ❓ 常见问题

<details>
<summary><b>会不会很费 token？</b></summary>

它会让 agent 一直干到任务需要的长度，这本来就是目的。上限参数（`--max-nudges`、`--stall-giveup`）控制总量，停滞检测会让已经没有进展的 agent 停下。
</details>

<details>
<summary><b>会不会影响我平时的普通会话？</b></summary>

不会。只有项目（或其上级目录）里存在 `.whiplash/state.json`、处于开启状态、并且属于当前会话时，hook 才起作用。验证通过的 DONE 之后它会自动关闭。内部出任何错误都会放行，并给你一条提示。
</details>

<details>
<summary><b>agent 直接输出 DONE 就能逃掉吗？</b></summary>

必须同时满足：清单全部勾完，`--verify` 命令通过（由 hook 亲自执行），并且开始时就存在的测试文件没有在 `NOTES.md` 未说明的情况下消失。agent 也不能执行 `whiplash.py off`，或悄悄换掉验证命令。所以请把 `--verify` 设成真正能证明完成的命令。
</details>

<details>
<summary><b>它真的需要我拍板怎么办？</b></summary>

它会以 `<whiplash>BLOCKED: <一句话的问题></whiplash>` 结尾，这次停止会被放行。你回答之后，执行 `whiplash.py on`（或直接回复它）就能继续。完全无人值守时可以用 `--no-blocked`。
</details>

<details>
<summary><b>它还是做一点就停了，为什么？</b></summary>

按顺序排查：

1. **agent 运行的地方装了吗？** `claude plugin list` / `codex plugin list` 里应该能看到 `whiplash@whiplash`。云端会话要用上面说的初始化脚本安装。
2. **Codex：信任 hook 了吗？** 执行 `/hooks`。未被信任的 hook 永远不会运行。
3. **开启了吗？** 输入 `whiplash status`。如果没有生效中的任务：在 git 仓库里说“一直尝试……”，或者用 `/whip`，或者执行 `init`。
4. **是开放式任务吗？** 用探索模式。普通模式下，清单短、全部勾完就算完成。
5. **它是不是报了 BLOCKED，或者触发了上限？** `whiplash.py status` 会显示原因（拦截次数上限、长时间没进展、超时）。调整上限后输入 `whiplash on`，或者直接回复它。
</details>

<details>
<summary><b>和 <code>/goal</code> 有什么区别？</b></summary>

Claude Code 的 `/goal` 在每轮结束后让一个小模型阅读对话记录，判断条件是否满足。它不会执行命令，所以可能被“看起来完成了”的输出骗过。Codex 的 `/goal` 保存一个持久目标并带 token 预算，由 Codex 自己判断有把握完成时停止。whiplash 会亲自运行你的验证命令，把计划保存在不依赖任何会话、也不依赖某个 agent 的文件里，还会拦住常见的偷懒手段（删测试、换验证命令）。它们可以一起用。
</details>

<details>
<summary><b>同一个仓库开了两个会话，whiplash 会抓错吗？</b></summary>

不会。任务属于开启它的那个会话：agent 执行 `init` 时会记录它的会话 ID（`CLAUDE_CODE_SESSION_ID` / `CODEX_THREAD_ID`）。如果是你自己在终端里开启的，则由第一个对话记录里真正提到 whiplash 的会话认领。其他会话一律不受影响。
</details>

<details>
<summary><b>支持 Windows 吗？</b></summary>

脚本本身跨平台。hook 命令会先尝试 `python3`，找不到再用 `python`，Codex 还单独配了 `commandWindows`。目前还没在真实的 Windows 机器上测过，欢迎反馈。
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

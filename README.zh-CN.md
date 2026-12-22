<div align="center">

<img src="assets/banner.png" alt="whiplash" width="100%">

<h3>一个 Stop hook：你的验收命令没通过，Claude Code 和 Codex 就不能说“做完了”。</h3>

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
[配置](#configuration) ·
[常见问题](#faq)

</div>

---

## 🤔 它做什么

agent 有时测试还红着就停了，或者没检查就说“做完了”。开启 whiplash 后，它每次想结束，hook 都会运行**你的命令**。没通过，就把输出交给它，让它继续干。

它只做这一件事。你不主动开启，它什么都不做。

## 📊 该不该用？

我们用一个[带隐藏评分的开放式研究任务](benchmarks/README.md)测过，whiplash **没有**让 agent 更容易找到答案：

- “换个思路再试”的推动话术，3 个失败的会话一个都没救回来；普通的“继续”救回 1 个。这个功能已经删掉。
- 新会话里给定目标分数，用验收门 5 次成功 1 次；不用 whiplash，2 次都成功。
- 告诉 agent 有应急出口，它就会用：6 次全用了，理由都是目标不可能达到，而那个目标其实能达到。

样本都很小。所以：

| 你的任务 | 建议 |
|---|---|
| 有明确的通过/失败检查：测试、构建、类型检查、迁移脚本 | 用 whiplash，它保证检查真的跑过。至于多大程度上能改变结果，我们还没测 |
| 开放式：做研究、“找个更好的方案” | 不要用 whiplash。开几个独立会话，再比较结果 |
| 日常小任务 | 都不需要 |

<a id="quick-start"></a>

## 🚀 快速开始

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

然后给它任务和终点线：

```text
/whip 把 API 迁移到 v2 --verify "npm test && npm run build"
```

也可以直接说“用 whiplash：……”，并说明用什么检查。

<a id="how-it-works"></a>

## 🧠 工作原理

agent 想结束这一轮时：

| 情况 | 处理 |
|---|---|
| 验收通过 | 完成，whiplash 自动关闭 |
| 验收失败 | 把输出交给 agent，让它继续 |
| 以 `<whiplash>BLOCKED: 问题</whiplash>` 结尾 | 先退回两次，确认它真的缺东西，然后才允许停。你回复后任务继续 |
| 只是在等后台任务 | 允许等，不算停 |
| 到了时间上限，或者验收一直失败且没有任何改动 | 允许停，并告诉你原因 |

agent 不能关掉 whiplash，也不能替换验收命令。但它仍然可以改验收用到的文件，所以请看一眼 diff。同一仓库里的其他会话不受影响。whiplash 自己出错时，一律放行。

**控制权在你手里。** 输入 `停止鞭策`（或 `whiplash off`）关闭，输入 `whiplash status` 查看状态。这两条由 hook 直接回答，不会发给 agent。

<a id="install"></a>

## 📦 安装

**Claude Code**：就是上面两条命令。升级：

```bash
claude plugin marketplace update whiplash && claude plugin update whiplash@whiplash
```

**Codex CLI**：安装后在 Codex 里执行一次 `/hooks`，信任三个 hook。hook 有变化时 Codex 会再问一次。

```bash
codex plugin marketplace add qw1840317740/whiplash && codex plugin add whiplash@whiplash
```

**云端会话**（claude.ai/code、Claude App）：每次都是全新容器，你本机装的插件那里没有。把这行加进环境设置里的 setup script：

```bash
claude plugin marketplace add qw1840317740/whiplash && claude plugin install whiplash@whiplash
```

**其他支持 Stop hook 的 agent**：复制 `skills/whiplash/`，把 `python3 <路径>/scripts/whiplash.py hook-stop` 注册为 Stop hook。

<a id="configuration"></a>

## ⚙️ 配置

| `init` / `/whip` 参数 | 默认 | 含义 |
|---|---|---|
| `--verify CMD` | 必填 | 必须以 0 退出的命令 |
| `--max-nudges N` | `30` | 失败多少次后放弃 |
| `--max-minutes M` | `180` | 时间上限，`0` 表示不限 |
| `--verify-timeout S` | `900` | 验收命令超过多少秒算失败 |

**一个会话装不下的任务：** `loop` 会不断启动新的无界面会话，直到验收通过。

```bash
python3 skills/whiplash/scripts/whiplash.py init "移植解析器" --verify "pytest -q"
```

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent claude --max-rounds 20 -- --permission-mode acceptEdits
```

<a id="faq"></a>

## ❓ 常见问题

**会多花 token 吗？** 只有验收失败、需要继续干活时才会。没开启时，hook 什么都不做。

**和 `/goal` 有什么区别？** Claude Code 的 `/goal` 让一个小模型读对话记录来判断，不会运行命令；whiplash 会真的运行。如果看对话记录就能判断目标是否达到，用 `/goal` 就够了。

**它还是早早停了。** 输入 `whiplash status`。如果显示没有任务，可能是没开启、那个环境没装插件，或者 hook 没被信任（Codex）。否则状态里会写明原因。

**支持 Windows 吗？** 代码按跨平台写的，但还没在 Windows 上测过。

## 🧪 开发

```bash
python3 -m unittest discover -s tests -v
```

见 [CONTRIBUTING.md](CONTRIBUTING.md)。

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

# whiplash 🪢

> 抽一鞭子动一下？让 Claude Code / Codex 在长任务、难任务上**一直干到真正完成**。

用 agent 开发软件时常见的毛病：

- 干完一个里程碑就停下来"汇报进度"
- 结尾来一句"需要我继续吗？"然后等你
- 遇到稍难的步骤就收工，甚至没遇到问题也擅自停
- 任务越抽象、越困难，越容易出现

whiplash 由两部分组成，同时支持 **Claude Code** 和 **Codex CLI**：

| 组件 | 作用 |
|---|---|
| **Skill**（`skills/whiplash/SKILL.md`） | 工作协议：先写可验证的"完成定义"和小粒度清单 `.whiplash/PLAN.md`，按清单干，不许中途汇报/请示；卡住时换方法而不是停 |
| **Stop hook**（`skills/whiplash/scripts/whiplash.py hook-stop`） | 强制执行：agent 每次想结束回合都会被检查。只有两种合法出口：`<whiplash>DONE</whiplash>`（清单全勾 + 验证命令通过才放行）或 `<whiplash>BLOCKED: 具体问题</whiplash>`（真正需要人来决策）。其它停止一律驳回，并把"剩下哪几项、下一步做什么"喂回给 agent |

## 和现有方案的区别

| 方案 | 机制 | 局限 |
|---|---|---|
| [Ralph Loop / ralph-wiggum](https://claude.com/plugins/ralph-loop)（Anthropic 官方插件） | Stop hook 把**同一个 prompt**反复喂回去，直到输出约定的完成词或达到迭代上限 | 只看完成词，不检查真实进度；没有"原地打转"检测；仅 Claude Code |
| Claude Code `/loop` | 定时/自定节奏重复执行某个 prompt | 面向轮询类任务，不是"把一个大任务做完" |
| 手写 Stop hook | 自己写 `decision: block` | 每个项目都要重写，容易死循环 |
| **whiplash** | 计划驱动 + 验证门禁 + 停滞检测 + 外层重启循环 | — |

whiplash 的具体做法：

- **DONE 要验收**：PLAN.md 里还有 `- [ ]` 未完成项，或 `--verify` 命令（测试/构建）失败，DONE 会被驳回，失败输出直接回传给 agent。
- **BLOCKED 要有具体问题**：空洞的 BLOCKED 会被驳回；可用 `--no-blocked` 完全禁用。
- **识别"请示式停顿"**：结尾是"需要我继续吗 / should I…"时，额外提示它自己做常规决定、记入 NOTES.md 后继续。
- **停滞检测**：通过 git 工作区 + PLAN/NOTES 指纹判断有没有进展。连续 `stall_limit`(3) 次没变化 → 强制要求换思路（拆小任务、写最小复现、读源码/日志…）；连续 `stall_giveup`(12) 次 → 放它停下，避免烧钱空转。
- **硬上限**：`max_nudges`(60) 次后放行。
- **按项目开关，fail-open**：只有存在 `.whiplash/state.json` 且 `active: true` 时生效；脚本出任何异常都放行，不会把 agent 卡死。
- **跨会话续跑**：所有进度在 `.whiplash/PLAN.md` / `NOTES.md` 里；`whiplash.py loop` 在上下文耗尽或会话结束后自动开新 headless 会话继续。
- 纯 Python 标准库单文件，无依赖。

## 安装

### Claude Code（插件）

```bash
claude plugin marketplace add qw1840317740/whiplash
```

```bash
claude plugin install whiplash@whiplash
```

本地调试：`claude --plugin-dir /path/to/whiplash`

### Codex CLI

Codex 的插件系统兼容 `.claude-plugin/` 清单和 `hooks/hooks.json`，hooks 在当前版本默认开启。两种用法：

**A. 作为插件**：把本仓库作为 marketplace 添加后安装（具体命令以你的 Codex 版本 `/plugins` 为准）。

**B. 手动**（任何版本都适用）：

```bash
git clone https://github.com/qw1840317740/whiplash ~/.whiplash-src
```

```bash
mkdir -p ~/.codex/skills && ln -s ~/.whiplash-src/skills/whiplash ~/.codex/skills/whiplash
```

然后在 `~/.codex/hooks.json`（全局）或 `<项目>/.codex/hooks.json` 中加入：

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

首次使用在 Codex 里运行 `/hooks` 审核并信任该 hook（Codex 要求新 hook 先被信任才会执行）。

> Claude Code 也可以用同样的手动方式：skill 放到 `~/.claude/skills/whiplash`，hook 写进 `~/.claude/settings.json` 的 `hooks.Stop`。

## 使用

在 Claude Code 里：

```
/whip 实现一个带登录的 todo web 应用，前后端都要 --verify "npm test && npm run build"
```

或者直接告诉 agent "用 whiplash 做这个任务"，它会按 skill 执行。也可以自己先在项目根目录开启：

```bash
python3 skills/whiplash/scripts/whiplash.py init "目标一句话" --verify "pytest -q"
```

之后正常给 agent 下任务即可。常用命令：

```bash
python3 skills/whiplash/scripts/whiplash.py status       # 进度、催促次数、停滞计数
python3 skills/whiplash/scripts/whiplash.py done-check   # 现在说 DONE 会不会被接受
python3 skills/whiplash/scripts/whiplash.py off          # 关闭（hook 变成空操作）
python3 skills/whiplash/scripts/whiplash.py on           # 重新开启（BLOCKED 回答后续跑）
```

超长任务（可能撑爆上下文）用外层循环，每轮新开一个 headless 会话，从 PLAN/NOTES 接着干：

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent claude --max-rounds 20 -- --permission-mode acceptEdits
```

```bash
python3 skills/whiplash/scripts/whiplash.py loop --agent codex --max-rounds 20 -- --full-auto
```

`--` 后面的参数原样传给 agent。权限模式请按你自己的安全要求选择。

`init` 可选参数：`--max-nudges N`、`--stall-limit N`、`--stall-giveup N`、`--verify-timeout 秒`、`--no-blocked`。

## 文件

```
.whiplash/            # 每个项目里生成，自动加入 .git/info/exclude
  state.json          # 开关、目标、验证命令、计数器
  PLAN.md             # 完成定义 + 清单（agent 维护）
  NOTES.md            # 决策、坑、当前假设（给新会话续跑用）
  log.jsonl           # 每次 Stop 的判定记录
```

## 实测

在本仓库开发时用 Claude Code 2.1 真实跑过：让它"写完测试文件后给我汇报一下"，它写完测试想停下汇报，被 hook 拦住，接着自己跑测试、勾完清单，输出 DONE，hook 跑了 `--verify` 通过后才放行。

## 开发

```bash
python3 -m unittest discover -s tests -v
```

## 注意

- 这会让 agent 跑得更久、花更多 token。用 `max_nudges` / `stall_giveup` 控制上限。
- hook 只是把"要不要停"的判断从模型手里拿走一部分；**清单写得好不好、验证命令是否真的能证明完成**，决定了最终质量。
- Windows：hook 命令是 `python3`，如果你的环境只有 `python`，请改 `hooks/hooks.json`（Codex 还支持 `commandWindows` 字段）。

MIT License

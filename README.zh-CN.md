# Codex Latency Doctor 中文指南

[English README](README.md) · [真实排查案例](CASE-STUDY.zh-CN.md) · [发布版本](https://github.com/lilinping/codex-latency-doctor/releases)

Codex 半天没动静，是在等回复、跑工具、压缩上下文，还是断线重试？Doctor 从本机记录里找依据。安装本身不会让模型变快，也不会修改配置。项目独立开发，采用 [MIT 许可证](LICENSE)。

**一轮任务跑了二十分钟，下一次怎样少空等？** 请 Doctor 按本地记录找出最长的等待区间，区分工具执行、请求等待、上下文压缩和连接重试。先复用已完成的结果，只改一个影响因素，再用同类任务比较耗时。可从[实际案例](CASE-STUDY.zh-CN.md)开始。

如果想看缓存是否有效，在同一批请求上用缓存输入 token 总数除以输入 token 总数。v0.12.0 不采集服务端缓存计数。缺少计数时只能说明减少了哪些重复输入。

## 长任务按需读取代码

从项目根目录只取下一步需要的定义。例如在本仓库运行

```sh
codex-latency-doctor focus skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py reference
```

脚本可在 `focus` 前加 `--json`。仅在仍完整保留所选定义时，原命令末尾加 `--retained 上次的完整回执值`。路径、文件全部字节和符号顺序一致时只返回短确认。有变更就重新返回全部所选定义。压缩、截断、换对话或不确定时省略该选项重新取齐。单有回执无法证明上下文仍在。

仅支持当前目录下不超过 1 MiB 的普通 UTF-8 .py 文件，用无软链的相对路径指定一个或多个唯一顶层函数或类。失败退出 2，不返回部分源码。依赖、调用方和最新作业回执单独核查，必要时直接检查原文件。输出可能含私有源码。Doctor 不执行或保存目标源码。返回量减少不能证明压缩次数或耗时下降。

## 第一次用，三步就够

1. **新开一个 Codex 聊天，直接复制这句：**
   ```text
   $codex-latency-doctor:codex-latency-doctor 最近一小时 Codex 卡过。只查本机日志：当时在等什么？给我证据和下一步，不改配置，不重跑任务。
   ```
   如果技能列表里找不到 Doctor，先按[两行命令安装插件](#安装默认自动更新的技能)，再开一个新聊天发同一句。不需要另装命令行工具。
2. **看卡在哪。** 工具慢，就看原任务的输出。如果是断线，把那条聊天的本地链接交给 Doctor，问“刚才那一轮到底完成没有？”。
3. **只接着做没完成的事。** 如果查不出写入或发布是否成功，先去原处核对，再决定要不要重试；已经完成就不用再做。

### v0.12.0 能帮你判断什么？

| 遇到的问题 | 能查到什么 |
| --- | --- |
| 一次聊天提示了好几次重连 | 按轮次归并重试，区分额度用尽与服务暂时繁忙。只有任务确实因容量问题停下且记录匹配时，才可能给出离线备选；不会自动换模型或重跑。 |
| 很久没看到文字 | 分开看工具耗时、等待响应头、上下文压缩；Mac 还能对照休眠和唤醒时间。没有记录就说不知道。 |
| 改过了，但没觉得快 | 用相近条件下的本机报告做前后对比，成功任务的用时与失败次数分开看。收到响应头不等于屏幕上出现了第一句话。 |
| 同样的上下文反复发送或读取 | 复用已经确认的结果，只补没完成的部分。少发重复文字有用，但**不能证明服务端命中缓存**。[怎么核算](#输入缓存到底有没有命中) |

### 前后对比：到底改善了什么？

| 观察条件 | 改前 → 改后 | 可以得出的结论 |
| --- | --- | --- |
| 同一台 Mac，清理启动失败的工具注册项；短时观察不同短任务，非受控测速 | 短请求约 8 秒 → 约 9–12 秒；相关启动报错不再出现 | 重复报错消失，但这些任务**没有变快**。[匿名案例](CASE-STUDY.zh-CN.md) |
| [公开命令行测试](tests/test_comparison.py)：两份合成报告各覆盖不重叠的 1 小时，各有 4 个配对样本 | 等待响应头的中位数 12.5 秒 → 9.0 秒（少 3.5 秒） | 验证差值算法，**不是用户实测提速**。[怎么比较自己的任务](#对比优化前后) |

要衡量自己的效果，用同一模型、推理档和相近的起始上下文重做同一类只读任务，记下多久看见第一句话、最后有没有完成、尝试了几次。条件不同就不下提速结论。

### 输入缓存到底有没有命中？

可以直接问 Doctor：**“这次重复发了什么？没有实际输入量和已缓存量，就说命中率未知。”** 复用上轮结果、查到历史对话，都不等于服务端命中缓存。v0.12.0 不采集服务端 `cached_input_tokens` 计数。

如果已有可比请求的用量记录，**输入 token 命中占比 = 已缓存输入总数 ÷ 输入总数**。分母包含已缓存部分，不取逐次百分比的平均值。还要看未缓存 token 的绝对数；冷启动、压缩后的第一轮、常规续作分开比较。缺少计数或总输入为零，结论都是**未知**，不是 0%。

### 固定规则只发一次

准备三个 UTF-8 文件。把可信固定规则放入 `rules.md`，首轮目标与必要上下文放入 `first.md`，完整变更放入 `change.md`。普通聊天直接补充变化即可。

```sh
codex-latency-doctor prompt --rules rules.md --task first.md
codex-latency-doctor prompt --follow-up retained --task change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

仅当调用方已知原会话保留必要前文且规则未变时，才使用 `--follow-up retained`。裸参数会报错退出，不输出正文。状态未知、会话重置或规则变化时，用 `--rules` 传入最新规则和完整任务。

前两条命令会输出私密正文，由调用方传入对话。工具不发送请求，也不保存或核实会话。新会话、无状态请求、规则丢失或交接不确定时用第一条，附上最新规则和完整的简短任务说明。只有原会话仍保留规则与必要上下文时才用第二条。变化放在固定前缀之后，保留新约束、决定和必要证据。

第三条只输出计数。若规则为 `Keep tests`，变更为 `Fix typo`，文件末尾均无换行，重发规则与仅发变更分别为 **20 和 8 个 UTF-8 字节**。前者含两个换行，不计 JSON 封装。服务端命中率、费用和耗时变化仍未知。

`--task -` 从标准输入读取。每份文本最多 1 MiB，去除 BOM，统一为 LF。仅在执行端本来就会从相同目录读取同一版本文件时使用 `--task-ref 文件相对路径`。引用会包含路径，后续读取不计入字节差。未加 `--compare` 时，全局 `--json` 会输出含可信规则和用户任务的消息正文，避免记录私密输出。

## 还在重连，或者用完没感觉变快？

**先查实际运行的版本。** 在这份仓库根目录执行：

```sh
python3 -E -S -B skills/codex-latency-doctor/scripts/doctor.py --version
python3 -E -S -B skills/codex-latency-doctor/scripts/doctor.py reconnect THREAD_ID --hours 1
```

Windows PowerShell 把 `python3` 换成 `py -3`。把 `THREAD_ID` 换成聊天 UUID 或本地 `codex://threads/UUID` 链接。使用插件时，直接运行已安装技能中 `scripts/doctor.py` 的绝对路径；独立 CLI 另查 `codex-latency-doctor --version`。v0.12.0 安装包和技能均显示 **turn-outcomes-v1**。单纯安装不会改动 Codex，也不会自动加速。

**先看原轮结果，再决定要不要继续。** 命令只读这条对话的本地运行日志和轮次索引元数据，不读聊天正文、不联网、不改配置、不重启、不重放命令。需要结构化输出时，在子命令前加 `--json`，用 `--limit 25` 最多查 25 个受影响轮次。命令成功只表示扫描完成。

| 看到什么 | 下一步 |
| --- | --- |
| 三行重试，一轮受影响，收到了响应头，但仍是 `unverified` | 响应头不代表任务已完成。先核对原任务，尤其是写入或发布回执，别重复提交。 |
| `completed` | 索引确认同一轮在最后一次异常后完成。先找原结果，界面是否恢复、外部操作是否成功仍需另验。 |
| `failed` 或 `interrupted` | 保留最后已完成步骤，先检查不确定的副作用，再只补缺失部分。 |
| `rate_limit` 或 `capacity` | 优先检查限流、容量和服务端等待提示，不凭外层断流提示改代理。 |
| `request_transport` 或 `stream_transport` | 核对故障时的实际线路和休眠唤醒记录。之后的 HTTPS 探测无法证明流式连接已恢复。 |
| 缺记录、无法归属、扫描截断或时间矛盾 | 核对 Codex 目录和时段。自定义日志库和 SQLite 目录可能不在扫描范围内，零记录不代表没有断线。 |

**怎么判断有没有用？** 保持模型、推理强度、工具组合和起始上下文近似，选同类只读任务，另记第一次可见输出的耗时。用纯 UUID 执行 `--json review THREAD_ID --limit 25`，看 `page_latency`：失败和中断单列，成功轮次仅统计本页有效客户端耗时。对比不能重复计算同一轮。P90 按最近秩法计算，少于 10 个有效样本不显示。即使响应头中位数更快，只要失败增加或长尾变慢，就不能据此承诺提速。[判定细节](skills/codex-latency-doctor/references/recovery.md#reconnect-evidence)。

容量不足时先核实原任务回执。将下方 MODEL 和 EFFORT 换成原模型和推理强度，离线查询备选。目录匹配无法确认实时容量。命令不会改设置或提交任务。

`codex-latency-doctor --json nearby --error server_overloaded --model MODEL --effort EFFORT --input text`

## 安装教程

推荐通过 Codex 插件市场安装技能，自动跟随本仓库的 `main` 分支。单独使用 CLI 时，下方命令安装已发布的 v0.12.0 wheel。

支持 Windows 10/11、macOS 和 Linux。需要 Python 3.11 或以上版本。先核对版本。

- **Windows PowerShell** 运行 `py -3 --version`。如果没有 `py` 启动器，运行 `python --version`，确认版本后将安装命令中的 `py -3` 换成 `python`。
- **macOS 和 Linux** 运行 `python3 --version`。如果系统解释器较旧，使用已安装的新版本，例如 `python3.12`。

如果还没有符合要求的解释器，安装后重新打开终端。[Python 官方下载](https://www.python.org/downloads/)

### 安装默认自动更新的技能

使用支持 `codex plugin marketplace` 的 Codex，并确保可以调用 Git。在 Windows PowerShell、macOS 或 Linux 终端执行以下两行一次。桌面版用户也可以把两行一起发给 Codex，请它在本机执行并验证安装。

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
```

以后启动 Codex 时，宿主会在后台检查这个 Git 市场并更新已安装的技能。离线时可以继续使用本机缓存。运行 `codex plugin list --marketplace lilinping-tools --json` 可查看版本，确认 `installed` 和 `enabled` 都为 `true`，且 `marketplaceSource.sourceType` 为 `git`。需要立即刷新时运行 `codex plugin marketplace upgrade lilinping-tools`。

新建聊天，输入 `$` 选中技能，也可以直接输入完整名称。诊断程序使用本机已有的 Python。

```text
$codex-latency-doctor:codex-latency-doctor 只读排查最近 24 小时的卡顿，给出日志覆盖情况、可能卡在哪一步，以及下一项验证。
```

**从旧版迁移。** `$skill-installer` 安装的是一次性副本，安装地址中写 `main` 也一样。先执行上面的两条市场安装命令，在新聊天确认能选到新版，再把旧的 `skills/codex-latency-doctor` 文件夹移到 Codex 的 `skills` 目录之外作为备份。Codex 默认目录为用户主目录下的 `.codex`，自定义位置以 `CODEX_HOME` 为准。保存过旧目录绝对路径的提示词可改用上面的技能全名。

**固定版本。** 需要固定在 v0.12.0 或使用尚无插件功能的 Codex 时，在聊天里运行下面的指令。此方式保留固定副本，技能名为 `$codex-latency-doctor`。

```text
$skill-installer 请从 https://github.com/lilinping/codex-latency-doctor/tree/v0.12.0/skills/codex-latency-doctor 安装技能
```

### Windows PowerShell 安装 CLI

在自己有写权限的目录中执行以下命令。后续 PowerShell 示例也从这个目录运行。

如果 Codex 运行在 WSL 中，请在该 WSL 发行版里按 Linux 步骤安装和诊断。Windows 原生 Codex 在 PowerShell 中诊断。

```powershell
py -3 -m venv .venv
$doctorPython = '.\.venv\Scripts\python.exe'
& $doctorPython -m pip install 'https://github.com/lilinping/codex-latency-doctor/releases/download/v0.12.0/codex_latency_doctor-0.12.0-py3-none-any.whl'
& $doctorPython -m codex_latency_doctor --version
& $doctorPython -m codex_latency_doctor audit --hours 24
```

直接调用虚拟环境中的 `python.exe` 无需激活虚拟环境，也无需修改 PowerShell 执行策略。新开 PowerShell 窗口时，先回到安装目录并重新设置上面的 `$doctorPython`。

### macOS 和 Linux 安装 CLI

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install 'https://github.com/lilinping/codex-latency-doctor/releases/download/v0.12.0/codex_latency_doctor-0.12.0-py3-none-any.whl'
codex-latency-doctor --version
codex-latency-doctor audit --hours 24
```

## 使用教程

### 找出一次卡顿可能发生在哪一步

1. 记录卡顿的大致时间。立即执行 `audit --hours 1`，或者用 `--hours` 选择覆盖问题时段的范围，取值 1 至 168 小时。先看 `logs.status`、最旧的扫描记录和 `truncated`。如果实际数据覆盖不到该时段，后续只能给出有限结论。
2. 对照配置值、运行时压缩阈值、自动压缩次数及耗时，再看模型重试和错误。模型步骤到 HTTP 响应头的计时包含本地准备和可能的重试，截止于首次成功收到响应头，后续流式输出需另查。已结束的工具调用有单独的计时。
3. 怀疑网络时运行 `network --samples 3 --compare-direct`。默认线路使用 curl 继承的代理环境，对照线路绕过 curl 代理。两者仍可能受到系统 VPN 影响。HTTP `401` 说明探测收到了响应，真实模型请求和流式稳定性需要另测。在 macOS 上还可参考睡眠和唤醒附近的错误。

### 界面显示「正在重新连接 1/5」

先按出现时间查 `audit`。`model_retry_rows_by_reason` 区分发送失败、响应流传输中断、模型容量和限流，WebSocket 与 SSE 的错误有单独计数。对照同一轮的后续响应和工具结果，确认执行到了哪一步。有副作用的操作如果结果不明，先查实际状态再决定是否重试。

macOS 可以运行 `codex-latency-doctor network --samples 3 --compare-direct --compare-macos-proxy`。第三条线路显式经过系统固定 HTTPS 代理，独立于 curl 继承的代理。它是可用性对照，PAC、自动发现和按目标地址选路需单独核查。直连失败、系统代理成功时，以实际客户端线路和流式日志为依据；普通 HTTPS 成功只能说明采样时线路可达。如果断流紧邻休眠或唤醒，再核对 Codex 运行时的防闲置休眠状态。

如果长任务跨越了已确认的休眠区间，可在接通电源、保持开盖时，用 `caffeinate -s -t 1800` 做一次最多 30 分钟的对照。它在到时或按 Ctrl+C 时释放临时防休眠断言。对照时看同类任务的断流、压缩耗时及是否从上一步续跑。

所有命令默认使用 `CODEX_HOME` 指定的目录，未设置时使用用户主目录下的 `.codex`。全局参数 `--codex-home` 和 `--json` 写在子命令前。下例中的路径请换成实际 Codex 目录。

```powershell
& $doctorPython -m codex_latency_doctor --codex-home 'D:\Codex Data' --json audit --hours 24
& $doctorPython -m codex_latency_doctor network --samples 3 --compare-direct
```

```sh
codex-latency-doctor --codex-home '/path/to/codex-home' --json audit --hours 24
codex-latency-doctor network --samples 3 --compare-direct
```

### 对比不同聊天的上下文

`audit` 汇总所选 Codex 目录中的运行日志。`tasks` 按聊天查看上下文观测值，可以单独查看交互聊天或后台任务。

已安装技能时，可以直接在 Codex 聊天中发送这条指令。

```text
$codex-latency-doctor:codex-latency-doctor 对比最近 24 小时的交互聊天和后台任务。列出各组的日志覆盖、上下文峰值、压缩阈值和自动压缩请求数。
```

```powershell
& $doctorPython -m codex_latency_doctor tasks --hours 24 --scope interactive --limit 10
& $doctorPython -m codex_latency_doctor tasks --hours 24 --scope background --limit 10
```

```sh
codex-latency-doctor tasks --hours 24 --scope interactive --limit 10
codex-latency-doctor tasks --hours 24 --scope background --limit 10
```

| 先看什么 | 怎么读 |
| --- | --- |
| 覆盖情况 | 查看实际扫描时段、是否截断、匹配的聊天数以及显示的条数。`--limit` 只控制显示条数。来源无法分类时，用 `--scope all` 将其纳入查看。 |
| 压缩阈值和完整上下文窗口 | 阈值是当前上下文计量范围下的压缩触发条件。完整窗口是模型或运行时支持的容量。同一聊天若出现多个观测值，应先确认是否换过模型或配置。 |
| 采样峰值和自动压缩请求数 | 峰值来自日志采样。只有同一条日志同时提供阈值和用量时，才可统计超阈值样本。自动压缩请求数来自识别到的记录，缺少样本时视为未知。 |

`task_…` 仅用于当前报告。对照时选同类聊天，并记录可复查的任务结果、配置和负载。`tasks` 的上下文统计无法识别具体读取了哪些记忆。需要判断是否更快时，再比较下面的耗时和长尾指标。

上下文压缩或换到新聊天后，沿用上一步已核实的产物，从待办步骤继续。输入和目标状态未变时，复用近期的证据。需要跟进运行中的任务直至完成时，先限时等待状态变化或新输出，再查询。排查时若状态相同且已无可推进的检查，就结束本次排查。

### 压缩后总是重读文件或旧图

**市场技能和捆绑 CLI 从 0.8.0 起支持按任务取用记忆。** 有当前对话、交接和项目证据就直接执行。确实缺一项历史决定时，可以用项目目录和任务关键词找到候选对话，用户无需提供旧对话名称或链接。用户举例描述一类问题时，按这类行为定位原因。已经验过的文件和截图可以沿用原结论。

```sh
codex-latency-doctor --json related --project "/项目工作目录" 租期 库存
codex-latency-doctor apply --use-memories off --dry-run
codex-latency-doctor apply --use-memories off
```

通过市场安装时，macOS/Linux 用 `python3 -B "<技能目录>/scripts/doctor.py"`，Windows 用 `py -3 -B "<技能目录>/scripts/doctor.py"`，后接示例中的参数。`related` 只匹配该工作目录里的对话标题和名称，要求包含所有关键词。唯一命中才返回对话 ID，再核对与缺失事实有关的轮次。多个命中时可用已知线索缩小范围，无命中就结束这次检索。交接已够用就跳过此命令。

配置命令可关闭选定 Codex 目录中新对话自动载入共享记忆的行为。已有聊天、生成记忆和定向查证都保留。应用后运行 `verify`，再看新对话的初始上下文。已有聊天可能仍含旧内容。用返回的备份 ID 执行 `rollback` 可恢复原配置。安装或更新技能本身不会改这项设置。需要其他技能也按此方式执行时，可在用户级 `AGENTS.md` 写入“先用本轮目标、当前交接和项目证据；仅在缺少影响下一步的历史事实时，按项目和任务线索定位对应轮次”。

用 `review THREAD_ID` 可以核查实际行为。`memory_reads.global_index_commands` 是本轮可识别的全局索引读取命令数，`compactions_with_early_index_read` 是恢复后前两条 Shell 命令内读取它的压缩次数。只在文字里提到路径、读取项目自己的同名文件均排除。索引字段不足时显示 `null`。

**主分支技能**的 `adjacent_single_read_repeats` 统计同一工作目录内连续出现的相同单项读取动作。连续三条这样的 Shell 命令记为两次重复；遇到不同命令或上下文压缩就重新计数。证据不足时为 `null`。相同操作不代表输出相同，先确认两次读取之间有没有变化，再决定能否省略。

通过 `harness` 可以让 Codex 在聊天压缩或恢复时收到一条简短提示，直接执行交接中尚未完成的一步。已验收的截图沿用原结论，出现新复现、相关改动或用户要求时再打开。提交结果不明时先查回执。普通工具调用和新聊天启动不执行这个钩子。

```text
$codex-latency-doctor:codex-latency-doctor 预览并安装恢复提示，检查本机登记情况。
```

CLI 可依次运行 `codex-latency-doctor harness install --dry-run`、`codex-latency-doctor harness install` 和 `codex-latency-doctor harness status`。Windows 使用上文的 `& $doctorPython -m codex_latency_doctor` 加同样的参数。看到 `registered` 表示登记成功。首次使用时，按所在界面审阅这条钩子。

- **Codex 桌面版**　打开「设置」→「钩子」，在「来自配置」中选择「用户配置」。展开 `SessionStart`，找到 **Codex Latency Doctor recovery**，核对匹配器为 `compact|resume` 后，点击该条的「信任」。列表为空时可点「重新加载钩子」。
- **Codex 终端版**　在终端运行 `codex`。启动时若出现 **Hooks need review**，选 **Review hooks**。如果已进入输入框，输入 `/hooks` 并回车。在事件列表选中 `SessionStart` 并回车，再选中 **Codex Latency Doctor recovery**。详情底部显示 `t trust` 时，按 `t` 信任这一条。

卸载用 `harness remove`。实际效果看下次恢复后的第一项工具调用是否推进待办。[设计依据与验收示例](skills/codex-latency-doctor/references/recovery.md)

例如，同一构建的回归测试已通过，模拟器却在键盘交互验收时断开。保留已通过的结果，重连后只补验键盘交互。如果中途换了构建，再复核受改动影响的测试。

### 只查一条慢对话

运行 `codex-latency-doctor --json review THREAD_ID`，把 `THREAD_ID` 换成 `codex://threads/` 后面的 ID。粘贴整条链接可能返回 `not_indexed`。PowerShell 使用上文的 `& $doctorPython -m codex_latency_doctor` 加同样参数。

**没看到卡顿的那一轮？** 首次最多显示最近 5 个已结束轮次。只要 `older_turns_omitted` 为真，即使 `has_more` 为假，也还有更早的轮次。要看倒数第 6 轮，运行 `codex-latency-doctor --json review THREAD_ID --limit 6`，不要加 `--after`。最多取 25 轮，更早的轮次按下方说明查它结束时所在的自然周。

`--after CURSOR` 只查后来结束的轮次。传入该对话上次返回的 `next_cursor`，若 `has_more` 为真就继续取。成功返回空页表示当前索引没有新增。`current_segment` 只覆盖当前续跑分段，换段后原游标失效。

记录的耗时属于整轮。命令、压缩、看图和显式睡眠的次数不能说明各项耗时，也不能证明提速。判断是否重复看旧图，要核对看图前后的操作。

排查两天内的频繁压缩时，把 `audit` 和 `tasks` 的窗口设为 `--hours 48`。分别看开轮前和执行中触发的请求、压缩接口的 HTTP 状态和配对耗时。同一次压缩可能记录多条 HTTP 响应，配对耗时也可能包含休眠。结合压缩前最后一个已完成步骤和压缩后的实际动作判断是否重做或漏掉验收。不同模型或任务的阈值可能不同，调参前先选同模型、同计量范围的长任务做对照。

### 复盘指定自然周

从 Codex 对话链接复制 ID，日期可以填目标周内的任意一天。例如，复盘 2026 年 11 月 23 日至 29 日时，先运行第一条命令。若返回 `has_more: true`，把这一页的 `next_cursor` 填入第二条的 `CURSOR`，继续取下一页。

```sh
codex-latency-doctor --json review THREAD_ID --week 2026-11-23
codex-latency-doctor --json review THREAD_ID --week 2026-11-23 --after CURSOR
```

按运行命令的电脑所在时区，从周一零点算到下周一零点之前。第一页从当周最早结束的轮次开始，每行耗时和事件数覆盖该轮完整执行过程。统计活跃对话时，把已归档和下周又更新过的对话也纳入候选。`week.activity_evidence` 为 `turn` 或 `item` 即可将该对话计入一次，即使它到下周才结束。`null` 表示当前索引分段缺少当周活动证据。输出同时给出周边界和索引覆盖范围。Windows PowerShell 可在 `& $doctorPython -m codex_latency_doctor` 后面加相同参数。[游标和覆盖范围说明](skills/codex-latency-doctor/references/recovery.md#calendar-week-review)

### 对比优化前后

1. **保存基线。** 优先使用已有的可比审计报告，或在改配置前执行一次有代表性的只读或隔离任务，再保存 JSON 报告。记录模型、推理档、输入、已有上下文和工具负载。涉及发布、发消息或修改真实数据的任务，使用预演或测试数据复测。
2. **一次只改一项。** 如需更改配置，按下面的修改流程保留备份并确认设置生效。优化后执行一次相同的安全任务。需要更多样本时，按明确的测量实验安排。让两次报告的观察窗口等长且互不重叠。示例使用 1 小时窗口，两次采集间隔应超过 1 小时，并在各自窗口内完成相应测试。
3. **查看对比。** 查看基线、当前值和变化量，再核对两次报告的扫描覆盖与有效样本数。重点看响应头延迟及长尾、压缩请求、模型重试和工具耗时。用户可见的首条回复和任务总耗时可以另外计时。样本不足时，报告已有发现和缺失的证据，结束本次对比。

**Windows PowerShell**

```powershell
# 改动前执行，并保留 before.json。
& $doctorPython -m codex_latency_doctor --json audit --hours 1 | Set-Content -LiteralPath .\before.json -Encoding utf8

# 等优化后的对照任务完成，再执行下面两行。
& $doctorPython -m codex_latency_doctor --json audit --hours 1 | Set-Content -LiteralPath .\after.json -Encoding utf8
& $doctorPython -m codex_latency_doctor compare .\before.json .\after.json
```

**macOS 和 Linux**

```sh
# 改动前执行，并保留 before.json。
codex-latency-doctor --json audit --hours 1 > before.json

# 等优化后的对照任务完成，再执行下面两行。
codex-latency-doctor --json audit --hours 1 > after.json
codex-latency-doctor compare before.json after.json
```

`compare` 读取本地的两份 `--json audit` 报告。自动处理时用 `--json compare before.json after.json`。每份 `audit` 都会汇总窗口内所有聊天，因此测试期间尽量避免混入无关任务。

如果两份报告已保存，也可以在 Codex 聊天中发送下面的指令。文件位于其他目录时，请写出完整路径。

```text
$codex-latency-doctor:codex-latency-doctor 比较 before.json 和 after.json。先核对采集窗口、日志覆盖和样本数，再解释有哪些指标变化。
```

先看两份报告的时间窗口是否等长、扫描是否截断、采集时间是否相隔足够久。差值是当前值减去基线值。工具只在观测窗口和有效数据允许时计算差值。缺少采集时间、日志正文超限或诊断版本不同时，不计算差值。模型、压缩和工具各自需要两边都有对应的计时样本。两边计时样本数量不同时，不给出对应原始计数的差值。慢响应头比例按等待至少 30 秒的配对样本占比计算，差值单位为百分点。缺失不等于零。

| 对比指标 | 应结合哪些证据 |
| --- | --- |
| 模型请求响应头等待 | 对照中位数、最大值和至少 30 秒的等待次数，并核对两边成功配对的样本数。 |
| 上下文压缩 | 对照配置及运行时阈值、自动压缩请求数和压缩耗时。确认两组任务的模型及上下文负载相近。 |
| 模型错误及工具耗时 | 对照重试、HTTP 错误和流式错误的记录数。工具耗时还要结合完成调用的样本数及工具类型。 |

下方是使用合成日志得到的输出片段。两列都只有一个配对样本，适合演示怎么看差值。

```text
Metric                                         Before        After       Change  Samples (before/after)
Step to HTTP headers median (s)                  45.0         15.0        -30.0  1 / 1
Paired header waits >= 30s                          1            0           -1  1 / 1
```

### 修改、验证和回滚

根据证据选一项修改，先按上一节保存基线。对照时使用同一个 Codex 目录、同一套 CLI 或桌面应用和同一个实际使用的模型。聊天内选择的推理档或 Codex CLI 的 `-c` 覆盖项可能优先于 `config.toml` 的默认值。

| 观察到的证据 | 可以执行的修改 | 修改后怎么确认 |
| --- | --- | --- |
| 同类长任务频繁自动压缩，每次压缩有明显等待 | 先收窄不必要的工具输出。仍频繁触发时，按实际模型窗口和上下文用量选一个候选阈值，用 `--compact-tokens N` 试验。下文的 120,000 是命令示例。 | 用同模型的新任务确认实际阈值，再比较执行中压缩次数、耗时和任务完成质量。 |
| 同类请求反复出现长等待，任务允许降低推理档 | `--reasoning-effort medium`。工具接受 `low`、`medium`、`high`，选择模型支持的档位。 | 用上一节的安全任务对照耗时和答复质量。案例中进一步调低的收益并不稳定。 |
| 启动日志反复指向同一个 MCP 服务，且当前工作流允许暂停它 | `--disable-mcp NAME`。把 `NAME` 换成已有 `[mcp_servers.NAME]` 配置表的服务名，支持英文字母、数字、连字符和下划线。修复服务后可用 `--enable-mcp NAME` 恢复。 | 检查对应启动报错，并在隔离环境中测试依赖该服务的工作流。报错消失只表明对应的启动问题解除。 |
| macOS 空闲睡眠与任务中断重合 | `--prevent-idle-sleep`。合盖仍可触发系统睡眠。 | 重新打开桌面应用，在任务运行期间用 `audit` 查看 `power.codex_idle_sleep_assertion`，任务结束后再核对睡眠事件。 |

如果 HTTPS 探测证据不足，先复核真实模型请求和流式稳定性，再决定是否需要调整代理。上表的命令只修改指定的 Codex 设置。

关闭其他会写入配置的程序。先用 `apply --dry-run` 预览，存在改动时输出 `status: planned` 和变更项，整个预览过程保持文件原样且不创建备份。确认后去掉 `--dry-run` 执行，工具会把原配置备份到 Codex 目录下的 `latency-doctor-backups/`，再原子替换 `config.toml`。看到 `status: applied` 后，记下返回的 `backup_id`。如果原配置已经符合要求，工具会返回 `status: unchanged`。

**Windows PowerShell**

```powershell
& $doctorPython -m codex_latency_doctor apply --dry-run --compact-tokens 120000
& $doctorPython -m codex_latency_doctor apply --compact-tokens 120000
& $doctorPython -m codex_latency_doctor verify
```

**macOS 和 Linux**

```sh
codex-latency-doctor apply --dry-run --compact-tokens 120000
codex-latency-doctor apply --compact-tokens 120000
codex-latency-doctor verify
```

已安装技能时，也可以在 Codex 聊天中直接指明要修改的设置。

```text
$codex-latency-doctor:codex-latency-doctor 在当前 Codex 目录先预览，再将自动压缩阈值改为 120000。只改这一项，执行校验并告诉我备份 ID。
```

应用改动后运行一次 `verify`。它用 `PATH` 上的 Codex CLI 启动新进程执行严格配置检查。需要比较桌面应用时，等活动任务完成，必要时重新打开应用，从界面或新任务的运行日志确认改动生效，再做对比。启动校验失败或无法确认运行时已生效时，记录当前结果，停止本次对比。

校验失败或出现退化后，如果决定回滚，用已确认的备份 ID 替换下面的 `BACKUP_ID`。该 ID 通常可以从 `apply` 的结果中获取。如果配置在应用改动后又被编辑过，回滚会拒绝覆盖当前文件。此时可在本地对照备份，手工合并要撤销的设置。

```powershell
& $doctorPython -m codex_latency_doctor rollback BACKUP_ID
& $doctorPython -m codex_latency_doctor verify
```

```sh
codex-latency-doctor rollback BACKUP_ID
codex-latency-doctor verify
```

恢复后，使用桌面应用时等活动任务结束再重新打开，并用只读或隔离任务复查受影响的工作流。

#### 写入中断后查找备份

如果 `apply` 在返回结果前中断，使用原参数和同一个 Codex 目录运行 `apply --dry-run`。返回 `planned` 时，先根据原请求核对尚待写入的变更。返回 `unchanged` 时，说明文件已经包含目标设置，可以运行 `backups` 查找备份 ID。

```powershell
& $doctorPython -m codex_latency_doctor --json backups
```

```sh
codex-latency-doctor --json backups
```

已安装技能时，也可以在 Codex 聊天中请求查询。

```text
$codex-latency-doctor:codex-latency-doctor 上一次 apply --compact-tokens 120000 的结果丢失了。请在同一个 Codex 目录做预览，如果目标设置已经在磁盘上，就列出匹配的备份 ID。
```

如果 `apply` 指定了 `--codex-home`，在 `backups` 前传入同一个目录。只读命令在 `matching_backup_ids` 中列出保存的摘要与当前配置匹配的备份。匹配只说明文件状态一致。还需根据独立记录确认备份来自这次中断的操作，例如可查到的原命令输出。无匹配、有多个匹配或无法确认来源时，暂缓回滚。确定要恢复时，再对已确认的 ID 执行 `rollback`。

## 安装和使用遇到问题

| 现象 | 排查方式 |
| --- | --- |
| `py` 或 `python3` 找不到，或者版本过低 | 先检查上面的解释器命令。安装符合要求的版本后重新打开终端。已经安装多个版本时，可显式选择，例如 Windows 的 `py -3.12` 或 macOS、Linux 的 `python3.12`。 |
| 日志为 `missing`、`unavailable` 或 `unsupported_schema` | 确认与出现问题的 Codex 实例使用的是同一个目录。用 `--codex-home` 指向实际目录。运行一次新任务后重查。不同版本的日志结构可能有差异，读取不到的指标按未知处理。 |
| `verify` 找不到或无法启动 Codex CLI | Windows 运行 `Get-Command codex -All` 和 `codex --version`。macOS 或 Linux 运行 `command -v codex` 和 `codex --version`。如果只有桌面端，安装 Codex CLI 并确保它在 `PATH` 上。Windows 支持原生 `codex.exe` 和正常安装的官方 npm 版本，后者需要 Node.js。严格启动校验还需要当前 CLI 支持相应的 `app-server` 参数。 |
| `network` 找不到 curl | Windows 用 `Get-Command curl.exe` 检查真正的可执行文件。macOS 或 Linux 用 `command -v curl`。安装 curl 或修正 `PATH` 后重试。 |
| `tasks` 交互聊天为空 | 试 `--scope all`。来源未知的聊天不会进入交互组。若仍为空，所选窗口可能没有可识别的上下文采样。 |
| `power.status` 显示 `unsupported_platform` | Windows 和 Linux 均会显示此状态。日志、配置及网络检查仍可使用。 |

## 本地数据和分享

**需要反馈问题？** 只提供命令名、版本、样本数和取整后的耗时。原始 JSON、精确时间、游标、对话链接、路径和截图留在本机。本源码版的 `review` 如遇异常序号或结束时间，会返回 `invalid_index`，不输出该页。异常时长显示为 `null`，不是零。保留上次有效游标，不要删除历史。

`audit` 和 `tasks` 只读扫描有限范围的本地日志。`tasks` 使用本地状态库的聊天 ID 与来源来分组。报告省略原始日志、聊天 ID 和标题、凭据、配置 URL 及项目路径。分享前检查时间与 token 计数等工作负载细节。配置备份可能含有密钥，请保存在本地。

## 引用

使用 [CITATION.cff](CITATION.cff)，并附上实际运行的版本号、比较条件和样本量。

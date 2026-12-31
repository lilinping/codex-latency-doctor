# Codex Latency Doctor 中文指南

[项目首页](README.zh-CN.md) · [English guide](GUIDE.md) · [技能说明](skills/codex-latency-doctor/SKILL.md) · [发布版本](https://github.com/lilinping/codex-latency-doctor/releases) · [MIT 许可证](LICENSE)

先选一种用法。想先看结果，可以直接[离线比较两份报告](#离线复现等待时间示例)。要排查自己的对话，先[安装技能或命令行工具](#安装教程)，再按[卡顿排查步骤](#使用教程)核对记录。

[查重连](#还在重连或者用完没感觉变快) · [查一条对话](#只查一条慢对话) · [查缓存](#cache) · [修改和回滚](#rollback) · [分享前的注意事项](#本地数据和分享)

## 第一次用，三步就够

1. 新开 Codex 对话，选择 [`codex-latency-doctor` 技能](skills/codex-latency-doctor/SKILL.md)。找不到时先[安装插件](#安装默认自动更新的技能)。
2. 发送下面的请求。知道哪一轮卡住时，附上本机对话链接。
3. 先核对报告覆盖的时段与缺失记录。已经完成的工作直接复用。写入结果不明确时，先查原任务和目标端的状态，再决定是否重试。

```text
$codex-latency-doctor:codex-latency-doctor 上一轮跑了 20 分钟，中间哪一步最耗时？只看本机记录，核对工具执行、请求等待、重连和压缩。列出证据和解释不了的时间，保留原设置，不重试任务。
```

### 离线复现等待时间示例

在仓库根目录用 Python 3.11 或更高版本比较[第一份报告](examples/before.json)和[第二份报告](examples/after.json)。两份报告都是虚构的。这个例子无需账号，也不会打开个人对话。

```sh
python3 -B skills/codex-latency-doctor/scripts/doctor.py --json compare examples/before.json examples/after.json
```

查看 `metrics.model_header_median` 下的中位数和样本量，再看 `metrics.tool_median.change`。`null` 表示缺少证据，0 表示测得的变化为零。两份报告各有 3 次压缩请求，仅凭次数无法判断压缩耗时。

<a id="v0120-能帮你判断什么"></a>
<a id="前后对比到底改善了什么"></a>

| 可以核对什么 | 示例结果 | 还不能确定什么 |
| --- | --- | --- |
| 两份合成报告，每份覆盖一小时，各含 4 次响应头等待 | 中位数从 **12.5 秒变为 9 秒**。两份报告都缺工具耗时样本，差值为 `null` | 第一段可见内容何时出现，真实工作能否提速 |
| 每次都发 `Keep tests` 和 `Fix typo`，与对话仍保留规则时只发改动相比 | 输入从 **20 个 UTF-8 字节减到 8 个**。前者包含两个换行符 | 服务端缓存命中、实际扣费和节省的时间 |
| [一台 Mac 的短期观察](CASE-STUDY.zh-CN.md)，没有设置对照组 | 工具启动报错消失，短请求耗时从约 **8 秒变为 9 至 12 秒** | 耗时变化是否由这次调整引起 |

**试一次错误输入。** 复制后一份报告，把 `at_least_30_seconds` 改为 8，保留 `samples` 为 4，再用这份副本比较。旧版可能算出多等了 7 次，但 4 次样本中不可能有 8 次长等待。0.12.1 将矛盾计数和对应差值留空，仍展示独立的中位数。[回归测试](tests/test_comparison.py)

**公开版的范围。** CLI 汇总已有事件及可核对的耗时。[Mac 个案](CASE-STUDY.zh-CN.md)记录了个人环境中的调整，安装软件不会自动套用那些修改。压缩、输入字节、缓存命中和实际扣费各需对应证据。记录解释不了的时间仍然无法判定为空等。

### 看看 Doctor 怎样省去重复读取

下载仓库后，在根目录运行下面两条命令。示例只操作临时文件和模拟记录，无需登录。

```sh
python3 examples/retained.py
python3 examples/pause.py
```

[第一条](examples/retained.py)读取一个计算运费的函数。首次返回 56 字节的代码。同一对话还保留着代码，文件也没变，第二次跳过正文。把包邮门槛改成 60，第三次就能读到新代码。再看同一任务的追问，仅发送变化的部分，英文输入从 88 字节降到 25 字节。实际扣费要看服务商的用量记录。

[第二条](examples/pause.py)模拟两次重连，两轮都等了 90 秒，也都重新收到了响应。Doctor 能从最终记录看出一轮完成、一轮中断。要判断写入是否成功，还得看目标文件。

## 安装教程

自带脚本和命令行工具需要 Python 3.11 或更高版本。只用技能时无需另装命令行工具。在仓库根目录运行 `python3 -ESB skills/codex-latency-doctor/scripts/doctor.py --version` 可以直接查看版本。按本机实际情况替换 `python3`。

### 安装默认自动更新的技能

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
codex plugin list --marketplace lilinping-tools --json
```

确认已安装、已启用、来源为 Git。Codex 启动时会检查更新。手动刷新可运行 `codex plugin marketplace upgrade lilinping-tools`。先在新对话中确认能选到技能，再把旧副本移出技能目录备份。

如果需要固定版本，在 Codex 里发送下面的指令。技能名为 `$codex-latency-doctor`，该副本会停留在指定版本。下文按当前仓库说明，[v0.12.1 发布版](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.12.1)可能缺少 `main` 上新增的字段。

```text
$skill-installer Install https://github.com/lilinping/codex-latency-doctor/tree/v0.12.1/skills/codex-latency-doctor
```

### Windows PowerShell 安装 CLI

在仓库根目录运行。后续命令中的 `codex-latency-doctor` 可替换成 `& $doctorPython -m codex_latency_doctor`。

```powershell
py -3 -m venv .venv
$doctorPython = '.\.venv\Scripts\python.exe'
& $doctorPython -m pip install .
& $doctorPython -m codex_latency_doctor --version
```

### macOS 和 Linux 安装 CLI

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
codex-latency-doctor --version
```

## 使用教程

### 找出一次卡顿可能发生在哪一步

如果一轮用了 20 分钟，先查覆盖这段时间的记录。时间范围支持 1 至 168 小时。`--codex-home`、`--json` 等全局选项放在子命令前。

```sh
codex-latency-doctor audit --hours 1
codex-latency-doctor tasks --hours 1 --scope interactive --limit 5
```

| 没动静时发生了什么 | 看哪些证据，接下来做什么 |
| --- | --- |
| 工具在执行，或代理明确要求等待 | 查原工具结果、耗时和休眠命令。对照结果何时可用、下一次有效操作何时开始。中间的间隔值得单独核对是否在空等 |
| 已发起模型步骤 | 到收到 HTTP 响应头的时间可能包含本地准备和重试。流式传输、第一段可见内容需要另记 |
| 长轮中途压缩上下文 | 区分轮次开始前和进行中的压缩请求。查压缩前已完成哪一步，恢复后接着做了什么。一次请求可能产生多条 HTTP 记录 |
| 记录中间有空白 | 查扫描时段、截断、本机 Codex 目录和 macOS 的睡眠唤醒记录。缺证据的时段保留未知。各类耗时可能重叠，直接相加减算不出空等时长 |

如果最近两天频繁压缩，把两条命令都改成 `--hours 48`。在相似任务间对比生效阈值、采样峰值、完整上下文窗口和能配对的耗时。先缩小重复读取范围，再考虑调整阈值。

<a id="还在重连或者用完没感觉变快"></a>

### 界面显示「正在重新连接 1/5」

```sh
codex-latency-doctor reconnect THREAD_ID --hours 1
```

将 `THREAD_ID` 换成受影响的对话 ID。[重连证据](skills/codex-latency-doctor/references/recovery.md#reconnect-evidence)按轮次汇总重试。后面又收到了响应头，仍可能不知道该轮的结果。即使轮次显示 `completed`，外部操作也可能要另查。遇到 `failed` 或 `interrupted`，保留已完成的结果，核清待确认的写入，再继续剩余步骤。

- 区分请求限额与服务容量。若因容量问题停下，可把实际模型和推理强度代入 `codex-latency-doctor --json nearby --error server_overloaded --model MODEL --effort EFFORT --input text`。它只查本地目录，不会自动切换模型或提交任务。
- 传输失败时，`network --samples 3 --compare-direct` 会用 curl 向外发请求，直连线路会绕过 curl 代理。先确认允许测试这些线路。在 macOS 上加 `--compare-macos-proxy` 可另测系统的固定 HTTPS 代理。HTTP 401 只说明探测收到了响应。登录鉴权和流式连接稳定性仍要另查。

### 对比不同聊天的上下文

`tasks --scope background` 查看后台任务，`--scope all` 会纳入来源未知的对话。`task_…` 标签只对本次报告有效。若确实缺少旧决定，可以用 `--json related --project "/path/to/project" calendar inventory` 在同一工作目录内按关键词查对话标题和名称。只有唯一匹配时才返回 ID。

### 只查一条慢对话

只填 `codex://threads/` 后的 UUID。默认最多看最近 5 个已结束轮次。`older_turns_omitted` 为真时可扩大到 25 轮，或者按周查询。即使 `has_more` 为假，样本之外仍可能有更早的记录。

```sh
codex-latency-doctor --json review THREAD_ID --limit 25
codex-latency-doctor --json review THREAD_ID --after CURSOR
```

`--after` 只查**更新**的已结束轮次，使用同一对话返回的 `next_cursor`。在 `has_more` 为真、游标前进时继续取页。成功返回空页表示索引没有更新的完成记录。`current_segment` 对应的分段改变后，旧游标失效。遇到 `invalid_index` 保留最后一个有效游标。[分页说明](skills/codex-latency-doctor/references/recovery.md#incremental-chat-review)

### 复盘指定自然周

```sh
codex-latency-doctor --json review THREAD_ID --week 2026-11-23
codex-latency-doctor --json review THREAD_ID --week 2026-11-23 --after CURSOR
```

选本地时间的周一，后续页沿用这一周和对应游标。纳入自该周一起更新过的活跃及归档对话，包括后来又有更新的对话。`week.activity_evidence` 确认这周有带日期的轮次或条目时，每条对话只计一次。另列索引覆盖缺口。[自然周规则](skills/codex-latency-doctor/references/recovery.md#calendar-week-review)

### 压缩后总是重读文件或旧图

先查对象或问题有没有变化。如果当前版本的回归测试已通过，键盘检查时断线，恢复后接着测键盘即可。仅凭查看图片的次数，无法判断再看一次是否必要。

`main` 上的 `adjacent_single_read_repeats` 标出同一目录中连续相同的单次读取操作。`memory_reads.global_index_commands` 和 `compactions_with_early_index_read` 可用来检查恢复前后有没有读共享索引。缺少记录时保留未知。

想加恢复提醒，先用 `harness install --dry-run` 预览。授权后运行 `harness install`，在压缩或恢复时显示一段固定文字。核对具体挂钩后再信任。用 `harness status` 检查注册状态，`harness remove` 撤销注册。[桌面和终端操作](skills/codex-latency-doctor/references/recovery.md#enable-the-native-reminder)

## 长任务按需读取代码

```sh
codex-latency-doctor focus skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py reference
```

在 1 MiB 以内的普通 UTF-8 Python 文件中选择名称唯一的顶层函数或类，使用工作目录内不经符号链接的相对路径。出错时返回 2，不输出残缺源码。依赖另查。输出可能含私有代码。

只有完整内容仍在上下文中时才用 `--retained RECEIPT`。路径、字节和有序名称均未变时只返回简短确认，发生变化会返回所选内容。压缩、重置或无法确定保留状态时，省略回执，重新取得源码。

### 固定规则只发一次

在新的临时目录里复现[对照表](#前后对比到底改善了什么)中的字节数。下面创建的两个文件末尾没有换行。

```sh
printf '%s' 'Keep tests' > rules.md
printf '%s' 'Fix typo' > change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

结果为 `resend_bytes=20`、`follow_up_bytes=8`、`omitted_bytes=12`。`server_cache_hit_pct` 与 `latency_saved_ms` 都是 `null`。

首轮用 `prompt --rules rules.md --task first.md` 放入可信规则和完整任务。只有同一对话仍保留规则与所需上下文时，才用 `prompt --follow-up retained --task change.md`。这两个命令都会在本地打印原文。重置后或规则有变化时，恢复现行规则与完整任务。

<a id="cache"></a>

### 输入缓存到底有没有命中？

用同一批请求的真实计数计算，**缓存输入 token 总数除以输入 token 总数**，分母包含命中缓存的部分。总输入减去缓存输入，得到未命中数。冷启动、压缩后首轮和普通续轮分别统计。计数缺失或总输入为零时，命中占比未知。

Doctor v0.12.1 不采集服务端 `cached_input_tokens` 或账单。实际扣费要核对相应账号同一时段的用量和账单。仅凭本地输入缩短、复用回执或缓存占比，都无法认定节省了费用。

<a id="cache-history"></a>

### 一台设备的长期记录

**从第一次正式对照到现在，缓存命中率变了多少？** 2026 年 12 月 7 日结束的基准周为 **95.6256%**（4,168/4,556 轮可计量），接下来一周为 **95.9094%**（3,858/4,017 轮）。从基准周结束到 12 月 31 日 22:00 约过了 24 天 8 小时，最近七天为 **96.6427%**（6,300/6,537 轮），比基准周高 **1.0171 个百分点**。命中率按可计量的输入 token 计算，任务构成和覆盖率都变了，不能据此推算省了多少时间或费用。

同三个窗口里，每个可计量轮次平均有 58,155、28,549、40,242 个输入 token 未命中缓存。算法是总输入减去缓存输入，再除以可计量轮次。从第二个窗口到第三个窗口，命中率提高了，每轮未命中的输入也增加了。

最早可核的七天（2026 年 8 月 11–17 日）命中率为 **97.2687%**，仅 20/36 轮可计量。到 12 月 31 日 22:00，过去七天为 **96.6427%**（6,300/6,537 轮，-0.6260 个百分点）。

11 月 2 日当周为 97.6342%，连续三周下降至 11 月 23 日当周的 95.4489%。12 月 14 日当周回升至 97.0706%，次周回落至 96.2273%（比四周前高 0.7783 个百分点）。

按北京时间结束时间归入 2026 年各周。用可核轮次的缓存输入之和除以其输入总和。缺失或不能验证的计数不计入，横线表示缺测。百分点差值按未舍入的比率计算。8 月 11 日首次有计量，距 12 月 31 日相隔 142 天。

| 时间 | 可计量轮次/已结束轮次 | 缓存输入 / 总输入（token） | 命中率 |
| --- | ---: | ---: | ---: |
| 08-10 – 08-16 | 20/36 | 172,005,760 / 176,835,686 | 97.2687% |
| 08-17 – 08-23 | 0/96 | — | — |
| 08-24 – 08-30 | 0/259 | — | — |
| 08-31 – 09-06 | 13/267 | 32,634,624 / 34,155,041 | 95.5485% |
| 09-07 – 09-13 | 0/71 | — | — |
| 09-14 – 09-20 | 2/65 | 2,679,936 / 2,977,525 | 90.0055% |
| 09-21 – 09-27 | 0/21 | — | — |
| 09-28 – 10-04 | 731/875 | 27,202,816 / 36,526,266 | 74.4747% |
| 10-05 – 10-11 | 3,407/3,497 | 1,599,673,088 / 1,691,445,997 | 94.5743% |
| 10-12 – 10-18 | 3,156/3,251 | 3,011,517,952 / 3,145,322,762 | 95.7459% |
| 10-19 – 10-25 | 1,829/1,973 | 2,553,105,920 / 2,631,147,964 | 97.0339% |
| 10-26 – 11-01 | 2,062/2,169 | 4,299,903,360 / 4,408,999,054 | 97.5256% |
| 11-02 – 11-08 | 2,110/2,206 | 3,302,058,880 / 3,382,072,330 | 97.6342% |
| 11-09 – 11-15 | 1,695/1,758 | 3,121,565,296 / 3,201,537,528 | 97.5021% |
| 11-16 – 11-22 | 2,011/2,078 | 3,517,523,328 / 3,630,082,231 | 96.8993% |
| 11-23 – 11-29 | 2,375/2,704 | 3,560,415,104 / 3,730,177,955 | 95.4489% |
| 11-30 – 12-06 | 4,207/4,597 | 5,267,415,808 / 5,507,542,984 | 95.6400% |
| 12-07 – 12-13 | 3,787/3,951 | 2,755,782,016 / 2,875,040,210 | 95.8519% |
| 12-14 – 12-20 | 3,030/3,270 | 2,335,936,909 / 2,406,430,796 | 97.0706% |
| 12-21 – 12-27 | 5,466/5,829 | 4,979,305,971 / 5,174,526,181 | 96.2273% |
| 12-28 00:00 – 12-31 22:00 * | 3,572/3,699 | 4,288,877,106 / 4,423,310,877 | 96.9608% |

\* 本周未结束。下表为独立七日窗口，结束时刻不含在内。原观测前后变化为 +0.2838 个百分点。窗口与周表重叠，不能相加。

| 时间 | 可计量轮次/已结束轮次 | 缓存输入 / 总输入（token） | 命中率 |
| --- | ---: | ---: | ---: |
| 08-11 00:00:00 – 08-18 00:00:00 | 20/36 | 172,005,760 / 176,835,686 | 97.2687% |
| 11-30 14:09:07 – 12-07 14:09:07 | 4,168/4,556 | 5,298,740,224 / 5,541,131,552 | 95.6256% |
| 12-07 14:09:07 – 12-14 14:09:07 | 3,858/4,017 | 2,582,386,944 / 2,692,528,702 | 95.9094% |
| 12-24 22:00:00 – 12-31 22:00:00 | 6,300/6,537 | 7,297,951,905 / 7,551,475,489 | 96.6427% |

任务和覆盖率会变。判断自己的优化是否有效，请比较同类任务正确完成时的未缓存输入和总耗时。

<a id="measurements"></a>

### 同一份交接单，缓存和耗时分别变了多少？

**12 月 30 日同任务对照**单独比较续聊策略，以下结果不计入长期变化的归因。

这两项对比使用同一批 16 次回答。**同批内**比较续聊时发多少文字。**两批之间**比较连接方式变化前后的用时。两项改善不能相加。

**怎么测的。** 用一份脱敏的真实交接单，先核对 6 条记录，再把范围缩小到其中 5 条。每批 4 个独立对话，各做首轮和续聊。首轮都发完整要求。续聊依次采用重发、只补、只补、重发。两批使用同一模型、推理强度和评分标准，16 次回答的字段、类型和数值全部正确。

#### 1. 少发重复要求，缓存命中率提高

重发使用 `prompt --rules rules.md --task delta.md`。原对话仍保留所有要求时，只补变更使用 `prompt --follow-up retained --task delta.md`。每次续聊发送的文字从 998 减到 151 个 UTF-8 字节。

| 样本和范围 | 重发时命中 / 总输入 | 只补时命中 / 总输入 | 未命中 token 的变化 |
| --- | ---: | ---: | ---: |
| 首测，续聊 | 23,532 / 24,341 | 23,548 / 23,888 | 809 → 340，少 58.0% |
| 复测，续聊 | 23,528 / 24,248 | 23,528 / 23,778 | 720 → 250，少 65.3% |
| 首测，含首轮 | 39,916 / 47,879 | 39,932 / 47,442 | 7,963 → 7,510，少 5.7% |
| 复测，含首轮 | 39,912 / 47,782 | 39,912 / 47,312 | 7,870 → 7,400，少 6.0% |

每格合计两个对话。首测续聊多命中 16 个 token，总输入少了 453 个。复测续聊的命中量相同，总输入少了 470 个。因此命中率上升主要靠减少重复输入。平均每次续聊的耗时，首测从 115.97 秒变为 115.78 秒，复测从 5.15 秒变为 5.59 秒。两批没有一致的提速。

#### 2. 找出连接重试，缩短等待

一条单独的诊断记录显示，WebSocket 多次重试，启动后第 111.807 秒才转用 HTTP。这个诊断样本未计入对照。复测仅对新进程手动选用 HTTP，保留原来的服务和登录方式，增加了连接日志。两批逐轮输入完全相同。

| 每批 8 轮 | 原连接方式 | 直接用 HTTP |
| --- | ---: | ---: |
| 首个输出 token 的中位等待时间 | 113.12 秒 | 4.05 秒 |
| 进程从启动到结束的中位用时 | 116.02 秒 | 5.51 秒 |
| 8 轮进程用时之和 | 927.60 秒 | 44.07 秒 |
| 通过核对 | 8/8 | 8/8 |

从本轮开始到首个输出 token 的时间包含模型处理。整轮用时已覆盖这段时间。现有记录无法单独算出纯空等和每轮扣费。两批运行时段不同，这组数据只描述当时的网络环境。

**版本和来源。** 实测使用 [Doctor v0.11.0](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.11.0)。缓存计数来自 Codex 原生逐轮用量，耗时来自本机计时。v0.12.1 的[输入生成代码](skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py)与实测版一致，离线复现的 16 份输入均与原记录逐字节相同。速度数据沿用原实测。

### 对比优化前后

基线任务结束后保存第一份报告。换到互不重叠的另一个一小时时段，保持任务、模型、推理强度、工具组合和初始上下文相近，再保存第二份。使用尚不存在的文件名。

```sh
codex-latency-doctor --json audit --hours 1 > before.json
```

```sh
codex-latency-doctor --json audit --hours 1 > after.json
codex-latency-doctor compare before.json after.json
```

另记第一段可见内容出现的时间与最终成功情况。`page_latency` 汇总当前页成功轮次的客户端耗时，失败和中断分别计数。P90 按最近秩计算，至少需要 10 个有效样本。时段重叠、记录截断或窗口不匹配时可能不给出变化量。

<a id="rollback"></a>

### 修改、验证和回滚

先做一次预览。下面的阈值仅用于演示命令格式，具体值按自己的记录选择。

```sh
codex-latency-doctor apply --dry-run --compact-tokens 120000
```

预览不产生备份。获得授权并关闭其他配置写入程序后，去掉 `--dry-run` 可备份并更新 `config.toml`。保留返回的 `backup_id`，运行 `codex-latency-doctor verify`，再检查原症状。重启前等活跃任务完成。确认备份归属且应用后的配置未再变化时，可用 `codex-latency-doctor rollback BACKUP_ID` 恢复。

还可以按需选用 `--reasoning-effort`、`--disable-mcp NAME`、`--enable-mcp NAME` 和 macOS 的 `--prevent-idle-sleep`。`--use-memories off` 控制新对话自动使用共享记忆的行为，保留已有历史。改完要复测受影响的流程。

#### 写入中断后查找备份

如果应用时中断，在同一个 Codex 目录重做预览，再用 `codex-latency-doctor --json backups` 查询。摘要匹配只能确认文件状态。先独立确认备份属于这次操作，有疑问时保持现状。

## 安装和使用遇到问题

`--codex-home` 要和受影响的会话一致。日志缺失或格式不支持会限制覆盖范围。`verify` 需要在 `PATH` 上找到能完成启动检查的 Codex CLI。网络探测需要 curl。电源检查仅支持 macOS。[此前版本的完整安装、排查和示例](https://github.com/lilinping/codex-latency-doctor/blob/9d2bb83eeb2f8d72de8fbdf7e75d808d154eed57/README.zh-CN.md)

## 本地数据和分享

对外可分享版本、命令名、样本数和取整后的耗时。原报告、时间戳、路径、对话链接、游标、截图与备份留在本机。配置备份可能含凭证。单纯安装不会调整 Codex 的运行参数。

## 测试

```sh
PYTHONPATH=skills/codex-latency-doctor/scripts python3 -BS -m unittest discover -s tests -v
```

## 引用

使用 [CITATION.cff](CITATION.cff) 或 GitHub 的 **Cite this repository**。附上版本标签或 `git rev-parse HEAD` 的结果。引用[案例观察](CASE-STUDY.zh-CN.md)时链接到对应版本。

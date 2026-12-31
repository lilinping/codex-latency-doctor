# Codex Doctor

**Codex Doctor helps you cut idle time during long Codex tasks, reduce repeated input and improve prompt cache reuse.** When a turn takes tens of minutes, it checks local logs for slow responses, repeated reconnects and frequent context compaction. It flags files and images read again after recovery. Fetching Python definitions by name cuts unnecessary input. Keeping instructions stable and sending only changes while the chat retains those rules can improve prompt cache reuse. Doctor also helps identify plugins that fail at startup and old memories that interfere with new chats. You can preview targeted settings changes, verify the result and roll back.

[Constructor Lab compared repeated input](https://github.com/lilinping/constructor-lab#what-changed-in-two-projects) · [AI Native checked the published build](https://github.com/lilinping/ai-native-development-workflow#projects-that-used-the-workflow)

[简体中文](README.zh-CN.md) · [Install](#install) · [Full guide](GUIDE.md) · [Benchmark details](GUIDE.md#measurements) · [Offline demo](GUIDE.md#reproduce-the-timing-example-offline)

- [First output](#reconnecting-or-no-noticeable-improvement) · We ran the same eight turns twice on one machine at different times. After a manual switch to HTTP, the median wait for the first token fell from **113.12 s to 4.05 s**. Installing Doctor leaves the connection unchanged.
- [Cache reuse](#did-the-input-cache-help) · In the first batch, we compared two follow-ups per method with the original rules still in context. Sending only the change cut total uncached input from **809 to 340 tokens** and raised the hit rate from **96.68% to 98.58%**. These figures cannot predict your bill.

<a id="what-v0120-helps-you-decide"></a>

## What problems does it solve?

The public skill analyzes local records, retrieves selected code and prepares shorter follow-ups. You decide whether to retry, switch connections or change settings.

| Symptom | What to check in the local record | What you can do next |
| --- | --- | --- |
| A turn goes quiet | Compare response waits, tool calls and compaction intervals. They can overlap. Leave gaps without evidence unassigned. | Check the last completed action and its output before repeating any write. |
| Codex keeps reconnecting | Look for a dropped connection, service overload or quota error. An optional network probe compares direct and proxy routes. | Check the original request status. [Only change routes](#reconnecting-or-no-noticeable-improvement) if the evidence points there. A different route cannot replenish quota. |
| Long chats pause during compaction | Count compactions and check what gets read immediately after recovery. | Restore only missing context. [Preview a threshold change](#preview-settings) if comparable tasks consistently compact too early. |
| Files or images keep reappearing | Look for consecutive matching reads. Check whether the file or the inspection goal changed. | [Reuse valid results](GUIDE.md#repeated-file-or-image-reads-after-recovery). Fetch Python definitions by name. Read again when material changed or was lost. |
| Each follow-up repeats the brief | Compare local bytes for the two prompts, then check uncached input in actual requests. | [Put stable rules first](#prepare-follow-up). Send only the change while the chat retains the rules. Restore the brief after a reset. |
| Startup stalls on a tool | Identify the MCP server that repeatedly fails and check whether the task depends on it. | Preview disabling just that server. Verify startup and test the affected workflow before keeping the change. |
| New chats pick up unrelated instructions | Check shared memory use and reads of the global index around recovery. | You can turn off automatic memory use for new chats while keeping stored memories and history. |

## Start with one slow conversation

In [one Mac investigation](CASE-STUDY.zh-CN.md#排查证据) (in Chinese), **23 minutes passed without a text update**. About 22 minutes went into waiting for responses to start. Tools ran for under 10 seconds in total. That pointed us toward the request timeline first. The wait alone could not tell us whether the network or the model was responsible.

Installing Doctor leaves connections unchanged. Neither faster runs nor lower bills are guaranteed.

[Review one conversation](GUIDE.md#review-one-slow-chat) or run the [offline example](examples/pause.py). With the CLI installed, replace `THREAD_ID` with the affected chat ID. The first command reviews up to 25 turns. Use the second for recent retries.

```sh
codex-latency-doctor --json review THREAD_ID --limit 25
codex-latency-doctor reconnect THREAD_ID --hours 1
```

**Before rerunning a command that writes a file**, open the file and check its contents. Even a completed turn in Doctor’s report leaves the outcome of that write unverified.

<a id="prepare-follow-up"></a>

### Reuse the brief without losing a requirement

Suppose you asked Codex to check six records. Now only five are in scope. Keep the checks in `rules.md`, the original brief in `first.md` and the revised scope in `change.md`. These commands print text locally for you to review and send. They can expose private instructions in your terminal.

```sh
codex-latency-doctor prompt --rules rules.md --task first.md
codex-latency-doctor prompt --follow-up retained --task change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

Use the second command only when the same chat still has the rules and all necessary context. After a reset, changed rules or uncertain recovery, use the first form with the current full brief. The third command compares local bytes. Only actual request counters can show a cache hit.

For code, `focus` selects named top-level Python functions or classes. Pass `--retained RECEIPT` only while you still have the complete selection. Unchanged requests get a short acknowledgement. Changed source returns the selection again. After compaction omit the receipt to fetch the full selection, and read dependencies separately.

[Repeated file or image reads after recovery](GUIDE.md#repeated-file-or-image-reads-after-recovery) · [Try the repeat-read demo](GUIDE.md#see-when-doctor-skips-a-repeat-read) · [Read code on demand](GUIDE.md#read-less-during-long-coding-tasks)

<a id="preview-settings"></a>

### Preview a change and decide whether to keep it

Save a baseline with `codex-latency-doctor --json audit --hours 1 > before.json`. Pick one change. For example, `codex-latency-doctor apply --dry-run --compact-tokens 120000` previews a threshold without writing a backup. The number illustrates syntax only.

If you approve the preview, close other configuration writers and omit `--dry-run`. Doctor backs up `config.toml` before updating it. Keep the returned `backup_id`, run `codex-latency-doctor verify` and check the original symptom. Wait for active tasks before restarting.

Repeat the audit over a separate, comparable hour into `after.json`. Run `codex-latency-doctor compare before.json after.json`. Check that the work still passes, then compare first output, completion time, retries and compactions. If the change hurts, confirm the backup and check for intervening edits before running `codex-latency-doctor rollback BACKUP_ID`.

For a reminder after recovery, preview `harness install --dry-run` in the CLI. Installing the reminder is optional. Inspect it with `harness status` and remove it with `harness remove`.

<a id="before-and-after-what-did-users-actually-gain"></a>
<a id="send-stable-rules-once"></a>
<a id="did-the-input-cache-help"></a>

## How much did the prompt cache hit rate improve?

**Dec 30, 2026.** Both comparisons below use the same 16 correct answers. Each batch had four fresh chats with two turns apiece. Within each batch we compared follow-up text. Across batches we compared connections. The two effects cannot be added.

We asked Codex to check six records in a handoff, then narrowed the request to five. The chat still had the original rules, so Doctor could prepare just the change. Each method ran twice per batch. All eight follow-ups returned correct answers.

| Follow-up results | Resend all instructions | Send only the change | Improvement |
| --- | ---: | ---: | ---: |
| Input cache hit rate | 96.68% | **98.58%** | **+1.90 percentage points** |
| Uncached input tokens | 809 | **340** | **58.0% fewer** |
| Hit rate on repeat | 97.03% | **98.95%** | **+1.92 percentage points** |
| Uncached input tokens on repeat | 720 | **250** | **65.3% fewer** |

The table covers follow-ups only. Sending less repeated text accounted for most of the increase in hit rate. Across the [full workflow](GUIDE.md#measurements), including the initial brief, uncached input fell by **5.7%** and **6.0%** across the two batches. Follow-ups were slightly faster in one batch and slower in the other. Per-task charges were unavailable.

<a id="reconnecting-or-no-noticeable-improvement"></a>

## How much time did a reconnect fix save?

One diagnostic trace showed connection retries until Codex fell back to HTTP about 112 seconds in. We manually selected HTTP from the start for new runs on that machine and replayed the same eight inputs.

| Median per turn | Original connection | HTTP from the start | Reduction |
| --- | ---: | ---: | ---: |
| Time to first token | 113.12 s | **4.05 s** | **96.4%** |
| Start to finish | 116.02 s | **5.51 s** | **95.25%** |

**The same eight turns took 15 min 28 s in total on the original connection and 44 s over HTTP.** Both batches passed 8/8 checks. They ran at different times on one machine with a specific reconnect problem. Installing Doctor leaves the connection settings unchanged.

[Inspect the counts, timing and versions](GUIDE.md#measurements) · [Measure cache hits and costs on your own tasks](GUIDE.md#cache)

### How other projects checked Doctor

| Related project | What it verified |
| --- | --- |
| Constructor Lab | Resending the full brief and sending just the change each passed 4/4 deliveries. Sending just the change reduced uncached input by 5.69% and 5.97% in two batches. |
| AI Native | Two builds shared the [v0.12.0](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.12.0) label. The corrected build passed 3/3 source-reading checks, up from 2/3, and matched the release. |

## Cache history on one machine

Divide summed cached input by summed input. For uncached input per measured turn, subtract cached input from total input and divide by measured turns. A larger brief can raise both the hit rate and the number of uncached tokens per turn. Separate opening requests, requests just after compaction and ordinary follow-ups.

In the original seven-day baseline ending Dec 7, 2026, the cache covered **95.6256%** of input tokens (4,168 of 4,556 turns measured). The next week it covered **95.9094%** (3,858/4,017). At 22:00 on Dec 31, about 24 days and 8 hours after the baseline closed, the latest seven days reached **96.6427%** (6,300/6,537). That is **+1.0171 percentage points** across measured turns. The tasks changed, so this trend alone cannot tell you how much time or money Doctor saved.

The earliest measurable seven days (Aug 11–17, 2026) had a **97.2687%** hit rate, with counters for only 20/36 turns. The Dec 31 figure was 0.6260 percentage points below that limited first reading.

The rate fell three weeks in a row from 97.6342% (week of Nov 2) to 95.4489% (Nov 23). It recovered to 97.0706% (Dec 14), then fell to 96.2273% (Dec 21), 0.7783 percentage points above Nov 23.

Workload and coverage varied. To assess a change, compare uncached input and elapsed time for equally successful runs of the same task. [Weekly counts and denominators](GUIDE.md#cache-history)

<a id="install-the-skill-with-automatic-updates"></a>

## Install

You need Codex and Python 3.11 or later. Run these commands once in a terminal.

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
```

Open a new Codex chat, select the `codex-latency-doctor` skill and paste the local link to the affected conversation.

> What caused the long pauses and frequent compactions? Which instructions could I keep stable for cache reuse? Suggest changes without applying them.

<a id="reproduce-the-timing-example-offline"></a>

[Try it offline](GUIDE.md#reproduce-the-timing-example-offline) · [Install the CLI](GUIDE.md#install) · [Change settings and roll back](GUIDE.md#rollback) · [Releases](https://github.com/lilinping/codex-latency-doctor/releases) · [MIT](LICENSE)

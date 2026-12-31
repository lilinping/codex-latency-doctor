# Codex Doctor

**A single Codex turn can take tens of minutes. How much of that time do you spend waiting for anything to happen?** Codex Doctor helps developers use local session logs to diagnose repeated reconnects, reduce unnecessary context compaction and improve cache reuse by sending less duplicate input. Preview each change, compare similar tasks afterward and restore your settings if it doesn’t help.

[Constructor Lab compared repeated input](https://github.com/lilinping/constructor-lab#what-changed-in-two-projects) · [AI Native checked the published build](https://github.com/lilinping/ai-native-development-workflow#projects-that-used-the-workflow)

[简体中文](README.zh-CN.md) · [Install](#install) · [Full guide](GUIDE.md) · [Benchmark details](GUIDE.md#measurements) · [Offline demo](GUIDE.md#reproduce-the-timing-example-offline)

<a id="what-v0120-helps-you-decide"></a>

## What problems does it solve?

| What’s getting in your way? | What Doctor helps you do |
| --- | --- |
| **A task seems stuck** | Open one slow conversation. Check how much time went into waiting for responses, connection retries, tools and context compaction. |
| **Codex keeps reconnecting** | Compare direct and proxy connections. Look for signs of a dropped connection, an overloaded service or a quota limit. Check the original request before retrying. |
| **Long chats pause too often** | See when Codex compacts its context and how often. If it starts too early, approve a threshold change and check the effect on similar tasks. |
| **The same instructions and code keep going back in** | Put stable instructions first for cache reuse. Send only changes while the chat retains the original. Read Python functions or classes by name and restore the full selection when the context is gone. |
| **A tool stalls at startup** | Identify which tool keeps failing. If you no longer need it, disable it and check that Codex starts normally. |
| **New chats inherit unrelated instructions** | Check automatic memory loading. You can turn it off for new chats while preserving existing memories and history. |

**How do you know a change helped?** Preview settings before applying them. Doctor backs up the original configuration so you can restore it. Compare waits, retries and compactions, then use Codex usage records to check cache hits and uncached input together. The public tool cannot read your provider’s bill or increase your quota.

[Repeated file or image reads after recovery](GUIDE.md#repeated-file-or-image-reads-after-recovery) · [Try the repeat-read demo](GUIDE.md#see-when-doctor-skips-a-repeat-read) · [Read code on demand](GUIDE.md#read-less-during-long-coding-tasks)

| Related project | What it verified |
| --- | --- |
| Constructor Lab | Resending the full brief and sending just the change each passed 4/4 deliveries. Sending just the change reduced uncached input by 5.69% and 5.97% in two batches. |
| AI Native | Two builds shared the [v0.12.0](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.12.0) label. The corrected build passed 3/3 source-reading checks, up from 2/3, and matched the release. |

## Start with one slow conversation

[Check one slow conversation](GUIDE.md#review-one-slow-chat) or [try the timing example](examples/pause.py) offline. In [one Mac case](CASE-STUDY.zh-CN.md#排查证据) (in Chinese), Codex produced no text for about 23 minutes. About 22 minutes went into waiting for responses to start. Tools ran for under 10 seconds in total. That gave the developer a reason to investigate the connection first.

**Before rerunning a command that writes a file**, open the file and check its contents. Even a completed turn in Doctor’s report leaves the outcome of that write unverified.

## Cache history on one machine

In the original seven-day baseline ending Dec 7, 2026, the cache covered **95.6256%** of input tokens (4,168 of 4,556 turns measured). The next week it covered **95.9094%** (3,858/4,017). At 22:00 on Dec 31, about 24 days and 8 hours after the baseline closed, the latest seven days reached **96.6427%** (6,300/6,537). That is **+1.0171 percentage points** across measured turns. The tasks changed, so this trend alone cannot tell you how much time or money Doctor saved.

The earliest measurable seven days (Aug 11–17, 2026) had a **97.2687%** hit rate, with counters for only 20/36 turns. The Dec 31 figure was 0.6260 percentage points below that limited first reading.

The rate fell three weeks in a row from 97.6342% (week of Nov 2) to 95.4489% (Nov 23). It recovered to 97.0706% (Dec 14), then fell to 96.2273% (Dec 21), 0.7783 percentage points above Nov 23.

Workload and coverage varied. To assess a change, compare uncached input and elapsed time for equally successful runs of the same task. [Weekly counts and denominators](GUIDE.md#cache-history)

<a id="before-and-after-what-did-users-actually-gain"></a>
<a id="send-stable-rules-once"></a>
<a id="did-the-input-cache-help"></a>

## How much did the prompt cache hit rate improve?

**Dec 30 matched task.** The comparison below isolates follow-up choices within each batch. It cannot explain the historical trend.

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

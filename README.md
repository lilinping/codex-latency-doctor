# Codex Doctor

**Codex Doctor is a local performance tuning skill for Codex.** It helps you find out why a turn took 20 minutes, cut avoidable waits, reduce frequent context compaction and improve prompt cache hit rates.

[简体中文](README.zh-CN.md) · [Install](#install) · [Full guide](GUIDE.md) · [Benchmark details](GUIDE.md#measurements) · [Offline demo](GUIDE.md#reproduce-the-timing-example-offline)

<a id="what-v0120-helps-you-decide"></a>

## What problems does it solve?

| What you notice | How Doctor helps |
| --- | --- |
| **A single turn takes 20 minutes with long stretches of no visible progress.** | See how much time went into waiting for responses, retrying connections, running tools and compacting context. Find the delay worth fixing first. |
| **Codex pauses to compact context every few messages.** | Check when and how often compaction runs. If it starts too early, adjust the threshold with your approval to reduce interruptions. |
| **The same project instructions accompany every request, yet cache hits are low.** | Keep fixed instructions first and changing details last so more requests share a cacheable prefix. When the chat still retains the instructions, send just the change. |
| **Codex keeps reconnecting.** | Distinguish a dropped connection from an overloaded service or an exhausted quota. Compare direct and proxy connections and check whether the original turn finished before retrying. |
| **Codex stalls on the same tool at startup.** | Identify the failing tool, disable it if you no longer need it and verify that Codex starts correctly. |
| **Instructions from another project keep surfacing in new chats.** | Check whether Codex loads shared memories automatically. Turn off automatic loading for new chats while keeping existing memories and history. |

Preview settings before applying them. Doctor backs up the original configuration so you can restore it. Compare waits, retries and compactions on similar workloads to see what changed.

[In one Mac case](CASE-STUDY.zh-CN.md#排查证据) (Chinese), Codex went quiet for about 23 minutes. About 22 minutes went into waiting for responses to start. Tools ran for under 10 seconds in total. That made request latency the first thing to investigate.

[Repeated file or image reads after recovery](GUIDE.md#repeated-file-or-image-reads-after-recovery) · [Try the repeat-read demo](GUIDE.md#see-when-doctor-skips-a-repeat-read) · [Read code on demand](GUIDE.md#read-less-during-long-coding-tasks)

<a id="before-and-after-what-did-users-actually-gain"></a>
<a id="send-stable-rules-once"></a>
<a id="did-the-input-cache-help"></a>

## How much did the prompt cache hit rate improve?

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

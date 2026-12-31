# Codex Doctor

**Codex Doctor is a local performance tuning skill for Codex.** It helps you find out why a turn took 20 minutes, cut avoidable waits, reduce frequent context compaction and improve prompt cache hit rates.

[简体中文](README.zh-CN.md) · [Install](#install) · [Full guide](GUIDE.md)

<a id="what-v0120-helps-you-decide"></a>
<a id="before-and-after-what-did-users-actually-gain"></a>
<a id="reconnecting-or-no-noticeable-improvement"></a>
<a id="send-stable-rules-once"></a>
<a id="did-the-input-cache-help"></a>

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

[Measuring cache hits and costs](GUIDE.md#cache) · The public version measures how much text you omit. Actual cache hit rates and savings require provider usage and billing data.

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

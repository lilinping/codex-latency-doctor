# Codex Doctor

**Why did a three-line change take 20 minutes in Codex?**

Doctor finds where Codex spent time waiting, helps you fix settings that slow work down, and cuts repeated code reads and instructions in long chats.

[Install](#install) · [简体中文](README.zh-CN.md) · [Full guide](GUIDE.md)

<a id="what-v0120-helps-you-decide"></a>
<a id="before-and-after-what-did-users-actually-gain"></a>

## Should you wait or investigate?

| What you saw | What the local logs showed | What to do |
| --- | --- | --- |
| **23 minutes** without a reply | About **22 minutes** waiting for requests to start returning data. Tools ran for **under 10 seconds** in total. | Check the connection and retries first. Speeding up tests would barely help. |
| **13 minutes** without a reply | Codex was still making requests and running tools, with dozens of operations in the background. | Check the latest result and let the original task continue. Starting a second copy could duplicate the work. |

[Read the two Mac cases](CASE-STUDY.zh-CN.md#排查证据) (Chinese). These are observed waits. They do not measure time saved.

<a id="reconnecting-or-no-noticeable-improvement"></a>

## What Doctor can do for you

| When this happens | Use Doctor to… |
| --- | --- |
| Codex keeps showing “Reconnecting” | Check whether the original turn finished or stopped. Verify the file or message before repeating a write. |
| Context compacts every few messages | Find the affected chat and measure compaction where timings exist. With your approval, back up the settings, adjust when compaction starts and compare similar runs. |
| The same tool fails on every startup | Identify the failing tool, disable it if you no longer need it and restore the previous configuration if needed. |
| Codex rereads a whole file for a one-function edit | Read just the Python function. Skip the repeat read when the earlier code is still in context and the source matches. |

<a id="send-stable-rules-once"></a>
<a id="did-the-input-cache-help"></a>

## Send only what changed

Start with “Keep the checkout tests. Only change the free shipping threshold.” If the same chat still has those instructions, the next message can be “Raise it from $50 to $60.” Doctor helps keep stable instructions at the start for cache reuse. Restore the full brief whenever context is missing.

[Try the repeat-read demo](GUIDE.md#see-when-doctor-skips-a-repeat-read) · [Check input reuse and costs](GUIDE.md#cache). The public CLI measures how much text you leave out. Cache hits and charges require provider usage data.

<a id="install-the-skill-with-automatic-updates"></a>

## Install

You need Codex and Python 3.11 or later. Run these commands once in a terminal.

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
```

In a new Codex chat, select the `codex-latency-doctor` skill, include the local link to the slow chat and try this question.

> That turn took 20 minutes. When was Codex working, when was it waiting, and what should I change first? Leave settings and jobs untouched.

<a id="reproduce-the-timing-example-offline"></a>

[Try it offline](GUIDE.md#reproduce-the-timing-example-offline) · [Install the CLI](GUIDE.md#install) · [Change settings and roll back](GUIDE.md#rollback) · [Releases](https://github.com/lilinping/codex-latency-doctor/releases) · [MIT](LICENSE)

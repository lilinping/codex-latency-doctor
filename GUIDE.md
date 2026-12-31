# Codex Latency Doctor

[Project home](README.md) · [简体中文指南](GUIDE.zh-CN.md) · [Skill instructions](skills/codex-latency-doctor/SKILL.md) · [Releases](https://github.com/lilinping/codex-latency-doctor/releases) · [MIT license](LICENSE)

To explore the report format, [compare the two offline examples](#reproduce-the-timing-example-offline). To investigate a pause in your own chat, [install the skill or CLI](#install) and [check the incident window](#diagnose-a-pause).

[Reconnects](#reconnecting-or-no-noticeable-improvement) · [One slow chat](#review-one-slow-chat) · [Cache reuse](#cache) · [Changes and rollback](#rollback) · [Sharing safely](#data-and-scope)

## First check in three steps

1. Select the [`codex-latency-doctor` skill](skills/codex-latency-doctor/SKILL.md) in a new Codex chat. If it is missing, [install the plugin](#install-the-skill-with-automatic-updates).
2. Send the request below. Add the local chat link if you know which turn stalled.
3. Check the time range and missing records. If the job finished, reuse its output. If the outcome is uncertain, check the original job and destination before repeating a write.

```text
$codex-latency-doctor:codex-latency-doctor One turn took 20 minutes. Which part took longest? Check local records for tools, request waits, reconnects and compaction. Show the evidence and any unexplained gaps. Leave settings and jobs unchanged.
```

### Reproduce the timing example offline

At the repository root, use Python 3.11 or newer to compare the fictional [baseline](examples/before.json) and [follow-up](examples/after.json). You can run this without an account or access to a personal chat.

```sh
python3 -B skills/codex-latency-doctor/scripts/doctor.py --json compare examples/before.json examples/after.json
```

Read `metrics.model_header_median` for the medians and sample counts, then inspect `metrics.tool_median.change`. A value of `null` means the evidence is missing. A zero would mean no measured change. Both reports record three compaction requests. The counts alone tell us nothing about their duration.

<a id="what-v0120-helps-you-decide"></a>
<a id="before-and-after-what-did-users-actually-gain"></a>

| What you can check | Example result | What remains unknown |
| --- | --- | --- |
| Two synthetic one-hour reports, four header waits each | Median **12.5 s → 9.0 s**. The tool-time difference is `null` because both reports lack tool samples | Time to the first visible answer and any real-world speedup |
| Sending `Keep tests` with `Fix typo` versus sending just the change in a chat that retains the rules | **20 → 8 UTF-8 bytes**. The longer input includes two line breaks | Provider cache hits, actual charges and time saved |
| [A short, uncontrolled Mac observation](CASE-STUDY.zh-CN.md) after fixing tool startup errors | Those errors disappeared. Short requests took about **8 s before and 9–12 s after** | Whether the change caused the timing difference |

**Check the denominator.** In a copy of the second report, change `at_least_30_seconds` to 8 while keeping `samples` at 4. Run the comparison with that copy. Version 0.12.1 leaves the affected count and its change unknown. Earlier versions could report an increase of seven waits from those impossible numbers. The independent median remains visible. [Regression tests](tests/test_comparison.py)

**What the public build measures.** The CLI reports recorded events and selected timings. The [Mac case study](CASE-STUDY.zh-CN.md) describes one local setup. Changes made on that machine do not become defaults when you install this package. Context compaction, input bytes, cache reuse and money spent each need their own evidence. The report cannot tell how much of an unexplained interval was idle.

### See when Doctor skips a repeat read

Run these from the repository root with Python 3.11 or later. Both demos use temporary files and fictional data. No account is required.

```sh
python3 examples/retained.py
python3 examples/pause.py
```

[The first demo](examples/retained.py) reads a shipping function. The first read returns 56 bytes of code. The next returns no code because the chat still has the same function. Change the threshold to $60 and Doctor returns the updated code. Sending just the change shortens the follow-up from 88 bytes to 25. Check provider usage for actual charges.

[The second demo](examples/pause.py) recreates two 90-second turns. Both got a response after reconnecting. Doctor finds that one turn finished and the other stopped. Check the target file before repeating a write.

## Install

The bundled script and CLI need Python 3.11 or newer. The skill can run the script without a separate CLI installation. From a checkout you can use `python3 -ESB skills/codex-latency-doctor/scripts/doctor.py --version`. Replace `python3` with the right interpreter for your system.

### Install the skill with automatic updates

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
codex plugin list --marketplace lilinping-tools --json
```

Check that the plugin is enabled, installed and sourced from Git. Codex checks for updates at startup. To refresh manually, run `codex plugin marketplace upgrade lilinping-tools`. Verify the skill appears in a new chat before moving an older copy outside the skills directory.

For a fixed snapshot, enter the following in Codex. This copy appears as `$codex-latency-doctor` and stays pinned. Examples below describe this checkout. The [v0.12.1 release](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.12.1) may lack newer fields on `main`.

```text
$skill-installer Install https://github.com/lilinping/codex-latency-doctor/tree/v0.12.1/skills/codex-latency-doctor
```

### Install the CLI in Windows PowerShell

At the repository root, run the following. For later commands, replace `codex-latency-doctor` with `& $doctorPython -m codex_latency_doctor`.

```powershell
py -3 -m venv .venv
$doctorPython = '.\.venv\Scripts\python.exe'
& $doctorPython -m pip install .
& $doctorPython -m codex_latency_doctor --version
```

### Install the CLI on macOS and Linux

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
codex-latency-doctor --version
```

## Diagnose a pause

### When a single turn takes 20 minutes

Start with the incident window, from 1 to 168 hours. Put global options such as `--codex-home` and `--json` before the subcommand.

```sh
codex-latency-doctor audit --hours 1
codex-latency-doctor tasks --hours 1 --scope interactive --limit 5
```

| What happened during the silence? | Evidence and next step |
| --- | --- |
| A tool was running or the agent explicitly waited | Look for the original tool result, elapsed time and sleep commands. Check when the result became available and when the next useful action began. A gap between those events may warrant a closer look |
| A model step had started | Time to HTTP headers can include setup and retries. Streaming and time to visible text require separate observations |
| Context was compacted | Separate requests before the turn from those in the middle. Check the last completed step and what the agent did after compaction. One request may generate multiple HTTP rows |
| The logs have a gap | Check the scanned window, truncation, local sleep and wake events on macOS, and the correct Codex home. Leave unexplained time unassigned. Overlapping timings cannot be added or subtracted to infer idle time |

For an apparent two-day burst of compaction, set `--hours 48` on both commands. Compare the effective threshold, sampled peak, full context window and paired durations for similar workloads. Narrow repeated reads before adjusting a threshold.

<a id="reconnecting-or-no-noticeable-improvement"></a>

### When Codex shows “Reconnecting 1/5”

```sh
codex-latency-doctor reconnect THREAD_ID --hours 1
```

Replace `THREAD_ID` with the affected chat ID. [Reconnect evidence](skills/codex-latency-doctor/references/recovery.md#reconnect-evidence) groups retries by turn. Later headers alone leave the outcome uncertain. A `completed` turn can still need a separate check of an external operation. For `failed` or `interrupted`, preserve completed work and verify pending side effects before resuming.

- Separate a rate limit from a capacity error. For a stopped capacity case, try `codex-latency-doctor --json nearby --error server_overloaded --model MODEL --effort EFFORT --input text` with the actual model and effort. This searches the local catalog without changing models or submitting work.
- For transport failures, `network --samples 3 --compare-direct` makes external curl requests and bypasses curl's proxy on the direct route. Run it only if the routes are allowed. On macOS, `--compare-macos-proxy` adds the fixed HTTPS proxy. An HTTP 401 confirms that the probe received a response. Check authentication and stream stability separately.

## Compare chats

### Review one slow chat

Use the bare UUID after `codex://threads/`. The default page covers up to five recent closed turns. If `older_turns_omitted` is true, widen the sample to 25 or select a week. A false `has_more` can still leave older turns outside that sample.

```sh
codex-latency-doctor --json review THREAD_ID --limit 25
codex-latency-doctor --json review THREAD_ID --after CURSOR
```

Use `--after` only for **newer** completions with that chat's `next_cursor`. Follow `has_more` while the cursor advances. A successful empty page means no new indexed completions. A `current_segment` cursor expires when the segment changes. On `invalid_index` retain the last good cursor. [Review details](skills/codex-latency-doctor/references/recovery.md#incremental-chat-review)

### Review a calendar week

```sh
codex-latency-doctor --json review THREAD_ID --week 2026-11-23
codex-latency-doctor --json review THREAD_ID --week 2026-11-23 --after CURSOR
```

Choose a local Monday. Continue with the same week and cursor until the page sequence ends. Include active and archived chats updated since that Monday, even if updated later. Count each chat once when `week.activity_evidence` confirms a dated turn or item. Report missing coverage. [Calendar rules](skills/codex-latency-doctor/references/recovery.md#calendar-week-review)

For cross-chat comparisons, `tasks --scope background` selects background work and `--scope all` includes unclassified chats. Labels such as `task_…` are local to one report. If a prior decision is missing, `--json related --project "/path/to/project" calendar inventory` searches titles and names in the exact directory. It returns an ID only for a unique match.

### Repeated file or image reads after recovery

Check whether the artifact or question changed. If tests still apply to the current build and a keyboard check was interrupted, resume the keyboard check. Repeated image counts alone cannot show whether the same image was needed again.

On `main`, `adjacent_single_read_repeats` flags consecutive identical single read actions in the same directory. `memory_reads.global_index_commands` and `compactions_with_early_index_read` help find shared-index reads around recovery. Missing evidence stays unknown.

Preview the optional recovery reminder with `harness install --dry-run`. With permission, `harness install` registers fixed text for compaction and resume. Review that specific hook before trusting it. Use `harness status` and `harness remove` to inspect or withdraw it. [Desktop and terminal steps](skills/codex-latency-doctor/references/recovery.md#enable-the-native-reminder)

## Read less during long coding tasks

```sh
codex-latency-doctor focus skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py reference
```

Choose unique top-level Python functions or classes in an ordinary UTF-8 file up to 1 MiB. Use relative paths inside the working directory without symlinks. Errors exit 2 without partial source. Read dependencies separately. Output may contain private code.

Use `--retained RECEIPT` only while you still have the complete selection. Unchanged path, bytes and ordered names yield a short acknowledgement. Changes return the selection. After compaction, a reset or uncertainty, omit the receipt to restore the source.

### Send stable rules once

In a fresh scratch directory, reproduce the [byte counts in the table](#before-and-after-what-did-users-actually-gain). These commands create two files without trailing newlines.

```sh
printf '%s' 'Keep tests' > rules.md
printf '%s' 'Fix typo' > change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

The counts are `resend_bytes=20`, `follow_up_bytes=8` and `omitted_bytes=12`. Both `server_cache_hit_pct` and `latency_saved_ms` are `null`.

For a first request use `prompt --rules rules.md --task first.md` with trusted instructions and a complete brief. Use `prompt --follow-up retained --task change.md` only when the same chat still has those rules and the necessary context. Both commands print raw private text locally. After a reset or changed rules, restore the current instructions and task.

<a id="cache"></a>

### Did the input cache help?

Use actual per-request counters from the same workload. Divide **total cached input tokens by total input tokens**, including cached tokens in the denominator. Subtract the cached count to report uncached input. Separate cold starts, first turns after compaction and ordinary follow-ups. Missing counters or zero total input leave the share unknown.

Doctor v0.12.1 does not collect provider `cached_input_tokens` or billing records. Confirm actual charges against the relevant account's usage and invoice for the same period. A smaller prompt, a local reuse receipt or a cache percentage alone cannot establish a saving.

<a id="cache-history"></a>

### Cache history on one machine

**What changed since we started comparing weeks?** In the original seven-day baseline ending Dec 7, 2026, the cache covered **95.6256%** of input tokens (4,168 of 4,556 turns measured). The next week it covered **95.9094%** (3,858/4,017). At 22:00 on Dec 31, about 24 days and 8 hours after the baseline closed, the latest seven days reached **96.6427%** (6,300/6,537). That is **+1.0171 percentage points** across measured turns. The tasks changed, so this trend alone cannot tell you how much time or money Doctor saved.

For the same three windows, uncached input averaged 58,155, 28,549 and 40,242 tokens per measured turn. To reproduce this number, subtract cached input from total input and divide by measured turns. A hit rate can rise even while the average uncached input goes up, as it did between the second and third windows.

The earliest measurable seven days (Aug 11–17, 2026) had a **97.2687%** hit rate, with counters for only 20/36 turns. In the seven days ending Dec 31 at 22:00 it was **96.6427%** (6,300/6,537 turns, -0.6260 percentage points).

The rate fell three weeks in a row from 97.6342% (week of Nov 2) to 95.4489% (Nov 23). It recovered to 97.0706% (Dec 14), then fell to 96.2273% (Dec 21), 0.7783 percentage points above Nov 23.

Weeks use turn completion dates in 2026 (UTC+8). Divide summed cached input by summed input for turns with validated counters. Missing or unverifiable counts are excluded. A dash indicates no measurement. Differences use unrounded rates. The first measurement on Aug 11 was 142 calendar days before Dec 31.

| Window | Measured/closed turns | Cached / total input tokens | Hit rate |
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

\* Partial week. The separate seven-day windows below exclude the end instant. The original before/after change was +0.2838 percentage points. These windows overlap the weekly table. Do not add them.

| Window | Measured/closed turns | Cached / total input tokens | Hit rate |
| --- | ---: | ---: | ---: |
| 08-11 00:00:00 – 08-18 00:00:00 | 20/36 | 172,005,760 / 176,835,686 | 97.2687% |
| 11-30 14:09:07 – 12-07 14:09:07 | 4,168/4,556 | 5,298,740,224 / 5,541,131,552 | 95.6256% |
| 12-07 14:09:07 – 12-14 14:09:07 | 3,858/4,017 | 2,582,386,944 / 2,692,528,702 | 95.9094% |
| 12-24 22:00:00 – 12-31 22:00:00 | 6,300/6,537 | 7,297,951,905 / 7,551,475,489 | 96.6427% |

Workload and coverage varied. To assess a change, compare uncached input and elapsed time for equally successful runs of the same task.

<a id="measurements"></a>

### What changed on a real handoff task?

**Dec 30 matched task.** The comparison below isolates follow-up choices within each batch. It cannot explain the historical trend.

We used the same 16 answers for two comparisons. **Within each batch** we varied how much text the user sent on a follow-up. **Across batches** we compared connection methods. Each comparison answers a different question.

**Setup.** We anonymized a real handoff, asked Codex to check six records and then narrowed the scope to five. Each batch had four fresh chats with two turns each. Every chat started with the full brief. The follow-ups used this order — resend, change only, change only, resend. Both batches used the same model, reasoning effort and scoring rules. All 16 answers matched the expected fields, types and values.

#### 1. Sending less repeated text improved the cache hit rate

We used `prompt --rules rules.md --task delta.md` to resend the instructions. When the chat retained all the rules, we used `prompt --follow-up retained --task delta.md` to send the change alone. Each follow-up shrank from 998 to 151 UTF-8 bytes.

| Sample | Resend, cached / total input | Change only, cached / total input | Uncached input tokens |
| --- | ---: | ---: | ---: |
| First batch, follow-ups | 23,532 / 24,341 | 23,548 / 23,888 | 809 → 340, down 58.0% |
| Repeat, follow-ups | 23,528 / 24,248 | 23,528 / 23,778 | 720 → 250, down 65.3% |
| First batch, including initial turns | 39,916 / 47,879 | 39,932 / 47,442 | 7,963 → 7,510, down 5.7% |
| Repeat, including initial turns | 39,912 / 47,782 | 39,912 / 47,312 | 7,870 → 7,400, down 6.0% |

Each cell totals two chats. In the first batch, follow-ups had 16 more cached tokens and 453 fewer input tokens. In the repeat, cached tokens stayed constant while input fell by 470 tokens. Less repeated input explains most of the higher hit rate. Mean follow-up time went from 115.97 s to 115.78 s in the first batch and from 5.15 s to 5.59 s in the repeat. We saw no consistent speedup from shorter prompts.

#### 2. Diagnosing connection retries cut the wait

A separate trace showed repeated WebSocket attempts until Codex fell back to HTTP 111.807 seconds after launch. We excluded that diagnostic run from the comparison. For the repeat, we manually selected HTTP for new processes, kept the same service and sign-in method, and enabled extra connection logging. Inputs matched across batches for every turn.

| Eight turns per batch | Original connection | HTTP from the start |
| --- | ---: | ---: |
| Median time to first token | 113.12 s | 4.05 s |
| Median process time from launch to exit | 116.02 s | 5.51 s |
| Sum of all eight process times | 927.60 s | 44.07 s |
| Correct answers | 8/8 | 8/8 |

Time to first token starts at the beginning of a turn and includes model processing. Total process time already includes that interval. The records cannot isolate idle time or per-turn charges. Batches ran at different times, so these figures describe this network and workload.

**Version and sources.** We ran [Doctor v0.11.0](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.11.0) and used native Codex per-turn token counts and local timers. The [prompt code](skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py) in v0.12.1 is identical. An offline replay with v0.12.1 reproduced all 16 inputs byte for byte. Timings come from the original live runs.

## Compare before and after a change

After the baseline workload, save the first report. Wait for a separate one-hour window with the same task, model, effort, tool mix and similar initial context before saving the second. Use fresh filenames.

```sh
codex-latency-doctor --json audit --hours 1 > before.json
```

```sh
codex-latency-doctor --json audit --hours 1 > after.json
codex-latency-doctor compare before.json after.json
```

Record first visible output and final success separately. `page_latency` summarizes successful client durations on the current review page. Failures and interruptions are counted separately. P90 uses nearest rank and requires ten valid samples. Overlapping, truncated or mismatched windows can suppress changes.

<a id="rollback"></a>

## Change, verify, and roll back

Start with a dry run. The threshold below illustrates the syntax. Pick the setting from your own evidence.

```sh
codex-latency-doctor apply --dry-run --compact-tokens 120000
```

A preview creates no backup. With approval, close other config writers and omit `--dry-run` to back up and update `config.toml`. Keep the returned `backup_id`, run `codex-latency-doctor verify` and check the original symptom. Wait for active jobs to finish before restarting. To restore the confirmed unchanged configuration, use `codex-latency-doctor rollback BACKUP_ID`.

Other targeted options include `--reasoning-effort`, `--disable-mcp NAME`, `--enable-mcp NAME` and macOS `--prevent-idle-sleep`. `--use-memories off` controls automatic shared memory use for new chats and leaves saved history intact. Test affected workflows after changing a setting.

### Recover from an interrupted apply

In the same Codex home, repeat the preview and use `codex-latency-doctor --json backups`. A matching digest confirms file state. Confirm the backup belongs to the intended operation before rolling back. Leave the file untouched if the match is uncertain.

## Troubleshooting

Use the same `--codex-home` as the affected session. A missing or unsupported log format limits coverage. `verify` needs the Codex CLI on `PATH` and a compatible startup check. The network probe requires curl. Power checks are macOS only. [Full setup, troubleshooting and examples at the previous revision](https://github.com/lilinping/codex-latency-doctor/blob/9d2bb83eeb2f8d72de8fbdf7e75d808d154eed57/README.md)

## Data and scope

Share the version, command name, counts and rounded timings. Keep raw reports, timestamps, paths, chat links, cursors, screenshots and backups private. Backups can contain secrets. Installation alone leaves your Codex settings unchanged.

## Test

```sh
PYTHONPATH=skills/codex-latency-doctor/scripts python3 -BS -m unittest discover -s tests -v
```

## Citation

Use [CITATION.cff](CITATION.cff) or **Cite this repository**. Include the tag or `git rev-parse HEAD` and the [case study](CASE-STUDY.zh-CN.md) at that revision when citing its observations.

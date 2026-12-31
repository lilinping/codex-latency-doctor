# Codex Latency Doctor

[简体中文](README.zh-CN.md) · [Skill instructions](skills/codex-latency-doctor/SKILL.md) · [Releases](https://github.com/lilinping/codex-latency-doctor/releases) · [MIT license](LICENSE)

**One Codex turn took 20 minutes. What was it waiting for in the middle?** Give `codex-latency-doctor` a time window or chat ID. Use its local report to find the longest recorded wait and check whether a tool was running, a request was waiting for headers, the connection was retrying or Codex was compacting context. When the records overlap or have gaps, leave the unexplained time open.

Compare similar turns by time to response headers, successful turn duration, failures and interruptions. For cache reuse, check the provider’s cached and total input counts. For actual charges, check the account’s bill.

<a id="what-v0120-helps-you-decide"></a>
<a id="before-and-after-what-did-users-actually-gain"></a>

| What you can check | Example result | What remains unknown |
| --- | --- | --- |
| Two synthetic one-hour reports, four header waits each | Median **12.5 s → 9.0 s**. The tool-time difference is `None` because both reports lack tool samples | Time to the first visible answer and any real-world speedup |
| Sending `Keep tests` with `Fix typo` versus sending just the change in a chat that retains the rules | **20 → 8 UTF-8 bytes**. The longer input includes two line breaks | Provider cache hits, actual charges and time saved |
| [A short, uncontrolled Mac observation](CASE-STUDY.zh-CN.md) after fixing tool startup errors | Those errors disappeared. Short requests took about **8 s before and 9–12 s after** | Whether the change caused the timing difference |

## First check in three steps

1. Select the [`codex-latency-doctor` skill](skills/codex-latency-doctor/SKILL.md) in a new Codex chat. If it is missing, [install the plugin](#install-the-skill-with-automatic-updates).
2. Send the request below. Add the local chat link if you know which turn stalled.
3. Check the time range and missing records. If the job finished, reuse its output. If the outcome is uncertain, check the original job and destination before repeating a write.

```text
$codex-latency-doctor:codex-latency-doctor One turn took 20 minutes. Which part took longest? Check local records for tools, request waits, reconnects and compaction. Show the evidence and any unexplained gaps. Leave settings and jobs unchanged.
```

### Reproduce the timing example offline

Run this from the repository root on macOS or Linux with Python 3.12. The [comparison test](tests/test_comparison.py) creates two temporary reports with fictional data. It works without a Codex account or access to your chat history.

```sh
PYTHONPATH=skills/codex-latency-doctor/scripts:tests python3.12 -BS - <<'PY'
from test_comparison import ComparisonTests
from codex_latency_doctor.comparison import compare_audits

case = ComparisonTests()
case.setUp()
try:
    case.write(case.snapshot(8), case.snapshot(10, median=9))
    metrics = compare_audits(case.before, case.after)["metrics"]
    print(metrics["model_header_median"])
    print(metrics["tool_median"]["change"])
finally:
    case.doCleanups()
PY
```

```text
{'before': 12.5, 'after': 9, 'change': -3.5, 'before_samples': 4, 'after_samples': 4}
None
```

## Install

The bundled script and CLI need Python 3.11 or newer. The skill can run the script without a separate CLI installation. From a checkout you can use `python3 -ESB skills/codex-latency-doctor/scripts/doctor.py --version`. Replace `python3` with the right interpreter for your system.

### Install the skill with automatic updates

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
codex plugin list --marketplace lilinping-tools --json
```

Check that the plugin is enabled, installed and sourced from Git. Codex checks for updates at startup. To refresh manually, run `codex plugin marketplace upgrade lilinping-tools`. Verify the skill appears in a new chat before moving an older copy outside the skills directory.

For a fixed snapshot, enter the following in Codex. This copy appears as `$codex-latency-doctor` and stays pinned. Examples below describe this checkout. The [v0.12.0 release](https://github.com/lilinping/codex-latency-doctor/releases/tag/v0.12.0) may lack newer fields on `main`.

```text
$skill-installer Install https://github.com/lilinping/codex-latency-doctor/tree/v0.12.0/skills/codex-latency-doctor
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

In a fresh scratch directory, try the byte-count example. These commands create two files without trailing newlines.

```sh
printf '%s' 'Keep tests' > rules.md
printf '%s' 'Fix typo' > change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

The counts are `resend_bytes=20`, `follow_up_bytes=8` and `omitted_bytes=12`. Both `server_cache_hit_pct` and `latency_saved_ms` are `null`.

For a first request use `prompt --rules rules.md --task first.md` with trusted instructions and a complete brief. Use `prompt --follow-up retained --task change.md` only when the same chat still has those rules and the necessary context. Both commands print raw private text locally. After a reset or changed rules, restore the current instructions and task.

### Did the input cache help?

Use actual per-request counters from the same workload. Divide **total cached input tokens by total input tokens**, including cached tokens in the denominator. Subtract the cached count to report uncached input. Separate cold starts, first turns after compaction and ordinary follow-ups. Missing counters or zero total input leave the share unknown.

Doctor v0.12.0 does not collect provider `cached_input_tokens` or billing records. Confirm actual charges against the relevant account's usage and invoice for the same period. A smaller prompt, a local reuse receipt or a cache percentage alone cannot establish a saving.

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

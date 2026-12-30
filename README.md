# Codex Latency Doctor

[简体中文使用指南](README.zh-CN.md) · [Chinese case study](CASE-STUDY.zh-CN.md) · [Releases](https://github.com/lilinping/codex-latency-doctor/releases)

When Codex goes quiet, find out whether it is waiting on a response, running a tool, compacting context, or retrying a connection. Doctor reads local evidence. Installing it does not speed up the model or change your settings. This is an independent [MIT-licensed project](LICENSE).

## Read less during long coding tasks

From the project root, request the definitions needed for the next decision. For example, in this repository:

```sh
codex-latency-doctor focus skills/codex-latency-doctor/scripts/codex_latency_doctor/prompt.py reference
```

Use `--json` before `focus` for scripts. To recheck while the complete selection is still available, append `--retained RECEIPT` using the final receipt from that read. The same file path, bytes and ordered names yield a short acknowledgement. Any change returns all requested definitions. After compaction, truncation, a new chat or uncertainty, omit the option to restore the selection. Never reuse a receipt alone as evidence of retained context.

Choose one or more unique top-level Python functions or classes. Only ordinary UTF-8 .py files up to 1 MiB below the working directory are supported. Use relative paths without symlinks. Errors exit 2 without partial source. Read dependencies, callers and fresh job receipts separately. Fall back to direct inspection when necessary. Output may expose private source. No source is executed or stored by Doctor. Smaller local outputs do not prove fewer compactions or faster responses.

## When a single turn takes 20 minutes

Ask Doctor to find the longest interval, separate tool execution from waiting, and identify work that already finished. Reuse that output before starting another run. [Compare similar turns](#compare-before-and-after-a-change) with the same task and model.

For [input caching](#did-the-input-cache-help), divide total cached input tokens by total input tokens across the same requests. Missing counters or a zero denominator leave the rate unknown. Doctor v0.12.0 cannot infer provider cache hits from shorter prompts.

## First check in three steps

1. **In a new Codex chat, paste this:**
   ```text
   $codex-latency-doctor:codex-latency-doctor Codex went quiet in the last hour. Check local logs only. What was it waiting for? Give me the evidence and one next step. Don't change settings or retry work.
   ```
   If Doctor is not in the skill picker, follow the [two-command plugin install](#install-the-skill-with-automatic-updates), open a new chat and paste the same line. You don't need the standalone CLI.
2. **Read what the evidence says.** A slow tool points to the original job's output. For a disconnect, give Doctor the affected chat's local link and ask whether that same turn finished.
3. **Resume only unfinished work.** If Doctor cannot tell whether a write or publish went through, check the original destination before you retry. If the job already finished, stop here.

### What v0.12.0 helps you decide

| Problem | What Doctor can tell you |
| --- | --- |
| Several reconnects in one chat | Groups retry rows by turn. Distinguishes quota from capacity; only a stopped capacity case with matching evidence can yield an offline model suggestion. It doesn't switch models or rerun the task. |
| Long silence | Separates recorded tool time, waits for response headers and context compaction. On a Mac, compare the timing with sleep/wake. Missing records stay unknown. |
| A change didn't feel faster | Compares like-for-like local audit reports; keeps successful timings separate from failures. A response header is not the first visible answer. |
| Context gets sent or read again | Reuse confirmed results and bring forward only the missing work. Less repeated text is useful, but it does **not** prove a provider cache hit. [How to measure it](#did-the-input-cache-help) |

### Before and after: what did users actually gain?

| Observation and conditions | Before → after | What it shows |
| --- | --- | --- |
| One Mac, short tasks around cleanup of failing tool registrations; short observation window, not a controlled benchmark | Short requests: ~8 s → ~9–12 s. The corresponding startup errors stopped appearing. | The repeated errors went away; these tasks did **not** get faster. [Anonymized case](CASE-STUDY.zh-CN.md) |
| [Public CLI test](tests/test_comparison.py); two separate one-hour synthetic reports, four paired waits per window | Median wait for response headers: 12.5 s → 9.0 s (−3.5 s) | Demonstrates the comparison calculation, **not** a user speedup. [Compare your own runs](#compare-before-and-after-a-change) |

For your own comparison, repeat the same read-only task with the same model, effort and similar context. Record the time to first visible output, whether the task finished, and the number of attempts. Do not claim improvement from unmatched runs.

### Did the input cache help?

Ask Doctor: **“What did we repeat? If the actual input and cached-token counts are missing, say unknown.”** Reusing a prior result or finding an old chat is not the same as the provider reusing cached input. v0.12.0 does not collect the provider's `cached_input_tokens` counter.

If you already have usage for comparable requests, calculate **cached share of input tokens** as **sum(cached input) / sum(total input)**, not the average of per-request percentages. Total input includes cached tokens. Report the uncached count as well. Separate cold starts, the first turn after compaction, and ordinary follow-ups. Missing counters or zero total input mean **unknown**, not 0%.

### Send stable rules once

Create three UTF-8 files. Keep trusted instructions in `rules.md`, the initial goal and required context in `first.md`, and the complete change in `change.md`. In an existing chat you can simply type the change.

```sh
codex-latency-doctor prompt --rules rules.md --task first.md
codex-latency-doctor prompt --follow-up retained --task change.md
codex-latency-doctor --json prompt --compare --rules rules.md --task change.md
```

Use `--follow-up retained` only when the caller knows the same chat retains the required history and the rules are unchanged. A bare flag fails without printing the prompt. If the state is unknown, reset or changed, use `--rules` with current rules and a complete task.

The first two commands **print private content** for your runner. They never send it or save a session. Use the first form for a new chat, a stateless request, or missing context. Use the second only when your runner retains the conversation **and** the rules. Include new constraints, decisions and required evidence. After a reset or uncertain handoff, restore the current rules and a short, complete task brief. Keep changing data after the stable prefix.

The last command prints counts only. It compares resending the rules with sending the same change alone. For files containing exactly `Keep tests` and `Fix typo` without trailing newlines, that is **20 → 8 UTF-8 bytes**, including the two LF separators in the first form. Counts exclude JSON overhead. This measures local text only. Provider cache hits, costs and latency remain unknown.

Use `--task -` for UTF-8 stdin (1 MiB per text input, BOM removed, LF normalized). Use `--task-ref FILE` instead only when the runner already reads that project-relative file from the same directory and version. A reference includes its path and does not measure later file reads. Without `--compare`, global `--json` emits message input with trusted rules as developer and task as user. Keep private output out of logs.

## Reconnecting, or no noticeable improvement?

**Check what is actually running.** From this checkout's root on macOS/Linux:

```sh
python3 -E -S -B skills/codex-latency-doctor/scripts/doctor.py --version
python3 -E -S -B skills/codex-latency-doctor/scripts/doctor.py reconnect THREAD_ID --hours 1
```

In PowerShell replace `python3` with `py -3`. Replace `THREAD_ID` with the chat UUID or its local `codex://threads/UUID` link. For a managed skill, run **its** `scripts/doctor.py` by absolute path. For the CLI check `codex-latency-doctor --version` separately. The v0.12.0 CLI and skill report **turn-outcomes-v1**. Installation alone does not change Codex or speed up tasks.

**Read the result before retrying.** This check reads one chat's local runtime logs and terminal index metadata, not its transcript. No account, network probe, config change, restart or command replay. `--json` goes before the command; `--limit 25` includes up to 25 affected turns. A successful command means the scan ran, not that a stream recovered.

| Observation | Next action |
| --- | --- |
| Three retry rows, one affected turn, later headers, `unverified` | Headers are not a finished turn. Check the original job and any write/publish receipt. Do not duplicate it. |
| `completed` | The index records that same turn as completed after the last signal. Check the actual result before resuming; the UI and external command outcome remain unverified. |
| `failed` or `interrupted` | Save the last confirmed step. Verify outstanding side effects first, then resume only the missing work. |
| `rate_limit` or `capacity` | Check limits and provider guidance, not the proxy. A generic “stream disconnected” wrapper can obscure service errors. |
| `request_transport` or `stream_transport` | Compare the actual route and wake time with the failure. A later HTTPS probe cannot certify streaming. |
| Missing, unbound, truncated or ambiguous evidence | Check the selected Codex home and incident window. A custom log or SQLite directory may not be covered. Absence of evidence is not stability. |

**Measure the effect.** Repeat a representative read-only task with the same model, effort, tool mix and similar starting context. Record time to first visible output separately. Run `--json review THREAD_ID --limit 25` with the bare UUID. `page_latency` counts failures and interruptions separately and gives successful client durations only for that page. Compare matched, non-overlapping work, not two views of the same turns. P90 is nearest rank, withheld below ten valid samples. A faster header median alongside more failures or a worse tail is not evidence of a better experience. [Matching rules](skills/codex-latency-doctor/references/recovery.md#reconnect-evidence).

After a capacity error, check the original receipt before retrying. For an offline suggestion, substitute the actual model and effort below. A catalog match does not establish live availability. No settings are changed and no task is submitted.

`codex-latency-doctor --json nearby --error server_overloaded --model MODEL --effort EFFORT --input text`

## Install

The recommended skill installation follows this repository's `main` branch. The standalone CLI commands below install the published v0.12.0 wheel.

Requires Python 3.11+ on Windows 10/11, macOS, or Linux. Check `py -3 --version` in PowerShell or `python3 --version` on macOS and Linux. If Windows has no `py` launcher, check `python --version` and use `python` in the virtual environment setup below. If you have several versions, you can select one explicitly, for example `py -3.12` or `python3.12`. Open a fresh terminal after installing Python. [Python downloads](https://www.python.org/downloads/)

### Install the skill with automatic updates

Use a Codex version that supports `codex plugin marketplace` and has access to Git. Run these two commands once in PowerShell, macOS or Linux, or paste them into a Codex chat and ask Codex to run them on your machine.

```sh
codex plugin marketplace add lilinping/codex-latency-doctor --ref main
codex plugin add codex-latency-doctor@lilinping-tools
```

On startup, Codex checks the Git marketplace in the background and refreshes the installed skill. If the source is offline, the cached version remains usable. `codex plugin list --marketplace lilinping-tools --json` shows the installed version. Look for `installed: true`, `enabled: true` and `marketplaceSource.sourceType` set to `git`. To check immediately, run `codex plugin marketplace upgrade lilinping-tools`.

In a new chat, select the skill from the `$` picker or enter its full name. The skill uses your existing Python installation.

```text
$codex-latency-doctor:codex-latency-doctor Investigate long pauses over the last 24 hours. Use read-only checks and report the log coverage.
```

**Migrating a previous installation.** `$skill-installer` copies a snapshot, even when its URL contains `main`. Run the two marketplace commands above and verify that the managed skill appears in a new chat. Then move the old `skills/codex-latency-doctor` folder outside the Codex `skills` directory as a backup. The default Codex home is `.codex` under your user home, unless `CODEX_HOME` points elsewhere. Update saved prompts that point directly at the old folder to use the full skill name above.

**Fixed version.** For a deliberate pin or a client without plugin support, use the command below in Codex. This copy stays on v0.12.0 and appears as `$codex-latency-doctor`.

```text
$skill-installer Install https://github.com/lilinping/codex-latency-doctor/tree/v0.12.0/skills/codex-latency-doctor
```

### Install the CLI in Windows PowerShell

Run these commands in a writable directory. Run the later PowerShell examples from the same directory.

For Codex running inside WSL, follow the Linux steps inside that WSL distribution. Use PowerShell for a native Windows Codex installation.

```powershell
py -3 -m venv .venv
$doctorPython = '.\.venv\Scripts\python.exe'
& $doctorPython -m pip install 'https://github.com/lilinping/codex-latency-doctor/releases/download/v0.12.0/codex_latency_doctor-0.12.0-py3-none-any.whl'
& $doctorPython -m codex_latency_doctor --version
& $doctorPython -m codex_latency_doctor audit --hours 24
```

Calling the virtual environment's Python executable directly avoids activating the environment or changing the PowerShell execution policy. In a new PowerShell window, return to the installation directory and set `$doctorPython` again as shown above.

### Install the CLI on macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install 'https://github.com/lilinping/codex-latency-doctor/releases/download/v0.12.0/codex_latency_doctor-0.12.0-py3-none-any.whl'
codex-latency-doctor --version
codex-latency-doctor audit --hours 24
```

From a checkout, you can also install with `python -m pip install .` inside an active virtual environment or run the bundled launcher directly, for example `python3 -B skills/codex-latency-doctor/scripts/doctor.py audit --hours 24` on macOS and Linux.

## Diagnose a pause

1. Note roughly when the pause occurred. Run `audit --hours 1` immediately after a recent incident, or choose a window from 1 to 168 hours to cover it. Check the log status, the time of the oldest scanned row and whether the scan was truncated.
2. Compare configured and observed compaction thresholds, then check compaction requests and duration, model retries and errors, and completed tool timings. Step-to-HTTP-header timing includes local preparation and possible retries through the first successful response headers. Streaming and unpaired requests need separate evidence. On macOS, check whether connection errors occurred near sleep or wake.
3. If connectivity is in question, run `network --samples 3 --compare-direct`. The default route uses curl's environment and the direct route bypasses curl's proxy. A system VPN can affect both. An HTTP 401 establishes that the unauthenticated probe received a response. Check model authentication and stream stability independently. If all selected routes fail to get an HTTP response, the command reports `no_http_response` and exits nonzero.

### When Codex shows “Reconnecting 1/5”

Check `model_retry_rows_by_reason` in `audit` near the incident time, alongside SSE and WebSocket error counts. Distinguish send failures and interrupted response streams from capacity and rate limits. A later successful HTTP response in the same turn confirms that headers arrived. Use the same-turn terminal index check above before deciding what to resume. If the result of a write is unclear, check the actual state before retrying.

On macOS, `network --samples 3 --compare-direct --compare-macos-proxy` also tests the fixed system HTTPS proxy explicitly. This is a separate route from curl's environment. Automatic proxy configuration, discovery and destination-specific routing need their own check. If sleep or wake coincides with disconnects, check the running app's idle sleep assertion. Use the effective client route and stream evidence to decide whether to change a route.

If a long task overlapped confirmed sleep, run one comparison on AC power with the lid open and `caffeinate -s -t 1800` active. The temporary assertion expires after 30 minutes or when you press Ctrl+C. Check disconnects, compaction time and whether the task resumes from its last completed step.

Every command defaults to the current `CODEX_HOME`, or to `.codex` in your user home. Put global options `--codex-home` and `--json` before the subcommand. Substitute the actual directory in the examples.

```powershell
& $doctorPython -m codex_latency_doctor --codex-home 'D:\Codex Data' --json audit --hours 24
& $doctorPython -m codex_latency_doctor network --samples 3 --compare-direct
```

```sh
codex-latency-doctor --codex-home '/path/to/codex-home' --json audit --hours 24
codex-latency-doctor network --samples 3 --compare-direct
```

## Compare chats

Use `tasks` to inspect the context evidence by chat and source. `audit` aggregates all chats in the scanned log window.

If you installed the skill, send this in a Codex chat.

```text
$codex-latency-doctor:codex-latency-doctor Compare interactive chats and background tasks over the last 24 hours. Include log coverage, sampled context peaks, compaction thresholds, and automatic compaction requests.
```

```powershell
& $doctorPython -m codex_latency_doctor tasks --hours 24 --scope interactive --limit 10
& $doctorPython -m codex_latency_doctor tasks --hours 24 --scope background --limit 10
```

```sh
codex-latency-doctor tasks --hours 24 --scope interactive --limit 10
codex-latency-doctor tasks --hours 24 --scope background --limit 10
```

| What to check | How to read it |
| --- | --- |
| Coverage and source | Check the scanned period, truncation and matched chat count. `--limit` controls how many chats are displayed. Include unclassified chats with `--scope all`. |
| Auto-compact threshold and full context window | The threshold is a trigger based on the measured context scope. The full window is the model or runtime limit. Check for model or configuration changes when one chat shows several observations. |
| Sampled peak and compaction requests | The peak is the highest observed sample. Only a log entry containing both context use and its threshold contributes to the above-threshold count. Compaction counts reflect recognized requests. Missing samples leave the corresponding measurement unknown. |

Each `task_…` label belongs to one report. Compare similar workloads and carry forward verified decisions with the source artifact or test and the conditions under which you verified it. Context size and compaction evidence cannot identify which memories were used or establish how much faster a chat became.

After context compaction or in a new chat, use the last verified result and continue with the next pending step. Reuse recent evidence while the inputs and target state still match. When following an active task to completion, wait for a state change or new output with a timeout before checking again. During diagnosis, stop when the same state leaves no further check to make.

### Repeated file or image reads after recovery

The marketplace skill and bundled CLI from **0.8.0** can scope memory use across tasks. Use the current chat, handoff and project files first. If a prior decision affects the next step, the agent can locate a candidate by project and a few distinctive words, even if the user has no chat name or link. An example of a recurring failure helps identify the behavior to fix across tasks.

```sh
codex-latency-doctor --json related --project "/path/to/project" calendar inventory
codex-latency-doctor apply --use-memories off --dry-run
codex-latency-doctor apply --use-memories off
```

For a marketplace installation, run these arguments after `python3 -B "<skill-dir>/scripts/doctor.py"` on macOS/Linux or `py -3 -B "<skill-dir>/scripts/doctor.py"` on Windows. `related` checks chat titles and names in the exact working directory. It returns an ID only on a unique match. Refine an ambiguous match before reading a turn. An empty result ends that lookup. Skip this command entirely when the handoff already gives the answer.

The optional config change controls automatic shared memory use for fresh chats in the selected Codex home. It preserves memory generation and saved chats. Run `verify` and check a new chat's initial context. Existing chats may still contain earlier material. Use the returned backup ID with `rollback` to restore the previous config. Installing or updating the plugin does not apply this setting. For the same behavior across skills, include the current-task-first rule in your user-level `AGENTS.md`.

In `review THREAD_ID`, `memory_reads.global_index_commands` counts recognized shell reads of the shared index. `compactions_with_early_index_read` counts recoveries that access it within the next two shell executions. A null measurement indicates missing evidence. Ordinary mentions and project-local files named `MEMORY.md` are excluded.

In the **main branch skill**, `adjacent_single_read_repeats` flags successive shell commands with one identical indexed read action in the same working directory. Three in a row count as two repeats. A different command or a compaction breaks the run. Missing evidence gives `null`. Check for changes between reads before skipping one: the count says nothing about whether the output was identical or work was wasted.

Run `codex-latency-doctor harness install --dry-run` to preview a native reminder. Use `harness install` to register it, `harness status` to inspect the registration and `harness remove` to withdraw it. When the host asks for trust, review the entry for `compact|resume` in the interface you use.

- **Codex desktop** — Open **Settings → Hooks**, select **User config** under **From Config**, then expand **SessionStart**. Choose **Trust** on the **Codex Latency Doctor recovery** row. If the list is empty, choose **Reload hooks**.
- **Codex terminal** — Start `codex`. Choose **Review hooks** at the startup prompt or enter `/hooks` at the Codex input prompt. Select **SessionStart**, press Enter, then select **Codex Latency Doctor recovery**. Press `t` when the detail view shows `t trust`.

The hook prints a fixed instruction on compact or resume. Check the next substantive action against the pending handoff to measure whether it helped. [Design and worked example](skills/codex-latency-doctor/references/recovery.md)

If the regression tests passed on the current build and the simulator disconnected during a keyboard check, keep the test result. After reconnecting, rerun the keyboard check. If the build changes, recheck the results affected by that change.

### Review one slow chat

Run `codex-latency-doctor --json review THREAD_ID` with just the ID after `codex://threads/`. Pasting the whole link can return `not_indexed`. In PowerShell, use `& $doctorPython -m codex_latency_doctor` with the same arguments.

**Missing the slow turn?** The first page shows up to five recent closed turns. If `older_turns_omitted` is true, older turns exist even when `has_more` is false. To include the sixth most recent turn, run `codex-latency-doctor --json review THREAD_ID --limit 6` without `--after` (maximum 25). For older turns, select the week they finished (below).

Use `--after CURSOR` only for newer completions. Pass this chat's last `next_cursor` and continue while `has_more` is true. A successful empty page means no new indexed completions. With `current_segment`, only the active segment is covered. A segment change invalidates its cursor.

The recorded duration covers the whole turn. Counts of commands, compactions, image views and explicit sleeps do not show how long each took or prove a speedup. Check nearby actions before calling an image view a repeat.

For a two-day burst of compaction, set `--hours 48` on both `audit` and `tasks`. Check pre-turn versus mid-turn requests, compact endpoint HTTP outcomes and paired elapsed times separately. A single compaction can produce several HTTP response log rows. A paired duration can include time spent asleep. Check the last completed step against the next meaningful action to detect lost progress. Compare similar long tasks with the same model and context scope before adjusting a threshold.

### Review a calendar week

Copy the chat ID from its Codex link. Use any date in the week you want. For November 23–29, 2026, run the first command. When `has_more` is true, replace `CURSOR` in the second command with the returned `next_cursor`.

```sh
codex-latency-doctor --json review THREAD_ID --week 2026-11-23
codex-latency-doctor --json review THREAD_ID --week 2026-11-23 --after CURSOR
```

The interval starts at local Monday midnight and ends just before the next Monday. Pages start at the earliest indexed completion in the week. Each row covers the whole finished turn. When counting active chats, include archived chats and candidates updated after the week ended. Count a chat once when `week.activity_evidence` is `turn` or `item`, even if its turn finished the following week. A null value means the selected index segment supplied no dated evidence. The response includes the time boundaries and segment coverage. Windows PowerShell users can pass the same arguments to `& $doctorPython -m codex_latency_doctor`. [Cursor and coverage details](skills/codex-latency-doctor/references/recovery.md#calendar-week-review)

## Compare before and after a change

1. **Capture a baseline.** Use an existing comparable audit or run a representative read-only or isolated workload once and save an audit JSON file afterward. Record the model, reasoning setting, input, starting context, and tool workload. For jobs that publish, send messages, or change real data, use a dry run or test fixture.
2. **Change one setting.** If you need a config change, back it up using the workflow below and confirm the setting took effect. Run the same safe workload once for the follow-up. Reserve additional runs for an explicit measurement experiment. Use equal-length, non-overlapping observation windows. With the one-hour windows below, take the captures more than one hour apart and complete each workload within its window.
3. **Read the comparison.** Inspect coverage and sample counts before interpreting differences in step-to-header median and long waits, compactions, retries, errors, or tool timing. Track first visible response and total task time separately if those are the user-facing outcomes you want to compare. If the samples are insufficient, record what was observed and what evidence is missing, then end the comparison.

**Windows PowerShell**

```powershell
# Run before the change.
& $doctorPython -m codex_latency_doctor --json audit --hours 1 | Set-Content -LiteralPath .\before.json -Encoding utf8

# Run after the follow-up workload.
& $doctorPython -m codex_latency_doctor --json audit --hours 1 | Set-Content -LiteralPath .\after.json -Encoding utf8
& $doctorPython -m codex_latency_doctor compare .\before.json .\after.json
```

**macOS and Linux**

```sh
# Run before the change.
codex-latency-doctor --json audit --hours 1 > before.json

# Run after the follow-up workload.
codex-latency-doctor --json audit --hours 1 > after.json
codex-latency-doctor compare before.json after.json
```

`compare` reads two local `--json audit` files. Use `--json compare before.json after.json` for scripted output. A delta is the current value minus the baseline value. Deltas need compatible windows, complete scans and observations for the metric. A missing capture time, clipped body or different evidence revision suppresses deltas. Model, compaction and tool deltas require paired timing samples from their respective groups in both windows. Unequal timing sample counts also withhold the corresponding raw count deltas. A missing measurement is not zero. The slow-header percentage is the share of paired waits of at least 30 seconds; changes are percentage points. Each audit aggregates all chats in its window, so minimize unrelated work during both test periods.

With both reports saved, you can send the following in a Codex chat. Include the full paths if the reports are in another directory.

```text
$codex-latency-doctor:codex-latency-doctor Compare before.json and after.json. Check the capture windows, log coverage, and sample counts before explaining which metrics changed.
```

| What changed | What to check before interpreting it |
| --- | --- |
| Step-to-HTTP-header wait | Read the median, maximum and count of waits of at least 30 seconds alongside the number of paired samples. |
| Context compaction | Compare configured and observed thresholds, automatic request counts and compaction timing across similar models and context workloads. |
| Model errors and tool timing | Compare recorded retries, HTTP errors and stream errors. Read completed tool timings alongside the number and type of calls. |

This excerpt uses synthetic logs with one paired sample in each window.

```text
Metric                                         Before        After       Change  Samples (before/after)
Step to HTTP headers median (s)                  45.0         15.0        -30.0  1 / 1
Paired header waits >= 30s                          1            0           -1  1 / 1
```

## Change, verify, and roll back

Choose one setting based on the evidence, then save the baseline from the section above. Use the same Codex home, CLI or desktop installation, and effective model for the follow-up. A reasoning level selected in the chat or passed as a Codex CLI override can take precedence over the default in `config.toml`.

| Evidence | Change to try | Follow-up check |
| --- | --- | --- |
| Frequent costly automatic compactions in comparable chats | Narrow unnecessary tool output first. If compaction remains frequent, choose a threshold based on the model window and observed context load, then test it with `--compact-tokens N`. The commands below use 120,000 as an example. | Confirm the observed threshold in a new task with the same model, then compare mid-turn compaction counts, durations and task quality. |
| Repeated comparable requests show a long wait, with room to lower reasoning effort | `--reasoning-effort medium` or another level supported by the model. The tool accepts `low`, `medium`, and `high`. | Compare timing and answer quality using the safe workload above. Lowering effort produced mixed timing results in the case study. |
| Startup logs repeatedly identify one MCP server that the workload can run without | `--disable-mcp NAME`. Use the exact name of an existing `[mcp_servers.NAME]` table. The tool accepts letters A–Z, digits, hyphens and underscores in the name. Use `--enable-mcp NAME` to re-enable the server after fixing it. | Check the corresponding startup error and test dependent workflows in isolation. An error disappearing confirms that change alone. |
| macOS idle sleep coincides with active work and connection loss | `--prevent-idle-sleep`. The lid can still trigger sleep. | Reopen the desktop app, then check `power.codex_idle_sleep_assertion` in `audit` during an active task and review sleep events afterward. |

If HTTPS probe results are inconclusive, check actual model requests and streaming stability before changing the proxy. The options above edit Codex settings only.

Close other config writers before applying the change. Preview with `apply --dry-run`. A proposed change shows `status: planned` and the settings to change. The preview leaves the file untouched and creates no backup. Run the same command without `--dry-run` to back up the current configuration under `latency-doctor-backups/` and atomically update `config.toml`. When the result is `status: applied`, keep the returned `backup_id`. If the selected settings already have the requested values, the command reports `status: unchanged`.

**Windows PowerShell**

```powershell
& $doctorPython -m codex_latency_doctor apply --dry-run --compact-tokens 120000
& $doctorPython -m codex_latency_doctor apply --compact-tokens 120000
& $doctorPython -m codex_latency_doctor verify
```

**macOS and Linux**

```sh
codex-latency-doctor apply --dry-run --compact-tokens 120000
codex-latency-doctor apply --compact-tokens 120000
codex-latency-doctor verify
```

With the skill installed, you can request the same action in a Codex chat.

```text
$codex-latency-doctor:codex-latency-doctor Preview and apply only the automatic compaction threshold of 120000 in the current Codex home. Verify it and give me the backup ID.
```

After applying a change, run `verify` once. It runs a strict startup check in a new process with the Codex CLI on `PATH`. For desktop measurements, let active tasks finish, reopen the app if needed, and confirm the setting in the app or in telemetry from a new run before comparing. If verification fails or runtime adoption remains unconfirmed, record the result and stop the comparison.

If you decide to roll back after failed verification or a regression, replace `BACKUP_ID` below with the confirmed backup ID. It is usually available in the `apply` result. Rollback refuses to overwrite the current file if it has changed since that backup. Review both versions locally and merge the intended change in that case.

```powershell
& $doctorPython -m codex_latency_doctor rollback BACKUP_ID
& $doctorPython -m codex_latency_doctor verify
```

```sh
codex-latency-doctor rollback BACKUP_ID
codex-latency-doctor verify
```

After restoring, reopen the desktop app when active tasks finish and check the affected workflow with a read-only or isolated task.

### Recover from an interrupted apply

If `apply` was interrupted before returning its result, run `apply --dry-run` with the original flags and Codex home. If it returns `planned`, review the remaining changes against the original request before any further write. If it returns `unchanged`, the requested values are already on disk. Use `backups` to look for the backup ID.

```powershell
& $doctorPython -m codex_latency_doctor --json backups
```

```sh
codex-latency-doctor --json backups
```

With the installed skill, you can also ask in a Codex chat.

```text
$codex-latency-doctor:codex-latency-doctor The result of apply --compact-tokens 120000 was lost. Use the same Codex home, check with a dry run, and show matching backup IDs if the setting is already on disk.
```

Pass the same `--codex-home` before `backups` if you used it for `apply`. The read-only command lists `matching_backup_ids` whose saved digest matches the current config. A match establishes file state only. Confirm the backup belongs to the interrupted operation using an independent record, such as the original command output if available. If there are zero or multiple matches, or the candidate is unconfirmed, leave the rollback pending. Run `rollback` only for a confirmed ID when you intend to restore it.

## Troubleshooting

| Symptom | Check |
| --- | --- |
| Python is missing or older than 3.11 | Check the interpreter commands in the installation instructions. If an appropriate version is installed, select it explicitly and retry. |
| `missing`, `unavailable`, or `unsupported_schema` in audit logs | Confirm that the tool and your Codex session use the same home directory. Set `--codex-home` for a custom directory. Run a recent task and retry. Log formats can vary by Codex version. |
| No interactive chats in `tasks` | Try `--scope all` to include chats with an unknown source. If it remains empty, check for recognized context telemetry in the selected window. |
| `verify` cannot find or start the Codex CLI | Run `Get-Command codex -All` on Windows or `command -v codex` on macOS and Linux, then check `codex --version`. Install the CLI and make it available on `PATH` if needed. Windows supports a native `codex.exe` or the official npm installation with Node.js. Strict startup verification requires a version that supports the app-server check. |
| `network` cannot find curl | Check `Get-Command curl.exe` in PowerShell or `command -v curl` on macOS and Linux. The probe requires the actual curl executable on `PATH`. |
| `power.status` is `unsupported_platform` | Expect this on Windows and Linux. Log, configuration, and network checks remain available. |

## Data and scope

**Sharing a diagnosis?** Report the command name, version, sample count and rounded timings. Keep raw JSON, exact timestamps, cursors, chat links, paths and screenshots local. In this checkout, `review` returns `invalid_index` instead of a page if a required position or completion time is malformed. An invalid duration is `null`, not zero. Keep the last good cursor; do not delete your history.

- `audit` and `tasks` make bounded reads of recognized runtime logs. `tasks` uses chat IDs and source metadata from local state to group evidence. Reports omit raw logs, chat IDs and titles, credentials, config URLs, and project paths. Review workload details before sharing. Local config backups may contain secrets.
- Check missing trust paths before cleanup. An external volume may be unavailable. Project, plugin, agent, and history cleanup stays under the operator's control.

## Test

```sh
PYTHONPATH=skills/codex-latency-doctor/scripts python3 -m unittest discover -s tests -v
```

## Citation

Use [CITATION.cff](CITATION.cff) or GitHub’s **Cite this repository**. Include the release tag or the commit printed by `git rev-parse HEAD`. Link the specific [case study](CASE-STUDY.zh-CN.md) at that revision when discussing its results.

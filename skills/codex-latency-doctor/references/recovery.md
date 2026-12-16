# Recovery after compaction or resume

Use the handoff already present in the chat. For example, “The card route passed on build A. The current request concerns the course page. The next action is its pending keyboard check.” An old card screenshot supplies evidence for the card route. A new report about that route can reopen it. If a publish was interrupted after submission, check the receipt before deciding whether to retry.

For example, if the regression suite passed on the current build and the simulator disconnected during the keyboard check, record both results. When the simulator reconnects, run the keyboard check. A code or build change can also reopen any regression checks it affects.

## Reconnect evidence

Use the bundled launcher with `--json reconnect THREAD_ID --hours 1 --limit 5`. The output lists the newest **affected turns**, not connection attempts or consecutive outage durations. Only the chosen thread's log tail is scanned (up to 50,000 rows, 16,384 characters per recognized body). The turn and process identifiers are matched in memory. Explicit compaction retries are excluded from these signals, while raw audit counters retain their broader scope. Missing identifiers leave rows unattributed, not successfully resumed.

A later successful sampling header is only a marker. The current history segment must have one matching turn with a recognized terminal status, valid closing position and completion strictly after the last observed error second. Inconsistent timing, conflicting processes, missing history or a partial scan withhold that conclusion. Missing older segments and custom log paths can limit coverage. These are two read-only snapshots, not a transaction across the running app; an in-flight task can finish after the check. If an affected write's result is missing, inspect the target, never relaunch it on the basis of this report. The hook below acts on compact or resume, not network retries.

## Enable the native reminder

Run these commands with the installed skill launcher (`python3 -B "<skill-dir>/scripts/doctor.py"` on macOS or Linux, `py -3 -B "<skill-dir>/scripts/doctor.py"` on Windows) or the installed CLI.

```sh
codex-latency-doctor harness install --dry-run
codex-latency-doctor harness install
codex-latency-doctor harness status
codex-latency-doctor harness remove
```

Installation appends one `SessionStart` group in the selected Codex home's `hooks.json`. It matches `compact` and `resume`. Its shell command prints fixed text, with a two-second timeout. It reads no transcript, project file, image or hook input and calls no model. Fresh starts and ordinary tool calls incur no handler execution. The handoff and evidence stay in their original chat.

`status` checks file registration. To review trust, locate **Codex Latency Doctor recovery** under the **SessionStart** event. Its matcher is `compact|resume` and its source is the selected Codex home's `hooks.json`.

- On desktop, open **Settings → Hooks → From Config → User config**, expand **SessionStart**, and choose **Trust** on that row. Use **Reload hooks** if the listing is stale.
- In the terminal, start `codex`. Choose **Review hooks** at startup or enter `/hooks` at the Codex input prompt. Select **SessionStart** and press Enter. Select the recovery entry and press `t` when the detail view shows `t trust`. At the event overview the same key applies to all hooks.

`remove` withdraws the registration and preserves other handlers. On a host without this event, apply the handoff rule directly.

## Check the outcome

For an ordinary task with a known target, such as pushing an already identified commit, use the existing repository and revision. For a complete handoff, perform its pending check. Start an unrelated task with its own project instructions. When an earlier decision is genuinely missing, derive one or two distinctive terms from the current work. A user giving an example of a recurring problem is identifying the class of problem.

```sh
codex-latency-doctor --json related --project "/path/to/project" calendar inventory
```

This lookup matches every literal term against local chat titles and names in the exact working directory. It excludes the running chat when Codex supplies its ID. A unique candidate returns its local chat ID. Check the relevant turn against the missing fact before using it. Multiple candidates return `ambiguous`, and zero return `none`. Neither opens history. If a different project owns a known dependency, select that project's directory explicitly. Recovery can reuse an earlier resolved reference.

On a comparable resumed chat, look for the completed recovery hook and the first substantive action. Count an unchanged skill reread or an old image reopened without a new reason separately from a new code range or an affected acceptance check. For a long silent tool batch, distinguish wall time from command runtime before attributing the delay. Registration, delivery of the hint and an actual reduction in repeat work are separate observations.

## Incremental chat review

Use the thread ID from the affected chat link. Use the last cursor for that same chat from the existing review or automation handoff.

```sh
codex-latency-doctor --json review THREAD_ID
codex-latency-doctor --json review THREAD_ID --after CURSOR
```

The first call returns the most recent closed turns in completion order. `older_turns_omitted` marks an initial sample. With a cursor, pages start after the previous completion, including a previously open turn that finished later. Consume each page before saving its `next_cursor`. Continue while `has_more` is true; an empty page keeps the cursor. The default page size is five and `--limit` accepts 1–25.

The query reads only local index metadata. When the state index points a sidebar chat at a continuation segment, `coverage: current_segment` identifies that scope. Older segments are outside that page. `direct_index` covers the selected ID in the turn index. A segment change invalidates an earlier cursor. `duration_ms` is client-recorded time. Event counts cover compaction, shell commands, image views and explicit sleep items. A null duration or null event summary means the corresponding measurement is missing. A count of image views alone cannot establish that an image was stale. Identify a suspected repeat in that turn only when it affects the conclusion.

`not_indexed`, `missing` and `unsupported_schema` indicate unavailable coverage. `invalid_cursor` means the chat and its previous position could not be matched. Report the gap before taking a fresh sample. A new baseline can omit intervening completions. The tool keeps no cursor file and reads no transcript or project media.

Under `memory_reads`, `global_index_commands` counts recorded shell executions with a recognized read or search of the selected Codex home's `memories/MEMORY.md`. Several matching actions in one execution count once. `compactions_with_early_index_read` counts recoveries with a match in the next two recorded shell executions, ending at the next compaction or the end of the turn. It counts each recovery once. The tool examines indexed action arguments in the selected turns and returns counts. A project-local namesake, text that mentions the path, arbitrary scripts and automatic prompt injection fall outside this measurement. Missing action metadata yields `null`. Missing or tied ordering can make the recovery count unavailable. Check whether a read answered a missing question before calling it wasted work.

`adjacent_single_read_repeats` compares consecutive indexed shell executions within one turn, resetting at compaction. Both must have the same recorded working directory and exactly one identical read action, including its command text and path. Three matching executions contribute two repeats. Other item types are not part of this sequence; edits or other tools may have intervened. Ambiguous order or missing read metadata yields `null`. No outputs are compared. This is not a count of model requests, proof of wasted work or a recommendation to skip a verification read.

### Calendar-week review

```sh
codex-latency-doctor --json review THREAD_ID --week 2026-11-23
codex-latency-doctor --json review THREAD_ID --week 2026-11-23 --after CURSOR
```

Any date in the desired week selects the interval from local Monday midnight up to the next Monday midnight. The report gives both boundaries with their UTC offsets. The first page starts at the earliest indexed completion in that interval. Pass its `next_cursor` while `has_more` is true. A weekly cursor belongs to the chat, segment and time window that produced it. Keep the regular incremental cursor separately.

Include archived chats and chats updated after the week ended when finding candidates. A chat updated in the sidebar on Friday may have no dated activity that week. A chat updated the following Monday can still have a Sunday turn. Count a chat once when `week.activity_evidence` is `turn` or `item`. An in-week turn start or timestamped item can establish activity even if the turn is still open or finished the following week. A null value means the available timestamps in this segment supply no evidence for that week. Durations and event counts describe each returned turn over its full lifetime.

## Design sources

- Anthropic's long-running harness passes verified progress between sessions and works on one outstanding feature at a time. This skill uses the existing handoff as that progress record. [Effective harnesses for long-running agents](https://www.anthropic.com/research/effective-harnesses-for-long-running-agents)
- LangGraph scopes short-term checkpoints to a thread. Recovery here takes its evidence from the current chat. [Persistence](https://docs.langchain.com/oss/python/langgraph/persistence)
- Aider selects repository context by relevance and a token budget. Here the next action determines which missing file range to read. [Repository map](https://aider.chat/docs/repomap.html)
- The native Codex handler matches a session source and can deliver a successful command's output as model context. [Codex SessionStart implementation](https://github.com/openai/codex/blob/rust-v0.171.0/codex-rs/hooks/src/events/session_start.rs)

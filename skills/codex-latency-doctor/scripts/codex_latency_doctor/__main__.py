"""Command line entry point."""

import argparse
import json
import os
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from . import EVIDENCE_REVISION, __version__
from .reconnect import reconnect
from .checks import probe_network, verify_native
from .comparison import METRICS, ComparisonError, compare_audits
from .config import REASONING_EFFORTS, ConfigError, change_config, find_matching_backups, inspect_config, restore_config
from .diagnostics import collect_diagnostics, collect_tasks
from .harness import recovery_harness
from .review import related_thread, review_turns


def _bounded(minimum: int, maximum: int):
    def parse(value: str) -> int:
        try:
            number = int(value)
        except ValueError:
            raise argparse.ArgumentTypeError("Expected an integer.") from None
        if not minimum <= number <= maximum:
            raise argparse.ArgumentTypeError(f"Expected an integer from {minimum} to {maximum}.")
        return number
    return parse


def _local_week(value: str) -> tuple[datetime, datetime]:
    try:
        day = date.fromisoformat(value)
        if day.isoformat() != value:
            raise ValueError
        monday = day - timedelta(days=day.weekday())
        following = monday + timedelta(days=7)
        # Resolve each midnight separately so a daylight-saving change is respected.
        return datetime.combine(monday, time.min).astimezone(), datetime.combine(following, time.min).astimezone()
    except (ValueError, OSError, OverflowError):
        raise argparse.ArgumentTypeError("Expected a local calendar date in YYYY-MM-DD format with a representable week.") from None


def _arguments(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="codex-latency-doctor",
        description="Diagnose Codex delays locally. Writes and network checks require explicit commands.",
    )
    parser.add_argument("--codex-home", type=Path, help="Directory containing Codex config, logs, and local state.")
    parser.add_argument("--json", action="store_true", help="Output structured JSON without raw log text.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__} ({EVIDENCE_REVISION})")
    commands = parser.add_subparsers(dest="command", required=True)
    focus = commands.add_parser("focus", allow_abbrev=False,
                                help="Read complete Python definitions locally. Output may contain private source.")
    focus.add_argument("file", help="Relative .py file below the current directory")
    focus.add_argument("symbols", nargs="+", help="Unique top-level functions or classes")
    focus.add_argument("--retained", metavar="RECEIPT",
                       help="Only when the complete previous selection remains available. Omit after compaction.")

    prompt = commands.add_parser("prompt", allow_abbrev=False,
                                 help="Prepare private input locally or compare repeated text.",
                                 description="Print private prompt text unless --compare is set. No chat is opened or verified.")
    context = prompt.add_mutually_exclusive_group(required=True)
    context.add_argument("--rules", metavar="FILE", help="Trusted fixed instructions for a new or reset chat.")
    context.add_argument("--follow-up", choices=("retained",), metavar="retained",
                         help="Assert that the same chat retains prior context and unchanged rules. Otherwise use --rules.")
    task = prompt.add_mutually_exclusive_group(required=True)
    task.add_argument("--task", metavar="FILE", help="UTF-8 task file or - for stdin. Include all necessary changes.")
    task.add_argument("--task-ref", metavar="FILE", help="Existing relative input already readable by the runner.")
    prompt.add_argument("--compare", action="store_true", help="With --rules, print only local UTF-8 byte counts.")

    audit = commands.add_parser("audit", help="Read configuration, recent logs, and macOS power state.")
    audit.add_argument("--hours", type=_bounded(1, 168), default=24)

    nearby = commands.add_parser("nearby", help="Select a compatible model after a capacity error (offline).")
    nearby.add_argument("--error", required=True, help="Short error code or message only.")
    nearby.add_argument("--model", required=True)
    nearby.add_argument("--effort", required=True)
    nearby.add_argument("--input", action="append", choices=("text", "image", "audio", "video"))
    nearby.add_argument("--exclude", action="append", default=[])
    incident = commands.add_parser("reconnect", help="Check original turn outcomes after retry or stream errors (read only).")
    incident.add_argument("thread_id", metavar="THREAD_ID", help="A local thread UUID or codex://threads/UUID.")
    incident.add_argument("--hours", type=_bounded(1, 168), default=24)
    incident.add_argument("--limit", type=_bounded(1, 25), default=5, help="Affected turns to inspect, newest first.")

    compare = commands.add_parser("compare", help="Compare two saved JSON audit snapshots.")
    compare.add_argument("baseline", type=Path, metavar="BASELINE")
    compare.add_argument("current", type=Path, metavar="CURRENT")

    tasks = commands.add_parser("tasks", help="Compare observed context usage across Codex chats.")
    tasks.add_argument("--hours", type=_bounded(1, 168), default=24)
    tasks.add_argument("--limit", type=_bounded(1, 100), default=10, help="Maximum chats to display (default: 10).")
    tasks.add_argument("--scope", choices=("all", "interactive", "background", "unknown"), default="all",
                       help="Filter by chat source. Counts include all observed chats.")

    review = commands.add_parser("review", help="Review recent or newly finished turns of one chat using local metadata.")
    review.add_argument("thread_id", metavar="THREAD_ID", help="ID from the local Codex chat link.")
    review.add_argument("--week", type=_local_week, metavar="YYYY-MM-DD",
                        help="Page completions for the local Monday–Sunday week containing this date, oldest first.")
    review.add_argument("--after", metavar="CURSOR", help="Continue after the last reviewed completion in this chat.")
    review.add_argument("--limit", type=_bounded(1, 25), default=5, help="Maximum turns per page (default: 5).")

    related = commands.add_parser("related", help="Locate a prior chat in one working directory by literal task terms.")
    related.add_argument("--project", type=Path, default=Path.cwd(), help="Exact chat working directory (default: current directory).")
    related.add_argument("terms", metavar="TERM", nargs="+", help="One to six distinctive terms for the missing task fact.")

    harness = commands.add_parser("harness", help="Manage the native Codex recovery hint for compacted or resumed chats.")
    harness.add_argument("action", choices=("status", "install", "remove"))
    harness.add_argument("--dry-run", action="store_true", help="Preview registration changes without writing.")

    network = commands.add_parser("network", help="Measure unauthenticated HTTPS reachability.")
    network.add_argument("--service", choices=("chatgpt", "api"), default="chatgpt")
    network.add_argument("--samples", type=_bounded(1, 5), default=3)
    network.add_argument("--compare-direct", action="store_true", help="Also probe with curl's proxy bypassed.")
    network.add_argument("--compare-macos-proxy", action="store_true",
                         help="Also probe through the fixed macOS HTTPS proxy, when configured.")

    commands.add_parser("verify", help="Check startup with the native Codex CLI on PATH.")
    apply = commands.add_parser("apply", help="Preview or back up and apply selected settings.")
    apply.add_argument("--dry-run", action="store_true", help="Show the changes without writing any files.")
    apply.add_argument("--compact-tokens", type=_bounded(1, 2**31 - 1), help="Set the automatic compaction threshold.")
    apply.add_argument("--reasoning-effort", choices=REASONING_EFFORTS, help="Set the default model reasoning effort.")
    apply.add_argument("--prevent-idle-sleep", action="store_true", help="Enable the macOS desktop idle sleep setting.")
    apply.add_argument("--use-memories", choices=("on", "off"), help="Set automatic use of shared Codex memories in new chats.")
    mcp = apply.add_mutually_exclusive_group()
    mcp.add_argument("--disable-mcp", metavar="NAME", help="Disable an existing MCP registration.")
    mcp.add_argument("--enable-mcp", metavar="NAME", help="Re-enable an existing MCP registration.")
    commands.add_parser("backups", help="List rollback backup IDs matching the current configuration without writing files.")
    restore = commands.add_parser("rollback", help="Restore an unchanged applied configuration from its backup.")
    restore.add_argument("backup_id")
    args = parser.parse_args(argv)
    if args.command == "prompt" and args.compare and args.follow_up:
        prompt.error("--compare requires --rules to measure the original prefix")
    return args


def _print_report(report: dict, level: int = 0) -> None:
    prefix = "  " * level
    for key, value in report.items():
        label = key.replace("_", " ")
        if isinstance(value, dict):
            print(prefix + label)
            _print_report(value, level + 1)
        else:
            print(f"{prefix}{label:.<36} {json.dumps(value, ensure_ascii=False)}")


def _print_tasks(report: dict) -> None:
    print(f"Chat context observations | last {report['window_hours']}h | {report['filter']}")
    if report["status"] != "ok":
        reason = report["status"].replace("_", " ")
        print(f"Runtime logs are {reason}.")
        return

    scopes = ", ".join(f"{count} {scope}" for scope, count in report["threads_by_scope"].items())
    print(f"Observed chats: {scopes}. Showing {len(report['tasks'])} of {report['threads_matched']} matching.")
    if report["classification_status"] != "ok":
        reason = report["classification_status"].replace("_", " ")
        print(f"Chat source metadata is {reason}. Use --scope all to include unclassified chats.")
    oldest_age = report["oldest_row_age_seconds"]
    coverage = f" Oldest scanned row was {oldest_age // 60:,} minutes ago." if oldest_age is not None else ""
    print(f"Scanned {report['rows_scanned']:,} log rows.{coverage}")
    if report["truncated"]:
        print("The log scan was truncated. Counts cover the rows scanned.")
    if report["unattributed_observations"]:
        print(f"Observations without a chat ID: {report['unattributed_observations']:,}.")
    if not report["tasks"]:
        print("No matching chats with recognized context telemetry.")
        return

    for task in report["tasks"]:
        thresholds = " / ".join(f"{int(value):,}" for value in task["effective_threshold_observations"]) or "unknown"
        windows = " / ".join(f"{int(value):,}" for value in task["full_context_window_observations"]) or "unknown"
        tokens = task["context_scope_tokens"]
        peak = f"{tokens['max']:,}" if tokens["max"] is not None else "unknown"
        requests = sum(task["compaction_requests"].values())
        print(f"\n{task['task']}  {task['classification']}")
        print(f"  Auto-compact threshold {thresholds} | full context window {windows}")
        print(f"  Peak sampled context {peak} | usage samples {tokens['samples']} | recorded automatic requests {requests}")
        paired = tokens["paired_threshold_samples"]
        if paired:
            print(f"  Paired threshold samples {paired} | above threshold {tokens['above_threshold_samples']}")
        if task["model_status"] == "mixed" or task["context_scope_status"] == "mixed":
            print("  Observations span more than one model or context scope.")
        if task["threshold_status"] == "partial":
            print("  Some context observations omit the auto-compact threshold.")


def _print_comparison(report: dict) -> None:
    def cell(value):
        return "-" if value is None else f"{value:,}"

    for label, coverage in (("Before", report["baseline"]), ("After", report["current"])):
        stamp = coverage["captured_at_utc"] or "unknown capture time"
        truncated = ", truncated" if coverage["truncated"] else ""
        print(f"{label} | {stamp} | {coverage['window_hours']}h | log status {coverage['log_status']}{truncated}")
        print(f"  Scanned rows {cell(coverage['rows_scanned'])} | oldest row age (s) {cell(coverage['oldest_row_age_seconds'])}")
        observed = ", ".join(cell(value) for value in coverage["observed_compact_tokens"]) or "-"
        print(f"  Compact tokens configured {cell(coverage['configured_compact_tokens'])} | observed {observed}")

    print(f"\n{'Metric':<40} {'Before':>12} {'After':>12} {'Change':>12}  Samples (before/after)")
    for key, metric in report["metrics"].items():
        delta = "-" if metric["change"] is None else f"{metric['change']:+,}"
        samples = (cell(metric["before_samples"]), cell(metric["after_samples"]))
        print(f"{METRICS[key]:<40} {cell(metric['before']):>12} {cell(metric['after']):>12} {delta:>12}  {' / '.join(samples)}")
    for reason in report["delta_limitations"]:
        print(f"Change unavailable. {reason}")
    for note in report["notes"]:
        print(note)


def main(argv: list[str] | None = None) -> int:
    args = _arguments(argv)
    if args.command == "focus":
        from .focus import run
        return run(args)
    if args.command == "prompt":
        from .prompt import run
        return run(args)
    codex_home = args.codex_home or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
    codex_home = codex_home.expanduser()
    exit_code = 0
    try:
        match args.command:
            case "audit":
                result = {"config": inspect_config(codex_home), **collect_diagnostics(codex_home, args.hours)}
            case "nearby":
                from .capacity import route

                result = route(codex_home, args.error, args.model, args.effort,
                               args.input or ["text"], args.exclude)
            case "reconnect":
                result = reconnect(codex_home, args.thread_id, args.hours, args.limit)
                if result["status"] != "ok":
                    exit_code = 1
            case "compare":
                result = compare_audits(args.baseline.expanduser(), args.current.expanduser())
            case "tasks":
                result = collect_tasks(codex_home, args.hours, args.limit, scope=args.scope)
                if result["status"] != "ok":
                    exit_code = 1
            case "review":
                result = review_turns(codex_home, args.thread_id, args.after, args.limit, week=args.week)
                if result["status"] != "ok":
                    exit_code = 1
            case "related":
                result = related_thread(codex_home, args.project, args.terms, os.environ.get("CODEX_THREAD_ID"))
                if result["status"] != "ok":
                    exit_code = 1
            case "harness":
                result = recovery_harness(codex_home, args.action, args.dry_run)
            case "network":
                result = probe_network(
                    args.service, args.samples,
                    compare_direct=args.compare_direct, compare_macos_proxy=args.compare_macos_proxy,
                )
                if result["status"] != "ok":
                    exit_code = 1
            case "verify":
                result = verify_native(codex_home)
                if result["status"] != "accepted":
                    exit_code = 1
            case "apply":
                if args.prevent_idle_sleep and sys.platform != "darwin":
                    raise ConfigError("--prevent-idle-sleep is supported on macOS only.")
                mcp_name = args.disable_mcp if args.disable_mcp is not None else args.enable_mcp
                result = change_config(
                    codex_home,
                    compact_tokens=args.compact_tokens,
                    prevent_idle_sleep=args.prevent_idle_sleep,
                    dry_run=args.dry_run,
                    reasoning_effort=args.reasoning_effort,
                    use_memories=None if args.use_memories is None else args.use_memories == "on",
                    mcp_name=mcp_name,
                    mcp_enabled=None if mcp_name is None else args.enable_mcp is not None,
                )
            case "backups":
                result = find_matching_backups(codex_home)
            case "rollback":
                result = restore_config(codex_home, args.backup_id)
    except (ConfigError, ComparisonError) as error:
        result, exit_code = {"status": "error", "message": str(error)}, 1
    except OSError:
        result, exit_code = {"status": "error", "message": "Could not access the requested files. Check ownership, permissions, and file type."}, 1

    if args.json:
        print(json.dumps(result, indent=2, ensure_ascii=False))
    elif args.command == "reconnect" and result["status"] == "ok":
        print(f"Last {result['window_hours']}h | {result['rows_scanned']} rows scanned | "
              f"{result['signal_rows']} signals | {result['affected_turns']} affected turns | "
              f"{result['unattributed_rows']} unbound signals | {result['compaction_rows_excluded']} compaction rows excluded")
        print(f"History: {result['history']}. UI and external actions: unverified.")
        if result["truncated"] or result["clipped_bodies"]:
            print("Partial scan. Narrow the time window; missing evidence is inconclusive.")
        for turn in result["turns"]:
            counts = ", ".join(f"{k}: {n}" for k, n in turn["reasons"].items())
            marker = turn["gap"] or "indexed terminal status"
            print(f"  {turn['last_signal_age_seconds']}s ago | {counts} | "
                  f"later headers: {turn['later_sampling_headers_observed']} | {turn['turn_status']} ({marker})")
            if choice := turn.get("text_fallback"):
                print("  Text fallback (not applied):", choice.get("model", choice["status"]), choice.get("effort", ""))
        if result["turns_omitted"]:
            print(f"Omitted {result['turns_omitted']} older affected turns. Increase --limit up to 25.")
        for step in result["next_checks"]:
            print(step)
    elif args.command == "tasks" and "window_hours" in result:
        _print_tasks(result)
    elif args.command == "compare" and result["status"] == "ok":
        _print_comparison(result)
    else:
        _print_report(result)
        if result.get("desktop_reload_needed"):
            print("After active tasks finish, reopen the desktop app and audit a new run.")
    return exit_code


if __name__ == "__main__":
    sys.exit(main())

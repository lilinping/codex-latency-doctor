"""Tie one chat's runtime failures to explicit terminal history records."""

import re
import sqlite3
import time
from collections import Counter
from pathlib import Path

from . import EVIDENCE_REVISION, __version__
from .diagnostics import _open_readonly, _read_logs
from .incidents import UUID, Tracker
from .review import _projection_id


def _outcomes(home, thread, turn_ids):
    if not turn_ids:
        return "not_needed", {}
    path = home / "thread_history_1.sqlite"
    if not path.is_file():
        return "missing", {}
    try:
        projection = _projection_id(home, thread)
        with _open_readonly(path) as db:
            fields = {r[1] for r in db.execute("PRAGMA table_info(thread_turns)")}
            required = {"thread_id", "turn_id", "status", "completed_at", "rollout_ordinal", "rollout_end_ordinal"}
            if not required <= fields:
                return "unsupported_schema", {}
            started = "started_at" if "started_at" in fields else "NULL"
            # Select only the indicated turn keys, never chat text or command arguments.
            marks = ",".join("?" for _ in turn_ids)
            cursor = db.execute(
                f"SELECT turn_id, status, completed_at, rollout_ordinal, rollout_end_ordinal, {started} "
                f"FROM thread_turns WHERE thread_id=? AND turn_id IN ({marks}) LIMIT ?",
                (projection, *turn_ids, len(turn_ids) + 1),
            )
            outcomes = {}
            for key, *values in cursor:
                if key in outcomes:
                    return "ambiguous_index", {}
                outcomes[key] = values
            return "current_segment" if projection != thread else "direct_index", outcomes
    except (OSError, sqlite3.Error, ValueError):
        return "unavailable", {}


def _terminal(row, incident, now):
    if row is None:
        return "unverified", "no_history_match"
    status, completed, start_pos, end_pos, started = row
    if status not in ("completed", "failed", "interrupted"):
        return "unverified", "no_terminal_status"
    if (any(type(v) is not int or v < 0 for v in (completed, start_pos, end_pos))
            or end_pos < start_pos or completed > now
            or (started is not None and (type(started) is not int or not 0 <= started <= incident.first))):
        return "unverified", "invalid_history"
    # History has second resolution. Same-second events cannot establish order.
    if completed <= incident.last:
        return "unverified", "ambiguous_timing"
    return status, None


def _next_steps(tracker, results):
    steps = []
    if tracker.unbound or any(t["turn_status"] != "completed" for t in results):
        steps.append("Check pending command, file or publish receipts before resuming. Never replay an uncertain write.")
    if tracker.rows["insufficient_quota"]:
        steps.append("Check available quota for the active account and organization before retrying.")
    if tracker.rows["rate_limit"] or tracker.rows["capacity"]:
        steps.append("Check provider limits and wait instructions; these signals do not diagnose a broken connection.")
    if tracker.rows["http_error"]:
        steps.append("Inspect the HTTP error category locally before changing any route.")
    if tracker.rows["request_transport"] or tracker.rows["stream_transport"]:
        steps.append("Match the incident to sleep/wake and the actual client route; an HTTPS probe cannot test streaming.")
    if any(t["turn_status"] == "completed" for t in results):
        steps.append("Inspect the original result first. A finished turn cannot confirm UI recovery or external delivery.")
    if not tracker.rows:
        steps.append("Check the selected home, chat and time window. No matching signal is not proof of stability.")
    if tracker.rows["other"] or tracker.rows["transport_fallback"]:
        steps.append("A generic retry or protocol switch does not establish the cause. Check the original turn outcome.")
    return steps


def reconnect(home: Path, thread: str, hours: int, limit: int) -> dict:
    match = re.fullmatch(r"(?:codex://threads/)?(" + UUID + r")/?", thread.strip(), re.I)
    if not match:
        return {"status": "invalid_thread"}
    thread = match[1].lower()
    now = time.time()
    tracker = Tracker()
    logs, _ = _read_logs(home, now - hours * 3600, now, thread_id=thread, tracker=tracker)
    base = {
        "status": logs["status"], "doctor_version": __version__, "evidence_revision": EVIDENCE_REVISION,
        "window_hours": hours, "ui_recovery": "unverified", "command_results": "unverified",
    }
    if logs["status"] != "ok":
        return base
    keys = list(tracker.affected)[:limit]
    history, outcomes = _outcomes(home, thread, [key[1] for key in keys])
    turns = []
    for key in keys:
        incident = tracker.affected[key]
        if logs["truncated"] or logs["clipped_bodies"]:
            status, gap = "unverified", "partial_scan"
        elif key in tracker.ambiguous:
            status, gap = "unverified", "ambiguous_process"
        else:
            row = outcomes.get(key[1])
            status, gap = _terminal(row, incident, now)
            header_stamp = tracker.headers.get(key)
            # A header in the terminal second cannot establish the order:
            # history keeps whole seconds, unlike the runtime log.
            if not gap and header_stamp is not None and header_stamp // 1_000_000_000 >= row[1]:
                status, gap = "unverified", "ambiguous_timing"
        turns.append({
            "last_signal_age_seconds": int(now) - incident.last,
            "signal_rows": sum(incident.reasons.values()),
            "reasons": dict(sorted(incident.reasons.items())),
            "later_sampling_headers_observed": incident.headers if key not in tracker.ambiguous else None,
            "turn_status": status, "gap": gap,
        })
        if (len(turns) == 1 and not gap and status in ("interrupted", "failed")
                and set(incident.reasons) == {"capacity"} and len(incident.requests) == 1
                and not incident.headers and 0 <= now - incident.last <= 1800):
            from .capacity import route

            turns[-1]["text_fallback"] = route(home, "server_overloaded", *next(iter(incident.requests)))
    return {
        **base, "history": history, "rows_scanned": logs["rows_scanned"],
        "oldest_row_age_seconds": logs["oldest_row_age_seconds"],
        "truncated": logs["truncated"], "clipped_bodies": logs["clipped_bodies"],
        **tracker.summary(), "turns_omitted": len(tracker.affected) - len(keys),
        "shown_outcomes": dict(Counter(t["turn_status"] for t in turns)),
        "turns": turns, "next_checks": _next_steps(tracker, turns),
    }

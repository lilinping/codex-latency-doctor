"""Offline receipts only. The fixtures contain no real chat or model input."""

import io
import json
import sqlite3
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from codex_latency_doctor import diagnostics as d
from codex_latency_doctor.__main__ import main
from codex_latency_doctor.comparison import compare_audits
from codex_latency_doctor.reconnect import reconnect
from codex_latency_doctor.review import review_turns


CHAT = "11111111-1111-1111-1111-111111111111"
TURN = "22222222-2222-2222-2222-222222222222"
OTHER = "33333333-3333-3333-3333-333333333333"
HEADER = "run_sampling_request{ Request completed path=/responses status=200"
RETRY = "stream connection failed; waiting to retry retry_delay=5s"
SSE = "codex_api::sse::responses"
WS = "codex_api::endpoint::responses_websocket"


class ReconnectTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.home = Path(temporary.name)
        self.logs = sqlite3.connect(self.home / "logs_2.sqlite")
        self.addCleanup(self.logs.close)
        self.logs.execute("""CREATE TABLE logs (ts INTEGER, ts_nanos INTEGER, level TEXT,
                             target TEXT, thread_id TEXT, process_uuid TEXT, feedback_log_body TEXT)""")
        self.history = sqlite3.connect(self.home / "thread_history_1.sqlite")
        self.addCleanup(self.history.close)
        self.history.executescript("""
            CREATE TABLE thread_turns(thread_id TEXT, turn_id TEXT, status TEXT, completed_at INTEGER,
                rollout_ordinal INTEGER, rollout_end_ordinal INTEGER, started_at INTEGER, duration_ms INTEGER);
            CREATE TABLE thread_items(thread_id TEXT, turn_id TEXT, item_type TEXT);
        """)
        self.enterContext(patch.object(d.time, "time", return_value=5000.5))
        self.enterContext(patch.object(d, "_read_power", return_value={"status": "unsupported_platform"}))

    def log(self, second=4800, body=RETRY, target=d.RETRY_TARGET, turn=TURN, chat=CHAT, process="private-proc",
            nanos=0, level="WARN"):
        if turn:
            body = f'turn_id="{turn}" ' + body
        self.logs.execute("INSERT INTO logs VALUES (?,?,?,?,?,?,?)",
                          (second, nanos, level, target, chat, process, body + " secret-content"))
        self.logs.commit()

    def end(self, status="completed", at=4950, turn=TURN, chat=CHAT, pos=1, end=2, start=4600, duration=100):
        self.history.execute("INSERT INTO thread_turns VALUES (?,?,?,?,?,?,?,?)",
                             (chat, turn, status, at, pos, end, start, duration))
        self.history.commit()

    def report(self, limit=5):
        return reconnect(self.home, CHAT, 1, limit)

    def test_quota_with_prior_overload_has_no_fallback(self):
        self.log(body="model=gpt-6.3-astra codex.turn.reasoning_effort=medium "
                      "error_kind=insufficient_quota; previous error: server_overloaded")
        self.end("interrupted")
        report = self.report()
        self.assertEqual(report["by_reason"], {"insufficient_quota": 1})
        self.assertNotIn("text_fallback", report["turns"][0])

    def test_only_stopped_capacity_selects_fallback(self):
        self.log(body="model=gpt-6.3-astra codex.turn.reasoning_effort=medium error_kind=server_overloaded")
        self.assertNotIn("text_fallback", self.report()["turns"][0])
        self.end("interrupted")
        with patch("codex_latency_doctor.capacity.route", return_value={"status": "selected"}) as choose:
            self.assertEqual(self.report()["turns"][0]["text_fallback"]["status"], "selected")
            choose.assert_called_once_with(self.home, "server_overloaded", "gpt-6.3-astra", "medium")

    def test_both_turn_formats_group_retries_cli_output_has_no_ids_or_raw_fields(self):
        self.log()
        self.log(4810, f'turn.id="{TURN}" retrying response stream error_kind=response_stream_failed', turn=None)
        self.log(4820, HEADER, d.HTTP_TARGET)
        self.end()
        files = {p: p.read_bytes() for p in self.home.iterdir()}
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main(["--codex-home", str(self.home), "--json", "reconnect",
                                   "codex://threads/" + CHAT, "--hours", "1"]), 0)
        raw = output.getvalue()
        for marker in (CHAT, TURN, "private-proc", "secret-content", str(self.home)):
            self.assertNotIn(marker, raw)
        r = json.loads(raw)
        self.assertEqual((r["signal_rows"], r["affected_turns"]), (2, 1))
        self.assertEqual(r["shown_outcomes"], {"completed": 1})
        self.assertTrue(r["turns"][0]["later_sampling_headers_observed"])
        self.assertEqual((r["ui_recovery"], r["command_results"]), ("unverified", "unverified"))
        self.assertEqual(files, {p: p.read_bytes() for p in self.home.iterdir()})

    def test_later_headers_another_turn_or_chat_do_not_prove_completion(self):
        self.log()
        self.log(4810, HEADER, d.HTTP_TARGET)
        self.log(4830, chat=OTHER)
        self.end(turn=OTHER)
        self.end(chat=OTHER)
        r = self.report()
        self.assertEqual(r["signal_rows"], 1)
        self.assertEqual(r["turns"][0]["gap"], "no_history_match")
        self.assertTrue(r["turns"][0]["later_sampling_headers_observed"])

    def test_failed_interrupted_and_missing_terminal_are_not_success(self):
        self.log()
        self.log(4810, turn=OTHER)
        self.log(4820, turn=CHAT)
        self.end("interrupted")
        self.end("failed", turn=OTHER)
        self.end("inProgress", turn=CHAT)
        self.assertEqual(self.report()["shown_outcomes"], {"failed": 1, "interrupted": 1, "unverified": 1})
        self.assertEqual(self.report(1)["turns_omitted"], 2)
        self.assertEqual(self.report(1)["shown_outcomes"], {"unverified": 1})

    def test_mixed_or_absent_process_does_not_confirm_recovery(self):
        self.log()
        self.log(4810, HEADER, d.HTTP_TARGET, process="another")
        self.log(4820, turn=OTHER, process=None)
        self.end()
        r = self.report()
        self.assertEqual(r["unattributed_rows"], 1)
        self.assertEqual(r["ambiguous_turns"], 1)
        self.assertEqual(r["turns"][0]["gap"], "ambiguous_process")
        self.assertIsNone(r["turns"][0]["later_sampling_headers_observed"])

    def test_compaction_requests_are_not_sampling_recovery(self):
        self.log()
        self.log(4810, HEADER.replace("/responses", "/responses/compact"), d.HTTP_TARGET)
        self.log(4820, "request=RemoteCompactionV2(MidTurn) " + RETRY)
        self.log(4830, "request=LocalCompaction(PreTurn) " + RETRY)
        self.log(4840, "path=/responses/compact status=503", d.HTTP_TARGET)
        r = self.report()
        self.assertEqual(r["compaction_rows_excluded"], 3)
        self.assertEqual(r["signal_rows"], 1)
        self.assertFalse(r["turns"][0]["later_sampling_headers_observed"])

    def test_retry_limit_capacity_and_request_transport_have_distinct_causes(self):
        for body in (
            "error_kind=retry_limit http_status_code=429",
            "error_kind=server_overloaded",
            "error_kind=connection_failed",
            "error_kind=response_stream_failed",
        ):
            self.log(body="stream disconnected before completion: retrying response stream " + body)
        r = self.report()
        self.assertEqual(r["by_reason"], {
            "rate_limit": 1, "capacity": 1, "request_transport": 1, "stream_transport": 1,
        })
        self.assertEqual(r["affected_turns"], 1)

    def test_current_stream_templates_and_payload_exclusion(self):
        self.log(body="idle timeout waiting for SSE", target=SSE)
        self.log(body="stream closed before response.completed", target=SSE)
        self.log(body="websocket closed by server before response.completed", target=WS)
        self.log(body="failed to connect to Responses WebSocket", target=WS)
        self.log(body='SSE event: {"delta":"stream disconnected"}', target=SSE, level="TRACE")
        self.log(body='SSE event: {"delta":"stream disconnected"}', target=SSE, level="DEBUG")
        self.log(body='payload={"delta":"stream disconnected"}', target=WS, level="DEBUG")
        self.log(body="failed to parse websocket event: error, data: connection reset", target=WS, level="DEBUG")
        self.log(body="SSE Error: malformed chunk", target=SSE, level="DEBUG")
        self.log(body="Turn error: stream closed before response.completed", target=d.TURN_TARGET, level="INFO")
        r = d.collect_diagnostics(self.home, 1)["logs"]
        self.assertEqual(r["model_stream_error_rows_by_transport"], {"websocket": 2, "sse": 3, "other": 0})
        self.assertEqual(r["incident_signals"]["signal_rows"], 6)

    def test_unattributed_conflicting_duplicate_and_missing_keys(self):
        self.log(body="turn.id=" + OTHER + " " + RETRY)
        self.log(turn=None)
        self.log(turn="malformed")
        self.log(body=f"turn.id={TURN} {RETRY}")
        self.end()
        self.end()
        r = self.report()
        self.assertEqual((r["signal_rows"], r["unattributed_rows"]), (4, 3))
        self.assertEqual(r["history"], "ambiguous_index")
        self.assertEqual(r["shown_outcomes"], {"unverified": 1})

    def test_exact_time_bounds_and_ties(self):
        self.log(1400, nanos=499_999_999)
        self.log(1400, nanos=500_000_000)
        self.log(5000, nanos=500_000_001)
        self.log(4900)
        self.log(4900, HEADER, d.HTTP_TARGET)
        self.end(at=4900, start=1200)
        r = self.report()
        self.assertEqual(r["signal_rows"], 2)
        self.assertFalse(r["turns"][0]["later_sampling_headers_observed"])
        self.assertEqual(r["turns"][0]["gap"], "ambiguous_timing")

    def test_invalid_terminal_times_and_ordinals(self):
        self.log()
        for kwargs in ({"at": 5100}, {"at": "private-data"}, {"start": 4801}, {"end": None}, {"end": 0}):
            with self.subTest(kwargs=kwargs):
                self.history.execute("DELETE FROM thread_turns")
                self.end(**kwargs)
                self.assertEqual(self.report()["turns"][0]["gap"], "invalid_history")

    def test_truncation_and_clipping_suppress_terminal_claims(self):
        self.log()
        self.log(4801)
        self.end()
        with patch.object(d, "ROW_LIMIT", 1):
            self.assertEqual(self.report()["turns"][0]["gap"], "partial_scan")
        self.log(4802, "x" * d.BODY_LIMIT)
        self.assertEqual(self.report()["turns"][0]["gap"], "partial_scan")

    def test_missing_history_and_invalid_thread_are_safe(self):
        self.log()
        self.history.execute("DROP TABLE thread_turns")
        self.history.commit()
        self.assertEqual(self.report()["history"], "unsupported_schema")
        self.assertEqual(reconnect(self.home, "bad?private", 1, 5), {"status": "invalid_thread"})

    def test_success_duration_excludes_failed_and_uses_nearest_rank(self):
        for i in range(11):
            self.end(turn=str(i), status="failed" if i == 10 else "completed",
                     pos=i * 2, end=i * 2 + 1, duration=(i + 1) * 100)
        page = review_turns(self.home, CHAT, None, 20)["page_latency"]
        self.assertEqual(page["completed_duration_p90_ms"], 900)
        self.assertEqual(page["completed_duration_median_ms"], 550)
        self.assertEqual(page["failed_turns"], 1)
        self.assertIsNone(review_turns(self.home, CHAT, None, 5)["page_latency"]["completed_duration_p90_ms"])

    def test_compare_has_measured_denominators_and_no_empty_scan_improvement(self):
        def snapshot(file, stamp):
            data = {"config": {}, **d.collect_diagnostics(self.home, 1)}
            data["captured_at_utc"] = stamp
            file.write_text(json.dumps(data), encoding="utf-8")

        for index in range(10):
            start = 1600 + index * 100
            self.log(start, "building step world state", d.COMPACTION_START_TARGET)
            self.log(start + index * 5 + 1, HEADER, d.HTTP_TARGET)
        self.log()
        before, after = self.home / "before", self.home / "after"
        snapshot(before, "2026-01-01T00:00:00Z")
        snapshot(after, "2026-01-01T02:00:00Z")
        report = compare_audits(before, after)
        self.assertEqual(report["metrics"]["model_header_p90"]["before"], 41)
        self.assertEqual(report["metrics"]["slow_header_pct"]["before"], 40)
        self.assertEqual(report["metrics"]["slow_header_pct"]["before_samples"], 10)
        self.assertEqual(report["metrics"]["affected_turns"]["before"], 1)
        self.logs.execute("DELETE FROM logs")
        self.log(target="unrelated")
        snapshot(after, "2026-01-01T02:00:00Z")
        report = compare_audits(before, after)
        self.assertFalse(report["deltas_available"])
        self.assertIsNone(report["metrics"]["model_retries"]["change"])

    def test_compaction_span_on_stream_and_retry_cannot_count_as_model_error(self):
        self.log(body="run_auto_compact{phase=MidTurn reason=ContextLimit} SSE Error: transport error", target=SSE)
        self.log(body="auto_compact{phase=PreTurn reason=ContextLimit} " + RETRY)
        r = self.report()
        self.assertEqual(r["signal_rows"], 0)
        self.assertEqual(r["compaction_rows_excluded"], 2)

    def test_sampling_header_after_terminal_is_inconsistent(self):
        self.log()
        self.log(4990, HEADER, d.HTTP_TARGET)
        self.end(at=4950)
        self.assertEqual(self.report()["turns"][0]["gap"], "ambiguous_timing")

    def test_sampling_header_in_terminal_second_cannot_confirm_order(self):
        self.log()
        self.end(at=4950)
        for nanos in (0, 949_000_000):
            with self.subTest(nanos=nanos):
                self.log(4950, HEADER, d.HTTP_TARGET, nanos=nanos)
                r = self.report()
                self.assertTrue(r["turns"][0]["later_sampling_headers_observed"])
                self.assertEqual(r["turns"][0]["gap"], "ambiguous_timing")
                self.assertEqual(r["shown_outcomes"], {"unverified": 1})
                self.assertEqual((r["ui_recovery"], r["command_results"]), ("unverified", "unverified"))

    def test_mixed_workloads_compare_only_shared_measurements(self):
        self.log(4700, "building step world state", d.COMPACTION_START_TARGET)
        self.log(4730, HEADER, d.HTTP_TARGET)
        self.log(4740, "Tool call completed total_duration_ms=120", d.TOOL_TARGET)
        self.log()
        before, after = self.home / "before", self.home / "after"
        data = {"config": {}, **d.collect_diagnostics(self.home, 1)}
        before.write_text(json.dumps(data))
        self.logs.execute("DELETE FROM logs")
        self.log(4740, "Tool call completed total_duration_ms=100", d.TOOL_TARGET)
        data = {"config": {}, **d.collect_diagnostics(self.home, 1)}
        data["captured_at_utc"] = "2026-01-01T02:00:00Z"
        after.write_text(json.dumps(data))
        report = compare_audits(before, after)
        self.assertIsNone(report["metrics"]["model_retries"]["change"])
        self.assertIsNone(report["metrics"]["affected_turns"]["change"])
        self.assertEqual(report["metrics"]["tool_median"]["change"], -20)

    def test_transport_switch_is_not_recovery(self):
        self.log(body="falling back to HTTP reason=transport", target=d.CLIENT_TARGET)
        self.log(body="falling back to HTTP http_status_code=429", target=d.CLIENT_TARGET)
        self.log(body="unrelated client warning", target=d.CLIENT_TARGET)
        r = self.report()
        self.assertEqual(r["by_reason"], {"transport_fallback": 1, "rate_limit": 1})
        self.assertEqual(r["shown_outcomes"], {"unverified": 1})

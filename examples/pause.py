"""Run from the public repository root with Python 3.11+. Uses fictional events only."""
from contextlib import closing
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

CLI = Path(__file__).resolve().parents[1] / "skills/codex-latency-doctor/scripts/doctor.py"
CHAT = "11111111-1111-1111-1111-111111111111"
TURN = "22222222-2222-2222-2222-222222222222"


def check(home, *args):
    return json.loads(subprocess.check_output(
        [sys.executable, "-ESB", CLI, "--codex-home", home, "--json", *args],
        cwd=home,
    ))


def show():
    start = int(time.time()) - 180
    with TemporaryDirectory() as home:
        root = Path(home)
        with closing(sqlite3.connect(root / "logs_2.sqlite")) as db:
            db.execute("""CREATE TABLE logs (ts, ts_nanos, level, target, thread_id,
                          process_uuid, feedback_log_body)""")
            retry = "stream connection failed; waiting to retry retry_delay=5s"
            header = "run_sampling_request{ Request completed path=/responses status=200"
            for second, level, target, text in [
                (20, "WARN", "codex_core::responses_retry", retry),
                (38, "WARN", "codex_core::responses_retry", retry),
                (52, "INFO", "codex_http_client::client", header),
            ]:
                db.execute("INSERT INTO logs VALUES (?,?,?,?,?,?,?)",
                           (start + second, 0, level, target, CHAT, "demo", f'turn_id="{TURN}" {text}'))
            db.commit()

        with closing(sqlite3.connect(root / "thread_history_1.sqlite")) as db:
            db.executescript("""
                CREATE TABLE thread_turns(thread_id, turn_id, rollout_ordinal,
                    rollout_end_ordinal, completed_at, status, duration_ms, started_at);
                CREATE TABLE thread_items(thread_id, turn_id, item_type);
            """)
            for outcome in ("completed", "interrupted"):
                db.execute("DELETE FROM thread_turns")
                db.execute("INSERT INTO thread_turns VALUES (?,?,?,?,?,?,?,?)",
                           (CHAT, TURN, 1, 8, start + 90, outcome, 90000, start))
                db.commit()
                r = check(root, "reconnect", CHAT, "--hours", "1")
                t, = r["turns"]
                v, = check(root, "review", CHAT, "--limit", "1")["turns"]
                assert r["signal_rows"] == 2 and r["affected_turns"] == 1
                assert t["later_sampling_headers_observed"] and t["turn_status"] == outcome
                assert r["command_results"] == "unverified" and v["duration_ms"] == 90000
                print(f"{v['duration_ms'] // 1000}s turn | {r['signal_rows']} retry signals | "
                      f"later headers | {t['turn_status']} | command results {r['command_results']}")
                if t["turn_status"] == "completed":
                    print(next(line for line in r["next_checks"] if line.startswith("Inspect the original result")))
                else:
                    print(next(line for line in r["next_checks"] if line.startswith("Check pending command")))


if __name__ == "__main__":
    show()

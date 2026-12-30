import json
import os
from pathlib import Path, PureWindowsPath
from unittest.mock import patch

from codex_latency_doctor.prompt import reference
import subprocess
import sys
import tempfile
import unittest

LAUNCHER = Path(__file__).resolve().parents[1] / "skills/codex-latency-doctor/scripts/doctor.py"


class PromptTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.cwd = Path(root.name) / "work"
        self.cwd.mkdir()
        (self.cwd / "rules").write_bytes(b"\xef\xbb\xbfPrivate rules\r\nKeep tests")
        (self.cwd / "task").write_bytes("只改标题\r\n".encode())
        self.new = ["--rules", "rules", "--task", "task"]

    def cli(self, *args, data=b"", structured=False, ok=True):
        mode = ["--json"] if structured else []
        r = subprocess.run([sys.executable, "-E", "-S", "-B", str(LAUNCHER), *mode, "prompt", *args],
                           cwd=self.cwd, input=data, capture_output=True, timeout=15,
                           env=dict(os.environ, CODEX_HOME=str(self.cwd / "unused")))
        if ok:
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stderr, b"")
        else:
            self.assertEqual(r.returncode, 2)
            self.assertEqual(r.stdout, b"")
            self.assertNotIn(b"Private", r.stderr)
            self.assertNotIn(b"Traceback", r.stderr)
        self.assertFalse((self.cwd / "unused").exists())
        return r.stdout

    def test_new_and_reset(self):
        self.assertEqual(self.cli(*self.new), "Private rules\nKeep tests\n\n只改标题\n".encode())

    def test_follow_up_keeps_all_changes_without_reading_rules(self):
        (self.cwd / "rules").unlink()
        delta = "新约束\n保留原测试\n".encode()
        self.assertEqual(self.cli("--follow-up", "retained", "--task", "-", data=delta), delta)

    def test_roles(self):
        messages = json.loads(self.cli(*self.new, structured=True))["input"]
        self.assertEqual(messages, [{"role": "developer", "content": "Private rules\nKeep tests"},
                                    {"role": "user", "content": "只改标题\n"}])
        self.assertEqual(json.loads(self.cli("--follow-up", "retained", "--task", "task", structured=True))["input"],
                         messages[1:])

    def test_compare_real_payload_lengths_and_privacy(self):
        a = self.cli(*self.new)
        b = self.cli("--follow-up", "retained", "--task", "task")
        for structured in (False, True):
            data = self.cli(*self.new, "--compare", structured=structured)
            for secret in (b"Private", "只改标题".encode(), str(self.cwd).encode()):
                self.assertNotIn(secret, data)
        r = json.loads(data)
        self.assertEqual((r["resend_bytes"], r["follow_up_bytes"], r["omitted_bytes"]),
                         (len(a), len(b), len(a)-len(b)))
        self.assertIsNone(r["server_cache_hit_pct"])
        self.assertIsNone(r["latency_saved_ms"])

    def test_retention_must_be_explicit(self):
        for value in ([], ["reset"], ["unknown"], ["changed"], ["true"]):
            for structured in (True, False):
                self.cli("--follow-up", *value, "--task", "-", data=b"Private task",
                         structured=structured, ok=False)

    def test_changed_rules_require_complete_restart(self):
        (self.cwd / "rules").write_bytes(b"Updated")
        self.assertEqual(self.cli(*self.new), "Updated\n\n只改标题\n".encode())

    def test_invalid_modes(self):
        for args in ([], ["--task", "task"], ["--rules", "rules"], self.new + ["--follow-up", "retained"],
                     self.new + ["--task-ref", "task"], ["--follow-up", "retained", "--compare", "--task", "task"],
                     ["--rules", "-", "--task", "task"]):
            self.cli(*args, ok=False)

    def test_empty_binary_missing_or_oversize(self):
        self.cli("--rules", "rules", "--task", "PrivateMissing", ok=False)
        for raw in (b"", b" \r\n", b"Private\xff", b"Private\0", b"A" * (1024**2+1)):
            self.cli("--follow-up", "retained", "--task", "-", data=raw, ok=False)

    def test_reference(self):
        args = ["--follow-up", "retained", "--task-ref"]
        result = self.cli(*args, "task")
        self.assertIn(b'"task"', result)
        self.assertNotIn("只改标题".encode(), result)
        for path in (".", "PrivateMissing", "../task", str(self.cwd / "task")):
            self.cli(*args, path, ok=False)

    def test_reference_windows_short_cwd(self):
        # Windows can return the 8.3 spelling from getcwd but expand it on resolve.
        short = Path("C:/Users/RUNNER~1/work")
        root = PureWindowsPath("C:/Users/Runner Account/work")

        def canonical(path, *, strict):
            self.assertTrue(strict)
            return {short: root, Path("task"): root / "task"}[path]

        with patch.object(Path, "cwd", return_value=short), \
             patch.object(Path, "is_file", return_value=True), \
             patch.object(Path, "resolve", canonical):
            self.assertIn('"task"', reference("task"))

    def test_reference_escape(self):
        target = self.cwd.parent / "PrivateFile"
        target.write_bytes(b"Private")
        try:
            (self.cwd / "link").symlink_to(target)
        except OSError:
            self.skipTest("Symlinks unavailable")
        self.cli("--follow-up", "retained", "--task-ref", "link", ok=False)

import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from codex_latency_doctor.focus import select

CLI = Path(__file__).resolve().parents[1] / "skills/codex-latency-doctor/scripts/doctor.py"


class FocusTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "sample.py"
        self.data = ('raise RuntimeError("PRIVATE")\n@decorate\nasync def run():\n'
                     '    return "测试"\nclass Record:\n    pass\n')
        self.path.write_bytes(self.data.encode())

    def call(self, *args, error=False):
        result = subprocess.run([sys.executable, "-E", "-S", "-B", CLI, "--json", "focus", *args],
                                cwd=self.root, capture_output=True)
        self.assertNotIn(b"PRIVATE", result.stdout + result.stderr)
        if error:
            self.assertEqual(result.returncode, 2)
            self.assertFalse(result.stdout)
            return
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_recovery(self):
        args = ["sample.py", "run"]
        full = self.call(*args)
        self.assertEqual(full["definitions"][0]["source"], '@decorate\nasync def run():\n    return "测试"\n')
        receipt = full["receipt"]
        retained = self.call(*args, "--retained", receipt)
        self.assertEqual(retained["status"], "retained")
        self.assertFalse(retained["definitions"])
        self.assertEqual(self.call(*args), full)
        self.assertEqual(len(self.call(*args, "Record", "--retained", receipt)["definitions"]), 2)
        for edited in (self.data.replace("PRIVATE", "ALTERED"), self.data.replace("测试", "变更")):
            self.path.write_bytes(edited.encode())
            changed = self.call(*args, "--retained", receipt)
            self.assertEqual(changed["status"], "full")
            self.assertNotEqual(changed["receipt"], receipt)
            self.assertIn(edited.split('"')[3], changed["definitions"][0]["source"])

    def test_no_partial_or_stale_body(self):
        for args in (["run", "missing"], ["run", "run"], ["run", "--retained"],
                     ["run", "--retained", "abc"], ["run", "--ret", "0"*64]):
            self.call("sample.py", *args, error=True)
        for bad in (b"def run(): pass\ndef run(): pass", b"def run(", b"\xff", b"x"*1048577):
            self.path.write_bytes(bad)
            self.call("sample.py", "run", error=True)

    def test_scope(self):
        for file in (self.path, "../sample.py", "."):
            self.call(file, "run", error=True)
        try:
            (self.root/"alias.py").symlink_to(self.path)
        except OSError:
            self.skipTest("symlinks unavailable")
        self.call("alias.py", "run", error=True)

    def test_replaced_during_read(self):
        with patch("codex_latency_doctor.focus._source", return_value=(self.path, self.path.stat(),
                                                                     self.data.encode())):
            self.path.write_bytes(b"")
            with self.assertRaises(ValueError):
                select(self.path, ["run"], None)

    def test_parenthesized_decorator_and_recovery(self):
        source = "@(\n   decorator\n)\ndef wanted():\n    return 3\n"
        self.path.write_bytes(source.replace("\n", "\r\n").encode())
        args = ["sample.py", "wanted"]
        first = self.call(*args)
        self.assertEqual(first["definitions"], [
            dict(symbol="wanted", start=1, end=5, source=source)])
        again = self.call(*args, "--retained", first["receipt"])
        self.assertEqual(again["status"], "retained")
        self.assertEqual(self.call(*args), first)
        self.path.write_text(source.replace("decorator", "other"))
        changed = self.call(*args, "--retained", first["receipt"])
        self.assertEqual(changed["definitions"][0]["source"], source.replace("decorator", "other"))

    def test_stacked_decorators_and_neighbors(self):
        before = "@previous\ndef prev(): pass\n"
        wanted = ("@(\n   outer\n)\n# between\n@other(\nleft\n@ right\n)\n"
                  "@(\n   inner\n)\nasync def wanted():\n    return 3\n")
        after = "@(\n    following\n)\nclass Next: pass\n"
        self.path.write_text(before + wanted + after)
        result = self.call("sample.py", "Next", "wanted", "prev")
        self.assertEqual([b["source"] for b in result["definitions"]], [after, wanted, before])
        self.assertEqual(result["definitions"][1]["start"], 3)

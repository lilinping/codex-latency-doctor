"""Run from the public repository root with Python 3.11+. No API or existing chats."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

CLI = Path(__file__).resolve().parents[1] / "skills/codex-latency-doctor/scripts/doctor.py"


def doctor(folder, *args):
    return json.loads(subprocess.check_output(
        [sys.executable, "-ESB", CLI, "--codex-home", folder, "--json", *args],
        cwd=folder,
    ))


def show():
    with TemporaryDirectory() as folder:
        root = Path(folder)
        formula = "def shipping(total):\n    return 0 if total >= 50 else 5\n"
        source = root / "shipping.py"
        source.write_bytes(formula.encode())
        args = ("focus", source.name, "shipping")
        first = doctor(folder, *args)
        receipt = first["receipt"]
        again = doctor(folder, *args, "--retained", receipt)
        source.write_bytes(formula.replace("50", "60").encode())
        edited = doctor(folder, *args, "--retained", receipt)
        assert first["status"] == edited["status"] == "full"
        assert again["status"] == "retained" and not again["definitions"]
        assert ">= 60" in edited["definitions"][0]["source"]
        for label, item in [("Initial read", first), ("Still in context", again), ("File edited", edited)]:
            size = sum(len(d["source"].encode()) for d in item["definitions"])
            print(f'{label} | {item["status"]} | {size} bytes of function text')

        fixed = "Keep checkout tests. Change only the free shipping threshold."
        change = "Raise it from $50 to $60."
        (root / "rules.txt").write_bytes(fixed.encode())
        (root / "change.txt").write_bytes(change.encode())
        result = doctor(folder, "prompt", "--compare", "--rules", "rules.txt", "--task", "change.txt")
        follow = doctor(folder, "prompt", "--follow-up", "retained", "--task", "change.txt")
        assert follow["input"] == [{"role": "user", "content": change}]
        assert result["server_cache_hit_pct"] is None and result["latency_saved_ms"] is None
        print(f'Full prompt {result["resend_bytes"]} bytes | change only {result["follow_up_bytes"]} bytes')
        print(f'Follow-up | {change}')
        print("Server cache hits and time saved remain unknown.")


if __name__ == "__main__":
    show()

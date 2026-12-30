"""Prepare local prompt text without accessing chat state or provider APIs."""
import json
import sys
from pathlib import Path

MAX_BYTES = 1024 * 1024


def read_text(filename, *, stdin=False):
    if filename == "-":
        if not stdin:
            raise ValueError
        data = sys.stdin.buffer.read(MAX_BYTES + 1)
    else:
        path = Path(filename).expanduser()
        if not path.is_file():
            raise ValueError
        with path.open("rb") as stream:
            data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or b"\x00" in data:
        raise ValueError
    text = data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    if not text.strip():
        raise ValueError
    return text


def reference(filename):
    path = Path(filename)
    if (path.anchor or ".." in path.parts or not path.is_file()
            or not path.resolve(strict=True).is_relative_to(Path.cwd().resolve(strict=True))):
        raise ValueError
    return f"Use the current contents of {json.dumps(path.as_posix(), ensure_ascii=False)} as the task input."


def render(args):
    rules = "" if args.follow_up else read_text(args.rules)
    task = reference(args.task_ref) if args.task_ref is not None else read_text(args.task, stdin=True)
    full = rules + "\n\n" + task
    if args.compare:
        before, after = len(full.encode()), len(task.encode())
        report = {"scope": "one_local_plain_text_follow_up", "resend_bytes": before,
                  "follow_up_bytes": after, "omitted_bytes": before - after,
                  "server_cache_hit_pct": None, "latency_saved_ms": None}
        if args.json:
            return json.dumps(report) + "\n"
        return (f"One same-chat follow-up (UTF-8 text): {before} bytes resending rules, "
                f"{after} bytes sending just the task, {before - after} bytes omitted.\n"
                "Requires retained rules. Server cache and latency change unknown.\n")
    if args.json:
        messages = [] if args.follow_up else [{"role": "developer", "content": rules}]
        messages.append({"role": "user", "content": task})
        return json.dumps({"input": messages}, ensure_ascii=False, indent=2) + "\n"
    return task if args.follow_up else full


def run(args):
    try:
        text = render(args)
        if hasattr(sys.stdout, "buffer"):
            sys.stdout.buffer.write(text.encode("utf-8"))
            sys.stdout.buffer.flush()
        else:
            sys.stdout.write(text)
    except (ValueError, OSError, RuntimeError):
        print("Prompt unavailable. Check UTF-8 text (1 MiB each), project reference and output.", file=sys.stderr)
        return 2
    return 0

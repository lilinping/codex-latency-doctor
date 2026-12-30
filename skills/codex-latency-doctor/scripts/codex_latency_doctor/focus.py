"""Return one bounded, versioned selection without importing the target."""
import ast
from bisect import bisect_left
from io import StringIO
import tokenize
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys

from .prompt import MAX_BYTES


def _version(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def _source(path):
    if path.anchor or ".." in path.parts or path.suffix != ".py":
        raise ValueError
    if any(p.is_symlink() or getattr(p, "is_junction", lambda: False)() for p in (path, *path.parents)):
        raise ValueError
    root = Path.cwd().resolve(strict=True)
    target = path.resolve(strict=True)
    if not target.is_relative_to(root):
        raise ValueError
    before = target.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > MAX_BYTES:
        raise ValueError
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0)
    with os.fdopen(os.open(target, flags), "rb") as stream:
        if _version(os.fstat(stream.fileno())) != _version(before):
            raise ValueError
        raw = stream.read(MAX_BYTES + 1)
        if len(raw) != before.st_size or _version(os.fstat(stream.fileno())) != _version(before):
            raise ValueError
    return target, before, raw


def _decorator_lines(text):
    """AST decorator expressions can start several lines after their @."""
    first = True
    for token in tokenize.generate_tokens(StringIO(text).readline):
        if token.type in (tokenize.COMMENT, tokenize.NL, tokenize.INDENT, tokenize.DEDENT):
            continue
        if first and token.string == "@" and token.start[1] == 0:
            yield token.start[0]
        # A physical newline inside parentheses does not end the statement.
        first = token.type == tokenize.NEWLINE


def select(path, names, retained):
    if retained is not None and not re.fullmatch("[a-f0-9]{64}", retained):
        raise ValueError
    if len(set(names)) != len(names) or not names or not all(name.isidentifier() for name in names):
        raise ValueError
    target, before, raw = _source(path)
    text = raw.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")
    tree = ast.parse(text)
    compile(tree, "<source>", "exec", dont_inherit=True)
    lines = text.split("\n")
    decorators = None
    blocks = []
    definitions = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    for name in names:
        node, = (n for n in tree.body if isinstance(n, definitions) and n.name == name)
        start = node.lineno
        if node.decorator_list:
            if decorators is None:
                decorators = list(_decorator_lines(text))
            index = bisect_left(decorators, start) - len(node.decorator_list)
            if index < 0:
                raise ValueError
            start = decorators[index]
        stop = node.end_lineno
        body = "\n".join(lines[start-1:stop]) + "\n"
        parsed, = ast.parse(body).body
        if ast.dump(parsed) != ast.dump(node):
            raise ValueError
        blocks.append(dict(symbol=name, start=start, end=stop, source=body))
    identity = json.dumps(["focus-v1", str(target), names]).encode()
    receipt = hashlib.sha256(identity + b"\0" + raw).hexdigest()
    if path.resolve(strict=True) != target or _version(path.stat()) != _version(before):
        raise ValueError
    reuse = retained == receipt
    return dict(status="retained" if reuse else "full", definitions=[] if reuse else blocks, receipt=receipt)


def run(args):
    try:
        result = select(Path(args.file), args.symbols, args.retained)
        if args.json:
            output = json.dumps(result, ensure_ascii=False) + "\n"
        else:
            output = result["status"] + "\n"
            for block in result["definitions"]:
                output += "# {symbol} L{start}-{end}\n{source}".format(**block)
            output += "receipt " + result["receipt"] + "\n"
        sys.stdout.buffer.write(output.encode("utf-8"))
        return 0
    except (OSError, ValueError, SyntaxError, tokenize.TokenError, RecursionError, OverflowError):
        print("Cannot verify selection. Check file, size, syntax, unique definitions and receipt. "
              "For recovery omit --retained and read the required source directly if needed.", file=sys.stderr)
        return 2

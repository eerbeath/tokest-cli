"""Command line entry point for tokest."""

import argparse
import sys
from pathlib import Path

from .heuristics import DEFAULT_MODEL, MODELS, estimate
from .report import cached_tokens, format_json, format_table, open_cache, summarize

SKIP_DIRS = {".git", "__pycache__", "node_modules", ".venv", ".mypy_cache"}
BINARY_SUFFIXES = {".png", ".jpg", ".gif", ".zip", ".pdf", ".so", ".pyc"}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="tokest",
        description="Estimate token counts per file with a pluggable heuristic.",
    )
    parser.add_argument("root", nargs="+", type=Path, help="files or directories")
    parser.add_argument("--model", default=DEFAULT_MODEL, choices=sorted(MODELS))
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--top", type=int, default=0, help="keep the N largest files")
    parser.add_argument("--max-bytes", type=int, default=2_000_000)
    parser.add_argument("--cache", type=Path, default=Path(".tokest-cache.sqlite3"))
    parser.add_argument("--no-cache", action="store_true")
    return parser.parse_args(argv)


def iter_files(roots):
    """Yield candidate files under each root, sorted and deduplicated."""
    seen = set()
    for root in roots:
        candidates = [root] if root.is_file() else sorted(root.rglob("*"))
        for path in candidates:
            if not path.is_file():
                continue
            if any(part in SKIP_DIRS for part in path.parts):
                continue
            if path.suffix.lower() in BINARY_SUFFIXES:
                continue
            key = str(path.resolve())
            if key in seen:
                continue
            seen.add(key)
            yield path


def read_text(path):
    """Read a file as text, replacing undecodable bytes instead of failing."""
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def collect(roots, model, cache_path=None, max_bytes=2_000_000):
    """Build one row per readable file."""
    conn = None if cache_path is None else open_cache(cache_path)
    rows = []
    try:
        for path in iter_files(roots):
            try:
                stat = path.stat()
            except OSError:
                continue
            if stat.st_size > max_bytes:
                continue
            text = read_text(path)
            if conn is None:
                tokens = estimate(text, model)
            else:
                tokens = cached_tokens(
                    conn,
                    path,
                    stat.st_size,
                    stat.st_mtime,
                    lambda body=text: estimate(body, model),
                )
            lines = text.count("\n")
            if text and not text.endswith("\n"):
                lines += 1
            rows.append({"path": str(path), "tokens": tokens, "lines": lines})
        if conn is not None:
            conn.commit()
    finally:
        if conn is not None:
            conn.close()
    return rows


def main(argv=None):
    args = parse_args(argv)
    cache = None if args.no_cache else args.cache
    rows = collect(args.root, args.model, cache, args.max_bytes)
    if args.top > 0:
        rows = sorted(rows, key=lambda row: row["tokens"], reverse=True)[: args.top]
    if args.as_json:
        print(format_json(rows, args.model))
        return 0
    if rows:
        print(format_table(rows))
    summary = summarize(rows, args.model)
    print(
        "\n%d files, %d tokens (%s)"
        % (summary["files"], summary["tokens"], summary["model"])
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())

"""Rendering and caching for token estimates."""

import json
import sqlite3

from .heuristics import DEFAULT_MODEL

CACHE_SCHEMA = """
CREATE TABLE IF NOT EXISTS estimates (
    path TEXT PRIMARY KEY,
    size INTEGER NOT NULL,
    mtime REAL NOT NULL,
    tokens INTEGER NOT NULL
)
"""


def open_cache(path):
    """Open (or create) the sqlite cache used between runs."""
    conn = sqlite3.connect(str(path))
    conn.execute(CACHE_SCHEMA)
    return conn


def cached_tokens(conn, path, size, mtime, compute):
    """Return tokens for `path`, recomputing only when size or mtime moved."""
    row = conn.execute(
        "SELECT size, mtime, tokens FROM estimates WHERE path = ?", (str(path),)
    ).fetchone()
    if row is not None and row[0] == size and row[1] == mtime:
        return row[2]
    tokens = compute()
    conn.execute(
        "INSERT OR REPLACE INTO estimates (path, size, mtime, tokens)"
        " VALUES (?, ?, ?, ?)",
        (str(path), size, mtime, tokens),
    )
    return tokens


def summarize(rows, model=DEFAULT_MODEL):
    """Fold per-file rows into a small summary dict."""
    total = sum(row["tokens"] for row in rows)
    largest = None
    if rows:
        largest = max(rows, key=lambda row: row["tokens"])["path"]
    return {
        "model": model,
        "files": len(rows),
        "tokens": total,
        "largest": largest,
    }


def format_table(rows, width=34):
    """Render rows as fixed-width columns, clipping long paths on the left."""
    lines = []
    for row in rows:
        path = row["path"]
        if len(path) > width:
            path = "..." + path[-(width - 3):]
        lines.append("%-*s %8d" % (width, path, row["tokens"]))
    return "\n".join(lines)


def format_json(rows, model=DEFAULT_MODEL):
    """Serialize rows plus their summary as indented JSON."""
    payload = {"model": model, "summary": summarize(rows, model), "files": rows}
    return json.dumps(payload, indent=2, sort_keys=True)

"""Minimal SQLite connectivity helper (no personal data stored)."""

from __future__ import annotations

import sqlite3
from pathlib import Path


def check_db_ready(db_path: str) -> tuple[bool, str]:
    """Verify SQLite database path is writable and responds to SELECT 1."""
    try:
        path = Path(db_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(path), timeout=2.0) as conn:
            conn.execute("CREATE TABLE IF NOT EXISTS _health (id INTEGER PRIMARY KEY)")
            row = conn.execute("SELECT 1").fetchone()
            if row and row[0] == 1:
                return True, "ok"
        return False, "unexpected query result"
    except sqlite3.Error as exc:
        return False, f"sqlite error: {exc}"

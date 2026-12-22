"""Copying the database safely, checking a copy, and keeping only the newest few."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from turnout.storage.database import SCHEMA_VERSION


def copy_database(source: sqlite3.Connection, destination: Path) -> None:
    """Copy with SQLite's backup API, which is safe while the file is in use."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    target = sqlite3.connect(str(destination))
    try:
        source.backup(target)
    finally:
        target.close()


def check_backup(path: Path) -> str | None:
    """Return None if the file is a sound Turnout database of this version, else a plain reason."""
    if not path.is_file():
        return "That file could not be found."
    try:
        conn = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
    except sqlite3.Error:
        return "That file could not be opened."
    try:
        if conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            return "That file is damaged."
        version = int(conn.execute("PRAGMA user_version").fetchone()[0])
        if version != SCHEMA_VERSION:
            return f"That file is from a different version of Turnout (version {version})."
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {"volunteer", "shift", "booking"} <= tables:
            return "That file is not a Turnout database."
    except sqlite3.Error:
        return "That file is not a Turnout database."
    finally:
        conn.close()
    return None


def list_backups(folder: Path) -> list[Path]:
    """Backup files, newest first (names carry the date)."""
    return sorted(folder.glob("turnout-*.db"), reverse=True) if folder.is_dir() else []


def prune(folder: Path, keep: int) -> None:
    """Delete all but the newest few backups."""
    for old in list_backups(folder)[keep:]:
        old.unlink(missing_ok=True)

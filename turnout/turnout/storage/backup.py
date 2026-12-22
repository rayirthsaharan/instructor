"""Copying the database safely, checking a copy, and keeping only the newest few."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from turnout.domain.constants import SAMPLE_ORG_NAME
from turnout.storage.database import MIGRATIONS, SCHEMA_FILE, SCHEMA_VERSION
from turnout.storage.private import private_file, private_folder


def copy_database(source: sqlite3.Connection, destination: Path) -> None:
    """Copy with SQLite's backup API, which is safe while the file is in use."""
    private_folder(destination.parent)
    target = sqlite3.connect(str(destination))
    try:
        source.backup(target)
    finally:
        target.close()
    private_file(destination)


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
        if version not in (SCHEMA_VERSION, *MIGRATIONS):
            return f"That file is from a different version of Turnout (version {version})."
        if _shape(conn) != _real_shape(version):
            return "That file is not a Turnout database, or its structure has been changed."
        if _is_sample(conn):
            return "That file holds the invented sample data. Restore a backup of your own data."
        if conn.execute("SELECT count(*) FROM account").fetchone()[0] == 0:
            return "That backup has no coordinator account, so no one could sign in to use it."
    except sqlite3.Error:
        return "That file is not a Turnout database."
    finally:
        conn.close()
    return None


def _shape(conn: sqlite3.Connection) -> set[tuple[str, str, str, str]]:
    """Every table, index, trigger and view: kind, name, table and normalized SQL."""
    rows = conn.execute(
        "SELECT type, name, tbl_name, sql FROM sqlite_master WHERE name NOT LIKE 'sqlite_%'"
    )
    return {(t, n, tbl, " ".join((sql or "").split())) for t, n, tbl, sql in rows}


def _is_sample(conn: sqlite3.Connection) -> bool:
    """True for a sample database: pinned to a sample day when built, or named like the sample organization."""
    settings = dict(conn.execute("SELECT key, value FROM settings").fetchall())
    return "sample_now" in settings or settings.get("org_name") == SAMPLE_ORG_NAME


def _real_shape(version: int = SCHEMA_VERSION) -> set[tuple[str, str, str, str]]:
    """What a correct Turnout database of a version looks like (a scratch copy of the schema).

    An older version lacks what later versions added, so a backup from before is still accepted.
    """
    scratch = sqlite3.connect(":memory:")
    try:
        scratch.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        if version == 1:
            scratch.execute("DROP TABLE sign_in_try")
        return _shape(scratch)
    finally:
        scratch.close()


def list_backups(folder: Path) -> list[Path]:
    """Backup files, newest first (names carry the date)."""
    return sorted(folder.glob("turnout-*.db"), reverse=True) if folder.is_dir() else []


def prune(folder: Path, keep: int) -> None:
    """Delete all but the newest few backups."""
    for old in list_backups(folder)[keep:]:
        old.unlink(missing_ok=True)

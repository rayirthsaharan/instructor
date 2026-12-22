"""Opening the SQLite file, creating or checking its schema, and running transactions.

The connection runs in autocommit mode so that transactions are only ever the explicit
ones opened here with BEGIN IMMEDIATE; nested use joins the outer transaction.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable, Iterable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

SCHEMA_VERSION = 2
# What to add to a file of an older version to make it current (each entry: version -> SQL).
MIGRATIONS = {
    1: """CREATE TABLE IF NOT EXISTS sign_in_try (
    key       TEXT PRIMARY KEY,
    wrong     INTEGER NOT NULL,
    locked_at REAL
);""",
}
SCHEMA_FILE = Path(__file__).with_name("schema.sql")
SqlValue = str | int | float | None


class RowLike(Protocol):
    """Anything that can be read by column name: a sqlite3.Row or a plain dict."""

    def __getitem__(self, key: str, /) -> Any:
        """Return the value of a column."""


class SchemaError(Exception):
    """The file is not a Turnout database, or was made by a newer version."""


class Database:
    """One open SQLite file. Close it when done: Windows will not let a file be replaced while open."""

    def __init__(self, path: Path | str, now: Callable[[], datetime]) -> None:
        """Open (and create if new) the database at path; `now` stamps the change log."""
        self.path = Path(path) if str(path) != ":memory:" else None
        self.now = now
        self.actor = "system"
        self._depth = 0
        self.conn = sqlite3.connect(str(path), isolation_level=None)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        """Create tables in a new file, or refuse a file of another version."""
        version = int(self.conn.execute("PRAGMA user_version").fetchone()[0])
        if version == SCHEMA_VERSION:
            return
        if version in MIGRATIONS:
            self.migrate()
            return
        has_tables = self.conn.execute("SELECT count(*) FROM sqlite_master").fetchone()[0]
        if version != 0 or has_tables:
            raise SchemaError(
                f"This file has database version {version}; Turnout needs {SCHEMA_VERSION}."
            )
        self.conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        self.conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")

    def migrate(self) -> None:
        """Bring a file of an older version up to date (additive changes only)."""
        version = int(self.conn.execute("PRAGMA user_version").fetchone()[0])
        while version in MIGRATIONS and version < SCHEMA_VERSION:
            self.conn.executescript(MIGRATIONS[version])
            version += 1
            self.conn.execute(f"PRAGMA user_version = {version}")

    @contextmanager
    def transaction(self) -> Iterator[None]:
        """Everything inside is saved together or not at all."""
        if self._depth == 0:
            self.conn.execute("BEGIN IMMEDIATE")
        self._depth += 1
        try:
            yield
        except BaseException:
            self._depth -= 1
            if self._depth == 0:
                self.conn.execute("ROLLBACK")
            raise
        else:
            self._depth -= 1
            if self._depth == 0:
                self.conn.execute("COMMIT")

    def rows(
        self, sql: str, params: Sequence[SqlValue] | dict[str, SqlValue] = ()
    ) -> list[sqlite3.Row]:
        """Run a SELECT and return all rows. Values are always bound, never pasted into the SQL."""
        return self.conn.execute(sql, params).fetchall()

    def row(
        self, sql: str, params: Sequence[SqlValue] | dict[str, SqlValue] = ()
    ) -> sqlite3.Row | None:
        """Run a SELECT and return the first row, or None."""
        row: sqlite3.Row | None = self.conn.execute(sql, params).fetchone()
        return row

    def run(self, sql: str, params: Sequence[SqlValue] | dict[str, SqlValue] = ()) -> int:
        """Run an INSERT, UPDATE or DELETE; returns the new row id for inserts."""
        cursor = self.conn.execute(sql, params)
        return int(cursor.lastrowid or 0)

    def many(self, sql: str, rows: Iterable[Sequence[SqlValue]]) -> None:
        """Run one statement for many rows."""
        self.conn.executemany(sql, rows)

    def close(self) -> None:
        """Close the file so it can be copied, replaced or deleted."""
        self.conn.close()

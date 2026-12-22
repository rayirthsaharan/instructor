"""The change log: one row for every write to people, shifts, bookings and hours."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime

from turnout.storage.codec import dt_from, dt_text
from turnout.storage.database import Database


@dataclass(frozen=True)
class ChangeEntry:
    """One logged change."""

    at: datetime
    actor: str
    record: str
    record_id: int
    summary: str


class ChangeLog:
    """Adds and reads change-log rows. Rows are never edited or removed (a trigger enforces it)."""

    def __init__(self, db: Database) -> None:
        """Use the given database."""
        self.db = db
        self.muted = False

    @contextmanager
    def quiet(self) -> Iterator[None]:
        """Skip logging while the sample data is built (it has no real history to record)."""
        self.muted = True
        try:
            yield
        finally:
            self.muted = False

    def add(
        self,
        record: str,
        record_id: int,
        summary: str,
        before: dict[str, object] | None = None,
        after: dict[str, object] | None = None,
    ) -> None:
        """Record who changed what, and the values before and after."""
        if self.muted:
            return
        self.db.run(
            "INSERT INTO change_log(at, actor, record, record_id, summary, before, after)"
            " VALUES (?, ?, ?, ?, ?, ?, ?)",
            (
                dt_text(self.db.now()),
                self.db.actor,
                record,
                record_id,
                summary,
                json.dumps(before, default=str) if before else "",
                json.dumps(after, default=str) if after else "",
            ),
        )

    def for_record(self, record: str, record_id: int, limit: int = 50) -> list[ChangeEntry]:
        """Newest-first history of one record."""
        rows = self.db.rows(
            "SELECT at, actor, record, record_id, summary FROM change_log"
            " WHERE record = ? AND record_id = ? ORDER BY id DESC LIMIT ?",
            (record, record_id, limit),
        )
        return [self._entry(r) for r in rows]

    def count(self) -> int:
        """Total rows, used by tests."""
        return int(self.db.rows("SELECT count(*) AS n FROM change_log")[0]["n"])

    @staticmethod
    def _entry(r: sqlite3.Row) -> ChangeEntry:
        """Build an entry from a row."""
        at = dt_from(r["at"])
        assert at is not None
        return ChangeEntry(at, r["actor"], r["record"], r["record_id"], r["summary"])

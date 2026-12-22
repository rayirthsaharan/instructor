"""Reading the facts reports are built from, and saving named reports."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Sequence
from datetime import date

from turnout.domain.models import BookingStatus
from turnout.domain.report_math import Fact, PlaceFact
from turnout.storage.codec import day_from, day_text
from turnout.storage.database import Database, SqlValue

_DONE = (BookingStatus.ATTENDED.value, BookingStatus.NO_SHOW.value, BookingStatus.EXCUSED.value)


class ReportRepo:
    """Closed-shift facts and saved report settings."""

    def __init__(self, db: Database) -> None:
        """Use the given database."""
        self.db = db

    def _program_filter(self, program_ids: Sequence[int]) -> tuple[str, list[SqlValue]]:
        """SQL piece and values limiting to some programs (empty means all)."""
        if not program_ids:
            return "", []
        marks = ",".join("?" for _ in program_ids)
        return f" AND s.program_id IN ({marks})", list(program_ids)

    def facts(self, start: date, end: date, program_ids: Sequence[int] = ()) -> list[Fact]:
        """One fact per booking on a closed shift whose day is in [start, end]."""
        skills: dict[int, list[str]] = defaultdict(list)
        for r in self.db.rows(
            "SELECT vs.volunteer_id, k.name FROM volunteer_skill vs JOIN skill k ON k.id = vs.skill_id"
            " ORDER BY k.name"
        ):
            skills[r[0]].append(r[1])
        extra, values = self._program_filter(program_ids)
        rows = self.db.rows(
            "SELECT b.volunteer_id, v.name AS vname, v.birth_date, s.program_id, p.name AS pname,"
            " s.id AS sid, substr(s.starts_at, 1, 10) AS day, b.status, COALESCE(b.minutes, 0) AS minutes"
            " FROM booking b JOIN volunteer v ON v.id = b.volunteer_id"
            " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
            " JOIN program p ON p.id = s.program_id"
            " WHERE s.status = 'closed' AND substr(s.starts_at, 1, 10) BETWEEN ? AND ?"
            f" AND b.status IN (?, ?, ?){extra}",  # noqa: S608
            (day_text(start), day_text(end), *_DONE, *values),
        )
        return [
            Fact(
                r["volunteer_id"],
                r["vname"],
                day_from(r["birth_date"]),
                tuple(skills.get(r["volunteer_id"], [])),
                r["program_id"],
                r["pname"],
                r["sid"],
                day_from(r["day"]),
                BookingStatus(r["status"]),
                r["minutes"],
            )
            for r in rows
        ]

    def places(self, start: date, end: date, program_ids: Sequence[int] = ()) -> list[PlaceFact]:
        """Places needed and taken for each closed shift in the range."""
        extra, values = self._program_filter(program_ids)
        taken = {
            r[0]: r[1]
            for r in self.db.rows(
                "SELECT r.shift_id, count(*) FROM booking b JOIN shift_role r ON r.id = b.role_id"
                " WHERE b.status IN (?, ?, ?) GROUP BY r.shift_id",
                _DONE,
            )
        }
        rows = self.db.rows(
            "SELECT s.id AS sid, s.program_id, p.name AS pname, substr(s.starts_at, 1, 10) AS day,"
            " SUM(r.needed) AS needed FROM shift s JOIN program p ON p.id = s.program_id"
            " JOIN shift_role r ON r.shift_id = s.id"
            " WHERE s.status = 'closed' AND substr(s.starts_at, 1, 10) BETWEEN ? AND ?"
            f"{extra} GROUP BY s.id",  # noqa: S608
            (day_text(start), day_text(end), *values),
        )
        return [
            PlaceFact(
                r["program_id"],
                r["pname"],
                r["sid"],
                day_from(r["day"]),
                r["needed"],
                min(taken.get(r["sid"], 0), r["needed"]),
            )
            for r in rows
        ]

    # ----- saved reports
    def saved(self) -> list[tuple[int, str, str]]:
        """Saved reports as (id, name, settings JSON), by name."""
        rows = self.db.rows(
            "SELECT id, name, settings FROM saved_report ORDER BY name COLLATE NOCASE"
        )
        return [(r["id"], r["name"], r["settings"]) for r in rows]

    def save(self, name: str, settings_json: str) -> int:
        """Add or replace a saved report of this name."""
        with self.db.transaction():
            self.db.run(
                "INSERT INTO saved_report(name, settings) VALUES (?, ?)"
                " ON CONFLICT(name) DO UPDATE SET settings = excluded.settings",
                (name, settings_json),
            )
            row = self.db.rows("SELECT id FROM saved_report WHERE name = ?", (name,))[0]
        return int(row["id"])

    def delete(self, report_id: int) -> None:
        """Remove a saved report."""
        self.db.run("DELETE FROM saved_report WHERE id = ?", (report_id,))

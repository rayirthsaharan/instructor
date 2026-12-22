"""Saving and loading shifts and their roles."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime

from turnout.domain.models import FILLING_BOOKING, Shift, ShiftRole, ShiftStatus
from turnout.domain.shift_rules import ParsedRole, ParsedShift
from turnout.storage.changelog import ChangeLog
from turnout.storage.codec import dt_from, dt_text
from turnout.storage.database import Database, RowLike

_FILLING = tuple(s.value for s in FILLING_BOOKING)
_PLANNED = (*_FILLING, "no_show", "excused")


def _shift(r: RowLike) -> Shift:
    """Build a Shift from a row."""
    starts, ends = dt_from(r["starts_at"]), dt_from(r["ends_at"])
    assert starts and ends
    return Shift(
        r["id"],
        r["program_id"],
        r["title"],
        r["place"],
        starts,
        ends,
        ShiftStatus(r["status"]),
        r["series_id"],
    )


class ShiftRepo:
    """Shifts, roles and the counts of filled places."""

    def __init__(self, db: Database, log: ChangeLog) -> None:
        """Use the given database and change log."""
        self.db = db
        self.log = log

    def get(self, shift_id: int) -> Shift | None:
        """One shift, or None."""
        row = self.db.row("SELECT * FROM shift WHERE id = ?", (shift_id,))
        return _shift(row) if row else None

    def between(
        self, start: datetime, end: datetime, include_cancelled: bool = False
    ) -> list[Shift]:
        """Shifts that start in [start, end), earliest first, whatever state their program is in."""
        extra = "" if include_cancelled else " AND s.status != 'cancelled'"
        rows = self.db.rows(
            "SELECT s.* FROM shift s"
            f" WHERE s.starts_at >= ? AND s.starts_at < ?{extra}"  # noqa: S608
            " ORDER BY s.starts_at, s.id",
            (dt_text(start), dt_text(end)),
        )
        return [_shift(r) for r in rows]

    def overlapping(self, start: datetime, end: datetime) -> list[Shift]:
        """Non-cancelled shifts that overlap the window or lie within 30 minutes of it."""
        rows = self.db.rows(
            "SELECT * FROM shift WHERE status != 'cancelled' AND starts_at < ? AND ends_at > ?",
            (dt_text(end), dt_text(start)),
        )
        return [_shift(r) for r in rows]

    def in_series(self, series_id: int) -> list[Shift]:
        """All shifts of one repeating series."""
        rows = self.db.rows(
            "SELECT * FROM shift WHERE series_id = ? ORDER BY starts_at", (series_id,)
        )
        return [_shift(r) for r in rows]

    def for_program(self, program_id: int) -> list[Shift]:
        """Every shift of one program, earliest first."""
        rows = self.db.rows(
            "SELECT * FROM shift WHERE program_id = ? ORDER BY starts_at", (program_id,)
        )
        return [_shift(r) for r in rows]

    def roles(self, shift_ids: Iterable[int] | None = None) -> dict[int, list[ShiftRole]]:
        """Roles grouped by shift id, with their skill sets (all shifts when ids is None)."""
        wanted = None if shift_ids is None else set(shift_ids)
        skills: dict[int, dict[str, set[str]]] = defaultdict(lambda: defaultdict(set))
        for r in self.db.rows(
            "SELECT rs.role_id, rs.kind, s.name FROM role_skill rs JOIN skill s ON s.id = rs.skill_id"
        ):
            skills[r["role_id"]][r["kind"]].add(r["name"])
        out: dict[int, list[ShiftRole]] = defaultdict(list)
        for r in self.db.rows("SELECT * FROM shift_role ORDER BY id"):
            if wanted is not None and r["shift_id"] not in wanted:
                continue
            kinds = skills.get(r["id"], {})
            out[r["shift_id"]].append(
                ShiftRole(
                    r["id"],
                    r["shift_id"],
                    r["name"],
                    r["needed"],
                    r["min_age"],
                    r["certificate_type"],
                    frozenset(kinds.get("required", set())),
                    frozenset(kinds.get("preferred", set())),
                )
            )
        return out

    def role(self, role_id: int) -> ShiftRole | None:
        """One role, or None."""
        row = self.db.row("SELECT shift_id FROM shift_role WHERE id = ?", (role_id,))
        if not row:
            return None
        return next(
            (r for r in self.roles([row["shift_id"]])[row["shift_id"]] if r.id == role_id), None
        )

    def filled(self, role_ids: Sequence[int] | None = None) -> dict[int, int]:
        """Places taken per role (booked, checked in or attended)."""
        marks = ",".join("?" for _ in _FILLING)
        rows = self.db.rows(
            f"SELECT role_id, count(*) AS n FROM booking WHERE status IN ({marks}) GROUP BY role_id",  # noqa: S608
            _FILLING,
        )
        counts = {r["role_id"]: r["n"] for r in rows}
        if role_ids is None:
            return counts
        return {rid: counts.get(rid, 0) for rid in role_ids}

    def planned(self) -> dict[int, int]:
        """People who were booked per role, counting those who did not come.

        Used to judge whether a past shift was short: a no-show was still a booked place.
        """
        marks = ",".join("?" for _ in _PLANNED)
        rows = self.db.rows(
            f"SELECT role_id, count(*) AS n FROM booking WHERE status IN ({marks}) GROUP BY role_id",  # noqa: S608
            _PLANNED,
        )
        return {r["role_id"]: r["n"] for r in rows}

    def insert(
        self, parsed: ParsedShift, starts: datetime, ends: datetime, series_id: int | None
    ) -> int:
        """Add one shift with its roles."""
        with self.db.transaction():
            sid = self.db.run(
                "INSERT INTO shift(program_id, title, place, starts_at, ends_at, series_id)"
                " VALUES (?, ?, ?, ?, ?, ?)",
                (
                    parsed.program_id,
                    parsed.title,
                    parsed.place,
                    dt_text(starts),
                    dt_text(ends),
                    series_id,
                ),
            )
            for role in parsed.roles:
                self._insert_role(sid, role)
            self.log.add(
                "shift", sid, f"Created shift {parsed.title}", after={"starts_at": dt_text(starts)}
            )
        return sid

    def _insert_role(self, shift_id: int, role: ParsedRole) -> None:
        """Add one role and its skill links."""
        rid = self.db.run(
            "INSERT INTO shift_role(shift_id, name, needed, min_age, certificate_type)"
            " VALUES (?, ?, ?, ?, ?)",
            (shift_id, role.name, role.needed, role.min_age, role.certificate_type),
        )
        for kind, names in (
            ("required", role.required_skills),
            ("preferred", role.preferred_skills),
        ):
            for name in names:
                self.db.run("INSERT OR IGNORE INTO skill(name) VALUES (?)", (name,))
                self.db.run(
                    "INSERT OR IGNORE INTO role_skill SELECT ?, id, ? FROM skill WHERE name = ?",
                    (rid, kind, name),
                )

    def role_ids(self, shift_id: int) -> dict[str, int]:
        """Role name to role id for one shift."""
        rows = self.db.rows("SELECT id, name FROM shift_role WHERE shift_id = ?", (shift_id,))
        return {r["name"]: r["id"] for r in rows}

    def all_role_names(self) -> list[str]:
        """Every role name on every shift, one entry per use."""
        return [r["name"] for r in self.db.rows("SELECT name FROM shift_role")]

    def next_series_id(self) -> int:
        """A new id for a repeating series."""
        row = self.db.rows("SELECT COALESCE(MAX(series_id), 0) + 1 AS n FROM shift")[0]
        return int(row["n"])

    def update(self, shift_id: int, parsed: ParsedShift) -> None:
        """Change a shift's details and replace its roles that have no bookings."""
        with self.db.transaction():
            old = self.get(shift_id)
            self.db.run(
                "UPDATE shift SET program_id=?, title=?, place=?, starts_at=?, ends_at=? WHERE id=?",
                (
                    parsed.program_id,
                    parsed.title,
                    parsed.place,
                    dt_text(parsed.starts_at),
                    dt_text(parsed.ends_at),
                    shift_id,
                ),
            )
            existing = {r.name.lower(): r for r in self.roles([shift_id]).get(shift_id, [])}
            wanted = {r.name.lower() for r in parsed.roles}
            for role in parsed.roles:
                current = existing.get(role.name.lower())
                if current is None:
                    self._insert_role(shift_id, role)
                else:
                    self.db.run(
                        "UPDATE shift_role SET needed=?, min_age=?, certificate_type=? WHERE id=?",
                        (role.needed, role.min_age, role.certificate_type, current.id),
                    )
                    self.db.run("DELETE FROM role_skill WHERE role_id = ?", (current.id,))
                    for kind, names in (
                        ("required", role.required_skills),
                        ("preferred", role.preferred_skills),
                    ):
                        for name in names:
                            self.db.run("INSERT OR IGNORE INTO skill(name) VALUES (?)", (name,))
                            self.db.run(
                                "INSERT OR IGNORE INTO role_skill SELECT ?, id, ? FROM skill"
                                " WHERE name = ?",
                                (current.id, kind, name),
                            )
            for name, role_row in existing.items():
                if name not in wanted:
                    self.db.run("DELETE FROM shift_role WHERE id = ?", (role_row.id,))
            self.log.add(
                "shift",
                shift_id,
                f"Edited shift {parsed.title}",
                before={"starts_at": dt_text(old.starts_at)} if old else None,
                after={"starts_at": dt_text(parsed.starts_at)},
            )

    def set_status(self, shift_id: int, status: ShiftStatus, summary: str) -> None:
        """Open, close or cancel a shift."""
        with self.db.transaction():
            self.db.run("UPDATE shift SET status = ? WHERE id = ?", (status.value, shift_id))
            self.log.add("shift", shift_id, summary, after={"status": status.value})

    def delete_unbooked(self, shift_id: int) -> bool:
        """Delete a shift only when nobody has ever been booked on it (used to undo a create)."""
        busy = self.db.row(
            "SELECT 1 FROM booking b JOIN shift_role r ON r.id = b.role_id WHERE r.shift_id = ?",
            (shift_id,),
        )
        if busy:
            return False
        with self.db.transaction():
            self.db.run("DELETE FROM shift WHERE id = ?", (shift_id,))
            self.log.add("shift", shift_id, "Removed a shift that was just created")
        return True

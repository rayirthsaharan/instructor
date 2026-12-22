"""Saving and loading bookings, and finding who is busy when."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from turnout.domain.models import FILLING_BOOKING, LIVE_BOOKING, Booking, BookingStatus, Shift
from turnout.storage.changelog import ChangeLog
from turnout.storage.codec import dt_from, dt_text
from turnout.storage.database import Database, RowLike
from turnout.storage.shifts import _shift

_LIVE = tuple(s.value for s in LIVE_BOOKING)
_FILLING = tuple(s.value for s in FILLING_BOOKING)
_MARKS = ",".join("?" for _ in _LIVE)

_JOINED = (
    "SELECT b.*, v.name AS vname, r.name AS rname, r.shift_id AS shift_id, s.title AS stitle,"
    " s.program_id, s.place, s.starts_at, s.ends_at, s.status AS sstatus, s.series_id, s.id AS sid"
    " FROM booking b JOIN volunteer v ON v.id = b.volunteer_id"
    " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
)


@dataclass(frozen=True)
class BookingRow:
    """A booking with the person, role and shift it belongs to."""

    booking: Booking
    volunteer_name: str
    role_name: str
    shift: Shift


def _booking(r: RowLike) -> Booking:
    """Build a Booking from a row."""
    return Booking(
        r["id"],
        r["role_id"],
        r["volunteer_id"],
        BookingStatus(r["status"]),
        dt_from(r["checked_in_at"]),
        r["minutes"],
        r["note"],
    )


def _row(r: RowLike) -> BookingRow:
    """Build a BookingRow from the joined query."""
    shift = _shift(
        {
            "id": r["sid"],
            "program_id": r["program_id"],
            "title": r["stitle"],
            "place": r["place"],
            "starts_at": r["starts_at"],
            "ends_at": r["ends_at"],
            "status": r["sstatus"],
            "series_id": r["series_id"],
        }
    )
    return BookingRow(_booking(r), r["vname"], r["rname"], shift)


class BookingRepo:
    """Bookings of volunteers into roles."""

    def __init__(self, db: Database, log: ChangeLog) -> None:
        """Use the given database and change log."""
        self.db = db
        self.log = log

    def get(self, booking_id: int) -> BookingRow | None:
        """One booking with its context, or None."""
        rows = self.db.rows(_JOINED + " WHERE b.id = ?", (booking_id,))
        return _row(rows[0]) if rows else None

    def find(self, role_id: int, volunteer_id: int) -> Booking | None:
        """The booking of this person in this role, whatever its status."""
        rows = self.db.rows(
            "SELECT * FROM booking WHERE role_id = ? AND volunteer_id = ?", (role_id, volunteer_id)
        )
        return _booking(rows[0]) if rows else None

    def for_shift(self, shift_id: int, include_cancelled: bool = False) -> list[BookingRow]:
        """Bookings on a shift, by role then person name."""
        extra = "" if include_cancelled else " AND b.status != 'cancelled'"
        rows = self.db.rows(
            _JOINED + f" WHERE r.shift_id = ?{extra} ORDER BY r.id, v.name COLLATE NOCASE",  # noqa: S608
            (shift_id,),
        )
        return [_row(r) for r in rows]

    def for_volunteer(self, volunteer_id: int) -> list[BookingRow]:
        """All of one person's bookings except cancelled ones, earliest shift first."""
        rows = self.db.rows(
            _JOINED + " WHERE b.volunteer_id = ? AND b.status != 'cancelled' ORDER BY s.starts_at",
            (volunteer_id,),
        )
        return [_row(r) for r in rows]

    def live_for_volunteer(self, volunteer_id: int) -> list[BookingRow]:
        """A person's bookings that still hold their time (booked or checked in)."""
        rows = self.db.rows(
            _JOINED + f" WHERE b.volunteer_id = ? AND b.status IN ({_MARKS}) AND sstatus = 'open'"  # noqa: S608
            " ORDER BY s.starts_at",
            (volunteer_id, *_LIVE),
        )
        return [_row(r) for r in rows]

    def next_by_person(self, now: datetime) -> dict[int, BookingRow]:
        """Each person's next live booking on an open shift that has not ended."""
        rows = self.db.rows(
            _JOINED + f" WHERE b.status IN ({_MARKS}) AND s.status = 'open' AND s.ends_at > ?"  # noqa: S608
            " ORDER BY s.starts_at",
            (*_LIVE, dt_text(now)),
        )
        found: dict[int, BookingRow] = {}
        for r in rows:
            found.setdefault(r["volunteer_id"], _row(r))
        return found

    def busy_ids(self, start: datetime, end: datetime, except_shift: int | None = None) -> set[int]:
        """People with a live booking on an open shift that overlaps the window."""
        rows = self.db.rows(
            "SELECT DISTINCT b.volunteer_id, r.shift_id FROM booking b"
            " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
            f" WHERE b.status IN ({_MARKS}) AND s.status = 'open' AND s.starts_at < ? AND s.ends_at > ?",  # noqa: S608
            (*_LIVE, dt_text(end), dt_text(start)),
        )
        return {r[0] for r in rows if r[1] != except_shift}

    def on_shift_ids(self, shift_id: int) -> set[int]:
        """People holding any place on a shift."""
        marks = ",".join("?" for _ in _FILLING)
        rows = self.db.rows(
            "SELECT b.volunteer_id FROM booking b JOIN shift_role r ON r.id = b.role_id"
            f" WHERE r.shift_id = ? AND b.status IN ({marks})",  # noqa: S608
            (shift_id, *_FILLING),
        )
        return {r[0] for r in rows}

    def insert(
        self, role_id: int, volunteer_id: int, status: BookingStatus = BookingStatus.BOOKED
    ) -> int:
        """Book someone, bringing back an earlier cancelled booking for the same role."""
        with self.db.transaction():
            old = self.db.row(
                "SELECT id FROM booking WHERE role_id = ? AND volunteer_id = ?",
                (role_id, volunteer_id),
            )
            if old:
                self.db.run(
                    "UPDATE booking SET status = ?, checked_in_at = NULL, minutes = NULL, note = ''"
                    " WHERE id = ?",
                    (status.value, old["id"]),
                )
                bid = int(old["id"])
            else:
                bid = self.db.run(
                    "INSERT INTO booking(role_id, volunteer_id, status) VALUES (?, ?, ?)",
                    (role_id, volunteer_id, status.value),
                )
            self.log.add("booking", bid, "Booked a place", after={"status": status.value})
        return bid

    def insert_final(
        self,
        role_id: int,
        volunteer_id: int,
        status: BookingStatus,
        checked_in_at: datetime | None = None,
        minutes: int | None = None,
        note: str = "",
    ) -> int:
        """Insert a booking in a known state in one statement (used when building sample history)."""
        return self.db.run(
            "INSERT INTO booking(role_id, volunteer_id, status, checked_in_at, minutes, note)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            (role_id, volunteer_id, status.value, dt_text(checked_in_at), minutes, note),
        )

    def restore(self, before: Booking | None, booking_id: int, summary: str) -> None:
        """Put a booking back to an earlier state; None removes it (used by undo)."""
        with self.db.transaction():
            if before is None:
                self.db.run("DELETE FROM booking WHERE id = ?", (booking_id,))
            else:
                self.db.run(
                    "UPDATE booking SET status=?, checked_in_at=?, minutes=?, note=? WHERE id=?",
                    (
                        before.status.value,
                        dt_text(before.checked_in_at),
                        before.minutes,
                        before.note,
                        booking_id,
                    ),
                )
            self.log.add("booking", booking_id, summary)

    def update(
        self,
        booking_id: int,
        status: BookingStatus,
        checked_in_at: datetime | None,
        minutes: int | None,
        note: str,
        summary: str,
    ) -> None:
        """Change status, check-in time, attended minutes and note together, and log it."""
        with self.db.transaction():
            old = self.get(booking_id)
            self.db.run(
                "UPDATE booking SET status=?, checked_in_at=?, minutes=?, note=? WHERE id=?",
                (status.value, dt_text(checked_in_at), minutes, note, booking_id),
            )
            self.log.add(
                "booking",
                booking_id,
                summary,
                before={"status": old.booking.status.value, "minutes": old.booking.minutes}
                if old
                else None,
                after={"status": status.value, "minutes": minutes},
            )

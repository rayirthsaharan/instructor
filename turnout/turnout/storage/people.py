"""Saving and loading volunteers with their skills, certificates, availability and interests."""

from __future__ import annotations

import sqlite3
from collections import defaultdict
from datetime import date, datetime

from turnout.domain.models import (
    ApplicantStage,
    ApplicantStep,
    Availability,
    BookingStatus,
    Certificate,
    Volunteer,
    VolunteerStats,
    VolunteerStatus,
)
from turnout.domain.validation import ParsedVolunteer
from turnout.storage.changelog import ChangeLog
from turnout.storage.codec import (
    day_from,
    day_text,
    dt_from,
    dt_text,
    time_from,
    time_text,
)
from turnout.storage.database import Database


class PeopleRepo:
    """Everything about volunteers in the database."""

    def __init__(self, db: Database, log: ChangeLog) -> None:
        """Use the given database and change log."""
        self.db = db
        self.log = log

    # ----- reading
    def all(self) -> list[Volunteer]:
        """Every volunteer with every list attached, in name order. Six queries, not hundreds."""
        return self._build(self.db.rows("SELECT * FROM volunteer ORDER BY name COLLATE NOCASE, id"))

    def get(self, volunteer_id: int) -> Volunteer | None:
        """One volunteer, or None."""
        rows = self.db.rows("SELECT * FROM volunteer WHERE id = ?", (volunteer_id,))
        built = self._build(rows)
        return built[0] if built else None

    def _build(self, rows: list[sqlite3.Row]) -> list[Volunteer]:
        """Attach skills, interests, certificates, windows and steps to volunteer rows."""
        if not rows:
            return []
        skills = self._pairs(
            "SELECT vs.volunteer_id, s.name FROM volunteer_skill vs JOIN skill s ON s.id = vs.skill_id"
        )
        interests = self._pairs(
            "SELECT vi.volunteer_id, c.name FROM volunteer_interest vi JOIN cause c ON c.id = vi.cause_id"
        )
        steps = self._pairs("SELECT volunteer_id, step FROM applicant_step")
        certs: dict[int, list[Certificate]] = defaultdict(list)
        for r in self.db.rows(
            "SELECT volunteer_id, type, issued_on, expires_on FROM certificate ORDER BY expires_on"
        ):
            certs[r["volunteer_id"]].append(
                Certificate(r["type"], day_from(r["issued_on"]), day_from(r["expires_on"]))
            )
        windows: dict[int, list[Availability]] = defaultdict(list)
        for r in self.db.rows(
            'SELECT volunteer_id, weekday, start, "end" FROM availability ORDER BY weekday, start'
        ):
            windows[r["volunteer_id"]].append(
                Availability(r["weekday"], time_from(r["start"]), time_from(r["end"]))
            )
        out = []
        for r in rows:
            vid = r["id"]
            out.append(
                Volunteer(
                    id=vid,
                    name=r["name"],
                    email=r["email"] or "",
                    phone=r["phone"],
                    birth_date=day_from(r["birth_date"]),
                    area=r["area"],
                    emergency_name=r["emergency_name"],
                    emergency_phone=r["emergency_phone"],
                    status=VolunteerStatus(r["status"]),
                    stage=ApplicantStage(r["stage"]) if r["stage"] else None,
                    archived_at=dt_from(r["archived_at"]),
                    goal_hours=r["goal_hours"],
                    created_on=day_from(r["created_on"]),
                    skills=frozenset(skills[vid]),
                    interests=frozenset(interests[vid]),
                    certificates=tuple(certs[vid]),
                    availability=tuple(windows[vid]),
                    steps_done=frozenset(ApplicantStep(s) for s in steps[vid]),
                )
            )
        return out

    def _pairs(self, sql: str) -> dict[int, list[str]]:
        """Group a two-column query by its first column."""
        grouped: dict[int, list[str]] = defaultdict(list)
        for r in self.db.rows(sql):
            grouped[r[0]].append(r[1])
        return grouped

    def emails(self) -> dict[str, tuple[int, str]]:
        """Lowercase email to (id, name), for the 'already used' check."""
        return {
            r["email"].lower(): (r["id"], r["name"])
            for r in self.db.rows("SELECT id, name, email FROM volunteer WHERE email IS NOT NULL")
        }

    def stats(self) -> dict[int, VolunteerStats]:
        """Attended and missed counts, minutes and service days for everyone, in one pass."""
        found: dict[int, list[tuple[str, date, int]]] = defaultdict(list)
        for r in self.db.rows(
            "SELECT b.volunteer_id AS vid, b.status AS status, substr(s.starts_at, 1, 10) AS day,"
            " COALESCE(b.minutes, 0) AS minutes FROM booking b"
            " JOIN shift_role r ON r.id = b.role_id JOIN shift s ON s.id = r.shift_id"
            " WHERE b.status IN (?, ?)",
            (BookingStatus.ATTENDED.value, BookingStatus.NO_SHOW.value),
        ):
            found[r["vid"]].append((r["status"], day_from(r["day"]), r["minutes"]))
        out: dict[int, VolunteerStats] = {}
        for vid, items in found.items():
            days = tuple(sorted(d for st, d, _ in items if st == BookingStatus.ATTENDED.value))
            out[vid] = VolunteerStats(
                attended=len(days),
                no_shows=sum(1 for st, _, _ in items if st == BookingStatus.NO_SHOW.value),
                last_served=days[-1] if days else None,
                attended_dates=days,
                minutes=sum(m for st, _, m in items if st == BookingStatus.ATTENDED.value),
            )
        return out

    def pin_hash(self, volunteer_id: int) -> str | None:
        """Stored PIN hash, or None when no PIN is set."""
        row = self.db.row("SELECT pin_hash FROM volunteer WHERE id = ?", (volunteer_id,))
        return row["pin_hash"] if row else None

    def has_bookings(self, volunteer_id: int) -> bool:
        """True when the person has any booking at all (so they must never be deleted)."""
        return (
            self.db.row("SELECT 1 FROM booking WHERE volunteer_id = ?", (volunteer_id,)) is not None
        )

    # ----- writing
    def insert(
        self,
        parsed: ParsedVolunteer,
        status: VolunteerStatus,
        stage: ApplicantStage | None,
        created_on: date,
    ) -> int:
        """Add a volunteer with all lists. Returns the new id."""
        with self.db.transaction():
            vid = self.db.run(
                "INSERT INTO volunteer(name, email, phone, birth_date, area, emergency_name,"
                " emergency_phone, status, stage, goal_hours, created_on)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    parsed.name,
                    parsed.email or None,
                    parsed.phone,
                    day_text(parsed.birth_date),
                    parsed.area,
                    parsed.emergency_name,
                    parsed.emergency_phone,
                    status.value,
                    stage.value if stage else None,
                    parsed.goal_hours,
                    day_text(created_on),
                ),
            )
            self._write_lists(vid, parsed)
            self.log.add("volunteer", vid, f"Added {parsed.name}", after={"name": parsed.name})
        return vid

    def update(self, volunteer_id: int, parsed: ParsedVolunteer) -> None:
        """Replace a volunteer's fields and lists."""
        with self.db.transaction():
            before = self.get(volunteer_id)
            self.db.run(
                "UPDATE volunteer SET name=?, email=?, phone=?, birth_date=?, area=?,"
                " emergency_name=?, emergency_phone=?, goal_hours=? WHERE id=?",
                (
                    parsed.name,
                    parsed.email or None,
                    parsed.phone,
                    day_text(parsed.birth_date),
                    parsed.area,
                    parsed.emergency_name,
                    parsed.emergency_phone,
                    parsed.goal_hours,
                    volunteer_id,
                ),
            )
            for table in ("volunteer_skill", "volunteer_interest", "certificate", "availability"):
                self.db.run(f"DELETE FROM {table} WHERE volunteer_id = ?", (volunteer_id,))  # noqa: S608
            self._write_lists(volunteer_id, parsed)
            changed = _changed_fields(before, parsed)
            self.log.add(
                "volunteer",
                volunteer_id,
                "Edited " + (", ".join(changed) if changed else "details"),
                before={"name": before.name} if before else None,
                after={"name": parsed.name},
            )

    def _write_lists(self, vid: int, parsed: ParsedVolunteer) -> None:
        """Write skills, interests, certificates and availability for one person."""
        for skill in parsed.skills:
            self.db.run("INSERT OR IGNORE INTO skill(name) VALUES (?)", (skill,))
            self.db.run(
                "INSERT INTO volunteer_skill SELECT ?, id FROM skill WHERE name = ?", (vid, skill)
            )
        for cause in parsed.interests:
            self.db.run("INSERT OR IGNORE INTO cause(name) VALUES (?)", (cause,))
            self.db.run(
                "INSERT INTO volunteer_interest SELECT ?, id FROM cause WHERE name = ?",
                (vid, cause),
            )
        self.db.many(
            "INSERT INTO certificate(volunteer_id, type, issued_on, expires_on) VALUES (?, ?, ?, ?)",
            [
                (vid, c.type, day_text(c.issued_on), day_text(c.expires_on))
                for c in parsed.certificates
            ],
        )
        self.db.many(
            'INSERT INTO availability(volunteer_id, weekday, start, "end") VALUES (?, ?, ?, ?)',
            [(vid, a.weekday, time_text(a.start), time_text(a.end)) for a in parsed.availability],
        )

    def set_status(
        self,
        volunteer_id: int,
        status: VolunteerStatus,
        stage: ApplicantStage | None,
        archived_at: datetime | None,
        summary: str,
    ) -> None:
        """Change status, stage and archive time together, and log it."""
        with self.db.transaction():
            old = self.db.row(
                "SELECT status, stage, archived_at FROM volunteer WHERE id = ?", (volunteer_id,)
            )
            self.db.run(
                "UPDATE volunteer SET status = ?, stage = ?, archived_at = ? WHERE id = ?",
                (status.value, stage.value if stage else None, dt_text(archived_at), volunteer_id),
            )
            self.log.add(
                "volunteer",
                volunteer_id,
                summary,
                before={"status": old["status"], "stage": old["stage"]} if old else None,
                after={"status": status.value, "stage": stage.value if stage else None},
            )

    def set_pin_hash(self, volunteer_id: int, pin_hash: str) -> None:
        """Store a PIN hash (the PIN itself is never stored)."""
        self.db.run("UPDATE volunteer SET pin_hash = ? WHERE id = ?", (pin_hash, volunteer_id))

    def set_goal(self, volunteer_id: int, hours: float | None) -> None:
        """Set or clear the person's hours goal."""
        self.db.run("UPDATE volunteer SET goal_hours = ? WHERE id = ?", (hours, volunteer_id))

    def complete_step(self, volunteer_id: int, step: ApplicantStep, done_on: date) -> None:
        """Record an applicant step as done (once)."""
        with self.db.transaction():
            self.db.run(
                "INSERT OR IGNORE INTO applicant_step VALUES (?, ?, ?)",
                (volunteer_id, step.value, day_text(done_on)),
            )
            self.log.add("volunteer", volunteer_id, f"Completed step: {step.value}")

    def clear_step(self, volunteer_id: int, step: ApplicantStep) -> None:
        """Take a step back (used by undo)."""
        self.db.run(
            "DELETE FROM applicant_step WHERE volunteer_id = ? AND step = ?",
            (volunteer_id, step.value),
        )

    def delete_new(self, volunteer_id: int) -> bool:
        """Delete a person who has no bookings (used to undo an add or an import)."""
        if self.has_bookings(volunteer_id):
            return False
        with self.db.transaction():
            self.db.run("DELETE FROM volunteer WHERE id = ?", (volunteer_id,))
            self.log.add("volunteer", volunteer_id, "Removed a record that was just added")
        return True

    def vocabulary(self) -> tuple[list[str], list[str], list[str]]:
        """Skill names, certificate types and cause names that exist."""
        skills = [r[0] for r in self.db.rows("SELECT name FROM skill ORDER BY name")]
        certs = [r[0] for r in self.db.rows("SELECT DISTINCT type FROM certificate ORDER BY type")]
        causes = [r[0] for r in self.db.rows("SELECT name FROM cause ORDER BY name")]
        return skills, certs, causes


def _changed_fields(before: Volunteer | None, parsed: ParsedVolunteer) -> list[str]:
    """Names of the fields that differ, for a readable log line."""
    if before is None:
        return []
    pairs = {
        "name": (before.name, parsed.name),
        "email": (before.email, parsed.email),
        "phone": (before.phone, parsed.phone),
        "birth date": (before.birth_date, parsed.birth_date),
        "area": (before.area, parsed.area),
        "emergency contact": (
            (before.emergency_name, before.emergency_phone),
            (parsed.emergency_name, parsed.emergency_phone),
        ),
        "skills": (before.skills, parsed.skills),
        "interests": (before.interests, parsed.interests),
        "certificates": (before.certificates, parsed.certificates),
        "availability": (before.availability, parsed.availability),
    }
    return [name for name, (old, new) in pairs.items() if old != new]

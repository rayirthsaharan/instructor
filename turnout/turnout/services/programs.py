"""Programs: the list with how often each was short, and adding or editing a program."""

from __future__ import annotations

from turnout.domain.formatting import format_date, format_time_range, plural
from turnout.domain.issues import Issue, error, warning
from turnout.domain.models import LIVE_BOOKING, BookingStatus, Program, ShiftStatus
from turnout.domain.validation import check_name, clean_text
from turnout.services.env import Env
from turnout.services.people_views import ProgramList, ProgramRow, ShiftBrief
from turnout.services.results import Result, Undo, blocked, saved, stopped_by


class ProgramService:
    """Programs and the numbers beside them."""

    def __init__(self, env: Env) -> None:
        """Use the shared toolbox."""
        self.env = env

    def overview(self, include_archived: bool = False) -> ProgramList:
        """Programs with their upcoming shifts and how often past shifts were short."""
        now = self.env.clock.now()
        filled = self.env.shifts.filled()
        planned = self.env.shifts.planned()
        roles = self.env.shifts.roles()
        rows = []
        for program in self.env.programs.all(include_archived):
            past = short = upcoming = 0
            nxt: list[ShiftBrief] = []
            for shift in self.env.shifts.for_program(program.id):
                if shift.status is ShiftStatus.CANCELLED:
                    continue
                places = roles.get(shift.id, [])
                open_places = sum(max(0, r.needed - filled.get(r.id, 0)) for r in places)
                if shift.status is ShiftStatus.CLOSED or shift.ends_at <= now:
                    # A past shift was short if places went unbooked; a no-show was still booked.
                    unbooked = sum(max(0, r.needed - planned.get(r.id, 0)) for r in places)
                    past += 1
                    short += 1 if unbooked else 0
                else:
                    upcoming += 1
                    if len(nxt) < 3:
                        when = (
                            f"{format_date(shift.starts_at)}, "
                            f"{format_time_range(shift.starts_at, shift.ends_at)}"
                        )
                        nxt.append(ShiftBrief(shift.id, shift.title, when, open_places))
            rows.append(self._row(program, upcoming, past, short, tuple(nxt)))
        return ProgramList(tuple(rows), "Add your first program to start scheduling.")

    @staticmethod
    def _row(
        program: Program, upcoming: int, past: int, short: int, nxt: tuple[ShiftBrief, ...]
    ) -> ProgramRow:
        """Build one row with its 'how often short' sentence."""
        if past == 0:
            text = "No finished shifts yet"
        elif short == 0:
            text = f"Never short in {plural(past, 'shift')}"
        else:
            text = f"Short on {short} of {plural(past, 'shift')}"
        return ProgramRow(
            program.id,
            program.name,
            program.area,
            tuple(sorted(program.causes)),
            upcoming,
            past,
            short,
            text,
            nxt,
            program.archived_at is not None,
        )

    def _check(self, name: str, area: str, program_id: int | None) -> list[Issue]:
        """Name rules for a program: 1 to 80 characters, and not used by another program."""
        issues = check_name(name, "program name")
        clean = clean_text(name).lower()
        if any(p.name.lower() == clean and p.id != program_id for p in self.env.programs.all(True)):
            issues.append(
                error("name", "program_taken", "A program with this name already exists.")
            )
        if len(clean_text(area)) > 80:
            issues.append(error("area", "area_long", "An area can have up to 80 characters."))
        return issues

    def create(self, name: str, area: str = "", causes: tuple[str, ...] = ()) -> Result[int]:
        """Add a program. Undo removes it if nothing was scheduled in it."""
        issues = self._check(name, area, None)
        if issues:
            return blocked(issues)
        pid = self.env.programs.insert(
            clean_text(name),
            clean_text(area),
            frozenset(clean_text(c) for c in causes if clean_text(c)),
        )
        return saved(pid, f"Added {clean_text(name)}.", Undo("Undo", lambda: self._drop(pid)))

    def _drop(self, program_id: int) -> None:
        """Remove a program that nothing uses (used to undo an add)."""
        if not self.env.shifts.for_program(program_id):
            self.env.db.run("DELETE FROM program WHERE id = ?", (program_id,))

    def update(
        self, program_id: int, name: str, area: str = "", causes: tuple[str, ...] = ()
    ) -> Result[int]:
        """Change a program."""
        before = self.env.programs.get(program_id)
        issues = self._check(name, area, program_id)
        if before is None or issues:
            return blocked(issues or [error("name", "not_found", "That program no longer exists.")])
        self.env.programs.update(
            program_id,
            clean_text(name),
            clean_text(area),
            frozenset(clean_text(c) for c in causes if clean_text(c)),
        )
        return saved(
            program_id,
            "Saved.",
            Undo(
                "Undo",
                lambda: self.env.programs.update(
                    program_id, before.name, before.area, before.causes
                ),
            ),
        )

    def archive(self, program_id: int, confirm_warnings: bool = False) -> Result[int]:
        """Archive a program. Its past shifts and hours stay in reports.

        Coming shifts would be invisible once the program is hidden, so they are never left
        behind: with coming shifts this warns (naming how many shifts and booked people), and
        once confirmed it cancels those shifts and bookings in the same transaction.
        Undo restores all of it.
        """
        if self.env.programs.get(program_id) is None:
            return blocked([error("program", "not_found", "That program no longer exists.")])
        now = self.env.clock.now()
        coming = [
            s
            for s in self.env.shifts.for_program(program_id)
            if s.status is ShiftStatus.OPEN and s.ends_at > now
        ]
        live = [
            r
            for s in coming
            for r in self.env.bookings.for_shift(s.id)
            if r.booking.status in LIVE_BOOKING
        ]
        if coming:
            people = len({r.booking.volunteer_id for r in live})
            issues = [
                warning(
                    "program",
                    "has_coming_shifts",
                    f"This program has {plural(len(coming), 'coming shift')} with "
                    f"{plural(people, 'person', 'people')} booked. Archiving cancels them. "
                    "Archive anyway?",
                    confirm="Archive anyway",
                )
            ]
            if stopped_by(issues, confirm_warnings):
                return Result(False, None, tuple(issues))
        with self.env.db.transaction():
            for r in live:
                self.env.bookings.update(
                    r.booking.id,
                    BookingStatus.CANCELLED,
                    None,
                    None,
                    "Program archived",
                    "Cancelled with the program",
                )
            for s in coming:
                self.env.shifts.set_status(
                    s.id, ShiftStatus.CANCELLED, f"Cancelled shift {s.title}"
                )
            self.env.programs.set_archived(program_id, now)

        def undo() -> None:
            with self.env.db.transaction():
                self.env.programs.set_archived(program_id, None)
                for s in coming:
                    self.env.shifts.set_status(s.id, ShiftStatus.OPEN, f"Restored shift {s.title}")
                for r in live:
                    self.env.bookings.restore(r.booking, r.booking.id, "Restored with the program")

        return saved(program_id, "Program archived.", Undo("Undo archive", undo))

    def vocabulary(self) -> tuple[tuple[str, ...], tuple[str, ...]]:
        """Causes and areas for pickers."""
        return tuple(self.env.programs.causes()), tuple(self.env.programs.areas())

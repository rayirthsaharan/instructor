"""The volunteer's own screens: find a shift, sign up, my schedule, my hours, my service record.

Every method takes the signed-in Session and only ever reads or changes that person's data.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta

from turnout.domain.eligibility import VOLUNTEER_ORDER, Exclusion, first_exclusion
from turnout.domain.formatting import (
    WEEKDAYS,
    format_date,
    format_hours,
    format_time,
    format_time_range,
    hours_text,
    join_words,
    plural,
)
from turnout.domain.issues import error
from turnout.domain.models import (
    LIVE_BOOKING,
    BookingStatus,
    Shift,
    ShiftRole,
    Volunteer,
    VolunteerStats,
)
from turnout.services.booking import BookingService
from turnout.services.cards import monday_of
from turnout.services.env import Env
from turnout.services.report_views import ServiceRecord
from turnout.services.reports import ReportService
from turnout.services.results import Result, blocked
from turnout.services.volunteer_views import (
    FindAShift,
    MyHours,
    MyHoursRow,
    MySchedule,
    MyShift,
    Session,
    Suggestion,
)


class VolunteerService:
    """Self-service for one signed-in volunteer at a time."""

    def __init__(self, env: Env, booking: BookingService, reports: ReportService) -> None:
        """Use the shared toolbox."""
        self.env = env
        self.booking = booking
        self.reports = reports

    def _me(self, session: Session) -> Volunteer | None:
        """The signed-in volunteer, or None for anyone else (including the coordinator)."""
        if session.role != "volunteer" or session.volunteer_id is None:
            return None
        return self.env.people.get(session.volunteer_id)

    # ----- find a shift
    def home(self, session: Session, week_start: date | None = None) -> FindAShift | None:
        """Shifts that suit the volunteer this week, why, and how many were left out."""
        me = self._me(session)
        if me is None:
            return None
        now = self.env.clock.now()
        monday = monday_of(week_start or now.date())
        shifts = [
            s
            for s in self.env.shifts.between(
                datetime.combine(monday, datetime.min.time()),
                datetime.combine(monday + timedelta(days=7), datetime.min.time()),
            )
            if s.starts_at > now and s.status.value == "open"
        ]
        roles = self.env.shifts.roles({s.id for s in shifts})
        filled = self.env.shifts.filled()
        mine = self.env.bookings.live_for_volunteer(me.id)
        programs = {p.id: p for p in self.env.programs.all(include_archived=True)}
        suggestions: list[Suggestion] = []
        hidden: list[str] = []
        for shift in shifts:
            on_it = any(m.shift.id == shift.id for m in mine)
            busy = any(m.shift.id != shift.id and m.shift.overlaps(shift) for m in mine)
            for role in roles.get(shift.id, []):
                left = role.needed - filled.get(role.id, 0)
                if left <= 0 or on_it:
                    continue
                why = first_exclusion(me, role, shift, busy, VOLUNTEER_ORDER)
                if why:
                    hidden.append(_hidden_reason(why, role))
                    continue
                program = programs.get(shift.program_id)
                causes = program.causes if program else frozenset()
                suggestions.append(self._suggestion(me, shift, role, left, causes))
        stats = self.env.people.stats().get(me.id, VolunteerStats())
        done = stats.minutes / 60
        nxt = self.env.bookings.next_by_person(now).get(me.id)
        goal = me.goal_hours
        return FindAShift(
            greeting=(
                f"Hi {me.first_name}, {plural(len(suggestions), 'shift')} "
                f"{'suits' if len(suggestions) == 1 else 'suit'} you"
            )
            if suggestions
            else f"Hi {me.first_name}, no open shifts suit you this week",
            hours_done=done,
            goal_hours=goal,
            progress_label=f"{format_hours(stats.minutes)} of {format_hours(goal * 60)} hours"
            if goal
            else hours_text(stats.minutes),
            progress_share=min(1.0, done / goal) if goal else 0.0,
            goal_text="toward your school goal" if goal else "served so far",
            next_shift=(
                f"{format_date(nxt.shift.starts_at)}, {format_time(nxt.shift.starts_at)}, "
                f"{nxt.shift.title}"
            )
            if nxt
            else "",
            suggestions=tuple(suggestions),
            hidden_count=len(hidden),
            hidden_text=_hidden_text(hidden),
            week_start=monday,
            previous_week=monday - timedelta(days=7),
            next_week=monday + timedelta(days=7),
            empty_text="Nothing open this week suits you. Try the next week.",
        )

    @staticmethod
    def _suggestion(
        me: Volunteer, shift: Shift, role: ShiftRole, left: int, causes: frozenset[str]
    ) -> Suggestion:
        """A suggestion with the reason it suits this person."""
        clauses = []
        asked = sorted((role.required_skills | role.preferred_skills) & me.skills)
        if asked:
            clauses.append(f"This role asks for {join_words(asked)}, which you have.")
        chosen = sorted(causes & me.interests)
        if chosen:
            clauses.append(f"You chose {join_words(chosen)} as an interest.")
        clauses.append(f"You are free on {WEEKDAYS[shift.starts_at.weekday()]}s.")
        return Suggestion(
            shift.id,
            role.id,
            format_date(shift.starts_at),
            format_time_range(shift.starts_at, shift.ends_at),
            f"{shift.title}: {role.name}",
            f"{shift.place}. {plural(left, 'place')} left.",
            " ".join(clauses),
            "Sign up",
        )

    def sign_up(
        self, session: Session, role_id: int, confirm_warnings: bool = False
    ) -> Result[int]:
        """Sign the volunteer up. All booking rules apply; undo is offered."""
        me = self._me(session)
        if me is None:
            return blocked(
                [error("volunteer", "not_volunteer", "Sign in as a volunteer to sign up.")]
            )
        return self.booking.book(me.id, role_id, confirm_warnings, for_self=True)

    # ----- schedule and hours
    def schedule(self, session: Session) -> MySchedule | None:
        """The volunteer's coming shifts."""
        me = self._me(session)
        if me is None:
            return None
        now = self.env.clock.now()
        rows = tuple(
            MyShift(
                r.booking.id,
                r.shift.id,
                r.shift.title,
                r.role_name,
                r.shift.place,
                format_date(r.shift.starts_at),
                format_time_range(r.shift.starts_at, r.shift.ends_at),
                "Checked in" if r.booking.status is BookingStatus.CHECKED_IN else "Booked",
                r.booking.status is BookingStatus.BOOKED,
            )
            for r in self.env.bookings.for_volunteer(me.id)
            if r.booking.status in LIVE_BOOKING
            and r.shift.ends_at > now
            and r.shift.status.value == "open"
        )
        return MySchedule(rows, "You have no coming shifts. Find one that suits you.")

    def cancel(self, session: Session, booking_id: int) -> Result[None]:
        """Cancel one of the volunteer's own bookings. Undo is offered."""
        me = self._me(session)
        row = self.env.bookings.get(booking_id)
        if me is None or row is None or row.booking.volunteer_id != me.id:
            return blocked([error("booking", "not_yours", "That shift is not on your schedule.")])
        return self.booking.remove(booking_id, for_self=True)

    def hours(self, session: Session) -> MyHours | None:
        """Past hours, progress toward the goal and the service record."""
        me = self._me(session)
        if me is None:
            return None
        record = self.service_record(session)
        assert record is not None
        rows = tuple(
            MyHoursRow(
                format_date(r.shift.starts_at), r.shift.title, r.role_name,
                hours_text(r.booking.minutes or 0), "Attended",
            )
            for r in reversed(self.env.bookings.for_volunteer(me.id))
            if r.booking.status is BookingStatus.ATTENDED
        )  # fmt: skip
        goal = me.goal_hours
        return MyHours(
            record.total_label,
            f"of {format_hours(goal * 60)} hours" if goal else "",
            min(1.0, record.total_minutes / 60 / goal) if goal else 0.0,
            rows,
            "Your hours appear here after your first shift.",
            record,
        )

    def service_record(self, session: Session) -> ServiceRecord | None:
        """The volunteer's own service record, for the PDF."""
        me = self._me(session)
        return self.reports.service_record(me.id) if me else None


def _hidden_reason(why: Exclusion, role: ShiftRole) -> str:
    """Why one place is not listed, in words."""
    if why is Exclusion.TOO_YOUNG:
        return f"{role.name.lower()}s must be {role.min_age} or older"
    if why is Exclusion.MISSING_CERTIFICATE:
        return f"{role.name.lower()}s need a {role.certificate_type}"
    if why is Exclusion.MISSING_SKILL:
        return f"{role.name.lower()}s need {join_words(sorted(role.required_skills))}"
    if why is Exclusion.NOT_FREE:
        return "you are not free then"
    return "you are booked at the same time"


def _hidden_text(reasons: list[str]) -> str:
    """Example text: '1 more open shift isn't listed because drivers must be 18 or older.'."""
    if not reasons:
        return ""
    unique = list(dict.fromkeys(reasons))
    count = len(reasons)
    noun = "open shift" if count == 1 else "open shifts"
    verb = "isn't" if count == 1 else "aren't"
    return f"{count} more {noun} {verb} listed because {join_words(unique)}."

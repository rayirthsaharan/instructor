"""What every Ask answer function shares: the services to read from, and a few small helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from turnout.domain.formatting import MONTHS, WEEKDAYS, format_date, format_short_date
from turnout.domain.models import Volunteer
from turnout.domain.questions import PART_HOURS, Entity, Reading, TimeSpec
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.env import Env
from turnout.services.matching import MatchingService
from turnout.services.recruiting import RecruitingService
from turnout.services.report_views import ReportResult, ReportSpec
from turnout.services.reports import ReportService
from turnout.services.settings import SettingsService
from turnout.services.shifts import ShiftService
from turnout.services.volunteer import VolunteerService

# What an answer function returns: a headline sentence, the rows under it, and where to go next.
Reply = tuple[str, list[AnswerRow], Target | None]


@dataclass(frozen=True)
class AskContext:
    """The services an answer function may read from. Answer functions never write."""

    env: Env
    settings: SettingsService
    shifts: ShiftService
    matching: MatchingService
    recruiting: RecruitingService
    reports: ReportService
    volunteer: VolunteerService

    def today(self) -> date:
        """Today, from the app's clock."""
        return self.env.clock.today()

    def span(
        self, reading: Reading, default_days: int, forward: bool = False
    ) -> tuple[date, date, str]:
        """The days the question is about, with a label."""
        today = self.today()
        if reading.when is not None:
            return reading.when.start, reading.when.end, when_words(reading.when)
        if forward:
            return (
                today,
                today + timedelta(days=default_days - 1),
                f"in the next {default_days} days",
            )
        return today - timedelta(days=default_days), today, f"in the last {default_days} days"

    def person(self, reading: Reading) -> Entity | None:
        """The person named in the question."""
        return next((e for e in reading.entities if e.kind == "person"), None)

    def program(self, reading: Reading) -> Entity | None:
        """The program named in the question, used as a filter."""
        return next((e for e in reading.entities if e.kind == "program"), None)

    def report(
        self,
        measure: Measure,
        group: GroupBy,
        start: date,
        end: date,
        program: Entity | None = None,
    ) -> tuple[list[AnswerRow], ReportResult]:
        """Run a report for an answer, for one program when one is named."""
        result = self.reports.run(self.spec(measure, group, start, end, program))
        rows = [AnswerRow(x.label, f"{x.cells[2]} hours, {x.cells[0]} people") for x in result.rows]
        return rows, result

    @staticmethod
    def spec(
        measure: Measure, group: GroupBy, start: date, end: date, program: Entity | None = None
    ) -> ReportSpec:
        """A report spec, limited to one program when one is named."""
        ids = (program.id,) if program and program.id is not None else ()
        return ReportSpec(measure, group, start, end, ids)


def report_target(spec: ReportSpec) -> Target:
    """A link that opens Reports with these choices already made."""
    return Target("reports", None, "Open this report", spec)


def days_of(when: TimeSpec | None, start: date, end: date) -> list[date]:
    """The days to look at: those of the time asked about (at most 14), or start to end."""
    first, last = (when.start, when.end) if when else (start, end)
    days = [first + timedelta(days=i) for i in range(min((last - first).days + 1, 14))]
    return [d for d in days if when is None or when.covers(d)]


def free_at(p: Volunteer, when: TimeSpec | None) -> bool:
    """Does the person's recorded free time overlap the time asked about (any day in it)?"""
    if when is None:
        return True
    lo, hi = PART_HOURS.get(when.part, (0, 24))
    weekdays = {d.weekday() for d in days_of(when, when.start, when.end)}
    return any(
        a.weekday in weekdays
        and a.start < time(min(hi, 23), 59 if hi >= 24 else 0)
        and a.end > time(lo)
        for a in p.availability
    )


def day_bounds(day: date, part: str = "") -> tuple[datetime, datetime]:
    """Start and end of a day, or of its morning, afternoon or evening."""
    lo, hi = PART_HOURS.get(part, (0, 24))
    return datetime.combine(day, time(lo)), datetime.combine(day, time.min) + timedelta(hours=hi)


def when_label(when: TimeSpec) -> str:
    """How a time reading is shown on its tag."""
    if when.label:
        base = when.label
    elif when.start == when.end:
        base = format_date(when.start)
    else:
        base = f"{format_short_date(when.start)} to {format_short_date(when.end)}"
    return f"{base}, {when.part}" if when.part else base


def when_words(when: TimeSpec) -> str:
    """The time as words that read well after a verb: "on Saturday morning, April 17".

    Named spans keep their name ("tomorrow morning", "next week"); a single day gets its
    weekday and date; a whole month is "in March"; any other span is "from Mar 1 to Mar 9".
    """
    if when.label:
        return f"{when.label} {when.part}" if when.part else when.label
    if when.part and when.start != when.end:  # "in the evening": the coming week's evenings
        return (
            f"in the {when.part}, {format_short_date(when.start)} to {format_short_date(when.end)}"
        )
    if when.start == when.end:
        day = when.start
        weekday = f"{WEEKDAYS[day.weekday()]} {when.part}".strip()
        return f"on {weekday}, {MONTHS[day.month - 1]} {day.day}"
    last = when.start.replace(day=28) + timedelta(days=4)
    month_end = last - timedelta(days=last.day)
    if when.start.day == 1 and when.end == month_end:
        return f"in {MONTHS[when.start.month - 1]} {when.start.year}"
    return f"from {format_short_date(when.start)} to {format_short_date(when.end)}"

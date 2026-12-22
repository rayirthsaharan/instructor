"""What every Ask answer function shares: the services to read from, and a few small helpers."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from turnout.domain.formatting import format_date, format_short_date
from turnout.domain.questions import Entity, Reading, TimeSpec
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.env import Env
from turnout.services.matching import MatchingService
from turnout.services.recruiting import RecruitingService
from turnout.services.report_views import ReportResult, ReportSpec
from turnout.services.reports import ReportService
from turnout.services.settings import SettingsService
from turnout.services.shifts import ShiftService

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

    def span(
        self, reading: Reading, default_days: int, forward: bool = False
    ) -> tuple[date, date, str]:
        """The days the question is about, with a label."""
        today = self.env.clock.today()
        if (
            reading.when is not None
            and reading.when.label != ""
            or (reading.when and reading.when.start != reading.when.end)
        ):
            w = reading.when
            return w.start, w.end, when_label(w)
        if reading.when is not None:
            return reading.when.start, reading.when.end, format_date(reading.when.start)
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

    def report(
        self, measure: Measure, group: GroupBy, start: date, end: date
    ) -> tuple[list[AnswerRow], ReportResult]:
        """Run a report for an answer."""
        result = self.reports.run(ReportSpec(measure, group, start, end))
        rows = [AnswerRow(x.label, f"{x.cells[2]} hours, {x.cells[0]} people") for x in result.rows]
        return rows, result


def when_label(when: TimeSpec) -> str:
    """How a time reading is shown on its tag."""
    if when.label:
        base = when.label
    elif when.start == when.end:
        base = format_date(when.start)
    else:
        base = f"{format_short_date(when.start)} to {format_short_date(when.end)}"
    return f"{base}, {when.part}" if when.part else base


def part_note(when: TimeSpec | None) -> str:
    """'on Sat, April 17 in the morning' for a headline."""
    if when is None:
        return ""
    base = when.label or (format_date(when.start) if when.start == when.end else "then")
    return f"{base} in the {when.part}" if when.part else base

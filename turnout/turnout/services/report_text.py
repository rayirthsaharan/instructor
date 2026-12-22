"""Plain sentences for reports, built only from the numbers (never invented)."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta

from turnout.domain.formatting import MONTHS, format_hours, money, percent, plural
from turnout.domain.report_math import Figures, GroupBy, GroupFigures, Measure

_NOUN = {
    GroupBy.PROGRAM: "programs",
    GroupBy.MONTH: "months",
    GroupBy.VOLUNTEER: "volunteers",
    GroupBy.SKILL: "skills",
    GroupBy.AGE_BAND: "age bands",
}


def date_label(start: date, end: date) -> str:
    """'January to March 2027' for whole months, otherwise 'Jan 1 to Mar 31, 2027'."""
    whole = start.day == 1 and (end + timedelta(days=1)).day == 1
    if whole and start.year == end.year:
        if start.month == end.month:
            return f"{MONTHS[start.month - 1]} {start.year}"
        return f"{MONTHS[start.month - 1]} to {MONTHS[end.month - 1]} {start.year}"
    if start.year == end.year:
        return f"{_short(start)} to {_short(end)}, {end.year}"
    return f"{_short(start)}, {start.year} to {_short(end)}, {end.year}"


def _short(day: date) -> str:
    """Jan 1."""
    return f"{MONTHS[day.month - 1][:3]} {day.day}"


def headline(
    measure: Measure, group_by: GroupBy, rows: Sequence[GroupFigures], total: Figures
) -> str:
    """The main finding of the report, worded as a title (no full stop at the end)."""
    return _finding(measure, group_by, rows, total).rstrip(".")


def _finding(
    measure: Measure, group_by: GroupBy, rows: Sequence[GroupFigures], total: Figures
) -> str:
    """The finding as a sentence; headline() drops its final period."""
    if not rows or (total.attended == 0 and total.missed == 0 and total.places_filled == 0):
        return "No volunteer service was recorded in this period."
    noun = _NOUN[group_by]
    if measure is Measure.ATTENDANCE:
        return _attendance(rows, total, noun)
    if measure is Measure.PLACES and group_by in (GroupBy.PROGRAM, GroupBy.MONTH):
        rated = [r for r in rows if r.figures.fill_rate is not None]
        if rated:
            low = min(rated, key=lambda r: (r.figures.fill_rate or 0, r.label))
            tail = f", the lowest of {len(rated)} {noun}" if len(rated) > 1 else ""
            return f"{low.label} filled {percent(low.figures.fill_rate or 0)} of its places{tail}."
    top = max(rows, key=lambda r: (r.figures.pick(measure), r.label))
    share_of = {
        Measure.HOURS: total.hours,
        Measure.VALUE: total.value,
        Measure.PEOPLE: float(total.people),
        Measure.PLACES: float(total.places_filled),
        Measure.ATTENDANCE: 0.0,
    }[measure]
    value = top.figures.pick(measure)
    share = value / share_of if share_of else 0.0
    if measure is Measure.HOURS:
        if group_by is GroupBy.PROGRAM and share > 0.5 and len(rows) > 1:
            return f"{top.label} earned over half of all volunteer hours."
        what = f"{format_hours(value * 60)} of {format_hours(total.hours * 60)} hours"
        return f"{top.label} led with {what}, {percent(share)} of the total."
    if measure is Measure.PEOPLE:
        return f"{top.label} had the most volunteers: {top.figures.people}."
    if measure is Measure.PLACES:
        return f"{top.label} filled the most places: {top.figures.places_filled}."
    return (
        f"{top.label} gave {money(top.figures.value)}, {percent(share)} of the estimated value "
        f"of {money(total.value)}."
    )


def _attendance(rows: Sequence[GroupFigures], total: Figures, noun: str) -> str:
    """Sentence for the attendance measure: the lowest group, or the overall rate."""
    rated = [r for r in rows if r.figures.attendance_rate is not None]
    overall = total.attendance_rate
    if len(rated) > 1:
        low = min(rated, key=lambda r: (r.figures.attendance_rate or 0, r.label))
        return (
            f"{low.label} had the lowest attendance, {percent(low.figures.attendance_rate or 0)}, "
            f"of {len(rated)} {noun}."
        )
    if overall is not None:
        return f"Volunteers attended {percent(overall)} of the shifts they signed up for."
    return "No attendance was recorded in this period."


def change_text(now: float, before: float | None) -> str:
    """'up 12%', 'down 5%' or 'no change'; empty when there is nothing to compare."""
    if before is None:
        return ""
    if before == 0:
        return "new" if now else "no change"
    change = (now - before) / before
    if abs(change) < 0.005:
        return "no change"
    return f"{'up' if change > 0 else 'down'} {round(abs(change) * 100)}%"


def totals_sentence(hours: float, people: int, shifts: int) -> str:
    """Example text: '760 hours by 58 people on 120 shifts.'."""
    return (
        f"{format_hours(hours * 60)} hours by {plural(people, 'person', 'people')} on "
        f"{plural(shifts, 'shift')}."
    )

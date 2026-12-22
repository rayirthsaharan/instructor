"""Ask: answers about shifts, coverage, totals, the asker's own data and help."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from turnout.domain.formatting import (
    format_date,
    format_time,
    hours_text,
    join_words,
    plural,
)
from turnout.domain.models import ShiftStatus
from turnout.domain.question_intents import Intent
from turnout.domain.questions import Reading
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.ask_context import AskContext, Reply
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.help_topics import best_topics
from turnout.services.report_views import ReportSpec
from turnout.services.volunteer_views import Session


def _short_rows(ask: AskContext, start: date, end: date) -> list[AnswerRow]:
    """Open shifts with open places in the days, as answer rows."""
    cards = ask.shifts.cards_between(
        datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)
    )
    rows = []
    for c in cards:
        if c.status is not ShiftStatus.OPEN or not c.open_places:
            continue
        roles = join_words([f"{x.name} {x.open}" for x in c.roles if x.open])
        rows.append(
            AnswerRow(
                f"{c.date_label}: {c.title}",
                f"{plural(c.open_places, 'place')} open: {roles}",
                Target("coverage", c.shift_id),
            )
        )
    return rows


def short_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Which shifts have open places."""
    start, end, label = ask.span(r, 7, forward=True)
    rows = _short_rows(ask, start, end)
    head = (
        f"{plural(len(rows), 'shift')} {'is' if len(rows) == 1 else 'are'} short {label}."
        if rows
        else f"No shift is short {label}."
    )
    if r.intent is Intent.OPEN_SHIFTS:
        head = (
            f"{plural(len(rows), 'shift')} {'has' if len(rows) == 1 else 'have'} open places "
            f"{label}."
            if rows
            else f"No shift has open places {label}."
        )
    return head, rows, Target("coverage", None, "Open Coverage")


def open_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Open shifts (for volunteers, a pointer to Find a shift)."""
    head, rows, target = short_shifts(ask, r, s)
    if not s.is_coordinator:
        return head, rows, Target("find_a_shift", None, "Open Find a shift")
    return head, rows, target


def total_hours(ask: AskContext, r: Reading, s: Session) -> Reply:
    """All hours in a period."""
    start, end, label = ask.span(r, 90)
    rows, result = ask.report(Measure.HOURS, GroupBy.PROGRAM, start, end)
    totals = result.totals
    return (
        f"We logged {hours_text(totals.hours * 60)} {label}, by "
        f"{plural(totals.people, 'person', 'people')}.",
        rows,
        Target("reports", None, "Open Reports"),
    )


def coverage_rate(ask: AskContext, r: Reading, s: Session) -> Reply:
    """How well each program fills its places."""
    start, end, _ = ask.span(r, 90)
    result = ask.reports.run(ReportSpec(Measure.PLACES, GroupBy.PROGRAM, start, end))
    rows = [AnswerRow(x.label, f"{x.cells[4]} places filled") for x in result.rows]
    return f"{result.headline}.", rows, Target("reports", None, "Open Reports")


def my_hours(ask: AskContext, r: Reading, s: Session) -> Reply:
    """The signed-in volunteer's hours."""
    if s.volunteer_id is None:
        return "Hours belong to volunteers. Sign in as a volunteer to see yours.", [], None
    record = ask.reports.service_record(s.volunteer_id)
    assert record is not None
    goal = (
        f", and your goal is {record.goal_label.removeprefix('Goal: ')}."
        if record.goal_label
        else "."
    )
    rows = [AnswerRow(f"{x.day_label}: {x.title}", x.hours_label) for x in record.rows[-5:]]
    return (
        f"You have {record.total_label}{goal}",
        rows,
        Target("my_hours", None, "Open My hours"),
    )


def my_next_shift(ask: AskContext, r: Reading, s: Session) -> Reply:
    """The signed-in volunteer's next shift."""
    if s.volunteer_id is None:
        return "Shifts belong to volunteers. Sign in as a volunteer to see yours.", [], None
    nxt = ask.env.bookings.next_by_person(ask.env.clock.now()).get(s.volunteer_id)
    if nxt is None:
        return (
            "You have no coming shifts. Find one that suits you.",
            [],
            Target("find_a_shift", None, "Open Find a shift"),
        )
    return (
        f"Your next shift is {format_date(nxt.shift.starts_at)}, "
        f"{format_time(nxt.shift.starts_at)}: {nxt.shift.title}.",
        [AnswerRow(nxt.shift.title, f"{nxt.shift.place}, {nxt.role_name}")],
        Target("my_schedule", None, "Open My schedule"),
    )


def help(ask: AskContext, r: Reading, s: Session) -> Reply:
    """A how-to answer from the help topics."""
    topics = best_topics(r.text)
    if not topics:
        return "Open Help to search the guides.", [], Target("help", None, "Open Help")
    first = topics[0]
    rows = [AnswerRow(first.answer)] + [AnswerRow(t.title, "Related") for t in topics[1:]]
    return first.title + ".", rows, Target(first.screen, None, "Open this screen")

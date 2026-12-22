"""Ask: answers about what already happened (hours, who came, who missed, value, comparisons).

All of these read closed shifts through the report facts, so they agree with Reports.
"""

from __future__ import annotations

from turnout.domain.formatting import hours_text, plural
from turnout.domain.models import BookingStatus
from turnout.domain.questions import Reading
from turnout.domain.report_math import CompareWith, GroupBy, Measure
from turnout.services.ask_context import AskContext, Reply, report_target, when_words
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session

Seen = dict[tuple[int, str], list[int]]  # (person id, name) -> [shifts, minutes]


def _facts(ask: AskContext, r: Reading, days: int, status: BookingStatus) -> tuple[Seen, str]:
    """People with bookings of one status in the asked time (or program or shift), and a label."""
    start, end, label = ask.span(r, days)
    program = ask.program(r)
    shift = next((e for e in r.entities if e.kind == "shift"), None)
    ids = (program.id,) if program and program.id is not None else ()
    counts: Seen = {}
    for f in ask.env.reports.facts(start, end, ids):
        if f.status is not status or (r.when and not r.when.covers(f.day)):
            continue
        if shift and ask.env.shifts.get(f.shift_id).title != shift.value:  # type: ignore[union-attr]
            continue
        seen = counts.setdefault((f.volunteer_id, f.volunteer_name), [0, 0])
        seen[0] += 1
        seen[1] += f.minutes
    where = f" for {program.value}" if program else f" for {shift.value}" if shift else ""
    return counts, f"{where} {label}"


def attended(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who came to their shifts ("who showed up last week", "who worked last Saturday")."""
    counts, label = _facts(ask, r, 7, BookingStatus.ATTENDED)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1][1], kv[0][1]))
    rows = [AnswerRow(name, f"{plural(n, 'shift')}, {hours_text(m)}", Target("person", pid))
            for (pid, name), (n, m) in ordered]  # fmt: skip
    if not rows:
        return f"No one is recorded as attending a shift{label}.", [], None
    verb = "person came" if len(rows) == 1 else "people came"
    return (
        f"{len(rows)} {verb} to their shifts{label}.",
        rows,
        Target("reports", None, "Open Reports"),
    )


def missed_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who missed shifts (marked no-show) in a period."""
    counts, label = _facts(ask, r, 90, BookingStatus.NO_SHOW)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1][0], kv[0][1]))
    rows = [AnswerRow(name, plural(n, "missed shift"), Target("person", pid))
            for (pid, name), (n, _) in ordered]  # fmt: skip
    head = (
        f"{plural(len(rows), 'person', 'people')} missed shifts{label}."
        if rows
        else f"No one missed a shift{label}."
    )
    return head, rows, Target("reports", None, "Open Reports")


def top_volunteers(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Volunteers with the most hours (5, or the number asked for)."""
    counts, label = _facts(ask, r, 90, BookingStatus.ATTENDED)
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1][1], kv[0][1]))[: r.number or 5]
    rows = [
        AnswerRow(name, hours_text(m), Target("person", pid)) for (pid, name), (_, m) in ordered
    ]
    head = (
        f"Top volunteers{label}: {rows[0].title} with {rows[0].detail}."
        if rows
        else f"No hours were recorded{label}."
    )
    return head, rows, Target("reports", None, "Open Reports")


def total_hours(ask: AskContext, r: Reading, s: Session) -> Reply:
    """All hours in a period, for one program when the question names one."""
    start, end, label = ask.span(r, 90)
    program = ask.program(r)
    rows, result = ask.report(Measure.HOURS, GroupBy.PROGRAM, start, end, program)
    totals = result.totals
    target = report_target(ask.spec(Measure.HOURS, GroupBy.PROGRAM, start, end, program))
    if not totals.people:
        where = f" for {program.value}" if program else ""
        return f"No hours were logged{where} {label}.", rows, target
    who = program.value if program else "We"
    people = plural(totals.people, "person", "people")
    return f"{who} logged {hours_text(totals.hours * 60)} {label}, by {people}.", rows, target


def hours_value(ask: AskContext, r: Reading, s: Session) -> Reply:
    """What the hours are worth, at the hourly value set in Settings."""
    start, end, label = ask.span(r, 365)
    program = ask.program(r)
    spec = ask.spec(Measure.VALUE, GroupBy.PROGRAM, start, end, program)
    result = ask.reports.run(spec)
    t = result.totals
    where = f" for {program.value}" if program else ""
    rows = [AnswerRow(x.label, f"{x.cells[2]} hours, {x.cells[5]}") for x in result.rows]
    if not t.hours:
        return f"No hours were logged{where} {label}.", rows, report_target(spec)
    return (f"{hours_text(t.hours * 60)}{where} {label} are worth about {t.value_label}.",
            rows, report_target(spec))  # fmt: skip


def hours_by(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Hours by program last quarter': the report, split the way asked, ready to open."""
    start, end, label = ask.span(r, 90)
    group = GroupBy(r.group or "program")
    program = ask.program(r)
    spec = ask.spec(Measure.HOURS, group, start, end, program)
    result = ask.reports.run(spec)
    rows = [AnswerRow(x.label, f"{x.cells[2]} hours") for x in result.rows]
    split = {"age_band": "age group"}.get(group.value, group.value)
    if not rows:
        return f"No hours were logged {label}.", [], report_target(spec)
    return (f"Hours by {split} {label}: {hours_text(result.totals.hours * 60)} in all.", rows,
            report_target(spec))  # fmt: skip


def compare(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Compare March with February': hours in each time, and the report that compares them."""
    program = ask.program(r)
    if len(r.periods) != 2:
        start, end, label = ask.span(r, 30)
        spec = ask.spec(Measure.HOURS, GroupBy.PROGRAM, start, end, program)
        spec = type(spec)(**{**spec.__dict__, "compare": CompareWith.PREVIOUS})
        result = ask.reports.run(spec)
        rows = [AnswerRow(x.label, f"{x.cells[2]} hours") for x in result.rows]
        return (f"Reports compares {label} with the time just before it.", rows,
                report_target(spec))  # fmt: skip
    rows = []
    for when in r.periods:
        _, result = ask.report(Measure.HOURS, GroupBy.PROGRAM, when.start, when.end, program)
        t = result.totals
        words = when_words(when)
        people = plural(t.people, "person", "people")
        rows.append(
            AnswerRow(words[:1].upper() + words[1:], f"{hours_text(t.hours * 60)} by {people}")
        )
    first, second = r.periods
    spec = ask.spec(Measure.HOURS, GroupBy.PROGRAM, first.start, first.end, program)
    head = f"Hours {when_words(first)} and {when_words(second)}" + (
        f" for {program.value}." if program else "."
    )
    return head, rows, report_target(spec)


def coverage_rate(ask: AskContext, r: Reading, s: Session) -> Reply:
    """How well each program (or the one named) fills its places."""
    start, end, _ = ask.span(r, 90)
    program = ask.program(r)
    spec = ask.spec(Measure.PLACES, GroupBy.PROGRAM, start, end, program)
    result = ask.reports.run(spec)
    rows = [AnswerRow(x.label, f"{x.cells[4]} places filled") for x in result.rows]
    return f"{result.headline}.", rows, report_target(spec)

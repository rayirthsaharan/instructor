"""Ask: answers about one person (hours, next shift, free or not) and about one shift."""

from __future__ import annotations

from datetime import datetime, time

from turnout.domain.formatting import (
    WEEKDAYS,
    format_clock_range,
    format_date,
    format_time,
    format_time_range,
    plural,
)
from turnout.domain.questions import Reading
from turnout.services.ask_context import (
    AskContext,
    Reply,
    day_bounds,
    days_of,
    free_at,
    when_words,
)
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session


def who_on_shift(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who is booked on a shift (the one on the asked day, or the next one with that title)."""
    entity = next((e for e in r.entities if e.kind == "shift"), None)
    shift = ask.env.shifts.get(entity.id) if entity and entity.id else None
    if shift is None:
        return "I could not find that shift.", [], None
    if r.when and r.when.start == r.when.end:
        lo, hi = datetime.combine(r.when.start, time.min), datetime.combine(r.when.start, time.max)
        same = [x for x in ask.env.shifts.between(lo, hi) if x.title == shift.title]
        shift = same[0] if same else shift
    rows = [
        AnswerRow(b.volunteer_name, b.role_name, Target("person", b.booking.volunteer_id))
        for b in ask.env.bookings.for_shift(shift.id)
    ]
    who = "No one" if not rows else plural(len(rows), "person", "people")
    return (
        f"{who} {'is' if len(rows) < 2 else 'are'} booked for {shift.title} "
        f"on {format_date(shift.starts_at)}.",
        rows,
        Target("coverage", shift.id, "Open this shift in Coverage"),
    )


def person_hours(ask: AskContext, r: Reading, s: Session) -> Reply:
    """One person's hours in a period."""
    person = ask.person(r)
    if person is None or person.id is None:
        return "Tell me whose hours you mean.", [], None
    start, end, label = ask.span(r, 3650)
    label = label if r.when else "so far"
    record = ask.reports.service_record(person.id, start, end)
    if record is None:
        return "I could not find that person.", [], None
    rows = [AnswerRow(f"{x.day_label}: {x.title}", x.hours_label) for x in record.rows]
    return (
        f"{person.value} logged {record.total_label} {label}.",
        rows,
        Target("person", person.id, "Open their page"),
    )


def person_next_shift(ask: AskContext, r: Reading, s: Session) -> Reply:
    """One person's next shift."""
    person = ask.person(r)
    if person is None or person.id is None:
        return "Tell me whose shift you mean.", [], None
    nxt = ask.env.bookings.next_by_person(ask.env.clock.now()).get(person.id)
    first = person.value.split(" ")[0]
    page = Target("person", person.id, "Open their page")
    if nxt is None:
        return f"{first} has no coming shifts.", [], page
    when = format_time_range(nxt.shift.starts_at, nxt.shift.ends_at)
    return (
        f"{first}'s next shift is {format_date(nxt.shift.starts_at)}, "
        f"{format_time(nxt.shift.starts_at)}: {nxt.shift.title}.",
        [AnswerRow(nxt.shift.title, f"{when}, {nxt.role_name}", Target("coverage", nxt.shift.id))],
        page,
    )


def person_summary(ask: AskContext, r: Reading, s: Session) -> Reply:
    """A name on its own: hours so far, next shift and a link to the person's page."""
    hours = person_hours(ask, r, s)
    nxt = person_next_shift(ask, r, s)
    return f"{hours[0]} {nxt[0]}", nxt[1], hours[2]


def person_free(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Is Daniel free on Saturday?': yes or no, the free time on record, and any booking."""
    person = ask.person(r)
    p = ask.env.people.get(person.id) if person and person.id is not None else None
    if p is None:
        return "I could not find that person.", [], None
    page = Target("person", p.id, "Open their page")
    times = [AnswerRow(WEEKDAYS[a.weekday] + "s", format_clock_range(a.start, a.end))
             for a in sorted(p.availability, key=lambda a: (a.weekday, a.start))]  # fmt: skip
    if r.when is None:
        head = f"{p.name} has free time on record for {plural(len(times), 'day')} a week."
        return head if times else f"{p.name} has no free time on record.", times, page
    days = days_of(r.when, r.when.start, r.when.end)
    booked = []
    for day in days:
        lo, hi = day_bounds(day, r.when.part)
        booked += [b for b in ask.env.bookings.live_for_volunteer(p.id)
                   if b.shift.starts_at < hi and b.shift.ends_at > lo]  # fmt: skip
    asked = {d.weekday() for d in days}
    rows = [t for t, a in zip(times, sorted(p.availability, key=lambda a: (a.weekday, a.start)),
                              strict=True) if a.weekday in asked]  # fmt: skip
    rows += [AnswerRow(f"Booked: {b.shift.title}", f"{format_date(b.shift.starts_at)}, "
                       f"{format_time(b.shift.starts_at)}", Target("coverage", b.shift.id))
             for b in booked]  # fmt: skip
    words = when_words(r.when)
    me = s.volunteer_id == p.id
    who, has, is_ = ("You", "have", "are") if me else (p.name, "has", "is")
    if not free_at(p, r.when):
        return f"No. {who} {has} no free time on record {words}.", rows, page
    if booked:
        return f"{who} {is_} usually free {words}, but {is_} already booked then.", rows, page
    return f"Yes. {who} {is_} usually free {words} and {is_} not booked then.", rows, page


def person_booked(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Is Maya working on Saturday?': yes with the shifts, or no."""
    person = ask.person(r)
    if person is None or person.id is None:
        return "I could not find that person.", [], None
    start, end, label = ask.span(r, 7, forward=True)
    found = []
    for day in days_of(r.when, start, end):
        lo, hi = day_bounds(day, r.when.part if r.when else "")
        found += [b for b in ask.env.bookings.live_for_volunteer(person.id)
                  if b.shift.starts_at < hi and b.shift.ends_at > lo]  # fmt: skip
    rows = [AnswerRow(f"{format_date(b.shift.starts_at)}: {b.shift.title}",
                      f"{format_time(b.shift.starts_at)}, {b.role_name}",
                      Target("coverage", b.shift.id)) for b in found]  # fmt: skip
    page = Target("person", person.id, "Open their page")
    who, are = ("You", "are") if s.volunteer_id == person.id else (person.value, "is")
    if not rows:
        return f"No. {who} {are} not booked {label}.", [], page
    return f"Yes. {who} {are} booked {label}: {plural(len(rows), 'shift')}.", rows, page

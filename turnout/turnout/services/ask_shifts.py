"""Ask: answers about shifts to come (short, open, who is working, who to ask) and one program."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from turnout.domain.formatting import format_date, format_time, hours_text, join_words, plural
from turnout.domain.models import ShiftStatus, VolunteerStatus
from turnout.domain.question_intents import Intent
from turnout.domain.questions import Entity, Reading, tokenize
from turnout.domain.report_math import GroupBy, Measure
from turnout.services.ask_context import AskContext, Reply, when_words
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.views import ShiftCard
from turnout.services.volunteer_views import Session

_TO_GO = {"need", "left", "remaining", "still", "until", "more", "reach", "far", "close", "go"}


def _cards(ask: AskContext, r: Reading, start: date, end: date) -> list[ShiftCard]:
    """Open shifts in the days asked (only the named days, of one program when named)."""
    program = ask.program(r)
    cards = ask.shifts.cards_between(
        datetime.combine(start, time.min), datetime.combine(end + timedelta(days=1), time.min)
    )
    return [c for c in cards if (not program or c.program_id == program.id)
            and (r.when is None or r.when.covers(c.starts_at.date()))
            and c.status is not ShiftStatus.CANCELLED]  # fmt: skip


def _short(cards: list[ShiftCard]) -> list[ShiftCard]:
    """Open shifts that still have open places."""
    return [c for c in cards if c.status is ShiftStatus.OPEN and c.open_places]


def _short_row(c: ShiftCard) -> AnswerRow:
    roles = join_words([f"{x.name} {x.open}" for x in c.roles if x.open])
    places = plural(c.open_places, "place")
    return AnswerRow(f"{c.date_label}: {c.title}", f"{places} open: {roles}",
                     Target("coverage", c.shift_id))  # fmt: skip


def _what(program: Entity | None) -> str:
    return f"{program.value} shift" if program else "shift"


def short_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Which shifts have open places (in one program when the question names one)."""
    start, end, label = ask.span(r, 7, forward=True)
    role = next((e.value for e in r.entities if e.kind == "role"), "")
    if role:  # "do we have enough drivers for Saturday": that role's places only
        lines = [(c, x) for c in _cards(ask, r, start, end) for x in c.roles if x.name == role]
        rows = [AnswerRow(f"{c.date_label}: {c.title}", f"{x.filled} of {x.needed} {role} places "
                          "filled", Target("coverage", c.shift_id)) for c, x in lines]  # fmt: skip
        open_ = sum(x.open for _, x in lines)
        if not lines:
            return (
                f"No shift needs a {role} {label}.",
                [],
                Target("coverage", None, "Open Coverage"),
            )
        if not open_:
            return (
                f"Yes. Every {role} place is filled {label}.",
                rows,
                Target("coverage", None, "Open Coverage"),
            )
        return (f"No. {plural(open_, f'{role} place')} still {'needs' if open_ == 1 else 'need'} "
                f"someone {label}.", rows, Target("coverage", None, "Open Coverage"))  # fmt: skip
    rows = [_short_row(c) for c in _short(_cards(ask, r, start, end))]
    shift, one = _what(ask.program(r)), len(rows) == 1
    if r.intent is Intent.OPEN_SHIFTS:
        head = (f"{plural(len(rows), shift)} {'has' if one else 'have'} open places {label}."
                if rows else f"No {shift} has open places {label}.")  # fmt: skip
    else:
        short = _short(_cards(ask, r, start, end))
        places = sum(c.open_places for c in short)
        head = (f"{plural(len(rows), shift)} {'is' if one else 'are'} short {label}, with "
                f"{plural(places, 'open place')}."
                if rows else f"No {shift} is short {label}.")  # fmt: skip
        if rows and {"hour", "hours"} & set(tokenize(r.text)):  # "how many hours are left to fill"
            minutes = sum(c.open_places * (c.ends_at - c.starts_at).seconds // 60 for c in short)
            head = head[:-1] + f", about {hours_text(minutes)} of volunteer time."
    return head, rows, Target("coverage", None, "Open Coverage")


def open_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Open shifts. A volunteer gets only what their Find a shift would offer them."""
    if s.is_coordinator:
        return short_shifts(ask, r, s)
    start, end, label = ask.span(r, 7, forward=True)
    program = ask.program(r)
    rows: list[AnswerRow] = []
    hidden: list[str] = []
    monday = start - timedelta(days=start.weekday())
    while monday <= end and len(hidden) < 6:
        week = ask.volunteer.home(s, monday)
        for x in week.suggestions if week else ():
            shift = ask.env.shifts.get(x.shift_id)
            day = shift.starts_at.date() if shift else start
            if not start <= day <= end or (r.when and not r.when.covers(day)):
                continue
            if program and shift and shift.program_id != program.id:
                continue
            rows.append(
                AnswerRow(f"{x.date_label}: {x.heading}", f"{x.time_label}. {x.place_line}")
            )
        if week and week.hidden_text:
            hidden.append(week.hidden_text)
        monday += timedelta(days=7)
    one = len(rows) == 1
    head = (f"{plural(len(rows), 'shift')} {'suits' if one else 'suit'} you {label}."
            if rows else f"No open shift suits you {label}.")  # fmt: skip
    rows += [AnswerRow(h) for h in dict.fromkeys(hidden)]
    return head, rows, Target("find_a_shift", None, "Open Find a shift")


def who_to_ask(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Who should I ask for Saturday?': the short places then, and the best match for each."""
    start, end, label = ask.span(r, 7, forward=True)
    wanted = {e.value for e in r.entities if e.kind in ("certificate", "skill")}
    rows = []
    for c in _short(_cards(ask, r, start, end)):
        for role in c.roles:
            if not role.open or (wanted and not wanted & {role.certificate, role.name}):
                continue
            listing = ask.matching.who_to_ask(role.role_id)
            best = listing.matches[0] if listing and listing.matches else None
            ask_who = f"ask {best.name} ({best.score})" if best else "no one fits"
            rows.append(AnswerRow(f"{c.date_label}: {c.title}, {role.name}",
                                  f"{plural(role.open, 'place')} open; {ask_who}",
                                  Target("coverage", c.shift_id)))  # fmt: skip
    if not rows:
        return f"No places need filling {label}.", [], Target("coverage", None, "Open Coverage")
    head = (f"{plural(len(rows), 'role')} {'needs' if len(rows) == 1 else 'need'} people {label}. "
            "Open a shift in Coverage to see everyone who fits.")  # fmt: skip
    return head, rows, rows[0].target


def who_working(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Who is working on Thursday?': everyone booked on shifts in the time asked.

    With "not" ("who isn't coming on Saturday", "who has no shifts booked"): the active people
    with no booking then (in the next 30 days when no time is given).
    """
    start, end, label = ask.span(r, 30 if r.negated else 1, forward=True)
    rows = []
    for c in _cards(ask, r, start, end):
        for b in ask.env.bookings.for_shift(c.shift_id):
            rows.append(AnswerRow(b.volunteer_name, f"{c.date_label}: {c.title}, {b.role_name}",
                                  Target("person", b.booking.volunteer_id)))  # fmt: skip
    people = len({x.title for x in rows})
    if r.negated:
        booked = {x.target.item_id for x in rows if x.target}
        free = [AnswerRow(p.name, p.area, Target("person", p.id)) for p in ask.env.people.all()
                if p.status is VolunteerStatus.ACTIVE and p.id not in booked]  # fmt: skip
        who = plural(len(free), "active volunteer")
        return (
            f"{who} {'has' if len(free) == 1 else 'have'} no shift booked {label}.",
            free,
            Target("people", None, "Open People"),
        )
    if not rows:
        return f"No one is booked {label}.", [], Target("coverage", None, "Open Coverage")
    who = plural(people, "person", "people")
    return (
        f"{who} {'is' if people == 1 else 'are'} booked {label}.",
        rows,
        Target("coverage", None, "Open Coverage"),
    )


def shift_list(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Shifts next month' or a day on its own: the shifts then, and how full each is."""
    if not s.is_coordinator:
        return open_shifts(ask, r, s)
    start, end, label = ask.span(r, 7, forward=True)
    cards = _cards(ask, r, start, end)
    rows = [AnswerRow(f"{c.date_label}: {c.title}", f"{c.time_label}. {c.status_label}",
                      Target("coverage", c.shift_id)) for c in cards]  # fmt: skip
    shift = _what(ask.program(r))
    head = (f"{plural(len(rows), shift)} {label}; {len(_short(cards))} still need people."
            if rows else f"No {shift}s {label}.")  # fmt: skip
    return head, rows, Target("coverage", None, "Open Coverage")


def program_summary(ask: AskContext, r: Reading, s: Session) -> Reply:
    """A program on its own: hours in the last 90 days and its shifts in the next two weeks.

    With a time in the past ("how did Tutoring do in February"): hours and places filled then.
    """
    program = ask.program(r)
    if program is None:
        return "Tell me which program you mean.", [], None
    today = ask.today()
    if r.when is not None and r.when.end < today:
        start, end, label = ask.span(r, 30)
        _, hours = ask.report(Measure.HOURS, GroupBy.PROGRAM, start, end, program)
        _, places = ask.report(Measure.PLACES, GroupBy.PROGRAM, start, end, program)
        t = hours.totals
        return (f"{program.value} {label}: {hours_text(t.hours * 60)} by "
                f"{plural(t.people, 'person', 'people')}, {plural(t.places_filled, 'place')} "
                "filled.", [], Target("programs", program.id, "Open Programs"))  # fmt: skip
    start, end = (r.when.start, r.when.end) if r.when else (today, today + timedelta(days=13))
    cards = _cards(ask, r, start, end)
    _, result = ask.report(
        Measure.HOURS, GroupBy.PROGRAM, today - timedelta(days=90), today, program
    )
    rows = [_short_row(c) if c.open_places else AnswerRow(f"{c.date_label}: {c.title}",
            c.status_label, Target("coverage", c.shift_id)) for c in cards]  # fmt: skip
    if r.when is not None:  # "is Food pantry covered on Thursday"
        short = len(_short(cards))
        state = "all covered" if not short else f"{short} short"
        head = f"{program.value} {when_words(r.when)}: {plural(len(cards), 'shift')}, {state}."
        return head, rows, Target("programs", program.id, "Open Programs")
    span = f"from {format_date(start)} to {format_date(end)}"
    head = (f"{program.value}: {hours_text(result.totals.hours * 60)} in the last 90 days; "
            f"{plural(len(cards), 'shift')} {span}, {len(_short(cards))} short.")  # fmt: skip
    return head, rows, Target("programs", program.id, "Open Programs")


def my_hours(ask: AskContext, r: Reading, s: Session) -> Reply:
    """The signed-in volunteer's hours, and how many are left to a goal (theirs or one typed)."""
    if s.volunteer_id is None:
        return "Hours belong to volunteers. Sign in as a volunteer to see yours.", [], None
    if r.when is not None:  # "how many hours did I do last month"
        start, end, label = ask.span(r, 30)
        part = ask.reports.service_record(s.volunteer_id, start, end)
        assert part is not None
        rows = [AnswerRow(f"{x.day_label}: {x.title}", x.hours_label) for x in part.rows[-8:]]
        return (
            f"You logged {part.total_label} {label}.",
            rows,
            Target("my_hours", None, "Open My hours"),
        )
    record = ask.reports.service_record(s.volunteer_id)
    assert record is not None
    me = ask.env.people.get(s.volunteer_id)
    goal = me.goal_hours if me else None
    stats = ask.env.people.stats().get(s.volunteer_id)
    done = stats.minutes / 60 if stats else 0.0
    rows = [AnswerRow(f"{x.day_label}: {x.title}", x.hours_label) for x in record.rows[-5:]]
    if r.number:
        left = max(r.number - done, 0)
        tail = (
            f"; {hours_text(left * 60)} more to reach {r.number}."
            if left
            else (f", so you have reached {r.number}.")
        )
    elif goal and _TO_GO & set(tokenize(r.text)):  # "hours I still need for my goal"
        left = max(goal - done, 0)
        more = f"{hours_text(left * 60)} to go" if left else "you have reached it"
        tail = f", and your goal is {goal:g} hours: {more}."
    elif goal:
        tail = f", and your goal is {goal:g} hours."
    else:
        tail = "."
    return f"You have {record.total_label}{tail}", rows, Target("my_hours", None, "Open My hours")


def my_next_shift(ask: AskContext, r: Reading, s: Session) -> Reply:
    """The signed-in volunteer's next shift."""
    if s.volunteer_id is None:
        return "Shifts belong to volunteers. Sign in as a volunteer to see yours.", [], None
    nxt = ask.env.bookings.next_by_person(ask.env.clock.now()).get(s.volunteer_id)
    if nxt is None:
        return ("You have no coming shifts. Find one that suits you.", [],
                Target("find_a_shift", None, "Open Find a shift"))  # fmt: skip
    return (f"Your next shift is {format_date(nxt.shift.starts_at)}, "
            f"{format_time(nxt.shift.starts_at)}: {nxt.shift.title} at {nxt.shift.place}.",
            [AnswerRow(nxt.shift.title, f"{nxt.shift.place}, {nxt.role_name}")],
            Target("my_schedule", None, "Open My schedule"))  # fmt: skip


def help(ask: AskContext, r: Reading, s: Session) -> Reply:
    """A how-to answer: the help topic the reading step picked (already limited to the role)."""
    topic = r.topic
    if topic is None:
        return "Open Help to search the guides.", [], Target("help", None, "Open Help")
    return (
        topic.title + ".",
        [AnswerRow(topic.answer)],
        Target(topic.screen, None, "Open this screen"),
    )

"""Ask: facts about one person, one shift, and applicants missing a check.

The person facts: came, missed, certificates, skills, age, contact.

A volunteer asking about themself ("did I miss any shifts") gets the same answers, worded
with "You" (`subject`). Contact details are never printed: the answer links to the record.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from turnout.domain.formatting import MONTHS, format_date, format_time_range, join_words, plural
from turnout.domain.models import STEP_LABELS, BookingStatus, VolunteerStatus
from turnout.domain.questions import Entity, Reading, tokenize
from turnout.services.ask_context import AskContext, Reply, when_words
from turnout.services.ask_people import age_on
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session


def subject(s: Session, person: Entity) -> tuple[str, bool]:
    """('You', True) when volunteers ask about themselves, else (their name, False)."""
    return ("You", True) if s.volunteer_id == person.id else (person.value, False)


_WHEN = {"when", "expire", "expires", "expiring", "until", "end", "ends"}


def long_date(day: date) -> str:
    """April 20, 2027."""
    return f"{MONTHS[day.month - 1]} {day.day}, {day.year}"


def _cert(name: str) -> str:
    return name if "certificate" in name.lower() else f"{name} certificate"


def _person(ask: AskContext, r: Reading) -> Entity:
    found = ask.person(r)
    assert found is not None and found.id is not None  # the intent needs a person
    return found


def _page(s: Session, person: Entity) -> Target:
    if s.volunteer_id == person.id:
        return Target("my_hours", None, "Open My hours")
    return Target("person", person.id, "Open their page")


def _history(
    ask: AskContext, r: Reading, person: Entity, status: BookingStatus
) -> tuple[str, list[AnswerRow], int, int]:
    """(label, rows, shifts booked, shifts with this status) in the time asked or last 90 days."""
    start, end, label = ask.span(r, 90)
    facts = [f for f in ask.env.reports.facts(start, end) if f.volunteer_id == person.id
             and (r.when is None or r.when.covers(f.day))]  # fmt: skip
    hits = [f for f in facts if f.status is status]
    titles = {f.shift_id: getattr(ask.env.shifts.get(f.shift_id), "title", "") for f in hits}
    rows = [AnswerRow(format_date(f.day), titles[f.shift_id]) for f in hits]
    return label, rows, len(facts), len(hits)


def person_attended(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Did Maya come last Saturday?', 'has Uma been coming', 'how many shifts have I done'."""
    person = _person(ask, r)
    who, me = subject(s, person)
    label, rows, facts, hits = _history(ask, r, person, BookingStatus.ATTENDED)
    if r.when is not None and r.when.start == r.when.end:
        if hits:
            return f"Yes. {who} came {label}.", rows, _page(s, person)
        if facts:
            was = "were" if me else "was"
            return f"No. {who} {was} booked {label} but did not come.", [], _page(s, person)
        return f"No. {who} had no shift {label}.", [], _page(s, person)
    stats = ask.env.people.stats().get(person.id)  # type: ignore[arg-type]
    last = stats.last_served if stats else None
    tail = f" The last time was {format_date(last)}." if last else " There is no shift on record."
    if not hits:
        return f"No. {who} came to no shifts {label}.{tail}", [], _page(s, person)
    return (f"{who} came to {plural(hits, 'shift')} {label}.{tail}", rows[-8:],
            _page(s, person))  # fmt: skip


def person_missed(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'How many shifts did Daniel miss?', 'did I miss any shifts'."""
    person = _person(ask, r)
    who, _ = subject(s, person)
    label, rows, _, hits = _history(ask, r, person, BookingStatus.NO_SHOW)
    if not hits:
        return f"{who} missed no shifts {label}.", [], _page(s, person)
    return f"{who} missed {plural(hits, 'shift')} {label}.", rows, _page(s, person)


def person_certificates(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Does Daniel have a Driver certificate?', 'can I drive', 'when does Oscar's expire'."""
    person = _person(ask, r)
    p = ask.env.people.get(person.id)  # type: ignore[arg-type]
    assert p is not None
    who, me = subject(s, person)
    today, page = ask.today(), _page(s, person)
    wanted = [e.value for e in r.entities if e.kind == "certificate"]
    certs = [c for c in p.certificates if not wanted or c.type in wanted]
    rows = [AnswerRow(c.type, ("Valid until " if c.valid_on(today) else "Ended ")
                      + long_date(c.expires_on)) for c in certs]  # fmt: skip
    has = "have" if me else "has"
    if not wanted:
        if not certs:
            return f"{who} {has} no certificates on record.", [], page
        if _WHEN & set(tokenize(r.text)):  # "when does Daniel's certificate expire"
            whose = "Your" if me else f"{who}'s"
            ends = join_words([f"{_cert(c.type)} {'ends' if c.expires_on >= today else 'ended'} "
                               f"on {long_date(c.expires_on)}" for c in certs])  # fmt: skip
            return f"{whose} {ends}.", rows, page
        return f"{who} {has} {plural(len(certs), 'certificate')} on record.", rows, page
    name, whose = _cert(wanted[0]), "Your" if me else f"{who}'s"
    last = max((c.expires_on for c in certs), default=None)
    if last and _WHEN & set(tokenize(r.text)):  # "when does Oscar's first aid expire"
        return (
            f"{whose} {name} {'ends' if last >= today else 'ended'} on {long_date(last)}.",
            rows,
            page,
        )
    if p.has_certificate(wanted[0], today):
        until = max(c.expires_on for c in certs if c.valid_on(today))
        return f"Yes. {who} {has} a valid {name}, until {long_date(until)}.", rows, page
    if last:
        return f"No. {whose} {name} ended on {long_date(last)}.", rows, page
    return f"No. {who} {'do' if me else 'does'} not have a {name}.", [], page


def person_skills(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Does Maya speak Spanish?', 'what skills does Maya have'."""
    person = _person(ask, r)
    p = ask.env.people.get(person.id)  # type: ignore[arg-type]
    assert p is not None
    who, me = subject(s, person)
    wanted = [e.value for e in r.entities if e.kind == "skill"]
    rows = [AnswerRow(x) for x in sorted(p.skills)]
    if wanted:
        yes = [w for w in wanted if w in p.skills]
        if len(yes) == len(wanted):
            return (
                f"Yes. {who} {'have' if me else 'has'} the skill {join_words(wanted)}.",
                rows,
                _page(s, person),
            )
        return (f"No. {who} {'do' if me else 'does'} not have the skill "
                f"{join_words([w for w in wanted if w not in yes])}.", rows,
                _page(s, person))  # fmt: skip
    if not rows:
        return f"{who} {'have' if me else 'has'} no skills on record.", [], _page(s, person)
    return (
        f"{who} {'have' if me else 'has'} {plural(len(rows), 'skill')} on record.",
        rows,
        _page(s, person),
    )


def person_age(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'How old is Daniel?' (coordinators, or a volunteer about themself)."""
    person = _person(ask, r)
    p = ask.env.people.get(person.id)  # type: ignore[arg-type]
    assert p is not None
    who, me = subject(s, person)
    return f"{who} {'are' if me else 'is'} {age_on(p, ask.today())}.", [], _page(s, person)


def person_contact(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Contact details stay on the person's record; Ask links to it instead of printing them."""
    person = _person(ask, r)
    return (f"{person.value}'s phone, email and emergency contact are on their page in People.",
            [], Target("person", person.id, "Open their page"))  # fmt: skip


def shift_details(ask: AskContext, r: Reading, s: Session) -> Reply:
    """When, where, what time, and how full: the shift on the day asked, or its next one."""
    entity = next(e for e in r.entities if e.kind == "shift")
    now = ask.env.clock.now()
    start, end = (
        (r.when.start, r.when.end) if r.when else (now.date(), now.date() + timedelta(days=60))
    )
    cards = [c for c in ask.shifts.cards_between(datetime.combine(start, time.min),
             datetime.combine(end + timedelta(days=1), time.min))
             if c.title == entity.value and (r.when is not None or c.ends_at >= now)]  # fmt: skip
    if not cards:
        at = when_words(r.when) if r.when else "in the next 60 days"
        return f"There is no {entity.value} shift {at}.", [], None
    c = cards[0]
    role = next((e.value for e in r.entities if e.kind == "role"), "")
    rows = [AnswerRow(x.name, f"{x.filled} of {x.needed} filled") for x in c.roles
            if not role or x.name == role]  # fmt: skip
    head = f"{c.title}: {c.date_label}, {format_time_range(c.starts_at, c.ends_at)}, at {c.place}."
    if role:
        line = next((x for x in c.roles if x.name == role), None)
        if line is None:
            head += f" It has no {role} places."
        else:
            head += (f" Its {role} places are all filled." if not line.open
                     else f" It still needs {line.open} more "
                     f"{role}{'s' if line.open > 1 else ''}.")  # fmt: skip
    else:
        head += (
            " All places are filled."
            if not c.open_places
            else (f" {plural(c.open_places, 'place')} still open.")
        )
    return head, rows, Target("coverage", c.shift_id, "Open this shift in Coverage")


def step_missing(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'Who still needs a background check?': applicants who have not finished that check."""
    label = next(e.value for e in r.entities if e.kind == "step")
    step = next(k for k, v in STEP_LABELS.items() if v == label)
    rows = [AnswerRow(p.name, "Applicant", Target("person", p.id)) for p in ask.env.people.all()
            if p.status is VolunteerStatus.APPLICANT and p.archived_at is None
            and step not in p.steps_done]  # fmt: skip
    if not rows:
        return (
            f"Every applicant has done the {label.lower()}.",
            [],
            Target("people", None, "Open applicants"),
        )
    one = len(rows) == 1
    return (f"{plural(len(rows), 'applicant')} still {'needs' if one else 'need'} the "
            f"{label.lower()}.", rows, Target("people", None, "Open applicants"))  # fmt: skip

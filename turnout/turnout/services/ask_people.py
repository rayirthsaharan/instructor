"""Ask: answers about people (who has a skill, who is free, hours, applicants, at-risk)."""

from __future__ import annotations

from datetime import datetime, time, timedelta

from turnout.domain.formatting import (
    format_date,
    format_time,
    format_time_range,
    hours_text,
    plural,
)
from turnout.domain.models import BookingStatus, Volunteer, VolunteerStatus
from turnout.domain.questions import PART_HOURS, Entity, Reading, TimeSpec
from turnout.services.ask_context import AskContext, Reply, when_words
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session


def _people_with(ask: AskContext, reading: Reading, kind: str) -> Reply:
    """People who hold a certificate or skill and are free at the asked time."""
    wanted = next((e for e in reading.entities if e.kind == kind), None)
    when = reading.when
    today = ask.env.clock.today()
    day = when.start if when else today
    snapped = _snap(ask, wanted, when) if wanted else None
    if snapped:
        listing = ask.matching.who_to_ask(snapped[1])
        if listing:
            rows = [
                AnswerRow(
                    m.name,
                    f"{m.score}, {m.summary.split('.')[0].lower()}",
                    Target("person", m.volunteer_id),
                )
                for m in listing.matches
            ]
            return (
                _headline(len(rows), kind, wanted, when),
                rows,
                Target("coverage", snapped[0], "Open this shift in Coverage"),
            )
    stats = ask.env.people.stats()
    found = []
    for p in ask.env.people.all():
        if p.status is not VolunteerStatus.ACTIVE:
            continue
        if wanted and not (
            p.has_certificate(wanted.value, day)
            if kind == "certificate"
            else wanted.value in p.skills
        ):
            continue
        if not _free_for(p, when):
            continue
        found.append(p)
    rows = []
    for p in found:
        s = stats.get(p.id)
        history = f"attended {s.attended} of {s.attended + s.no_shows}" if s else "new"
        rows.append(AnswerRow(p.name, history.capitalize(), Target("person", p.id)))
    return (
        _headline(len(rows), kind, wanted, when),
        rows,
        Target("people", None, "Open People"),
    )


def _headline(count: int, kind: str, wanted: Entity | None, when: TimeSpec | None) -> str:
    """The headline for who has a certificate or skill, and is free at the asked time.

    Says "No one" for none and "1 person ... is" for one, so it reads well for any count.
    Example: 3 people with a Driver certificate are free on Saturday morning, April 17.
    """
    what = "volunteers"
    if wanted is not None:
        what = f"a {wanted.value}" if kind == "certificate" else f"the skill {wanted.value}"
    if when is None:
        if count == 0:
            return f"No one has {what}."
        return f"{plural(count, 'person', 'people')} {'has' if count == 1 else 'have'} {what}."
    who = "No one" if count == 0 else plural(count, "person", "people")
    return f"{who} with {what} {'is' if count < 2 else 'are'} free {when_words(when)}."


def _snap(ask: AskContext, wanted: Entity, when: TimeSpec | None) -> tuple[int, int] | None:
    """Find the shift at the asked time that has a role needing the certificate or skill."""
    if when is None or when.start != when.end:
        return None
    lo, hi = PART_HOURS.get(when.part, (0, 24))
    start = datetime.combine(when.start, time(lo))
    end = datetime.combine(when.start, time.min) + timedelta(hours=hi)
    for shift in ask.env.shifts.between(start, end):
        for role in ask.env.shifts.roles([shift.id]).get(shift.id, []):
            if wanted.value in (
                role.certificate_type,
                *role.required_skills,
                *role.preferred_skills,
            ):
                return shift.id, role.id
    return None


def _free_for(p: Volunteer, when: TimeSpec | None) -> bool:
    """Does the person's availability overlap the asked time (any day in the span)?"""
    if when is None:
        return True
    lo, hi = PART_HOURS.get(when.part, (0, 24))
    days = {
        (when.start + timedelta(days=i)).weekday()
        for i in range(min((when.end - when.start).days + 1, 14))
    }
    return any(
        a.weekday in days
        and a.start < time(min(hi, 23), 59 if hi >= 24 else 0)
        and a.end > time(lo)
        for a in p.availability
    )


def people_by_certificate(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who has a certificate."""
    return _people_with(ask, r, "certificate")


def people_by_skill(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who has a skill."""
    return _people_with(ask, r, "skill")


def people_free(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who is free at a time."""
    people = [
        p
        for p in ask.env.people.all()
        if p.status is VolunteerStatus.ACTIVE and _free_for(p, r.when)
    ]
    rows = [AnswerRow(p.name, "", Target("person", p.id)) for p in people]
    when = f" {when_words(r.when)}" if r.when else ""
    who = "No one" if not rows else plural(len(rows), "person", "people")
    return (
        f"{who} {'is' if len(rows) < 2 else 'are'} free{when}.",
        rows,
        Target("people", None, "Open People"),
    )


def who_on_shift(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who is booked on a shift."""
    entity = next((e for e in r.entities if e.kind == "shift"), None)
    shift = ask.env.shifts.get(entity.id) if entity and entity.id else None
    if shift is None:
        return "I could not find that shift.", [], None
    if r.when and r.when.start == r.when.end:
        lo, hi = (
            datetime.combine(r.when.start, time.min),
            datetime.combine(r.when.start, time.max),
        )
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
    if nxt is None:
        return (
            f"{first} has no coming shifts.",
            [],
            Target("person", person.id, "Open their page"),
        )
    return (
        f"{first}'s next shift is {format_date(nxt.shift.starts_at)}, "
        f"{format_time(nxt.shift.starts_at)}: {nxt.shift.title}.",
        [
            AnswerRow(
                nxt.shift.title,
                f"{format_time_range(nxt.shift.starts_at, nxt.shift.ends_at)}, {nxt.role_name}",
                Target("coverage", nxt.shift.id),
            )
        ],
        Target("person", person.id, "Open their page"),
    )


def missed_shifts(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Who missed shifts in a period."""
    start, end, label = ask.span(r, 90)
    counts: dict[str, int] = {}
    for f in ask.env.reports.facts(start, end):
        if f.status is BookingStatus.NO_SHOW:
            counts[f.volunteer_name] = counts.get(f.volunteer_name, 0) + 1
    ordered = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    rows = [AnswerRow(n, plural(c, "missed shift")) for n, c in ordered]
    head = (
        f"{plural(len(rows), 'person', 'people')} missed shifts {label}."
        if rows
        else f"No one missed a shift {label}."
    )
    return head, rows, Target("reports", None, "Open Reports")


def top_volunteers(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Volunteers with the most hours."""
    start, end, label = ask.span(r, 90)
    totals: dict[str, int] = {}
    for f in ask.env.reports.facts(start, end):
        if f.status is BookingStatus.ATTENDED:
            totals[f.volunteer_name] = totals.get(f.volunteer_name, 0) + f.minutes
    ordered = sorted(totals.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    rows = [AnswerRow(n, hours_text(m)) for n, m in ordered]
    head = (
        f"Top volunteers {label}: {rows[0].title} with {rows[0].detail}."
        if rows
        else f"No hours were recorded {label}."
    )
    return head, rows, Target("reports", None, "Open Reports")


def volunteer_count(ask: AskContext, r: Reading, s: Session) -> Reply:
    """How many volunteers there are."""
    people = ask.env.people.all()
    active = sum(1 for p in people if p.status is VolunteerStatus.ACTIVE)
    applicants = sum(1 for p in people if p.status is VolunteerStatus.APPLICANT)
    return (
        f"{plural(active, 'active volunteer') if active else 'No active volunteers'} and "
        f"{plural(applicants, 'applicant') if applicants else 'no applicants'} waiting.",
        [],
        Target("people", None, "Open People"),
    )


def applicants_waiting(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Applicants waiting."""
    cards = [c for col in ask.recruiting.board().columns for c in col.cards]
    rows = [
        AnswerRow(
            c.name,
            f"{c.stage.value.capitalize()}. {c.next_step}.",
            Target("person", c.volunteer_id),
        )
        for c in cards
    ]
    head = (
        f"{plural(len(rows), 'applicant')} {'is' if len(rows) == 1 else 'are'} waiting."
        if rows
        else "No applicants are waiting."
    )
    return head, rows, Target("people", None, "Open applicants")


def expiring_certificates(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Certificates ending soon."""
    found = ask.recruiting.expiring_certificates()
    rows = [
        AnswerRow(
            f"{e.name}: {e.cert_type}",
            f"Ends {e.expires_label} ({plural(e.days_left, 'day')})",
            Target("person", e.volunteer_id),
        )
        for e in found
    ]
    head = (
        f"{plural(len(rows), 'certificate')} {'ends' if len(rows) == 1 else 'end'} in the "
        f"next 30 days."
        if rows
        else "No certificates end in the next 30 days."
    )
    return head, rows, Target("people", None, "Open People")


def at_risk(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Regulars who have gone quiet."""
    found = ask.recruiting.at_risk()
    rows = [AnswerRow(x.name, x.reason, Target("person", x.volunteer_id)) for x in found]
    head = (
        f"{plural(len(rows), 'regular volunteer')} {'has' if len(rows) == 1 else 'have'} gone "
        f"quiet."
        if rows
        else "No regular volunteers have gone quiet."
    )
    return head, rows, Target("people", None, "Open the at-risk list")

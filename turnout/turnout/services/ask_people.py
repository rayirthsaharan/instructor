"""Ask: lists of people who fit conditions (certificate, skill, area, age, free or not).

One function, `people_matching`, answers "who can drive", "who speaks Spanish but cannot
drive", "volunteers in Riverbend", "who is under 18" and "who isn't free on Saturday": each
named thing is a condition, and a "not" in front of it turns that one condition around.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta

from turnout.domain.formatting import join_words, plural
from turnout.domain.models import ShiftRole, Volunteer, VolunteerStatus
from turnout.domain.questions import Entity, Reading, TimeSpec
from turnout.services.ask_context import AskContext, Reply, day_bounds, free_at, when_words
from turnout.services.ask_views import AnswerRow, Target
from turnout.services.volunteer_views import Session

_CONDITIONS = ("certificate", "skill", "area", "age", "role")


def age_on(p: Volunteer, day: date) -> int:
    """Age in whole years on a day."""
    born = p.birth_date
    return day.year - born.year - ((day.month, day.day) < (born.month, born.day))


def role_rules(ask: AskContext, name: str) -> list[ShiftRole]:
    """The different ways a role is set up on shifts in the 60 days around today."""
    now = datetime.combine(ask.today(), time.min)
    shifts = ask.env.shifts.between(now - timedelta(days=60), now + timedelta(days=60))
    found = {}
    for roles in ask.env.shifts.roles({x.id for x in shifts}).values():
        for r in roles:
            if r.name == name:
                found[(r.certificate_type, r.required_skills, r.min_age)] = r
    return list(found.values())


def qualifies(p: Volunteer, rules: list[ShiftRole], day: date) -> bool:
    """Does the person meet the certificate, required skills and age of a role (any setup)?"""
    return any((not r.certificate_type or p.has_certificate(r.certificate_type, day))
               and r.required_skills <= p.skills and age_on(p, day) >= r.min_age
               for r in rules)  # fmt: skip


def _needs(rules: list[ShiftRole]) -> str:
    """What a role asks for, in words: 'a Driver certificate and age 18 or older'."""
    if not rules:
        return "nothing recorded"
    r = rules[0]
    parts = [f"a {r.certificate_type}"] if r.certificate_type else []
    parts += [f"the skill {x}" for x in sorted(r.required_skills)]
    parts += [f"age {r.min_age} or older"] if r.min_age else []
    return join_words(parts) if parts else "no certificate or skill"


def _holds(p: Volunteer, e: Entity, day: date, ages: tuple[int, int] | None,
           rules: dict[str, list[ShiftRole]] | None = None) -> bool:  # fmt: skip
    """Does the person meet one condition (before any "not")?"""
    if e.kind == "role":
        return qualifies(p, (rules or {}).get(e.value, []), day)
    if e.kind == "certificate":
        return p.has_certificate(e.value, day)
    if e.kind == "skill":
        return e.value in p.skills
    if e.kind == "area":
        return p.area == e.value
    low, high = ages or (0, 200)
    return low <= age_on(p, day) <= high


def _thing(e: Entity) -> str:
    """'a Driver certificate', 'a First aid certificate', 'the skill Spanish'."""
    if e.kind == "skill":
        return f"the skill {e.value}"
    return f"a {e.value}" if "certificate" in e.value.lower() else f"a {e.value} certificate"


def _clause(e: Entity, many: bool) -> str:
    """One condition as words after the subject: 'have a Driver certificate', 'live in ...'."""
    have, do, live, are = ("have", "do", "live", "are") if many else ("has", "does", "lives", "is")
    if e.kind in ("certificate", "skill"):
        return f"{do} not have {_thing(e)}" if e.negated else f"{have} {_thing(e)}"
    if e.kind == "area":
        return f"{do} not live in {e.value}" if e.negated else f"{live} in {e.value}"
    if e.kind == "role":
        return f"{are} {'not ' if e.negated else ''}qualified to be a {e.value}"
    return f"{are} not {e.value}" if e.negated else f"{are} {e.value}"


def _describe(wanted: Entity | list[Entity]) -> str:
    """'a Driver certificate', 'the skill Spanish', or both joined with 'and'."""
    items = wanted if isinstance(wanted, list) else [wanted]
    return join_words([_thing(e) for e in items]) if items else "volunteers"


def _headline(
    count: int, kind: str, wanted: Entity | list[Entity] | None, when: TimeSpec | None
) -> str:
    """Headline for who holds certificates or skills, and is free at the asked time.

    Example: 3 people with a Driver certificate are free on Saturday morning, April 17.
    `kind` is kept for callers that pass one entity; each entity carries its own kind.
    """
    what = _describe(wanted) if wanted else "volunteers"
    if when is None:
        if count == 0:
            return f"No one has {what}."
        return f"{plural(count, 'person', 'people')} {'has' if count == 1 else 'have'} {what}."
    who = "No one" if count == 0 else plural(count, "person", "people")
    return f"{who} with {what} {'is' if count < 2 else 'are'} free {when_words(when)}."


def _general_headline(count: int, conditions: list[Entity], when: TimeSpec | None,
                      not_free: bool) -> str:  # fmt: skip
    """Headline for any mix: '3 people have a Driver certificate and do not have the skill ...'."""
    many = count != 1
    clauses = [_clause(e, many) for e in conditions]
    if when is not None:
        are = "are" if many else "is"
        clauses.append(f"{are} {'not ' if not_free else ''}free {when_words(when)}")
    who = "No one" if count == 0 else plural(count, "person", "people")
    if count == 0:
        clauses = [_clause(e, False) for e in conditions]
        if when is not None:
            clauses.append(f"is {'not ' if not_free else ''}free {when_words(when)}")
    return f"{who} {join_words(clauses)}." if clauses else f"{who}."


def _snap(ask: AskContext, wanted: Entity, when: TimeSpec | None) -> tuple[int, int] | None:
    """The shift at the asked time with a role needing the certificate or skill, if any."""
    if when is None or when.start != when.end:
        return None
    start, end = day_bounds(when.start, when.part)
    for shift in ask.env.shifts.between(start, end):
        for role in ask.env.shifts.roles([shift.id]).get(shift.id, []):
            if wanted.value in (role.certificate_type, *role.required_skills,
                                *role.preferred_skills):  # fmt: skip
                return shift.id, role.id
    return None


def people_matching(ask: AskContext, r: Reading, s: Session) -> Reply:
    """Active people who meet every condition named, and are free (or not) at the asked time."""
    conditions = [e for e in r.entities if e.kind in _CONDITIONS]
    when = r.when
    day = when.start if when else ask.today()
    plain = [e for e in conditions if e.kind in ("certificate", "skill") and not e.negated]
    if len(plain) == 1 == len(conditions) and not r.negated:
        snapped = _snap(ask, plain[0], when)
        listing = ask.matching.who_to_ask(snapped[1]) if snapped else None
        if snapped and listing:
            rows = [
                AnswerRow(m.name, f"{m.score}, {m.summary.split('.')[0].lower()}",
                          Target("person", m.volunteer_id))
                for m in listing.matches
            ]  # fmt: skip
            return (_headline(len(rows), plain[0].kind, plain, when), rows,
                    Target("coverage", snapped[0], "Open this shift in Coverage"))  # fmt: skip
    stats = ask.env.people.stats()
    rules = {e.value: role_rules(ask, e.value) for e in conditions if e.kind == "role"}
    rows = []
    for p in ask.env.people.all():
        if p.status is not VolunteerStatus.ACTIVE:
            continue
        if any(_holds(p, e, day, r.age, rules) == e.negated for e in conditions):
            continue
        if when is not None and free_at(p, when) == r.negated:
            continue
        st = stats.get(p.id)
        detail = f"Attended {st.attended} of {st.attended + st.no_shows}" if st else "New"
        if r.age is not None:
            detail = f"Age {age_on(p, day)}"
        elif any(e.kind == "area" for e in conditions):
            detail = p.area
        rows.append(AnswerRow(p.name, detail, Target("person", p.id)))
    if not r.negated and conditions == plain and plain:
        headline = _headline(len(rows), "", plain, when)
    elif not conditions and not r.negated:
        who = "No one" if not rows else plural(len(rows), "person", "people")
        at = f" {when_words(when)}" if when else ""
        headline = f"{who} {'is' if len(rows) < 2 else 'are'} free{at}."
    else:
        headline = _general_headline(len(rows), conditions, when, r.negated)
    return headline, rows, Target("people", None, "Open People")


def role_people(ask: AskContext, r: Reading, s: Session) -> Reply:
    """'List all tutors': who is booked in that role soon, then who else qualifies for it.

    With a time ("who can tutor on Wednesday afternoon"), the people qualified and free then.
    """
    if r.when is not None:
        return people_matching(ask, r, s)
    role = next(e for e in r.entities if e.kind == "role")
    today = ask.today()
    rules = role_rules(ask, role.value)
    start = datetime.combine(today, time.min)
    booked: dict[int, str] = {}
    for shift in ask.env.shifts.between(start, start + timedelta(days=30)):
        for b in ask.env.bookings.for_shift(shift.id):
            if b.role_name == role.value and b.booking.volunteer_id not in booked:
                booked[b.booking.volunteer_id] = f"Booked as {role.value}: {shift.title}, " + (
                    f"{shift.starts_at:%b} {shift.starts_at.day}"
                )
    others = [e for e in r.entities if e.kind in ("area", "age")]
    rows: list[AnswerRow] = []
    extra = 0
    for p in ask.env.people.all():
        if p.status is not VolunteerStatus.ACTIVE:
            continue
        if any(_holds(p, e, today, r.age) == e.negated for e in others):
            continue
        if p.id in booked:
            rows.insert(0, AnswerRow(p.name, booked[p.id], Target("person", p.id)))
        elif qualifies(p, rules, today):
            extra += 1
            rows.append(AnswerRow(p.name, "Qualified, not booked", Target("person", p.id)))
    n = len(rows) - extra
    head = (f"{plural(n, 'person', 'people')} {'is' if n == 1 else 'are'} booked as {role.value} "
            f"in the next 30 days, and {extra} more {'is' if extra == 1 else 'are'} qualified "
            f"(a {role.value} needs {_needs(rules)}).")  # fmt: skip
    return head, rows, Target("people", None, "Open People")

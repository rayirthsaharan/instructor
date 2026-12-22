"""People list helpers: which people pass the filters, and the hint shown when none do."""

from __future__ import annotations

from turnout.domain.formatting import WEEKDAYS, plural
from turnout.domain.models import BookingStatus, Volunteer
from turnout.services.people_views import PeopleFilter


def booking_word(status: BookingStatus) -> str:
    """Plain word for a past booking."""
    return {"attended": "Attended", "no_show": "Did not come", "excused": "Excused"}.get(
        status.value, ""
    )


def matches(p: Volunteer, flt: PeopleFilter) -> bool:
    """True when the person passes every filter that is set."""
    if flt.statuses and p.status not in flt.statuses:
        return False
    if flt.skill and flt.skill.lower() not in {s.lower() for s in p.skills}:
        return False
    if flt.free_day is not None and not any(a.weekday == flt.free_day for a in p.availability):
        return False
    text = flt.text.strip().lower()
    if text:
        haystack = " ".join([p.name, p.email, p.area, *p.skills]).lower()
        return all(word in haystack for word in text.split())
    return True


def empty_hint(everyone: list[Volunteer], flt: PeopleFilter) -> str:
    """Example text: 'No one matches. Clear the Saturday filter to see 14 people.'."""
    options = [
        ("free_day", f"the {WEEKDAYS[flt.free_day]} filter" if flt.free_day is not None else ""),
        ("skill", f"the {flt.skill} filter"),
        ("statuses", "the status filter"),
        ("text", "the search"),
    ]
    for field_name, label in options:
        value = getattr(flt, field_name)
        if value in ("", None, ()):
            continue
        relaxed = PeopleFilter(**{**flt.__dict__, field_name: blank(field_name)})
        count = sum(1 for p in everyone if matches(p, relaxed))
        if count:
            return f"No one matches. Clear {label} to see {plural(count, 'person', 'people')}."
    return "No one matches. Add a person to get started." if not everyone else "No one matches."


def blank(field_name: str) -> object:
    """The 'no filter' value for a filter field."""
    return {"free_day": None, "statuses": (), "skill": "", "text": ""}[field_name]

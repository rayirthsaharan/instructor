"""Ask on the sample data: everyday phrasings, each answer checked against the raw data.

Also: what a declined answer says, and that every suggestion offered (to either role) is a
question Ask fully answers when clicked.
"""

from __future__ import annotations

from datetime import datetime, time, timedelta

import pytest

from turnout.domain.models import BookingStatus, VolunteerStatus
from turnout.services.app import AppContext
from turnout.services.ask import VOLUNTEER_SCREENS
from turnout.services.volunteer_views import Session

ROSA = Session("coordinator", "Rosa Delgado")


def _maya(sample: AppContext) -> Session:
    return sample.accounts.sign_in_volunteer("Maya Chen", "2468").value  # type: ignore[return-value]


def _count(headline: str) -> int:
    return int(headline.split()[0])


def _active(sample: AppContext) -> list:
    return [p for p in sample.env.people.all() if p.status is VolunteerStatus.ACTIVE]


def test_showed_up_counts_attendance_not_missed_shifts(sample: AppContext) -> None:
    answer = sample.ask.ask("how many people showed up last week", ROSA)
    today = sample.env.clock.today()
    start = today - timedelta(days=today.weekday() + 7)
    facts = sample.env.reports.facts(start, start + timedelta(days=6))
    came = {f.volunteer_id for f in facts if f.status is BookingStatus.ATTENDED}
    assert answer.understood and answer.intent == "attended"
    assert answer.headline.startswith(f"{len(came)} people came to their shifts")
    missed = sample.ask.ask("who didn't show up last week", ROSA)
    assert missed.intent == "missed_shifts" and "missed" in missed.headline


def test_a_volunteer_only_sees_what_find_a_shift_offers(sample: AppContext) -> None:
    maya = _maya(sample)
    answer = sample.ask.ask("what can I sign up for on saturday", maya)
    assert answer.understood
    titles = [r.title for r in answer.rows]
    assert titles and not any("Driver" in t for t in titles)
    offered = sample.volunteer.home(maya)
    assert offered is not None
    saturday = {
        f"{s.date_label}: {s.heading}" for s in offered.suggestions if "Sat" in s.date_label
    }
    assert {t for t in titles if t.startswith("Sat")} == saturday
    assert any("drivers must be 18" in r.title for r in answer.rows)  # why one is not listed


def test_is_a_person_free(sample: AppContext) -> None:
    answer = sample.ask.ask("is Daniel free on Saturday?", ROSA)
    daniel = next(p for p in sample.env.people.all() if p.name == "Daniel Okafor")
    assert any(a.weekday == 5 for a in daniel.availability)
    assert answer.understood and answer.headline.startswith("Yes. Daniel Okafor is usually free")
    assert answer.rows[0].title == "Saturdays"


def test_positive_and_negated_conditions_combine(sample: AppContext) -> None:
    answer = sample.ask.ask("who can drive but doesn't speak Spanish", ROSA)
    today = sample.env.clock.today()
    want = [p for p in _active(sample)
            if p.has_certificate("Driver certificate", today) and "Spanish" not in p.skills]  # fmt: skip
    assert answer.understood and _count(answer.headline) == len(want)
    assert "do not have the skill Spanish" in answer.headline


def test_role_lists_say_booked_and_qualified(sample: AppContext) -> None:
    answer = sample.ask.ask("who are the drivers", ROSA)
    today = sample.env.clock.today()
    drivers = [p for p in _active(sample) if p.has_certificate("Driver certificate", today)]
    words = answer.headline.split()
    assert answer.understood and "booked as Driver" in answer.headline
    assert int(words[0]) + int(words[words.index("more") - 1]) == len(drivers)


def test_who_is_working_counts_bookings(sample: AppContext) -> None:
    today = sample.env.clock.today()
    thursday = today + timedelta(days=(3 - today.weekday()) % 7)
    day = datetime.combine(thursday, time.min)
    ids = [s.id for s in sample.env.shifts.between(day, day + timedelta(days=1))]
    people = {b.booking.volunteer_id for i in ids for b in sample.env.bookings.for_shift(i)}
    answer = sample.ask.ask("who is working thursday", ROSA)
    assert answer.understood and _count(answer.headline) == len(people)


def test_ages_are_for_coordinators_only(sample: AppContext) -> None:
    today = sample.env.clock.today()
    sixteen = [p for p in _active(sample)
               if (today.year - p.birth_date.year
                   - ((today.month, today.day) < (p.birth_date.month, p.birth_date.day))) == 16]  # fmt: skip
    answer = sample.ask.ask("how many are 16", ROSA)
    assert answer.understood and _count(answer.headline) == len(sixteen)
    assert not sample.ask.ask("who is under 18", _maya(sample)).understood


def test_hours_by_program_opens_the_matching_report(sample: AppContext) -> None:
    answer = sample.ask.ask("hours by program last quarter", ROSA)
    assert answer.understood and answer.target is not None and answer.target.report is not None
    spec = answer.target.report
    assert (spec.start.month, spec.end.month, spec.group_by.value) == (1, 3, "program")


def test_orders_are_not_carried_out(sample: AppContext) -> None:
    before = len(sample.env.people.all())
    answer = sample.ask.ask("delete Daniel", ROSA)
    assert answer.headline.startswith("Ask only looks things up")
    assert answer.target is not None and answer.target.screen == "people"
    assert len(sample.env.people.all()) == before
    booked = sample.ask.ask("book Daniel for Saturday", ROSA)
    assert booked.target is not None and booked.target.screen == "coverage"


def test_my_hours_until_a_number(sample: AppContext) -> None:
    answer = sample.ask.ask("how many hours until 40", _maya(sample))
    assert answer.understood and "more to reach 40" in answer.headline


def test_declined_wording(sample: AppContext) -> None:
    answer = sample.ask.ask("who is about to rain", ROSA)
    assert answer.headline == "I can't answer that one yet."
    assert "I didn't recognize 'rain'." in answer.notes
    assert not any("'about'" in n or "'who'" in n for n in answer.notes)


DECLINED = ("purple monkey dishwasher", "who is not at risk", "who came late", "hours",
            "what is Daniel's phone number", "Saturday morning and Sunday evening", "asdfgh",
            "who can drive in the rain", "does Daniel juggle", "which program had the most rain", "can I fly", "how do I fly", "Maya", "first aid tomorrow please now")  # fmt: skip


@pytest.mark.parametrize("text", DECLINED)
def test_every_suggestion_is_answered_when_clicked(sample: AppContext, text: str) -> None:
    for session in (ROSA, _maya(sample)):
        answer = sample.ask.ask(text, session)
        for question in answer.suggestions:
            clicked = sample.ask.ask(question, session)
            assert clicked.understood, (session.role, text, question, clicked.notes)
            if not session.is_coordinator:
                assert clicked.target is None or clicked.target.screen in VOLUNTEER_SCREENS


def test_a_coordinator_is_never_offered_my_questions(sample: AppContext) -> None:
    answer = sample.ask.ask("purple monkey dishwasher", ROSA)
    assert answer.suggestions and not any(" my " in f" {q.lower()} " for q in answer.suggestions)

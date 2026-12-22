"""Ask on the sample data: facts about one person, a volunteer about themself, one shift,
rankings, missing things, greetings and reasoned declines. Each answer is checked against the
raw data, not against Ask's own numbers.
"""

from __future__ import annotations

from collections import Counter
from datetime import datetime, time, timedelta

import pytest

from turnout.domain.models import ApplicantStep, BookingStatus, VolunteerStatus
from turnout.services.app import AppContext
from turnout.services.volunteer_views import Session

ROSA = Session("coordinator", "Rosa Delgado")


def _maya(sample: AppContext) -> Session:
    return sample.accounts.sign_in_volunteer("Maya Chen", "2468").value  # type: ignore[return-value]


def _person(sample: AppContext, name: str):  # type: ignore[no-untyped-def]
    return next(p for p in sample.env.people.all() if p.name == name)


def _last_90(sample: AppContext) -> list:
    today = sample.env.clock.today()
    return sample.env.reports.facts(today - timedelta(days=90), today)


def test_person_certificate_yes_no_and_expiry(sample: AppContext) -> None:
    today = sample.env.clock.today()
    daniel = _person(sample, "Daniel Okafor")
    answer = sample.ask.ask("DOES DANIEL HAVE A DRIVER CERTIFICATE???", ROSA)
    assert answer.understood
    assert answer.headline.startswith(
        "Yes." if daniel.has_certificate("Driver certificate", today) else "No."
    )
    grace = sample.ask.ask("is Grace certified in first aid", ROSA)
    assert grace.headline.startswith("No.") == (
        not _person(sample, "Grace Kim").has_certificate("First aid", today)
    )
    oscar = _person(sample, "Oscar Kaplan").certificates[0].expires_on
    when = sample.ask.ask("when does Oscar's first aid expire", ROSA)
    assert f"{oscar.day}, {oscar.year}" in when.headline and not when.headline.startswith("Yes")


def test_person_missed_and_came_counts(sample: AppContext) -> None:
    facts = _last_90(sample)
    missed = sum(
        1
        for f in facts
        if f.volunteer_name == "Daniel Okafor" and f.status is BookingStatus.NO_SHOW
    )
    answer = sample.ask.ask("how many shifts did Daniel miss", ROSA)
    assert answer.understood and f"missed {missed} shift" in answer.headline
    came = sum(
        1 for f in facts if f.volunteer_name == "Uma Osei" and f.status is BookingStatus.ATTENDED
    )
    uma = sample.ask.ask("has Uma been coming", ROSA)
    assert uma.intent == "person_attended" and f"came to {came} shift" in uma.headline


def test_contact_details_are_linked_not_printed(sample: AppContext) -> None:
    daniel = _person(sample, "Daniel Okafor")
    answer = sample.ask.ask("what's Daniel's phone number", ROSA)
    assert answer.understood and answer.target is not None and answer.target.screen == "person"
    assert daniel.phone not in answer.headline and daniel.email not in answer.headline
    assert not sample.ask.ask("what's Daniel's phone number", _maya(sample)).understood


def test_a_volunteer_can_ask_the_same_facts_about_themself(sample: AppContext) -> None:
    maya = _maya(sample)
    me = _person(sample, "Maya Chen")
    today = sample.env.clock.today()
    done = sum(
        1
        for f in _last_90(sample)
        if f.volunteer_id == me.id and f.status is BookingStatus.ATTENDED
    )
    shifts = sample.ask.ask("how many shifts have I done", maya)
    assert shifts.understood and shifts.headline.startswith(f"You came to {done} shift")
    drive = sample.ask.ask("can I drive", maya)
    assert drive.understood and drive.headline.startswith("No. You")
    assert not me.has_certificate("Driver certificate", today)
    saturday = sample.ask.ask("am I working saturday", maya)
    assert saturday.understood and "You are" in saturday.headline
    where = sample.ask.ask("where is my next shift", maya)
    nxt = sample.env.bookings.next_by_person(sample.env.clock.now())[me.id]
    assert nxt.shift.place in where.headline
    for answer in (shifts, drive, saturday, where):
        assert answer.target is None or answer.target.screen in (
            "my_hours",
            "my_schedule",
            "find_a_shift",
            "help",
        )


def test_shift_facts(sample: AppContext) -> None:
    now = sample.env.clock.now()
    cards = sample.shifts.cards_between(now, now + timedelta(days=30))
    cleanup = next(c for c in cards if c.title == "Park cleanup")
    answer = sample.ask.ask("when is the next park cleanup", ROSA)
    assert (
        answer.understood
        and cleanup.date_label in answer.headline
        and cleanup.place in answer.headline
    )
    drivers = sample.ask.ask("does saturday distribution have enough drivers", ROSA)
    dist = next(c for c in cards if c.title == "Saturday distribution")
    left = next(x.open for x in dist.roles if x.name == "Driver")
    assert drivers.understood and (
        f"needs {left} more Driver" in drivers.headline
        if left
        else "all filled" in drivers.headline
    )


def test_rankings(sample: AppContext) -> None:
    hours = Counter()
    misses = Counter()
    for f in _last_90(sample):
        if f.status is BookingStatus.ATTENDED:
            hours[f.program_name] += f.minutes
        if f.status is BookingStatus.NO_SHOW:
            misses[f.volunteer_name] += 1
    top = hours.most_common(1)[0][0]
    assert sample.ask.ask("which program has the most hours", ROSA).headline.startswith(top)
    answer = sample.ask.ask("who missed the most shifts", ROSA)
    assert answer.understood and f"{misses.most_common(1)[0][1]} missed shifts" in answer.headline


def test_missing_things(sample: AppContext) -> None:
    applicants = [p for p in sample.env.people.all() if p.status is VolunteerStatus.APPLICANT
                  and p.archived_at is None and ApplicantStep.BACKGROUND not in p.steps_done]  # fmt: skip
    answer = sample.ask.ask("who still needs a background check", ROSA)
    assert answer.understood and answer.headline.startswith(f"{len(applicants)} applicant")
    start = datetime.combine(sample.env.clock.today(), time.min)
    booked = {b.booking.volunteer_id for s in sample.env.shifts.between(start, start + timedelta(days=30))
              for b in sample.env.bookings.for_shift(s.id)}  # fmt: skip
    free = [
        p
        for p in sample.env.people.all()
        if p.status is VolunteerStatus.ACTIVE and p.id not in booked
    ]
    nobody = sample.ask.ask("who has no shifts booked", ROSA)
    assert nobody.understood and nobody.headline.startswith(f"{len(free)} active volunteer")


@pytest.mark.parametrize("text", ["hello", "thanks", "help", "", "good morning"])
def test_greetings_are_friendly(sample: AppContext, text: str) -> None:
    for session in (ROSA, _maya(sample)):
        answer = sample.ask.ask(text, session)
        assert answer.understood and answer.intent == "greeting" and len(answer.suggestions) == 3


def test_a_volunteer_asking_about_their_pin_is_told_who_can(sample: AppContext) -> None:
    answer = sample.ask.ask("how do I change my pin", _maya(sample))
    assert answer.understood and "coordinator" in answer.rows[0].title


@pytest.mark.parametrize(
    ("text", "reason"),
    [("who has a birthday this month", "birthdays"), ("who's the best driver", "Who to ask"),
     ("shifts on april 31", "April 31 is not a real date"),
     ("which shifts were short last week", "still to come")],
)  # fmt: skip
def test_declines_say_why(sample: AppContext, text: str, reason: str) -> None:
    answer = sample.ask.ask(text, ROSA)
    assert not answer.understood and any(reason in n for n in answer.notes), answer.notes


@pytest.mark.parametrize(
    ("role", "text", "title"),
    [("c", "how do I fix wrong hours", "Close a shift and record hours"),
     ("c", "how do I correct a closed shift", "Close a shift and record hours"),
     ("c", "how do I make a backup", "Back up or restore data"),
     ("c", "what is reliability", "How the match score and reliability work"),
     ("c", "how is the score calculated", "How the match score and reliability work"),
     ("v", "how do I get a copy of my hours", "Print your service record")],
)  # fmt: skip
def test_help_phrasings_reach_their_topic(
    sample: AppContext, role: str, text: str, title: str
) -> None:
    answer = sample.ask.ask(text, ROSA if role == "c" else _maya(sample))
    assert answer.understood and answer.headline == f"{title}."


def test_round_five_answers(sample: AppContext) -> None:
    maya = _maya(sample)
    me = _person(sample, "Maya Chen")
    stats = sample.env.people.stats()[me.id]
    left = (me.goal_hours or 0) - stats.minutes / 60
    goal = sample.ask.ask("hours I still need for my goal", maya)
    assert goal.understood and f"{left:g} hours to go" in goal.headline
    other = sample.ask.ask("who is on my shift", maya)
    assert not other.understood and "Ask your coordinator" in other.headline
    assert not sample.ask.ask("who booked Daniel", ROSA).understood
    now = sample.env.clock.now()
    cards = [c for c in sample.shifts.cards_between(now, now + timedelta(days=7))
             if c.status.value == "open" and c.open_places]  # fmt: skip
    minutes = sum(c.open_places * (c.ends_at - c.starts_at).seconds // 60 for c in cards)
    fill = sample.ask.ask("how many hours are left to fill", ROSA)
    assert fill.understood and f"{minutes / 60:g} hours" in fill.headline

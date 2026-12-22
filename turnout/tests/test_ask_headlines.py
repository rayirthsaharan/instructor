"""Every Ask headline reads naturally for none, one and many results."""

from __future__ import annotations

from datetime import date

import pytest

from tests.helpers import add_person, add_program, add_shift, person_draft
from turnout.domain.questions import Entity, TimeSpec
from turnout.services.app import AppContext
from turnout.services.ask_people import _headline
from turnout.services.volunteer_views import Session

COORD = Session("coordinator", "Rosa Delgado")
SATURDAY = TimeSpec(date(2027, 4, 17), date(2027, 4, 17), "morning", "")
DRIVER = Entity("certificate", "Driver certificate", None)
SPANISH = Entity("skill", "Spanish", None)


@pytest.mark.parametrize(
    ("count", "kind", "wanted", "when", "expected"),
    [
        (3, "certificate", DRIVER, SATURDAY,
         "3 people with a Driver certificate are free on Saturday morning, April 17."),
        (1, "certificate", DRIVER, SATURDAY,
         "1 person with a Driver certificate is free on Saturday morning, April 17."),
        (0, "certificate", DRIVER, SATURDAY,
         "No one with a Driver certificate is free on Saturday morning, April 17."),
        (16, "certificate", DRIVER, None, "16 people have a Driver certificate."),
        (1, "certificate", DRIVER, None, "1 person has a Driver certificate."),
        (0, "certificate", DRIVER, None, "No one has a Driver certificate."),
        (2, "skill", SPANISH, TimeSpec(date(2027, 4, 13), date(2027, 4, 13), "", "tomorrow"),
         "2 people with the skill Spanish are free tomorrow."),
        (1, "skill", SPANISH, None, "1 person has the skill Spanish."),
        (0, "skill", SPANISH, None, "No one has the skill Spanish."),
    ],
)  # fmt: skip
def test_who_has_headlines(
    count: int, kind: str, wanted: Entity, when: TimeSpec | None, expected: str
) -> None:
    assert _headline(count, kind, wanted, when) == expected


def headline(ctx: AppContext, question: str, who: Session = COORD) -> str:
    """The headline Ask gives for a question."""
    return ctx.ask.ask(question, who).headline


def test_headlines_with_no_data(empty: AppContext) -> None:
    table = {
        "Which applicants are waiting?": "No applicants are waiting.",
        "How many volunteers do we have?": "No active volunteers and no applicants waiting.",
        "Which certificates expire soon?": "No certificates end in the next 30 days.",
        "Who has gone quiet?": "No regular volunteers have gone quiet.",
        "Who missed shifts last month?": "No one missed a shift last month.",
        "Who are our top volunteers?": "No hours were recorded in the last 90 days.",
        "Which shifts are short next week?": "No shift is short next week.",
        "What shifts are open?": "No shift has open places in the next 7 days.",
        "Who is free on Saturday morning?": "No one is free on Saturday morning, April 17.",
    }
    for question, expected in table.items():
        assert headline(empty, question) == expected, question


def test_headlines_with_one_result(empty: AppContext) -> None:
    daniel = add_person(empty, "Daniel Okafor")
    empty.people.create(person_draft("Ana Flores"), as_applicant=True)
    assert headline(empty, "Which applicants are waiting?") == "1 applicant is waiting."
    assert headline(empty, "How many volunteers do we have?") == (
        "1 active volunteer and 1 applicant waiting."
    )
    assert headline(empty, "Who is free on Saturday morning?") == (
        "1 person is free on Saturday morning, April 17."
    )
    assert headline(empty, "When is Daniel's next shift?") == "Daniel has no coming shifts."
    sid, roles = add_shift(empty, add_program(empty))
    assert headline(empty, "Who is on Saturday distribution?") == (
        "No one is booked for Saturday distribution on Sat, April 17."
    )
    empty.booking.book(daniel, roles["Packer"])
    assert headline(empty, "Who is on Saturday distribution?") == (
        "1 person is booked for Saturday distribution on Sat, April 17."
    )
    _ = sid


def test_headlines_with_many_results_on_the_sample(sample: AppContext) -> None:
    table = {
        "Who can drive on Saturday morning?": (
            "3 people with a Driver certificate are free on Saturday morning, April 17."
        ),
        "Who can drive on Monday morning?": (
            "No one with a Driver certificate is free on Monday morning, April 12."
        ),
        "Who speaks Spanish?": "20 people have the skill Spanish.",
        "Which shifts are short next week?": "5 shifts are short next week, with 8 open places.",
        "Which shifts are short today?": "No shift is short today.",
        "How many hours did Maya log in March?": "Maya Chen logged 17 hours in March 2027.",
        "When is Maya's next shift?": "Maya's next shift is Thu, April 15, 5:00 pm: Food sorting.",
        "When is Priya's next shift?": "Priya has no coming shifts.",
        "Who is on Saturday distribution?": (
            "8 people are booked for Saturday distribution on Sat, April 17."
        ),
        "How many volunteers do we have?": "61 active volunteers and 8 applicants waiting.",
        "Which applicants are waiting?": "8 applicants are waiting.",
        "Which certificates expire soon?": "3 certificates end in the next 30 days.",
        "What shifts are open?": "3 shifts have open places in the next 7 days.",
    }
    for question, expected in table.items():
        assert headline(sample, question) == expected, question


def test_volunteer_headlines(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    assert headline(sample, "How many hours have I done?", maya) == (
        "You have 26.5 hours, and your goal is 40 hours."
    )
    assert headline(sample, "When is my next shift?", maya) == (
        "Your next shift is Thu, April 15, 5:00 pm: Food sorting at Riverbend Pantry."
    )
    assert headline(sample, "How do I print my service record?", maya) == (
        "Print your service record."
    )


def test_words_that_look_like_names_are_not_names(sample: AppContext) -> None:
    # "when" is close to the volunteer Wen, and "March" to the volunteer Marsh.
    answer = sample.ask.ask("When is Maya's next shift?", COORD)
    assert [t.label for t in answer.tags if t.removable][:1] == ["Maya Chen"]
    assert "Maya Chen" in {t.label for t in answer.tags} or "Maya" in answer.headline
    march = sample.ask.ask("How many hours did Maya log in March?", COORD)
    assert "in March 2027" in march.headline

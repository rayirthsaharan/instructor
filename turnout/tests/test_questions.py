"""Ask, step one: reading questions."""

from __future__ import annotations

from datetime import date

import pytest
from hypothesis import given
from hypothesis import strategies as st

from turnout.domain.question_intents import INTENTS, Intent
from turnout.domain.questions import Vocabulary, read_question, stem, tokenize

TODAY = date(2027, 4, 12)  # a Monday
VOCAB = Vocabulary(
    people=((1, "Maya Chen"), (2, "Daniel Okafor"), (3, "Priya Raman")),
    skills=("Spanish", "Math tutoring", "Lifting training"),
    certificates=("Driver certificate", "First aid"),
    programs=((1, "Food pantry"), (2, "Tutoring")),
    shifts=((10, "Saturday distribution"), (11, "Homework help")),
    areas=("Riverbend", "Eastside"),
    roles=("Driver", "Tutor", "Greeter"),
    steps=("Background check", "Interview", "Orientation"),
)


@pytest.mark.parametrize(
    ("question", "intent"),
    [
        ("Who can drive on Saturday morning?", Intent.PEOPLE_BY_CERTIFICATE),
        ("Who speaks Spanish?", Intent.PEOPLE_BY_SKILL),
        ("Who is free on Wednesday afternoon?", Intent.PEOPLE_FREE),
        ("Which shifts are short next week?", Intent.SHORT_SHIFTS),
        ("How many hours did Maya log in March?", Intent.PERSON_HOURS),
        ("When is Maya's next shift?", Intent.PERSON_NEXT_SHIFT),
        ("Who is on Saturday distribution?", Intent.WHO_ON_SHIFT),
        ("Who missed shifts last month?", Intent.MISSED_SHIFTS),
        ("Who are our top volunteers?", Intent.TOP_VOLUNTEERS),
        ("How many hours did we log last month?", Intent.TOTAL_HOURS),
        ("How many volunteers do we have?", Intent.VOLUNTEER_COUNT),
        ("Who is waiting to be approved? applicants", Intent.APPLICANTS_WAITING),
        ("Which applicants are waiting?", Intent.APPLICANTS_WAITING),
        ("Which certificates expire soon?", Intent.EXPIRING_CERTIFICATES),
        ("Who has gone quiet?", Intent.AT_RISK),
        ("What is the coverage rate by program?", Intent.COVERAGE_RATE),
        ("How many hours have I done?", Intent.MY_HOURS),
        ("When is my next shift?", Intent.MY_NEXT_SHIFT),
        ("What shifts are open?", Intent.OPEN_SHIFTS),
        ("How do I add a repeating shift?", Intent.HELP),
    ],
)
def test_each_intent_is_recognized(question: str, intent: Intent) -> None:
    assert read_question(question, VOCAB, TODAY).intent is intent


def test_at_least_fifteen_intents_with_examples() -> None:
    assert len(INTENTS) >= 15
    for spec in INTENTS:
        assert read_question(spec.example, VOCAB, TODAY).intent is spec.intent, spec.example


def test_the_demo_question_reading() -> None:
    reading = read_question("Who can drive on Saturday morning?", VOCAB, TODAY)
    assert [e.tag_id for e in reading.entities] == ["certificate:driver certificate"]
    assert reading.when is not None
    assert (reading.when.start, reading.when.part) == (date(2027, 4, 17), "morning")


def test_words_are_stemmed() -> None:
    assert len({stem(w) for w in ("drive", "drives", "driver", "drivers", "driving")}) == 1
    assert tokenize("Maya's shift!") == ["maya", "shift"]


@pytest.mark.parametrize(
    ("text", "start", "end"),
    [
        ("who can drive today", date(2027, 4, 12), date(2027, 4, 12)),
        ("who can drive tomorrow", date(2027, 4, 13), date(2027, 4, 13)),
        ("who can drive wednesday", date(2027, 4, 14), date(2027, 4, 14)),
        ("who can drive on saturdays", date(2027, 4, 17), date(2027, 4, 17)),
        ("shifts short this week", date(2027, 4, 12), date(2027, 4, 18)),
        ("shifts short next week", date(2027, 4, 19), date(2027, 4, 25)),
        ("who can drive this weekend", date(2027, 4, 17), date(2027, 4, 18)),
        ("hours did we log last month", date(2027, 3, 1), date(2027, 3, 31)),
        ("hours did Maya log in March", date(2027, 3, 1), date(2027, 3, 31)),
        ("hours did Maya log in december", date(2026, 12, 1), date(2026, 12, 31)),
        ("who is free april 20", date(2027, 4, 20), date(2027, 4, 20)),
        ("who is free 4/20", date(2027, 4, 20), date(2027, 4, 20)),
    ],
)
def test_time_words(text: str, start: date, end: date) -> None:
    when = read_question(text, VOCAB, TODAY).when
    assert when is not None and (when.start, when.end) == (start, end)


def test_dayparts() -> None:
    for word, part in (("morning", "morning"), ("afternoon", "afternoon"), ("evening", "evening")):
        when = read_question(f"who is free monday {word}", VOCAB, TODAY).when
        assert when is not None and when.part == part


def test_fuzzy_names_skills_and_shifts() -> None:
    reading = read_question("when is danel's next shift", VOCAB, TODAY)
    assert reading.intent is Intent.PERSON_NEXT_SHIFT and reading.entities[0].id == 2
    reading = read_question("who speeks spanich", VOCAB, TODAY)
    assert [e.value for e in reading.entities] == ["Spanish"]
    reading = read_question("who is on saturday distrobution", VOCAB, TODAY)
    assert reading.entities[0].kind == "shift" and reading.entities[0].id == 10
    assert reading.when is None  # the weekday belongs to the shift's name


def test_removing_a_tag_changes_the_reading() -> None:
    plain = read_question("Who can drive on Saturday morning?", VOCAB, TODAY)
    without_day = read_question(plain.text, VOCAB, TODAY, frozenset({"when"}))
    assert without_day.when is None and without_day.intent is plain.intent
    without_cert = read_question(
        plain.text, VOCAB, TODAY, frozenset({"certificate:driver certificate"})
    )
    assert not without_cert.entities and without_cert.intent is not Intent.PEOPLE_BY_CERTIFICATE


def test_unknown_question_offers_three_closest() -> None:
    reading = read_question("What is the weather on Mars", VOCAB, TODAY)
    assert reading.intent is None and len(reading.closest) == 3
    assert len(set(reading.closest)) == 3
    assert read_question("", VOCAB, TODAY).intent is Intent.GREETING


@given(st.text(max_size=300))
def test_reading_never_raises(text: str) -> None:
    reading = read_question(text, VOCAB, TODAY)
    assert reading.intent is None or reading.confidence > 0


@given(st.text(max_size=200), st.dates(min_value=date(2000, 1, 1), max_value=date(2099, 12, 31)))
def test_reading_any_text_on_any_day(text: str, today: date) -> None:
    read_question(text, VOCAB, today)

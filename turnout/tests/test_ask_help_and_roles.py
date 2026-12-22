"""Ask: how-to questions find the right topic, and every answer respects the asker's role."""

from __future__ import annotations

from datetime import date

import pytest

from tests.helpers import add_person
from turnout.domain.question_help import TOPICS, as_question, visible_topics
from turnout.domain.questions import Vocabulary, read_question
from turnout.services.app import AppContext
from turnout.services.ask import NOT_ALLOWED, VOLUNTEER_SCREENS
from turnout.services.volunteer_views import Session

TODAY = date(2027, 4, 12)
ROSA = Session("coordinator", "Rosa Delgado")

# Three ways to ask for every topic. Coordinator topics are asked by the coordinator,
# volunteer topics by a volunteer, and "everyone" topics by both.
PHRASINGS: dict[str, tuple[str, str, str]] = {
    "Add a shift or a repeating shift": (
        "How do I add a shift?",
        "how do I make a weekly repeating shift",
        "how can I create a new shift",
    ),
    "Change or cancel a shift": (
        "How do I cancel a shift?",
        "how do I edit a shift",
        "how can I change the time of a shift",
    ),
    "Fill an open place": (
        "How do I fill an open place?",
        "how do I book someone for a short shift",
        "where do I find someone to fill a place",
    ),
    "Fill a whole shift at once": (
        "how do I fill a whole shift",
        "how do I fill every place at once",
        "how to fill all places automatically",
    ),
    "Check people in on the day": (
        "how do I check people in",
        "where do I check people in on the day",
        "how do people check in when they arrive",
    ),
    "Close a shift and record hours": (
        "How do I close a shift?",
        "how do I record hours",
        "where do I record hours for a finished shift",
    ),
    "Add a person or import volunteers": (
        "how to add a person",
        "How do I import volunteers from a CSV?",
        "how do I upload a spreadsheet of people",
    ),
    "Edit or archive a person": (
        "how do I archive a volunteer",
        "how do I edit a person",
        "how do I update a person's email",
    ),
    "Move applicants forward": (
        "how do I approve an applicant",
        "how do I move applicants forward",
        "where are the applicant steps",
    ),
    "Check on volunteers who went quiet": (
        "how do I see who is at risk",
        "how do I check on volunteers who went quiet",
        "how do I message regulars who stopped coming",
    ),
    "Build and export a report": (
        "how do I build a report",
        "how do I export a pdf for funders",
        "how to save a report",
    ),
    "Back up or restore data": (
        "How do I back up my data?",
        "how do I restore a backup",
        "how do I make a copy of my data",
    ),
    "Change the match weights": (
        "how do I change the match weights",
        "how do I change the points for reliability",
        "where are the matching weights",
    ),
    "Change the coordinator password": (
        "how do I change my password",
        "how do I reset the password",
        "where can I update the coordinator password",
    ),
    "Change text size or theme": (
        "how do I make the text bigger",
        "how can I change the theme",
        "where is the text size setting",
    ),
    "Undo a change": (
        "how do I undo something",
        "how can I undo a mistake",
        "how do I revert a change I made by accident",
    ),
    "Change your PIN": (
        "how do I change my pin",
        "how can I reset my PIN",
        "how do I get a new pin",
    ),
    "How the match score and reliability work": (
        "what is reliability",
        "how is the score calculated",
        "how do I read the match score",
    ),
    "Use Ask and keyboard shortcuts": (
        "how do I use Ask",
        "where are the keyboard shortcuts",
        "how do I ask a question",
    ),
    "Find and sign up for a shift": (
        "how do I sign up",
        "how do I find a shift",
        "how can I join a shift",
    ),
    "See or cancel your shifts": (
        "How do I cancel a shift?",
        "how do I see my shifts",
        "how can I drop a shift I booked",
    ),
    "Print your service record": (
        "How do I print my service record?",
        "how do I get proof of my hours for school",
        "where is my service record pdf",
    ),
}


def _cases() -> list[tuple[str, str, str]]:
    out = []
    for topic in TOPICS:
        roles = ["coordinator", "volunteer"] if topic.audience == "everyone" else [topic.audience]
        for role in roles:
            out += [(role, text, topic.title) for text in PHRASINGS[topic.title]]
    return out


def test_every_topic_has_three_phrasings() -> None:
    assert set(PHRASINGS) == {t.title for t in TOPICS}


@pytest.mark.parametrize(("role", "text", "title"), _cases())
def test_how_to_questions_pick_the_right_topic(role: str, text: str, title: str) -> None:
    vocab = Vocabulary(help_topics=visible_topics(role))
    reading = read_question(text, vocab, TODAY)
    assert reading.understood, (text, reading.unused, reading.problems)
    assert reading.topic is not None and reading.topic.title == title, (text, reading.topic)


@pytest.mark.parametrize("role", ["coordinator", "volunteer"])
def test_every_topic_offered_as_a_suggestion_is_understood(role: str) -> None:
    vocab = Vocabulary(help_topics=visible_topics(role))
    for topic in visible_topics(role):
        reading = read_question(as_question(topic), vocab, TODAY)
        assert reading.understood and reading.topic == topic, as_question(topic)


def test_a_how_to_with_no_topic_says_so() -> None:
    reading = read_question("how do I bake bread", Vocabulary(), TODAY)
    assert not reading.understood and reading.topic is None and reading.problems


def test_volunteers_never_get_a_coordinator_topic(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    for text in (
        "How do I add a repeating shift?",
        "how do I import volunteers from a csv",
        "how do I run a report",
        "how do I back up my data",
        "how do i archive someone",
    ):
        answer = sample.ask.ask(text, maya)
        assert answer.target is None or answer.target.screen in VOLUNTEER_SCREENS, text
        assert (
            not answer.understood
            or answer.intent != "help"
            or (answer.target and answer.target.screen in VOLUNTEER_SCREENS)
        ), text


def test_every_link_in_a_volunteer_answer_is_a_volunteer_screen(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    questions = ["What shifts are open?", "open shifts tomorrow", "How many hours have I done?",
                 "When is my next shift?", "how do I sign up", "How do I cancel a shift?",
                 "How do I print my service record?", "how do I make the text bigger",
                 "Who can drive on Saturday?", "Which shifts are short next week?"]  # fmt: skip
    for text in questions:
        answer = sample.ask.ask(text, maya)
        targets = [answer.target, *(r.target for r in answer.rows)]
        assert all(t is None or t.screen in VOLUNTEER_SCREENS for t in targets), text


def test_volunteer_questions_about_other_people_are_refused_in_one_sentence(
    sample: AppContext,
) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    for text in (
        "when is Daniel's next shift",
        "How many hours did Daniel log?",
        "hours for Danl",
        "What is Priya Raman's phone number?",
        "Grace's hours",
    ):
        answer = sample.ask.ask(text, maya)
        assert answer.headline == NOT_ALLOWED, text
        assert not answer.rows and not answer.tags and not answer.notes, text


def test_a_volunteer_naming_themself_gets_their_own_answer(sample: AppContext) -> None:
    maya = sample.accounts.sign_in_volunteer("Maya Chen", "2468").value
    assert maya is not None
    answer = sample.ask.ask("When is Maya's next shift?", maya)
    assert answer.understood and answer.headline.startswith("Your next shift")


def test_a_spelling_guess_is_said_in_a_note(sample: AppContext) -> None:
    answer = sample.ask.ask("hours for Danl", ROSA)
    assert answer.understood and answer.notes == ("I read 'Danl' as Daniel Okafor.",)
    assert answer.headline.startswith("Daniel Okafor logged")
    assert answer.notes == ("I read 'Danl' as Daniel Okafor.",)


def test_two_people_with_one_first_name_are_both_listed(empty: AppContext) -> None:
    add_person(empty, "Alex Reed", email="a1@example.org")
    add_person(empty, "Alex Stone", email="a2@example.org")
    answer = empty.ask.ask("hours for Alex", ROSA)
    assert not answer.understood
    assert answer.headline == "That name could be Alex Reed or Alex Stone. Which one do you mean?"
    assert [r.title for r in answer.rows] == ["Alex Reed", "Alex Stone"]


def test_a_declined_answer_shows_what_was_read_and_what_was_not_used(sample: AppContext) -> None:
    answer = sample.ask.ask("Who can drive on Saturday in the rain", ROSA)
    assert not answer.understood and not answer.rows
    assert answer.headline == "I can't answer that one yet."
    assert "I didn't recognize 'rain'." in answer.notes and len(answer.suggestions) == 3
    assert {"Driver certificate", "Sat, April 17"} <= {t.label for t in answer.tags}


def test_negated_and_combined_questions_on_the_sample(sample: AppContext) -> None:
    every = sample.ask.ask("Who can drive?", ROSA)
    cannot = sample.ask.ask("who can't drive", ROSA)
    active = sample.ask.ask("How many volunteers do we have?", ROSA).headline.split()[0]
    assert cannot.understood and "do not have a Driver certificate" in cannot.headline
    assert int(every.headline.split()[0]) + int(cannot.headline.split()[0]) == int(active)
    both = sample.ask.ask("Who speaks Spanish and can drive?", ROSA)
    spanish = {r.title for r in sample.ask.ask("Who speaks Spanish?", ROSA).rows}
    assert both.understood and {r.title for r in both.rows} <= spanish


def test_expired_and_expiring_are_different_answers(sample: AppContext) -> None:
    expired = sample.ask.ask("Who has an expired certificate?", ROSA)
    expiring = sample.ask.ask("Which certificates expire soon?", ROSA)
    assert expired.intent == "expired_certificates" and "expired" in expired.headline
    assert expiring.intent == "expiring_certificates" and "next 30 days" in expiring.headline
    assert not {r.title for r in expired.rows} & {r.title for r in expiring.rows}

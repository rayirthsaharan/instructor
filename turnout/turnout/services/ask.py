"""Ask: reads a typed question with the rules in domain/questions.py and answers from the data.

Each kind of question (an Intent) has one small answer function. HANDLERS is the whole map from
intent to function, so adding a question type means writing one function and one line here.
What Ask says when it does not answer lives in ask_replies.py.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import timedelta

from turnout.domain.models import STEP_LABELS
from turnout.domain.question_intents import VOLUNTEER_INTENTS, Intent
from turnout.domain.questions import Reading, Vocabulary, read_question, tokenize
from turnout.services import ask_facts as facts
from turnout.services import ask_history as history
from turnout.services import ask_lists as lists
from turnout.services import ask_people as people
from turnout.services import ask_person as person
from turnout.services import ask_shifts as shifts
from turnout.services.ask_context import AskContext, Reply, when_label
from turnout.services.ask_replies import (
    COORDINATOR_EXAMPLES,
    HEADLINE,
    NOT_ALLOWED,
    VOLUNTEER_EXAMPLES,
    declined_notes,
    suggestions,
)
from turnout.services.ask_views import Answer, AnswerRow, ReadingTag, Target
from turnout.services.env import Env
from turnout.services.help_topics import visible_topics
from turnout.services.matching import MatchingService
from turnout.services.recruiting import RecruitingService
from turnout.services.reports import ReportService
from turnout.services.settings import SettingsService
from turnout.services.shifts import ShiftService
from turnout.services.volunteer import VolunteerService
from turnout.services.volunteer_views import Session

Handler = Callable[[AskContext, Reading, Session], Reply]
I = Intent  # noqa: E741 - a short name keeps the table readable

HANDLERS: dict[Intent, Handler] = {
    I.PEOPLE_BY_CERTIFICATE: people.people_matching,
    I.PEOPLE_BY_SKILL: people.people_matching,
    I.PEOPLE_FREE: people.people_matching,
    I.PEOPLE_IN_AREA: people.people_matching,
    I.PEOPLE_BY_AGE: people.people_matching,
    I.ROLE_PEOPLE: people.role_people,
    I.PERSON_FREE: person.person_free,
    I.PERSON_BOOKED: person.person_booked,
    I.PERSON_ATTENDED: facts.person_attended,
    I.PERSON_MISSED: facts.person_missed,
    I.PERSON_CERTIFICATES: facts.person_certificates,
    I.PERSON_SKILLS: facts.person_skills,
    I.PERSON_AGE: facts.person_age,
    I.PERSON_CONTACT: facts.person_contact,
    I.SHIFT_DETAILS: facts.shift_details,
    I.STEP_MISSING: facts.step_missing,
    I.RANK: history.rank,
    I.PERSON_HOURS: person.person_hours,
    I.PERSON_NEXT_SHIFT: person.person_next_shift,
    I.PERSON_SUMMARY: person.person_summary,
    I.WHO_ON_SHIFT: person.who_on_shift,
    I.SHORT_SHIFTS: shifts.short_shifts,
    I.OPEN_SHIFTS: shifts.open_shifts,
    I.WHO_TO_ASK: shifts.who_to_ask,
    I.WHO_WORKING: shifts.who_working,
    I.SHIFT_LIST: shifts.shift_list,
    I.PROGRAM_SUMMARY: shifts.program_summary,
    I.MY_HOURS: shifts.my_hours,
    I.MY_NEXT_SHIFT: shifts.my_next_shift,
    I.HELP: shifts.help,
    I.ATTENDED: history.attended,
    I.MISSED_SHIFTS: history.missed_shifts,
    I.TOP_VOLUNTEERS: history.top_volunteers,
    I.TOTAL_HOURS: history.total_hours,
    I.HOURS_BY: history.hours_by,
    I.COMPARE: history.compare,
    I.HOURS_VALUE: history.hours_value,
    I.COVERAGE_RATE: history.coverage_rate,
    I.VOLUNTEER_COUNT: lists.volunteer_count,
    I.APPLICANTS_WAITING: lists.applicants_waiting,
    I.EXPIRING_CERTIFICATES: lists.expiring_certificates,
    I.EXPIRED_CERTIFICATES: lists.expired_certificates,
    I.AT_RISK: lists.at_risk,
    I.ACTION: lists.action,
}

_ROW_LIMIT = 8
# The screens a volunteer may be sent to. Every link in an answer to a volunteer is checked.
VOLUNTEER_SCREENS = frozenset({"find_a_shift", "my_schedule", "my_hours", "help"})
# A volunteer asking about themself by name, or about shifts in general, gets their own answer.
_SELF_INTENTS = {I.PERSON_HOURS: I.MY_HOURS, I.PERSON_NEXT_SHIFT: I.MY_NEXT_SHIFT}
_VOLUNTEER_AS = {I.SHIFT_LIST: I.OPEN_SHIFTS}
# Coordinators have no hours or shifts of their own.
_VOLUNTEER_ONLY = {I.MY_HOURS, I.MY_NEXT_SHIFT}


class AskService:
    """Answers questions. Volunteers can only ask about themselves, open shifts and help."""

    def __init__(
        self,
        env: Env,
        settings: SettingsService,
        shifts: ShiftService,
        matching: MatchingService,
        recruiting: RecruitingService,
        reports: ReportService,
    ) -> None:
        """Use the shared toolbox and the services whose numbers Ask quotes."""
        self.env = env
        self.settings = settings
        self.shifts = shifts
        self.matching = matching
        self.recruiting = recruiting
        self.reports = reports
        volunteer = VolunteerService(env, matching.booking, reports)
        self.context = AskContext(env, settings, shifts, matching, recruiting, reports, volunteer)

    def examples(self, session: Session) -> tuple[str, ...]:
        """Questions to show as hints in the Ask box."""
        return COORDINATOR_EXAMPLES if session.is_coordinator else VOLUNTEER_EXAMPLES

    def ask(self, text: str, session: Session, removed: frozenset[str] = frozenset()) -> Answer:
        """Answer a question, or say plainly what was read and why it was not answered.

        Pass tag ids in `removed` to ask again without that part of the reading.
        """
        vocab = self._vocabulary(session)
        reading = self.read(text, session, vocab, removed)
        if reading.intent is Intent.GREETING:
            return self._greeting(reading, session, vocab)
        if not session.is_coordinator and self._others(reading, session):
            # a question about someone else: refused, without repeating the name
            return self._not_allowed(reading, session, vocab)
        if reading.intent is not None and not self._allowed(reading.intent, session):
            return self._not_allowed(reading, session, vocab)
        if reading.choices:
            return self._which_one(reading, session)
        if not reading.understood:
            if not session.is_coordinator and tokenize(text)[:1] == ["who"]:
                return self._not_allowed(reading, session, vocab)  # about other people
            return self._declined(reading, session, vocab)
        assert reading.intent is not None
        headline, rows, target = HANDLERS[reading.intent](self.context, reading, session)
        answer = Answer(
            text, True, reading.intent.value, headline, tuple(rows[:_ROW_LIMIT]),
            self._tags(reading, session), target, self._follow_ups(reading, session),
            reading.notes,
        )  # fmt: skip
        return self._for_role(answer, session)

    def read(self, text: str, session: Session, vocab: Vocabulary,
             removed: frozenset[str] = frozenset()) -> Reading:  # fmt: skip
        """Read a question for this person.

        For a volunteer, a question that does not work as typed is read once more with "I",
        "me" and "my" as their own name, so "am I working Saturday" is "is Maya working".
        """
        today = self.env.clock.today()
        reading = read_question(text, vocab, today, removed)
        if session.is_coordinator:
            return reading
        reading = self._as_self(reading, session)
        if self._usable(reading, session) or session.volunteer_id is None:
            return reading
        me = replace(vocab, me=(session.volunteer_id, session.name))
        again = self._as_self(read_question(text, me, today, removed), session)
        return again if self._usable(again, session) else reading

    def _usable(self, r: Reading, session: Session) -> bool:
        return bool(r.understood and r.intent and self._allowed(r.intent, session)
                    and not self._others(r, session))  # fmt: skip

    @staticmethod
    def _others(r: Reading, session: Session) -> bool:
        """Does the question name anyone other than the volunteer asking?"""
        return bool(r.choices) or any(
            e.kind == "person" and e.id != session.volunteer_id for e in r.entities
        )

    def answers(self, text: str, session: Session, vocab: Vocabulary) -> bool:
        """Would Ask fully answer this question for this person? Used to check suggestions."""
        r = self.read(text, session, vocab)
        if r.intent is Intent.GREETING:
            return False
        if not r.understood or r.intent is None or not self._allowed(r.intent, session):
            return False
        return session.is_coordinator or not self._others(r, session)

    @staticmethod
    def _allowed(intent: Intent, session: Session) -> bool:
        if session.is_coordinator:
            return intent not in _VOLUNTEER_ONLY
        return intent in VOLUNTEER_INTENTS

    @staticmethod
    def _as_self(reading: Reading, session: Session) -> Reading:
        """'How many hours did Maya log?' asked by Maya becomes 'How many hours have I done?'."""
        if reading.intent in _VOLUNTEER_AS:
            return replace(reading, intent=_VOLUNTEER_AS[reading.intent])
        people_named = [e for e in reading.entities if e.kind == "person"]
        if reading.intent in _SELF_INTENTS and [p.id for p in people_named] == [
            session.volunteer_id
        ]:
            kept = tuple(e for e in reading.entities if e.kind != "person")
            return replace(reading, intent=_SELF_INTENTS[reading.intent], entities=kept, notes=())
        return reading

    @staticmethod
    def _for_role(answer: Answer, session: Session) -> Answer:
        """Volunteers never get a link to a coordinator screen, in the answer or its rows."""
        if session.is_coordinator:
            return answer

        def allowed(target: Target | None) -> Target | None:
            return target if target is not None and target.screen in VOLUNTEER_SCREENS else None

        rows = tuple(AnswerRow(r.title, r.detail, allowed(r.target)) for r in answer.rows)
        return replace(answer, target=allowed(answer.target), rows=rows)

    # ----- reading
    def _vocabulary(self, session: Session) -> Vocabulary:
        """Names a question may mention, and the help topics this person may be given.

        Volunteers' questions are read with people's names too, but only so that a question
        about someone else is noticed and refused; no name is ever shown back to them.
        """
        everyone = self.env.people.all()
        skills, certs, _ = self.env.people.vocabulary()
        programs = tuple((p.id, p.name) for p in self.env.programs.all())
        titles: dict[str, tuple[tuple[int, float], int]] = {}
        now = self.env.clock.now()
        for s in self.env.shifts.between(now - timedelta(days=60), now + timedelta(days=60)):
            # A title means its next coming shift, or the most recent one if none is coming.
            rank = (0 if s.starts_at >= now else 1, abs((s.starts_at - now).total_seconds()))
            if s.title not in titles or rank < titles[s.title][0]:
                titles[s.title] = (rank, s.id)
        return Vocabulary(
            tuple((p.id, p.name) for p in everyone), tuple(skills), tuple(certs), programs,
            tuple((i, t) for t, (_, i) in titles.items()),
            visible_topics("coordinator" if session.is_coordinator else "volunteer"),
            tuple(sorted({p.area for p in everyone if p.area})),
            tuple(sorted({r.name for roles in self.env.shifts.roles().values() for r in roles})),
            tuple(STEP_LABELS.values()),
        )  # fmt: skip

    @staticmethod
    def _tags(reading: Reading, session: Session) -> tuple[ReadingTag, ...]:
        """Chips for 'I read this as'. Each can be removed."""
        tags = [ReadingTag("subject", "Volunteers" if session.is_coordinator else "You", False)]
        tags += [ReadingTag(e.tag_id, ("not " if e.negated else "") + e.value, True)
                 for e in reading.entities]  # fmt: skip
        if reading.when is not None:
            tags.append(ReadingTag("when", when_label(reading.when), True))
        return tuple(tags)

    def _follow_ups(self, reading: Reading, session: Session) -> tuple[str, ...]:
        """Three other questions to try."""
        return tuple(q for q in self.examples(session) if q != reading.text)[:3]

    def _suggest(self, reading: Reading, session: Session, vocab: Vocabulary) -> tuple[str, ...]:
        return suggestions(reading, session.is_coordinator,
                           lambda q: self.answers(q, session, vocab))  # fmt: skip

    def _declined(self, reading: Reading, session: Session, vocab: Vocabulary) -> Answer:
        """Not answered: "I can't answer that one yet.", what was read, and what to try."""
        tags = self._tags(reading, session) if reading.intent else self._tags(reading, session)[1:]
        return Answer(
            reading.text, False, reading.intent.value if reading.intent else "", HEADLINE, (),
            tags, None, self._suggest(reading, session, vocab),
            declined_notes(reading, session.is_coordinator),
        )  # fmt: skip

    def _greeting(self, reading: Reading, session: Session, vocab: Vocabulary) -> Answer:
        """'Hello', 'thanks', 'help' or nothing typed: one friendly line and three questions."""
        about = (
            "volunteers, shifts and hours" if session.is_coordinator else "your shifts and hours"
        )
        head = f"Hello. Ask me about {about}, or how to do something in Turnout."
        if {"thanks", "thank", "cheers"} & set(reading.text.lower().split()):
            head = "You're welcome. Ask me anything else about " + about + "."
        return Answer(reading.text, True, Intent.GREETING.value, head, (), (), None,
                      self.examples(session)[:3])  # fmt: skip

    def _which_one(self, reading: Reading, session: Session) -> Answer:
        """Two or more people fit a name: list them all and ask which one. Never choose."""
        names = [e.value for e in reading.choices]
        if len(set(names)) == 1:
            head = f"{len(names)} people are called {names[0]}. Which one do you mean?"
        else:
            head = f"That name could be {' or '.join(names)}. Which one do you mean?"
        rows = []
        for e in reading.choices:
            found = self.env.people.get(e.id) if e.id is not None else None
            detail = (found.email or found.area or found.status.value) if found else ""
            rows.append(AnswerRow(e.value, detail, Target("person", e.id, "Open their page")))
        return Answer(
            reading.text, False, reading.intent.value if reading.intent else "", head,
            tuple(rows), self._tags(reading, session), None, (),
        )  # fmt: skip

    def _not_allowed(self, reading: Reading, session: Session, vocab: Vocabulary) -> Answer:
        """A question this person cannot ask: one plain sentence and questions they can ask."""
        if session.is_coordinator:  # only "my hours" or "my next shift"
            head = "Coordinators have no hours or shifts of their own in Turnout."
        elif tokenize(reading.text)[:1] == ["who"]:  # "who is on my shift"
            head = "Volunteers can't see who else is booked or free. Ask your coordinator."
        else:
            head = NOT_ALLOWED
        blank = replace(reading, intent=None, entities=(), choices=(), notes=())
        return Answer(
            reading.text, False, reading.intent.value if reading.intent else "", head,
            (), (), None, self._suggest(blank, session, vocab),
        )  # fmt: skip

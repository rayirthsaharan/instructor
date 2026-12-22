"""Ask: reads a typed question with the rules in domain/questions.py and answers from the data.

Each kind of question (an Intent) has one small answer function. HANDLERS is the whole map from
intent to function, so adding a question type means writing one function and one line here.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta

from turnout.domain.question_intents import Intent
from turnout.domain.questions import Reading, Vocabulary, read_question
from turnout.services import ask_people as people
from turnout.services import ask_shifts as shifts
from turnout.services.ask_context import AskContext, Reply, when_label
from turnout.services.ask_views import Answer, ReadingTag
from turnout.services.env import Env
from turnout.services.matching import MatchingService
from turnout.services.recruiting import RecruitingService
from turnout.services.reports import ReportService
from turnout.services.settings import SettingsService
from turnout.services.shifts import ShiftService
from turnout.services.volunteer_views import Session

Handler = Callable[[AskContext, Reading, Session], Reply]

HANDLERS: dict[Intent, Handler] = {
    Intent.PEOPLE_BY_CERTIFICATE: people.people_by_certificate,
    Intent.PEOPLE_BY_SKILL: people.people_by_skill,
    Intent.PEOPLE_FREE: people.people_free,
    Intent.SHORT_SHIFTS: shifts.short_shifts,
    Intent.PERSON_HOURS: people.person_hours,
    Intent.PERSON_NEXT_SHIFT: people.person_next_shift,
    Intent.WHO_ON_SHIFT: people.who_on_shift,
    Intent.MISSED_SHIFTS: people.missed_shifts,
    Intent.TOP_VOLUNTEERS: people.top_volunteers,
    Intent.TOTAL_HOURS: shifts.total_hours,
    Intent.VOLUNTEER_COUNT: people.volunteer_count,
    Intent.APPLICANTS_WAITING: people.applicants_waiting,
    Intent.EXPIRING_CERTIFICATES: people.expiring_certificates,
    Intent.AT_RISK: people.at_risk,
    Intent.COVERAGE_RATE: shifts.coverage_rate,
    Intent.MY_HOURS: shifts.my_hours,
    Intent.MY_NEXT_SHIFT: shifts.my_next_shift,
    Intent.OPEN_SHIFTS: shifts.open_shifts,
    Intent.HELP: shifts.help,
}

_VOLUNTEER_INTENTS = (Intent.MY_HOURS, Intent.MY_NEXT_SHIFT, Intent.OPEN_SHIFTS, Intent.HELP)
_VOLUNTEER_EXAMPLES = (
    "How many hours have I done?",
    "When is my next shift?",
    "What shifts are open?",
    "How do I print my service record?",
)
_COORDINATOR_EXAMPLES = (
    "Who can drive on Saturday morning?",
    "Which shifts are short next week?",
    "How do I add a repeating shift?",
    "How many hours did Maya log in March?",
)
_ROW_LIMIT = 8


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
        self.context = AskContext(env, settings, shifts, matching, recruiting, reports)

    def examples(self, session: Session) -> tuple[str, ...]:
        """Questions to show as hints in the Ask box."""
        return _VOLUNTEER_EXAMPLES if not session.is_coordinator else _COORDINATOR_EXAMPLES

    def ask(self, text: str, session: Session, removed: frozenset[str] = frozenset()) -> Answer:
        """Answer a question.

        Pass tag ids in `removed` to ask again without that part of the reading.
        """
        today = self.env.clock.today()
        reading = read_question(text, self._vocabulary(session), today, removed)
        if reading.intent is None:
            return self._unknown(reading, session)
        if not session.is_coordinator and reading.intent not in _VOLUNTEER_INTENTS:
            return self._not_allowed(reading, session)
        headline, rows, target = HANDLERS[reading.intent](self.context, reading, session)
        return Answer(
            text, True, reading.intent.value, headline, tuple(rows[:_ROW_LIMIT]),
            self._tags(reading, session), target, self._follow_ups(reading, session),
        )  # fmt: skip

    # ----- reading
    def _vocabulary(self, session: Session) -> Vocabulary:
        """Names a question may mention. Volunteers get no other person's name."""
        people: tuple[tuple[int, str], ...] = ()
        if session.is_coordinator:
            people = tuple((p.id, p.name) for p in self.env.people.all())
        skills, certs, _ = self.env.people.vocabulary()
        programs = tuple((p.id, p.name) for p in self.env.programs.all())
        titles: dict[str, tuple[tuple[int, float], int]] = {}
        now = self.env.clock.now()
        for s in self.env.shifts.between(now - timedelta(days=60), now + timedelta(days=60)):
            # A title means its next coming shift, or the most recent one if none is coming.
            gap = abs((s.starts_at - now).total_seconds())
            rank = (0 if s.starts_at >= now else 1, gap)
            if s.title not in titles or rank < titles[s.title][0]:
                titles[s.title] = (rank, s.id)
        return Vocabulary(
            people,
            tuple(skills),
            tuple(certs),
            programs,
            tuple((i, t) for t, (_, i) in titles.items()),
        )

    @staticmethod
    def _tags(reading: Reading, session: Session) -> tuple[ReadingTag, ...]:
        """Chips for 'I read this as'. Each can be removed."""
        tags = [ReadingTag("subject", "Volunteers" if session.is_coordinator else "You", False)]
        tags += [ReadingTag(e.tag_id, e.value, True) for e in reading.entities]
        if reading.when is not None:
            tags.append(ReadingTag("when", when_label(reading.when), True))
        return tuple(tags)

    def _follow_ups(self, reading: Reading, session: Session) -> tuple[str, ...]:
        """Three other questions to try."""
        pool = self.examples(session)
        return tuple(q for q in pool if q != reading.text)[:3]

    def _unknown(self, reading: Reading, session: Session) -> Answer:
        """Say so, and offer the three closest questions. Ask never guesses."""
        close = reading.closest or self.examples(session)
        if not session.is_coordinator:
            close = _VOLUNTEER_EXAMPLES[:3]
        return Answer(
            reading.text,
            False,
            "",
            "I did not understand that question. Did you mean one of these?",
            (), self._tags(reading, session)[1:], None, tuple(close[:3]),
        )  # fmt: skip

    def _not_allowed(self, reading: Reading, session: Session) -> Answer:
        """Volunteers cannot ask about other people."""
        return Answer(
            reading.text, False, reading.intent.value if reading.intent else "",
            "Volunteers can ask about their own hours and shifts, open shifts, and how to use "
            "Turnout.",
            (), (), None, _VOLUNTEER_EXAMPLES[:3],
        )  # fmt: skip

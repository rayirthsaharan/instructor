"""The kinds of question Ask understands: the words that point to each, and what each can use.

An IntentSpec says what one kind of question looks like:
* words: words that point to it, with a weight ("free 3, who 1"); the best total wins;
* needs: things the question must name (a person, a shift, a certificate ...);
* uses: other things it can take into account (a program filter, a second skill ...);
* time, number, negation: whether a time, a number or a "not" can change the answer;
* must_have / must_not: exact words that decide between look-alikes ("expired" or "expiring").
Anything the question names that the chosen intent cannot use is reported, never ignored.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    """The kinds of question Ask understands."""

    PEOPLE_BY_CERTIFICATE = "people_by_certificate"
    PEOPLE_BY_SKILL = "people_by_skill"
    PEOPLE_FREE = "people_free"
    PERSON_FREE = "person_free"
    PERSON_BOOKED = "person_booked"
    PEOPLE_IN_AREA = "people_in_area"
    PEOPLE_BY_AGE = "people_by_age"
    ROLE_PEOPLE = "role_people"
    SHORT_SHIFTS = "short_shifts"
    WHO_TO_ASK = "who_to_ask"
    PERSON_HOURS = "person_hours"
    PERSON_NEXT_SHIFT = "person_next_shift"
    PERSON_SUMMARY = "person_summary"
    WHO_ON_SHIFT = "who_on_shift"
    WHO_WORKING = "who_working"
    ATTENDED = "attended"
    MISSED_SHIFTS = "missed_shifts"
    TOP_VOLUNTEERS = "top_volunteers"
    TOTAL_HOURS = "total_hours"
    HOURS_BY = "hours_by"
    COMPARE = "compare"
    HOURS_VALUE = "hours_value"
    VOLUNTEER_COUNT = "volunteer_count"
    APPLICANTS_WAITING = "applicants_waiting"
    EXPIRING_CERTIFICATES = "expiring_certificates"
    EXPIRED_CERTIFICATES = "expired_certificates"
    AT_RISK = "at_risk"
    COVERAGE_RATE = "coverage_rate"
    PROGRAM_SUMMARY = "program_summary"
    SHIFT_LIST = "shift_list"
    MY_HOURS = "my_hours"
    MY_NEXT_SHIFT = "my_next_shift"
    OPEN_SHIFTS = "open_shifts"
    HELP = "help"
    ACTION = "action"


# What a "not" does for an intent: nothing allowed, turn the answer around, or part of a phrase
# next to one of `not_with` ("didn't show up" is how people say "missed").
NO_NOT, INVERT, PHRASE = "", "invert", "phrase"
NOTS = ("not", "no", "never", "cannot", "without", "nobody", "none")


def weights(text: str) -> tuple[tuple[str, int], ...]:
    """'free 3, who 1' becomes (('free', 3), ('who', 1))."""
    pairs = (item.split() for item in text.split(",") if item.strip())
    return tuple((word, int(weight)) for word, weight in pairs)


@dataclass(frozen=True)
class IntentSpec:
    """Words that point to an intent, what it needs and can use, and an example question."""

    intent: Intent
    words: tuple[tuple[str, int], ...]
    example: str
    needs: tuple[str, ...] = ()
    uses: tuple[str, ...] = ()
    time: bool = True
    negation: str = NO_NOT
    not_with: tuple[str, ...] = ()  # for PHRASE: a "not" must be next to one of these
    one_person: bool = True  # a person intent answers about one person only
    number: bool = False  # can use a plain number ("hours until 40", "top 5")
    must_have: tuple[str, ...] = ()  # at least one of these exact words must be typed
    must_not: tuple[str, ...] = ()  # none of these exact words may be typed
    volunteer: bool = False  # volunteers may ask it


def spec(intent: Intent, words: str, example: str, **options: object) -> IntentSpec:
    """One row of the table below; `words` is written as 'free 3, who 1'."""
    return IntentSpec(intent, weights(words), example, **options)  # type: ignore[arg-type]


_CONDITIONS = ("certificate", "skill", "area", "age", "role")
I = Intent  # noqa: E741 - a short name keeps the table readable

INTENTS: tuple[IntentSpec, ...] = (
    spec(I.PEOPLE_BY_CERTIFICATE, "can 1, has 1, have 1, with 1, certified 2, hold 1, who 1, "
         "shift 0, volunteer 0, speak 0, know 0, good 0", "Who can drive on Saturday morning?",
         needs=("certificate",), uses=_CONDITIONS, negation=INVERT),
    spec(I.PEOPLE_BY_SKILL, "can 1, speak 2, know 1, skill 2, has 1, have 1, with 1, who 1, "
         "good 1, shift 0, volunteer 0, certified 0, hold 0", "Who speaks Spanish?",
         needs=("skill",), uses=_CONDITIONS, negation=INVERT),
    spec(I.PEOPLE_FREE, "free 3, available 3, availability 3, who 1, shift 0, volunteer 0",
         "Who is free on Wednesday afternoon?", uses=_CONDITIONS, negation=INVERT),
    spec(I.PERSON_FREE, "free 3, available 3, availability 3", "Is Daniel free on Saturday?",
         needs=("person",)),
    spec(I.PERSON_BOOKED, "working 4, booked 4, scheduled 4, signed 3, coming 2, helping 3",
         "Is Maya working on Saturday?", needs=("person",),
         must_not=("next", "schedule", "when", "upcoming")),
    spec(I.PEOPLE_IN_AREA, "live 3, volunteer 1, who 1, area 1, near 2, from 1",
         "Which volunteers live in Riverbend?", needs=("area",), uses=_CONDITIONS, time=False),
    spec(I.PEOPLE_BY_AGE, "who 1, many 1, volunteer 1, old 1, age 1, year 0",
         "Who is under 18?", needs=("age",), uses=_CONDITIONS, time=False),
    spec(I.ROLE_PEOPLE, "list 3, who 1, show 2, all 0, our 0, many 1, volunteer 0",
         "List all tutors", needs=("role",), uses=("area", "age", "program")),
    spec(I.SHORT_SHIFTS, "short 3, shift 1, need 3, unfilled 3, fill 2, help 1, gap 2, "
         "places 1, next 1, staff 2, understaffed 3, open 1, program 0",
         "Which shifts are short next week?", uses=("program",), must_not=("did", "filled")),
    spec(I.WHO_TO_ASK, "ask 4, call 3, contact 3, invite 3, who 1, fill 1, place 1",
         "Who should I ask for Saturday?", uses=("program", "certificate", "skill")),
    spec(I.PERSON_HOURS, "hour 3, log 1, serve 1, work 1, volunteer 1, total 1",
         "How many hours did Maya log in March?", needs=("person",),
         must_not=("working", "booked", "scheduled", "signed")),
    spec(I.PERSON_NEXT_SHIFT, "next 2, shift 2, schedule 2, coming 1, upcoming 2, working 1, "
         "serving 1, book 1", "When is Maya's next shift?", needs=("person",), time=False),
    spec(I.PERSON_SUMMARY, "profile 3, info 2, details 2", "Tell me about Daniel",
         needs=("person",), time=False),
    spec(I.WHO_ON_SHIFT, "who 2, working 2, booked 2, signed 2, coming 1, roster 3, "
         "attending 2, on 1", "Who is on Saturday distribution?", needs=("shift",)),
    spec(I.WHO_WORKING, "working 4, booked 3, scheduled 3, signed 2, coming 2, helping 3, who 1",
         "Who is working on Thursday?", uses=("program",),
         must_not=("worked", "came", "attended", "showed", "served") + NOTS),
    spec(I.ATTENDED, "show 3, came 3, attended 4, worked 3, turned 2, served 2, who 1, many 1, "
         "volunteer 0, people 0",
         "How many people showed up last week?", uses=("program", "shift"),
         must_not=("working", "coming", "scheduled", "booked", "missed", "absent") + NOTS),
    spec(I.MISSED_SHIFTS, "miss 3, show 3, absent 4, skipped 3, shift 1, who 1, volunteer 0, "
         "turn 1", "Who missed shifts last month?", negation=PHRASE,
         not_with=("show", "turn", "come", "came"),
         must_have=("missed", "miss", "misses", "missing", "absent", "skipped", "skip", "not",
                    "no", "never", "noshow", "noshows")),
    spec(I.TOP_VOLUNTEERS, "top 3, most 2, best 2, thank 3, hour 1, who 1, volunteer 1, "
         "serve 1, worked 1", "Who are our top volunteers?", number=True),
    spec(I.TOTAL_HOURS, "hour 3, total 2, log 1, we 1, serve 1, work 1, volunteer 0",
         "How many hours did we log last month?", uses=("program",)),
    spec(I.HOURS_BY, "hour 3, by 0, per 0, each 0, breakdown 3, split 2, report 1, "
         "program 2, month 2, volunteer 2, skill 2, age 2", "Hours by program last quarter",
         uses=("program",), must_have=("by", "per", "each", "breakdown", "split")),
    spec(I.COMPARE, "compare 5, versus 4, vs 4, against 2, with 0, hour 1, to 0",
         "Compare March with February", uses=("program",),
         must_have=("compare", "versus", "vs", "against")),
    spec(I.HOURS_VALUE, "value 4, worth 4, dollar 3, money 3, hour 1, volunteer 0, our 0",
         "What is the value of our volunteer hours?", uses=("program",)),
    spec(I.VOLUNTEER_COUNT, "many 1, volunteer 2, people 1, active 2, count 3, number 2, we 1",
         "How many volunteers do we have?", time=False),
    spec(I.APPLICANTS_WAITING, "applicant 4, approved 3, waiting 2, applied 3, new 1, "
         "recruit 2, pending 2, approval 3", "Which applicants are waiting?", time=False),
    spec(I.EXPIRING_CERTIFICATES, "expire 4, certificate 2, renew 4, ending 1, soon 1, need 0",
         "Which certificates expire soon?", uses=("certificate",), time=False,
         must_not=("expired", "lapsed", "outdated")),
    spec(I.EXPIRED_CERTIFICATES, "expired 6, lapsed 6, certificate 2, outdated 6, has 1, who 1",
         "Who has an expired certificate?", uses=("certificate",), time=False,
         must_have=("expired", "lapsed", "outdated")),
    spec(I.AT_RISK, "risk 4, quiet 3, gone 2, disappeared 3, stopped 4, coming 0, lost 2, "
         "volunteer 0, quit 4, quitting 4, while 3, come 1, lately 2, recently 2, about 0, "
         "inactive 3", "Who has gone quiet?", time=False, negation=PHRASE,
         not_with=("come", "came", "been", "shown", "show", "serve", "served", "volunteered")),
    spec(I.COVERAGE_RATE, "coverage 3, rate 2, fill 3, often 2, program 2, percent 2, "
         "shift 0, many 0, did 0, we 0", "What is the coverage rate by program?",
         uses=("program",)),
    spec(I.PROGRAM_SUMMARY, "program 1, doing 2, going 1, status 2, overview 3",
         "How is Food pantry doing?", needs=("program",)),
    spec(I.SHIFT_LIST, "shift 3, schedule 2, calendar 3, happening 3, planned 2, coming 1, "
         "upcoming 2, on 0", "What shifts are next month?", uses=("program",)),
    spec(I.MY_HOURS, "my 3, i 2, me 2, hour 3, goal 3, done 1, close 0, until 2, left 2, "
         "remaining 2, more 1, need 1, reach 2, far 2", "How many hours have I done?",
         number=True, volunteer=True, must_not=("we", "our", "us")),
    spec(I.MY_NEXT_SHIFT, "my 3, i 2, me 2, next 2, shift 2, schedule 2",
         "When is my next shift?", time=False, volunteer=True),
    spec(I.OPEN_SHIFTS, "open 3, available 2, shift 1, sign 4, join 2, can 0, i 0",
         "What shifts are open?", uses=("program",), volunteer=True, must_not=("signed",)),
    spec(I.HELP, "", "How do I add a repeating shift?",
         uses=("person", "program", "shift", "skill", "certificate", "area"), volunteer=True),
    spec(I.ACTION, "", "Book Daniel for Saturday",
         uses=("person", "program", "shift", "skill", "certificate", "area", "age"),
         volunteer=True),
)  # fmt: skip

SPECS: dict[Intent, IntentSpec] = {s.intent: s for s in INTENTS}
VOLUNTEER_INTENTS = frozenset(s.intent for s in INTENTS if s.volunteer)

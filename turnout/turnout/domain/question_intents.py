"""The kinds of question Ask understands, with the words that point to each one."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Intent(StrEnum):
    """The kinds of question Ask understands."""

    PEOPLE_BY_CERTIFICATE = "people_by_certificate"
    PEOPLE_BY_SKILL = "people_by_skill"
    PEOPLE_FREE = "people_free"
    SHORT_SHIFTS = "short_shifts"
    PERSON_HOURS = "person_hours"
    PERSON_NEXT_SHIFT = "person_next_shift"
    WHO_ON_SHIFT = "who_on_shift"
    MISSED_SHIFTS = "missed_shifts"
    TOP_VOLUNTEERS = "top_volunteers"
    TOTAL_HOURS = "total_hours"
    VOLUNTEER_COUNT = "volunteer_count"
    APPLICANTS_WAITING = "applicants_waiting"
    EXPIRING_CERTIFICATES = "expiring_certificates"
    AT_RISK = "at_risk"
    COVERAGE_RATE = "coverage_rate"
    MY_HOURS = "my_hours"
    MY_NEXT_SHIFT = "my_next_shift"
    OPEN_SHIFTS = "open_shifts"
    HELP = "help"


@dataclass(frozen=True)
class IntentSpec:
    """Words (and what they weigh) that point to an intent, plus an example question."""

    intent: Intent
    words: tuple[tuple[str, int], ...]
    example: str
    needs: tuple[str, ...] = ()
    forbids: tuple[str, ...] = ()


INTENTS: tuple[IntentSpec, ...] = (
    IntentSpec(
        Intent.PEOPLE_BY_CERTIFICATE,
        (("who", 1), ("can", 1), ("has", 1), ("have", 1), ("with", 1), ("certified", 2)),
        "Who can drive on Saturday morning?",
        needs=("certificate",),
        forbids=("person",),
    ),
    IntentSpec(
        Intent.PEOPLE_BY_SKILL,
        (("who", 1), ("can", 1), ("speak", 2), ("know", 1), ("skill", 2), ("has", 1)),
        "Who speaks Spanish?",
        needs=("skill",),
        forbids=("person",),
    ),
    IntentSpec(
        Intent.PEOPLE_FREE,
        (("who", 1), ("free", 3), ("available", 3), ("availability", 3), ("open", 0)),
        "Who is free on Wednesday afternoon?",
        forbids=("person", "certificate", "skill"),
    ),
    IntentSpec(
        Intent.SHORT_SHIFTS,
        (
            ("short", 3),
            ("shift", 1),
            ("shifts", 1),
            ("need", 2),
            ("open", 2),
            ("unfilled", 3),
            ("fill", 2),
            ("help", 1),
            ("gap", 2),
            ("places", 1),
        ),
        "Which shifts are short next week?",
        forbids=("person",),
    ),
    IntentSpec(
        Intent.PERSON_HOURS,
        (("hour", 3), ("log", 1), ("how", 1), ("many", 1), ("serve", 1), ("volunteer", 0)),
        "How many hours did Maya log in March?",
        needs=("person",),
    ),
    IntentSpec(
        Intent.PERSON_NEXT_SHIFT,
        (("next", 2), ("shift", 2), ("when", 2), ("schedule", 2), ("coming", 1), ("upcoming", 2)),
        "When is Maya's next shift?",
        needs=("person",),
    ),
    IntentSpec(
        Intent.WHO_ON_SHIFT,
        (
            ("who", 2),
            ("on", 1),
            ("working", 2),
            ("booked", 2),
            ("signed", 2),
            ("coming", 1),
            ("roster", 3),
            ("attending", 2),
        ),
        "Who is on Saturday distribution?",
        needs=("shift",),
    ),
    IntentSpec(
        Intent.MISSED_SHIFTS,
        (("miss", 3), ("missed", 3), ("show", 2), ("absent", 3), ("skipped", 3), ("who", 1)),
        "Who missed shifts last month?",
        forbids=("person",),
    ),
    IntentSpec(
        Intent.TOP_VOLUNTEERS,
        (
            ("top", 3),
            ("most", 2),
            ("best", 2),
            ("thank", 2),
            ("hours", 1),
            ("who", 1),
            ("volunteers", 1),
        ),
        "Who are our top volunteers?",
    ),
    IntentSpec(
        Intent.TOTAL_HOURS,
        (("hour", 3), ("total", 2), ("how", 1), ("many", 1), ("log", 1), ("we", 1)),
        "How many hours did we log last month?",
        forbids=("person",),
    ),
    IntentSpec(
        Intent.VOLUNTEER_COUNT,
        (
            ("many", 2),
            ("how", 1),
            ("volunteer", 2),
            ("people", 1),
            ("active", 2),
            ("count", 2),
            ("have", 1),
        ),
        "How many volunteers do we have?",
        forbids=("person", "skill", "certificate"),
    ),
    IntentSpec(
        Intent.APPLICANTS_WAITING,
        (
            ("applicant", 4),
            ("approved", 3),
            ("waiting", 2),
            ("applied", 3),
            ("new", 1),
            ("recruit", 2),
            ("pending", 2),
        ),
        "Which applicants are waiting?",
    ),
    IntentSpec(
        Intent.EXPIRING_CERTIFICATES,
        (
            ("expire", 4),
            ("expiring", 4),
            ("expires", 4),
            ("certificate", 2),
            ("renew", 3),
            ("ending", 1),
        ),
        "Which certificates expire soon?",
    ),
    IntentSpec(
        Intent.AT_RISK,
        (
            ("risk", 4),
            ("quiet", 3),
            ("gone", 2),
            ("disappeared", 3),
            ("stopped", 3),
            ("check", 1),
            ("lost", 2),
        ),
        "Who has gone quiet?",
    ),
    IntentSpec(
        Intent.COVERAGE_RATE,
        (
            ("coverage", 3),
            ("rate", 2),
            ("filled", 2),
            ("often", 2),
            ("short", 1),
            ("program", 2),
            ("percent", 1),
        ),
        "What is the coverage rate by program?",
    ),
    IntentSpec(
        Intent.MY_HOURS,
        (("my", 3), ("i", 3), ("me", 2), ("hour", 3), ("many", 1), ("how", 1), ("goal", 2)),
        "How many hours have I done?",
    ),
    IntentSpec(
        Intent.MY_NEXT_SHIFT,
        (("my", 3), ("i", 2), ("me", 2), ("next", 2), ("shift", 2), ("when", 2), ("schedule", 2)),
        "When is my next shift?",
    ),
    IntentSpec(
        Intent.OPEN_SHIFTS,
        (
            ("open", 3),
            ("available", 2),
            ("shift", 1),
            ("sign", 2),
            ("find", 2),
            ("what", 1),
            ("can", 1),
            ("do", 1),
        ),
        "What shifts are open?",
        forbids=("person",),
    ),
    IntentSpec(
        Intent.HELP,
        (
            ("how", 2),
            ("do", 2),
            ("i", 1),
            ("back", 2),
            ("data", 1),
            ("password", 2),
            ("text", 1),
            ("add", 2),
            ("create", 2),
            ("change", 2),
            ("make", 1),
            ("help", 2),
            ("where", 2),
            ("export", 2),
            ("backup", 2),
            ("restore", 2),
            ("import", 2),
            ("print", 2),
            ("report", 1),
            ("service", 1),
            ("record", 2),
        ),
        "How do I add a repeating shift?",
        forbids=("person",),
    ),
)

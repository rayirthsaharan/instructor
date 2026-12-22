"""The invented people of the sample organization. Every name, date and number is made up."""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from datetime import date, time, timedelta
from typing import Any

from turnout.domain.models import ApplicantStep, Availability, Certificate
from turnout.domain.validation import ParsedVolunteer

DRIVER = "Driver certificate"
FIRST_AID = "First aid"
LIFTING = "Lifting training"
VAN = "Van experience"
MATH = "Math tutoring"
SPANISH = "Spanish"
HUNGER, EDUCATION, ENVIRONMENT, SENIORS = "Hunger relief", "Education", "Environment", "Seniors"
AREAS = ("Riverbend", "Eastside", "Mill Creek", "Northgate", "Harbor")

_FIRST = [
    "Marcus",
    "Alma",
    "Brian",
    "Carla",
    "Dev",
    "Elena",
    "Felix",
    "Grace",
    "Henry",
    "Imani",
    "Jun",
    "Kara",
    "Liam",
    "Mina",
    "Noah",
    "Olive",
    "Pablo",
    "Quinn",
    "Rhea",
    "Tomas",
    "Uma",
    "Victor",
    "Wen",
    "Ximena",
    "Yusuf",
    "Zara",
    "Adele",
    "Bruno",
    "Cora",
    "Dante",
    "Esme",
    "Farid",
    "Gwen",
    "Hugo",
    "Ines",
    "Jamal",
    "Keiko",
    "Lena",
    "Mateo",
    "Nia",
    "Oscar",
    "Petra",
    "Rafa",
    "Sasha",
    "Theo",
    "Una",
    "Vera",
    "Wade",
    "Yara",
]
_LAST = [
    "Bell",
    "Okoye",
    "Frost",
    "Mendoza",
    "Patel",
    "Kowalski",
    "Larsen",
    "Kim",
    "Doyle",
    "Abara",
    "Sato",
    "Novak",
    "Hughes",
    "Ito",
    "Duarte",
    "Lindqvist",
    "Rivera",
    "Moreau",
    "Singh",
    "Brandt",
    "Osei",
    "Vargas",
    "Tanaka",
    "Whitfield",
    "Castillo",
    "Nasser",
    "Ferreira",
    "Holt",
    "Bianchi",
    "Mbeki",
    "Quade",
    "Ellis",
    "Sandoval",
    "Park",
    "Dunn",
    "Yilmaz",
    "Fontaine",
    "Greer",
    "Ibarra",
    "Jensen",
    "Kaplan",
    "Lowe",
    "Morrow",
    "Nair",
    "Pruitt",
    "Rao",
    "Stein",
    "Vogel",
    "Zhou",
]
_APPLICANTS = [
    "Priscilla Ware",
    "Tobias Nakamura",
    "Amara Diallo",
    "Gideon Fox",
    "Leona Marsh",
    "Nikhil Bose",
    "Delia Cortez",
    "Ewan Strand",
]
_ARCHIVED = ["Harold Pierce", "Sylvia Nunez", "Ravi Menon", "Colette Barre", "Dmitri Volkov"]
_INACTIVE = ["Juniper Hale", "Anders Roth", "Mei Lin Chao"]

_FIRST_AID_ENDS = {40: date(2027, 4, 20), 41: date(2027, 4, 29), 42: date(2027, 5, 8)}

# Weekly free windows (weekday 0 is Monday). None covers Saturday 8:00 to 11:00.
_PATTERNS: tuple[tuple[tuple[int, int, int, int, int], ...], ...] = (
    ((1, 17, 0, 20, 0), (3, 17, 0, 20, 0)),
    ((2, 15, 0, 18, 30), (5, 12, 30, 17, 0)),
    ((0, 15, 30, 19, 0), (2, 15, 0, 18, 30)),
    ((3, 16, 30, 20, 0), (6, 10, 0, 16, 0)),
    ((4, 9, 0, 13, 0), (2, 15, 0, 18, 30)),
    ((5, 12, 30, 17, 0), (6, 10, 0, 16, 0)),
    ((1, 17, 0, 20, 0), (2, 15, 0, 18, 30), (5, 12, 30, 17, 0)),
    ((0, 15, 30, 19, 0), (3, 16, 30, 20, 0), (4, 9, 0, 13, 0)),
)
# Patterns for the eleven certificate holders who cannot do Saturday morning.
_BUSY_SAT_AM: tuple[tuple[tuple[int, int, int, int, int], ...], ...] = (
    ((1, 17, 0, 20, 0),),
    ((5, 12, 30, 17, 0),),
    ((3, 16, 30, 20, 0), (6, 10, 0, 16, 0)),
    ((2, 15, 0, 18, 30),),
)


@dataclass(frozen=True)
class Spec:
    """A person plus the role the sample gives them."""

    parsed: ParsedVolunteer
    status: str = "active"  # active, inactive, applicant, archived
    created_on: date = date(2025, 6, 1)
    stage: str = ""
    steps: tuple[ApplicantStep, ...] = ()
    archived_on: date | None = None
    pin: str = ""
    tags: frozenset[str] = field(default_factory=frozenset)


def _windows(rows: tuple[tuple[int, int, int, int, int], ...]) -> tuple[Availability, ...]:
    """Turn compact tuples into availability windows."""
    return tuple(Availability(d, time(h1, m1), time(h2, m2)) for d, h1, m1, h2, m2 in rows)


def _person(
    index: int,
    name: str,
    born: date,
    area: str,
    skills: set[str],
    interests: set[str],
    certs: tuple[Certificate, ...],
    windows: tuple[Availability, ...],
    goal: float | None = None,
) -> ParsedVolunteer:
    """Build one validated-looking person with a made-up email and phone."""
    slug = name.lower().replace(" ", ".")
    return ParsedVolunteer(
        name=name,
        email=f"{slug}@example.org",
        phone=f"555555{index:04d}",
        birth_date=born,
        area=area,
        emergency_name=f"{name.split(' ')[-1]} family contact",
        emergency_phone=f"555556{index:04d}",
        skills=frozenset(skills),
        interests=frozenset(interests),
        certificates=certs,
        availability=windows,
        goal_hours=goal,
    )


def _driver(expires: date) -> Certificate:
    """A driver certificate that was issued two years before it ends."""
    return Certificate(DRIVER, date(expires.year - 2, expires.month, 1), expires)


def build_roster(seed: int) -> list[Spec]:
    """All people of the sample story: 61 active, 8 applicants, 5 archived and 3 inactive."""
    rnd = random.Random(seed)
    sat_am = ((5, 7, 0, 12, 0),)
    specs: list[Spec] = []
    n = 0

    def add(
        name: str,
        born: date,
        area: str,
        skills: set[str],
        interests: set[str],
        certs: tuple[Certificate, ...],
        windows: tuple[Availability, ...],
        goal: float | None = None,
        **extra: Any,  # noqa: ANN401 - forwarded to Spec (status, tags, created_on ...).
    ) -> None:
        nonlocal n
        n += 1
        parsed = _person(n, name, born, area, skills, interests, certs, windows, goal)
        specs.append(Spec(parsed, **extra))

    # The people the story names.
    add("Maya Chen", date(2010, 8, 20), "Eastside", {MATH, SPANISH}, {ENVIRONMENT, EDUCATION}, (),
        _windows(((2, 15, 0, 18, 30), (3, 16, 30, 19, 30), (5, 8, 0, 16, 0))), 40.0,
        pin="2468", created_on=date(2026, 9, 1), tags=frozenset({"maya"}))  # fmt: skip
    add("Daniel Okafor", date(1991, 6, 3), "Riverbend", {LIFTING, VAN, SPANISH}, {HUNGER},
        (_driver(date(2027, 11, 30)),), _windows(sat_am + ((2, 15, 0, 18, 30),)),
        tags=frozenset({"daniel"}))  # fmt: skip
    add("Priya Raman", date(1990, 2, 14), "Harbor", {LIFTING, VAN}, {HUNGER},
        (_driver(date(2028, 3, 31)),), _windows(sat_am + ((6, 10, 0, 16, 0),)),
        created_on=date(2027, 4, 5), tags=frozenset({"priya"}))  # fmt: skip
    add("Luis Ortega", date(1985, 9, 10), "Riverbend", {VAN}, {HUNGER},
        (_driver(date(2027, 9, 30)),), _windows(sat_am + ((0, 15, 0, 19, 0),)),
        tags=frozenset({"luis"}))  # fmt: skip
    for who, cause in (("Ana Flores", EDUCATION), ("Ben Whitaker", HUNGER), ("Chloe Nguyen", HUNGER),
                       ("Jordan Reyes", ENVIRONMENT), ("Leila Haddad", HUNGER), ("Omar Aziz", SENIORS)):  # fmt: skip
        add(who, date(rnd.randint(1980, 2005), rnd.randint(1, 12), rnd.randint(1, 28)), "Riverbend",
            {LIFTING}, {cause}, (), _windows(sat_am + ((3, 16, 30, 20, 0),)),
            tags=frozenset({"packer"}))  # fmt: skip
    add("Isaac Cole", date(1998, 1, 22), "Eastside", {SPANISH}, {HUNGER, EDUCATION}, (),
        _windows(sat_am), tags=frozenset({"isaac"}))  # fmt: skip
    add("Sam Porter", date(1988, 11, 5), "Riverbend", {LIFTING, VAN}, {HUNGER},
        (_driver(date(2027, 12, 31)),), _windows(((5, 7, 0, 13, 0),)), tags=frozenset({"sam"}))  # fmt: skip

    # The 49 others: indexes 0 to 11 hold a certificate but are not free Saturday morning.
    spanish = {1, 3, 5, 7, 12, 14, 16, 18, 20, 22, 24, 26, 28, 30, 32, 34, 36}
    tutors = {
        2,
        4,
        6,
        8,
        10,
        13,
        15,
        17,
        19,
        21,
        23,
        25,
        27,
        29,
        31,
        33,
        35,
        37,
        39,
        41,
        43,
        45,
        47,
    }
    for i in range(49):
        name = f"{_FIRST[i]} {_LAST[i]}"
        skills: set[str] = set()
        certs: list[Certificate] = []
        if i in spanish:
            skills.add(SPANISH)
        if i in tutors:
            skills.add(MATH)
        if rnd.random() < 0.5:
            skills.add(LIFTING)
        if i <= 11:
            skills.add(VAN)
            certs.append(_driver(date(2027, 7 + i % 5, 15) if i % 2 else date(2028, 1 + i % 6, 20)))
        if i in _FIRST_AID_ENDS:
            certs.append(Certificate(FIRST_AID, date(2025, 5, 1), _FIRST_AID_ENDS[i]))
        if i in (44, 45):  # A driver certificate that has already ended.
            certs.append(Certificate(DRIVER, date(2025, 3, 1), date(2027, 3, 15)))
        windows = _windows(rnd.choice(_PATTERNS))
        if i == 0:
            windows = _windows(((1, 17, 0, 20, 0), (3, 17, 0, 20, 0)))  # Not free Saturday morning.
        elif 1 <= i <= 11:
            windows = _windows(_BUSY_SAT_AM[i % len(_BUSY_SAT_AM)])
        age = (
            rnd.choice((15, 16, 17, 19, 24, 31, 38, 45, 52, 63)) if i > 11 else rnd.randint(22, 60)
        )
        born = date(2027 - age - 1, rnd.randint(1, 12), rnd.randint(1, 28))
        interests = set(rnd.sample((HUNGER, EDUCATION, ENVIRONMENT, SENIORS), rnd.randint(1, 2)))
        n_area = "Riverbend" if i == 0 else rnd.choice(AREAS)
        tags = set()
        if i == 0:
            tags.add("elsewhere")
        if i in (20, 21, 22):
            tags.add("atrisk")
        joined = date(2025, 3, 1) + timedelta(days=rnd.randint(0, 640))
        add(name, born, n_area, skills, interests, tuple(certs), windows,
            created_on=joined, tags=frozenset(tags))  # fmt: skip
    return specs + _others(rnd, len(specs))


def _others(rnd: random.Random, offset: int) -> list[Spec]:
    """Applicants (with steps done), archived people and inactive people."""
    out: list[Spec] = []
    steps_by_applicant = (
        (), (), (ApplicantStep.APPLICATION,),
        (ApplicantStep.APPLICATION,), (ApplicantStep.APPLICATION, ApplicantStep.INTERVIEW),
        (ApplicantStep.APPLICATION, ApplicantStep.INTERVIEW, ApplicantStep.ORIENTATION),
        tuple(ApplicantStep), tuple(ApplicantStep),
    )  # fmt: skip
    stages = (
        "applied",
        "applied",
        "applied",
        "screening",
        "screening",
        "screening",
        "screening",
        "screening",
    )
    for k, name in enumerate(_APPLICANTS):
        parsed = _person(offset + k + 1, name, date(rnd.randint(1985, 2008), rnd.randint(1, 12), rnd.randint(1, 28)), rnd.choice(AREAS), set(), {rnd.choice((HUNGER, EDUCATION))}, (), _windows(rnd.choice(_PATTERNS)))  # fmt: skip
        out.append(
            Spec(
                parsed,
                "applicant",
                date(2027, 4, 11) - timedelta(days=3 + 4 * k),
                stages[k],
                steps_by_applicant[k],
            )
        )
    for k, name in enumerate(_ARCHIVED):
        parsed = _person(offset + 20 + k, name, date(rnd.randint(1970, 2000), rnd.randint(1, 12), rnd.randint(1, 28)), rnd.choice(AREAS), set(), {HUNGER}, (), _windows(rnd.choice(_PATTERNS)))  # fmt: skip
        out.append(
            Spec(
                parsed,
                "archived",
                date(2025, 4, 1),
                "",
                (),
                date(2027, 1, 5),
                tags=frozenset({"archived"}),
            )
        )
    for k, name in enumerate(_INACTIVE):
        parsed = _person(offset + 40 + k, name, date(rnd.randint(1970, 2000), rnd.randint(1, 12), rnd.randint(1, 28)), rnd.choice(AREAS), set(), {EDUCATION}, (), _windows(rnd.choice(_PATTERNS)))  # fmt: skip
        out.append(Spec(parsed, "inactive", date(2025, 4, 1), tags=frozenset({"inactive"})))
    return out

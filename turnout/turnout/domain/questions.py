"""Ask, step one: turn a typed question into a Reading (intent, entities, time, confidence).

It uses rules, not a cloud model, so it works offline and gives the same answer every time.
Close spellings are accepted with difflib; words are reduced to a crude stem so that drive,
driver and driving are the same word.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta
from difflib import SequenceMatcher, get_close_matches

from turnout.domain.formatting import MONTHS, WEEKDAYS
from turnout.domain.question_intents import INTENTS, Intent, IntentSpec


@dataclass(frozen=True)
class Entity:
    """Something the question names: a person, skill, certificate, program or shift."""

    kind: str
    value: str  # the real name in the data
    id: int | None = None

    @property
    def tag_id(self) -> str:
        """Stable id so the screen can ask to remove this reading."""
        return f"{self.kind}:{self.id if self.id is not None else self.value.lower()}"


@dataclass(frozen=True)
class TimeSpec:
    """A span of days, optionally narrowed to part of the day."""

    start: date
    end: date
    part: str = ""
    label: str = ""


@dataclass(frozen=True)
class Vocabulary:
    """Names in the data that a question may mention."""

    people: tuple[tuple[int, str], ...] = ()
    skills: tuple[str, ...] = ()
    certificates: tuple[str, ...] = ()
    programs: tuple[tuple[int, str], ...] = ()
    shifts: tuple[tuple[int, str], ...] = ()


@dataclass(frozen=True)
class Reading:
    """How a question was understood. intent is None when nothing fits."""

    text: str
    intent: Intent | None
    entities: tuple[Entity, ...]
    when: TimeSpec | None
    confidence: float
    closest: tuple[str, ...] = ()


_PAST_HINT = ("log", "work", "serv", "did", "hour", "miss", "was", "were", "total")
_GENERIC = {"certificate", "training", "check", "certification", "skill", "the", "and", "for"}
_PARTS = {
    "morning": "morning",
    "afternoon": "afternoon",
    "evening": "evening",
    "tonight": "evening",
}
PART_HOURS = {"morning": (6, 12), "afternoon": (12, 17), "evening": (17, 22)}


def stem(word: str) -> str:
    """Crude stem: drive, drives, driver, drivers and driving all become 'driv'."""
    w = re.sub(r"[^a-z0-9]", "", word.lower())
    for suffix in ("ing", "ers", "er", "ed", "es", "s", "e"):
        if w.endswith(suffix) and len(w) - len(suffix) >= 3:
            return w[: -len(suffix)]
    return w


def tokenize(text: str) -> list[str]:
    """Lowercase words with possessive endings removed: Maya's becomes maya."""
    cleaned = re.sub(r"['’]s\b", "", text.lower())
    return re.findall(r"[a-z0-9/]+", cleaned)


def _fuzzy_equal(a: str, b: str, cutoff: float = 0.84) -> bool:
    """True when two words are the same, or spelled closely enough."""
    return a == b or (len(a) >= 4 and SequenceMatcher(None, a, b).ratio() >= cutoff)


def _match_name(tokens: list[str], name: str, consumed: set[int]) -> list[int] | None:
    """Find a name (all its words, in order, fuzzy) in the tokens; return token positions."""
    words = tokenize(name)
    for start in range(len(tokens) - len(words) + 1):
        window = range(start, start + len(words))
        if any(i in consumed for i in window):
            continue
        if all(_fuzzy_equal(tokens[i], w) for i, w in zip(window, words, strict=True)):
            return list(window)
    return None


_NOT_NAMES = (
    {w.lower() for w in (*WEEKDAYS, *MONTHS)}
    | {word for spec in INTENTS for word, _ in spec.words}
    | {"when", "what", "which", "where", "who", "whom", "how", "many", "much", "does", "did"}
    | {"have", "this", "that", "next", "last", "shift", "shifts", "today", "tomorrow", "week"}
)  # Words that must never be mistaken, by a spelling guess, for someone's name.


def _find_people(tokens: list[str], vocab: Vocabulary, consumed: set[int]) -> list[Entity]:
    """Find full names first, then a first or last name that only one person has."""
    found: list[Entity] = []
    for pid, name in vocab.people:
        if hit := _match_name(tokens, name, consumed):
            consumed.update(hit)
            found.append(Entity("person", name, pid))
    parts: dict[str, list[tuple[int, str]]] = {}
    for pid, name in vocab.people:
        for word in tokenize(name):
            parts.setdefault(word, []).append((pid, name))
    for i, token in enumerate(tokens):
        if i in consumed or len(token) < 4:
            continue
        close = get_close_matches(token, list(parts), n=1, cutoff=0.8)
        if close and close[0] != token and token in _NOT_NAMES:
            continue  # "when" is not a misspelling of Wen, and "March" is not Marsh
        owners = dict(parts[close[0]]) if close else {}
        if len(owners) == 1 and not any(e.id in owners for e in found):
            ((pid, name),) = owners.items()
            consumed.add(i)
            found.append(Entity("person", name, pid))
    return found


def _find_named(
    tokens: list[str], kind: str, names: list[tuple[int | None, str]], consumed: set[int]
) -> list[Entity]:
    """Find whole names such as a shift title or program by their words, allowing typos."""
    found = []
    for ident, name in names:
        if hit := _match_name(tokens, name, consumed):
            consumed.update(hit)
            found.append(Entity(kind, name, ident))
    return found


def _find_by_stem(
    tokens: list[str], kind: str, names: tuple[str, ...], consumed: set[int]
) -> list[Entity]:
    """Match skills and certificates by the stems of their meaningful words."""
    text_stems = {stem(t) for i, t in enumerate(tokens) if i not in consumed}
    found = []
    for name in names:
        wanted = [stem(w) for w in tokenize(name) if w not in _GENERIC]
        for w in wanted:
            if w in text_stems or get_close_matches(w, text_stems, n=1, cutoff=0.82):
                found.append(Entity(kind, name))
                break
    return found


def _next_weekday(today: date, weekday: int, back: bool) -> date:
    """The coming (or, with back, the most recent) day with this weekday; today counts."""
    if back:
        return today - timedelta(days=(today.weekday() - weekday) % 7 or 7)
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def _month_span(year: int, month: int) -> tuple[date, date]:
    """First and last day of a month."""
    first = date(year, month, 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return first, nxt - timedelta(days=1)


def parse_when(tokens: list[str], text: str, today: date, consumed: set[int]) -> TimeSpec | None:
    """Find a day, week, weekend, month or part of the day in the question."""
    live = [t for i, t in enumerate(tokens) if i not in consumed]
    joined = " ".join(live)
    part = next((_PARTS[t] for t in live if t in _PARTS), "")
    monday = today - timedelta(days=today.weekday())
    span: TimeSpec | None = None
    if "this weekend" in joined or "weekend" in live:
        shift = 7 if "next weekend" in joined else 0
        sat = monday + timedelta(days=5 + shift)
        span = TimeSpec(sat, sat + timedelta(days=1), part, "this weekend")
    elif "next week" in joined:
        span = TimeSpec(monday + timedelta(days=7), monday + timedelta(days=13), part, "next week")
    elif "last week" in joined:
        span = TimeSpec(monday - timedelta(days=7), monday - timedelta(days=1), part, "last week")
    elif "this week" in joined:
        span = TimeSpec(monday, monday + timedelta(days=6), part, "this week")
    elif "last month" in joined:
        prev = today.replace(day=1) - timedelta(days=1)
        span = TimeSpec(*_month_span(prev.year, prev.month), part, "last month")
    elif "this month" in joined:
        span = TimeSpec(*_month_span(today.year, today.month), part, "this month")
    elif "next month" in joined:
        nxt = (today.replace(day=28) + timedelta(days=5)).replace(day=1)
        span = TimeSpec(*_month_span(nxt.year, nxt.month), part, "next month")
    elif "tomorrow" in live:
        day = today + timedelta(days=1)
        span = TimeSpec(day, day, part, "tomorrow")
    elif "today" in live or "tonight" in live:
        span = TimeSpec(today, today, part, "today")
    elif "yesterday" in live:
        day = today - timedelta(days=1)
        span = TimeSpec(day, day, part, "yesterday")
    else:
        span = _named_day_or_month(live, text, today, part)
    if span is None and part:
        return TimeSpec(today, today + timedelta(days=6), part, "")
    return span


def _named_day_or_month(live: list[str], text: str, today: date, part: str) -> TimeSpec | None:
    """Weekday names ('saturday', 'sat') and month names ('in March', 'april 17')."""
    for i, word in enumerate(live):
        for number, name in enumerate(WEEKDAYS):
            lower = name.lower()
            if word in (lower, lower + "s", lower[:3]) and (len(word) > 3 or word == lower[:3]):
                back = i > 0 and live[i - 1] == "last"
                day = _next_weekday(today, number, back)
                return TimeSpec(day, day, part, "")
        for number, name in enumerate(MONTHS, start=1):
            lower = name.lower()
            abbrev_ok = word == lower[:3] and lower != "may" and word != "mar"
            if (
                word == lower
                or abbrev_ok
                or (word == "may" and i > 0 and live[i - 1] in ("in", "during", "for", "of"))
            ):
                year = today.year
                past = any(h in text.lower() for h in _PAST_HINT)
                if number > today.month and past:
                    year -= 1
                if i + 1 < len(live) and live[i + 1].isdigit() and 1 <= int(live[i + 1]) <= 31:
                    try:
                        day = date(year, number, int(live[i + 1]))
                    except ValueError:
                        return None
                    return TimeSpec(day, day, part, "")
                return TimeSpec(*_month_span(year, number), part, "")
    slash = re.search(r"\b(\d{1,2})/(\d{1,2})\b", text)
    if slash:
        try:
            day = date(today.year, int(slash[1]), int(slash[2]))
        except ValueError:
            return None
        return TimeSpec(day, day, part, "")
    return None


def _score(spec: IntentSpec, stems: set[str], kinds: set[str]) -> float:
    """Points for one intent: its words plus needed entities; zero if a forbidden one shows."""
    if any(k in kinds for k in spec.forbids) or any(k not in kinds for k in spec.needs):
        return 0.0
    points = sum(w for word, w in spec.words if stem(word) in stems)
    points += 3 * len(spec.needs)
    return float(points)


def closest_questions(text: str, count: int = 3) -> tuple[str, ...]:
    """The example questions that look most like the typed text."""
    scored = sorted(
        INTENTS,
        key=lambda s: -SequenceMatcher(None, text.lower(), s.example.lower()).ratio(),
    )
    return tuple(s.example for s in scored[:count])


def read_question(
    text: str, vocab: Vocabulary, today: date, removed: frozenset[str] = frozenset()
) -> Reading:
    """Understand a question. Entities listed in `removed` (by tag id) are ignored."""
    tokens = tokenize(text)
    consumed: set[int] = set()
    entities = _find_named(tokens, "shift", [(i, t) for i, t in vocab.shifts], consumed)
    entities += _find_people(tokens, vocab, consumed)
    entities += _find_named(tokens, "program", [(i, t) for i, t in vocab.programs], consumed)
    entities += _find_by_stem(tokens, "certificate", vocab.certificates, consumed)
    entities += _find_by_stem(tokens, "skill", vocab.skills, consumed)
    entities = [e for e in entities if e.tag_id not in removed]
    when = parse_when(tokens, text, today, consumed)
    if when is not None and "when" in removed:
        when = None
    kinds = {e.kind for e in entities}
    stems = {stem(t) for i, t in enumerate(tokens)}
    scored = [(_score(spec, stems, kinds), spec) for spec in INTENTS]
    best_score, best = max(scored, key=lambda pair: pair[0])
    if best_score < 4 or not tokens:
        return Reading(text, None, tuple(entities), when, 0.0, closest_questions(text))
    top_possible = sum(w for _, w in best.words) + 3 * len(best.needs)
    confidence = min(1.0, best_score / max(top_possible * 0.5, 1))
    return Reading(text, best.intent, tuple(entities), when, round(confidence, 2))

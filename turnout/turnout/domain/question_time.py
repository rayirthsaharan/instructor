"""Ask: finding the time a question is about ("Saturday morning", "in March 2026", "4/20").

`find_time` looks at the words, marks the ones it used, and returns the span. It never guesses:
an impossible date ("February 30") or two different times ("today and tomorrow") come back as a
problem sentence, so Ask can say so instead of quietly dropping them.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

from turnout.domain.formatting import MONTHS, WEEKDAYS

FIRST_YEAR, LAST_YEAR = 1900, 2100  # years outside this are not a year anyone means here
PART_HOURS = {"morning": (6, 12), "afternoon": (12, 17), "evening": (17, 22)}
_PARTS = {"morning": "morning", "afternoon": "afternoon", "evening": "evening",
          "tonight": "evening", "night": "evening"}  # fmt: skip
_PAST_HINT = ("log", "work", "serv", "did", "hour", "miss", "was", "were", "total", "absent")
_MONTH_WORDS = {m.lower(): i for i, m in enumerate(MONTHS, start=1)}
_MONTH_WORDS.update({m.lower()[:3]: i for i, m in enumerate(MONTHS, start=1)})
_MONTH_WORDS["sept"] = 9
_WEEKDAY_WORDS: dict[str, int] = {}
for _number, _name in enumerate(WEEKDAYS):
    _low = _name.lower()
    _WEEKDAY_WORDS.update({_low: _number, _low + "s": _number, _low[:3]: _number})
_WEEKDAY_WORDS.update({"tues": 1, "thur": 3, "thurs": 3})
_WHICH = ("this", "next", "last", "coming")
_ORDINAL = re.compile(r"^(\d{1,2})(st|nd|rd|th)?$")
_SLASH = re.compile(r"^(\d{1,2})/(\d{1,2})(?:/(\d{4}))?$")


@dataclass(frozen=True)
class TimeSpec:
    """A span of days, optionally narrowed to part of the day."""

    start: date
    end: date
    part: str = ""
    label: str = ""
    days: tuple[date, ...] = ()  # only these days ("Saturday or Sunday"); empty means all

    def covers(self, day: date) -> bool:
        """Is the day in the span (and one of `days` when those are given)?"""
        return self.start <= day <= self.end and (not self.days or day in self.days)


@dataclass
class TimeFound:
    """What find_time saw: the span, the word positions it used, and any problems."""

    when: TimeSpec | None = None
    used: set[int] = field(default_factory=set)
    problems: list[str] = field(default_factory=list)
    several: list[TimeSpec] = field(default_factory=list)  # two or more different times
    several_words: str = ""  # those times as typed: "'March' and 'February'"


@dataclass
class _Span:
    start: date
    end: date
    label: str
    words: str  # the words as typed, to name them in a problem
    at: int = -1  # position of the word
    weekday: int = -1  # set when the span came from a weekday name ("Saturday")


def month_span(year: int, month: int) -> tuple[date, date]:
    """First and last day of a month."""
    first = date(year, month, 1)
    nxt = date(year + (month == 12), month % 12 + 1, 1)
    return first, nxt - timedelta(days=1)


def _day_number(word: str) -> int | None:
    """17 or 17th as a number from 1 to 31, otherwise None."""
    match = _ORDINAL.match(word)
    return int(match[1]) if match and 1 <= int(match[1]) <= 31 else None


def _year(word: str) -> int | None:
    """A four-digit number as a year (range checked later), otherwise None."""
    return int(word) if len(word) == 4 and word.isdigit() else None


def find_time(tokens: list[str], today: date, taken: set[int], past: bool = False) -> TimeFound:
    """Find days, weeks, months, years and parts of the day. Skips positions in `taken`.

    `past` (the question is in the past tense) makes "Saturday" mean the last Saturday.
    """
    found = TimeFound()
    spans: list[_Span] = []
    parts: list[tuple[str, str]] = []
    in_past = past
    past = past or any(h in t for t in tokens for h in _PAST_HINT)
    monday = today - timedelta(days=today.weekday())
    i = 0
    while i < len(tokens):
        if i in taken:
            i += 1
            continue
        word = tokens[i]
        before = tokens[i - 1] if i > 0 and i - 1 not in taken else ""
        after = tokens[i + 1] if i + 1 < len(tokens) and i + 1 not in taken else ""
        used = 1  # how many words this step used, starting at i
        lead = False  # True when the word before ("next", "last", ...) belongs to the time
        if word in _PARTS:
            parts.append((_PARTS[word], word))
            if word == "tonight":
                spans.append(_Span(today, today, "today", word))
        elif word in ("today", "tomorrow", "yesterday"):
            day = today + timedelta(days={"today": 0, "tomorrow": 1, "yesterday": -1}[word])
            spans.append(_Span(day, day, word, word))
        elif word in ("week", "weekend", "month", "year", "quarter") and (
            before in _WHICH or word == "weekend"
        ):
            lead = before in _WHICH
            spans.append(_named_span(word, before if lead else "this", today, monday))
        elif word in _WEEKDAY_WORDS:
            lead = before in _WHICH
            number = _WEEKDAY_WORDS[word]
            if before == "last":
                day = today - timedelta(days=(today.weekday() - number) % 7 or 7)
            elif in_past and before not in ("next", "this", "coming"):  # "who came on Saturday"
                day = today - timedelta(days=(today.weekday() - number) % 7)
            else:
                day = today + timedelta(days=(number - today.weekday()) % 7)
            spans.append(_Span(day, day, "", word, weekday=number))
        elif word in _MONTH_WORDS and _is_month(word, before, after):
            used = _month(tokens, i, today, past, spans, found, taken)
        elif slash := _SLASH.match(word):
            month, day_no = int(slash[1]), int(slash[2])
            year = int(slash[3]) if slash[3] else today.year
            try:
                day = date(year, month, day_no)
                spans.append(_Span(day, day, "", word))
            except ValueError:
                found.problems.append(f"{word} is not a real date.")
        elif (whole := _year(word)) is not None:
            if FIRST_YEAR <= whole <= LAST_YEAR:
                spans.append(_Span(date(whole, 1, 1), date(whole, 12, 31), f"in {whole}", word))
            else:
                found.problems.append(f"{word} is not a year I can use.")
        else:
            i += 1
            continue
        if spans and spans[-1].at < 0:
            spans[-1].at = i
        found.used.update(range(i - lead, i + used))
        i += used
    _settle(found, spans, parts, today, tokens)
    return found


def _is_month(word: str, before: str, after: str) -> bool:
    """'may' and 'mar' are months only next to a date word ("in May", "May 3")."""
    if word not in ("may", "mar", "jan", "jun", "jul", "aug", "dec", "nov", "oct", "sep"):
        return True
    return before in ("in", "during", "for", "of", "on", "since") or (
        _day_number(after) is not None or _year(after) is not None
    )


def _month(
    tokens: list[str],
    i: int,
    today: date,
    past: bool,
    spans: list[_Span],
    found: TimeFound,
    taken: set[int],
) -> int:
    """Read 'march', 'march 2026', 'april 17', 'april 17th 2027', 'feb 30'. Returns words used."""
    number = _MONTH_WORDS[tokens[i]]
    name = MONTHS[number - 1]
    nxt = tokens[i + 1] if i + 1 < len(tokens) and i + 1 not in taken else ""
    third = tokens[i + 2] if i + 2 < len(tokens) and i + 2 not in taken else ""
    day_no = _day_number(nxt)
    year = _year(third if day_no is not None else nxt)
    used = 1 + (day_no is not None) + (year is not None)
    if year is None:
        year = today.year - 1 if past and number > today.month else today.year
    elif not FIRST_YEAR <= year <= LAST_YEAR:
        found.problems.append(f"{year} is not a year I can use.")
        return used
    if day_no is None:
        spans.append(_Span(*month_span(year, number), "", name))
        return used
    try:
        day = date(year, number, day_no)
    except ValueError:
        found.problems.append(f"{name} {day_no} is not a real date in {year}.")
        return used
    spans.append(_Span(day, day, "", f"{name} {day_no}"))
    return used


def _named_span(word: str, which: str, today: date, monday: date) -> _Span:
    """this/next/last week, weekend, month or year."""
    step = {"this": 0, "coming": 0, "next": 1, "last": -1}[which]
    label = f"{which} {word}" if which != "coming" else f"this {word}"
    if word == "weekend":
        sat = monday + timedelta(days=5 + 7 * max(step, 0))
        return _Span(sat, sat + timedelta(days=1), label if step else "this weekend", label)
    if word == "week":
        start = monday + timedelta(days=7 * step)
        return _Span(start, start + timedelta(days=6), label, label)
    if word == "quarter":
        first = (today.month - 1) // 3 * 3 + 1 + 3 * step  # first month of the quarter
        year = today.year + (first - 1) // 12
        first = (first - 1) % 12 + 1
        return _Span(date(year, first, 1), month_span(year, first + 2)[1], label, label)
    if word == "month":
        month = today.month + step
        year = today.year + (month > 12) - (month < 1)
        month = (month - 1) % 12 + 1
        return _Span(*month_span(year, month), label, label)
    year = today.year + step
    return _Span(date(year, 1, 1), date(year, 12, 31), label, label)


def _settle(
    found: TimeFound, spans: list[_Span], parts: list[tuple[str, str]], today: date,
    tokens: list[str],
) -> None:  # fmt: skip
    """Turn what was seen into one TimeSpec.

    Two days joined by "or" ("Saturday or Sunday") become one span of just those days. Other
    different times are kept in `several`: a comparison can use two, anything else reports them.
    """
    if len({p for p, _ in parts}) > 1:
        words = " and ".join(f"'{w}'" for _, w in parts)
        found.problems.append(f"The question names more than one part of the day: {words}.")
        return
    part = parts[0][0] if parts else ""
    dates = {x.start for x in spans if x.weekday < 0 and x.start == x.end}
    # "Saturday April 3": the weekday only repeats the date, when it is that day of the week
    spans = [x for x in spans if x.weekday < 0 or all(d.weekday() != x.weekday for d in dates)]
    distinct = list({(s.start, s.end): s for s in spans}.values())
    if len(distinct) > 1:
        ors = [i for i, t in enumerate(tokens) if t == "or" and i not in found.used]
        joined = all(
            any(a.at < i < b.at for i in ors) for a, b in zip(distinct, distinct[1:], strict=False)
        )
        if joined and all(s.start == s.end for s in distinct):
            found.used.update(i for i in ors if distinct[0].at < i < distinct[-1].at)
            days = tuple(sorted(s.start for s in distinct))
            label = "on " + " or ".join(s.words.capitalize() for s in distinct)
            found.when = TimeSpec(days[0], days[-1], part, label, days)
            return
        found.several = [TimeSpec(s.start, s.end, part, s.label) for s in distinct]
        found.several_words = " and ".join(f"'{s.words}'" for s in distinct)
        return
    if spans:
        found.when = TimeSpec(spans[0].start, spans[0].end, part, spans[0].label)
    elif part:  # "who is free in the morning": mornings in the coming week
        found.when = TimeSpec(today, today + timedelta(days=6), part, "")

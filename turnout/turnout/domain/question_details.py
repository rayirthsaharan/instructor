"""Ask, step 7 and helpers: ages, numbers, "not", the asker's "I", tense, greetings, ranks.

Like question_names.py, each step marks the word positions it used.
"""

from __future__ import annotations

from turnout.domain.question_names import Entity, Vocabulary, Work
from turnout.domain.question_words import (
    AGE_ABOVE,
    AGE_BELOW,
    AGE_GROUPS,
    FEWEST_WORDS,
    FUTURE_WORDS,
    GREETING_WORDS,
    MOST_WORDS,
    PAST_WORDS,
    RANK_GROUPS,
    RANK_MEASURES,
    SELF_WORDS,
)


# ----- ages and plain numbers
def _number(word: str) -> int | None:
    """A whole number from 1 to 999, otherwise None."""
    return int(word) if word.isdigit() and 0 < int(word) < 1000 else None


def find_age(work: Work) -> None:
    """'under 18', 'younger than 16', 'over 65', '18 or older', 'aged 16', 'is 16', 'minors'."""
    t, free = work.texts, set(work.free())

    def at(i: int) -> str:
        return t[i] if i in free and 0 <= i < len(t) else ""

    for i in sorted(free):
        word, found, used = t[i], None, [i]
        if word in AGE_GROUPS:
            found = AGE_GROUPS[word]
        elif word in AGE_BELOW | AGE_ABOVE:
            j = i + 1 + (at(i + 1) == "than")
            if (n := _number(at(j))) is not None:
                found = (0, n - 1) if word in AGE_BELOW else (n + 1, 200)
                used = list(range(i, j + 1))
        elif (n := _number(word)) is not None and n <= 120:
            if at(i + 1) == "or" and at(i + 2) in AGE_BELOW | AGE_ABOVE | {"more", "less"}:
                found = (0, n) if at(i + 2) in AGE_BELOW | {"less"} else (n, 200)
                used = [i, i + 1, i + 2]
            elif at(i - 1) in ("aged", "age", "is", "are", "turning") or at(i + 1) == "years":
                found = (n, n)
                used = [i - 1, i] if at(i - 1) in ("aged", "age", "turning") else [i]
                used += [i + 1, i + 2] if at(i + 1) == "years" and at(i + 2) == "old" else []
        if found is not None:
            low, high = found
            label = (f"under {high + 1}" if low == 0 else f"{low} or older" if high >= 200
                     else str(low) if low == high else f"{low} to {high}")  # fmt: skip
            work.age = found
            work.entities.append(Entity("age", label, at=i))
            work.taken.update(used)
            return


def find_number(work: Work) -> None:
    """The first plain number left ("hours until 40", "top 5"), kept for intents that use one."""
    for i in work.free():
        if (n := _number(work.texts[i])) is not None:
            work.number = n
            work.taken.add(i)
            return


def scope_negations(work: Work, negations: list[int]) -> bool:
    """Each "not" turns around the next certificate, skill, area or age after it.

    Returns True when a "not" is left that applies to nothing named ("who isn't free").
    """
    left = False
    conditions = sorted((e.at, n) for n, e in enumerate(work.entities)
                        if e.kind in ("certificate", "skill", "area", "age"))  # fmt: skip
    for pos in negations:
        if {"free", "available"} & set(work.texts[pos + 1 : pos + 3]):
            left = True  # "not free" is about the time, not about a skill named later
            continue
        target = next((n for at, n in conditions if at > pos), None)
        if target is None or work.entities[target].negated:
            left = True
            continue
        e = work.entities[target]
        work.entities[target] = Entity(e.kind, e.value, e.id, True, e.at)
    return left


def find_self(work: Work, vocab: Vocabulary) -> None:
    """'I', 'me', 'my' become the asker (only when the vocabulary says who that is)."""
    if vocab.me is None:
        return
    pid, name = vocab.me
    for i in work.free():
        if work.texts[i] in SELF_WORDS:
            work.taken.add(i)
            if all(e.id != pid for e in work.entities):
                work.entities.append(Entity("person", name, pid, at=i))


def tense_of(texts: list[str]) -> str:
    """'past' ("did", "been", "came"), 'future' ("will", "upcoming") or '' for either.

    "has Uma been coming" is past: a past word wins over "coming".
    """
    if PAST_WORDS & set(texts):
        return "past"
    return "future" if FUTURE_WORDS & set(texts) else ""


def is_greeting(texts: list[str]) -> bool:
    """'hello', 'thanks', 'help', 'good morning', or nothing typed at all."""
    return set(texts) <= GREETING_WORDS


def find_rank(work: Work) -> tuple[str, str, str]:
    """For 'which program has the most hours': ('most', 'program', 'hours'). Empty if none.

    The superlative word is marked used; the group and measure words stay for the intent's
    own word list, so they are still accounted for.
    """
    order = group = measure = ""
    for i in work.free():
        word = work.texts[i]
        if not order and word in MOST_WORDS | FEWEST_WORDS:
            order = "most" if word in MOST_WORDS else "fewest"
            measure = "age" if word in ("youngest", "oldest") else measure
        elif word in RANK_GROUPS and not group:
            group = RANK_GROUPS[word]
        elif word in RANK_MEASURES and not measure:
            measure = RANK_MEASURES[word]
    texts = work.texts
    if any(a == "no" and b.startswith("show") for a, b in zip(texts, texts[1:], strict=False)):
        measure = measure or "missed"  # "the most no shows"
    return order, group or "volunteer", measure

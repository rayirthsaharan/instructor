"""Ask, steps 1 to 6: split a question into words and find the things it names.

Each step marks the word positions it used (`Work.taken`), so the next step and the final
check ("is every word used?") see only what is left. Nothing here decides what is asked.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from turnout.domain.formatting import MONTHS, WEEKDAYS
from turnout.domain.question_help import TOPICS, HelpTopic, topic_words
from turnout.domain.question_intents import INTENTS
from turnout.domain.question_words import (
    ACTION_WORDS,
    AGE_ABOVE,
    AGE_BELOW,
    AGE_GROUPS,
    COMMON_WORDS,
    CONTRACTIONS,
    GROUP_WORDS,
    NAME_SLOT_WORDS,
    NEGATIONS,
    STOP_WORDS,
    _words,
    stem,
)

_TIME_WORDS = _words(
    "today tomorrow yesterday week weekend month year quarter morning afternoon "
    "evening tonight night next last this"
)
_GENERIC = {"certificate", "certification", "training", "experience", "skill", "check"}


@dataclass(frozen=True)
class Entity:
    """Something the question names: a person, skill, certificate, program, shift, area, age."""

    kind: str
    value: str  # the real name in the data ("under 18" for an age)
    id: int | None = None
    negated: bool = False  # "doesn't speak Spanish": this condition is turned around
    at: int = field(default=-1, compare=False)  # position of its first word in the question

    @property
    def tag_id(self) -> str:
        """Stable id so the screen can ask to remove this reading."""
        return f"{self.kind}:{self.id if self.id is not None else self.value.lower()}"


@dataclass(frozen=True)
class Vocabulary:
    """Names in the data that a question may mention, and the help topics the asker may see."""

    people: tuple[tuple[int, str], ...] = ()
    skills: tuple[str, ...] = ()
    certificates: tuple[str, ...] = ()
    programs: tuple[tuple[int, str], ...] = ()
    shifts: tuple[tuple[int, str], ...] = ()
    help_topics: tuple[HelpTopic, ...] = TOPICS
    areas: tuple[str, ...] = ()
    roles: tuple[str, ...] = ()  # role names on shifts: Driver, Tutor ...


@dataclass(frozen=True)
class Word:
    """One word of the question: lowercase text, the text as typed, and whether it had 's."""

    text: str
    raw: str
    possessive: bool


@dataclass
class Work:
    """What the reading steps share: the words, which are used, and what was found."""

    words: list[Word]
    taken: set[int] = field(default_factory=set)
    entities: list[Entity] = field(default_factory=list)
    choices: list[Entity] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)
    age: tuple[int, int] | None = None
    number: int | None = None

    @property
    def texts(self) -> list[str]:
        """The lowercase words."""
        return [w.text for w in self.words]

    def free(self) -> list[int]:
        """Positions not yet used."""
        return [i for i in range(len(self.words)) if i not in self.taken]


# ----- step 1: words
def split_words(text: str) -> list[Word]:
    """Words, with contractions spelled out ("can't" -> "cannot") and a possessive 's noted."""
    text = text.replace("\u2019", "'")
    for short, full in CONTRACTIONS.items():
        text = re.sub(re.escape(short) + r"\b", full, text, flags=re.IGNORECASE)
    out = []
    for raw in re.findall(r"[A-Za-z0-9/]+(?:'[A-Za-z]+)?", text):
        base, _, ending = raw.partition("'")
        out.append(Word(base.lower(), base, ending.lower() == "s"))
    return out


def tokenize(text: str) -> list[str]:
    """Lowercase words with possessive endings removed: Maya's becomes maya."""
    return [w.text for w in split_words(text)]


def known_words(vocab: Vocabulary) -> set[str]:
    """Words Ask knows. They are never guessed to be a misspelled name or skill."""
    return set(COMMON_WORDS) | asks_vocabulary(vocab)


def asks_vocabulary(vocab: Vocabulary) -> set[str]:
    """Words Ask itself uses (not everyday English): a word outside this is "not recognized"."""
    known = set(STOP_WORDS | NEGATIONS | set(ACTION_WORDS) | set(GROUP_WORDS) | AGE_BELOW)
    known |= AGE_ABOVE | set(AGE_GROUPS) | {"or", "and", "than", "years", "old"}
    known |= {w for spec in INTENTS for w, _ in spec.words}
    known |= {m.lower() for m in MONTHS} | {d.lower() for d in WEEKDAYS}
    known |= set(_TIME_WORDS)
    known |= {w for t in vocab.help_topics for w in topic_words(t.title + " " + t.keywords)}
    names = [*vocab.skills, *vocab.certificates, *vocab.areas, *vocab.roles]
    names += [n for _, n in (*vocab.programs, *vocab.shifts, *vocab.people)]
    for name in names:
        known |= set(tokenize(name))
    return known


def close(word: str, target: str, cutoff: float) -> bool:
    """A spelling guess: same first letter and similar enough (difflib ratio)."""
    return (
        len(word) >= 3
        and word[0] == target[0]
        and SequenceMatcher(None, word, target).ratio() >= cutoff
    )


# ----- step 2: whole names
def _same(word: str, target: str, known: set[str], loose: bool) -> tuple[bool, bool]:
    """(matches, was a spelling guess). `loose` also accepts the same stem (drivers/driver)."""
    if word == target or (loose and stem(word) == stem(target)):
        return True, False
    if word not in known and len(word) >= 4 and close(stem(word), stem(target), 0.8):
        return True, True
    return False, False


def find_phrases(work: Work, vocab: Vocabulary, known: set[str]) -> None:
    """Whole names of shifts, programs, certificates, skills, areas and people, longest first."""
    named: list[tuple[str, str, list[int | None]]] = []  # (kind, name, ids)
    named += [("shift", n, [i]) for i, n in vocab.shifts]
    named += [("program", n, [i]) for i, n in vocab.programs]
    named += [("certificate", n, [None]) for n in vocab.certificates]
    named += [("skill", n, [None]) for n in vocab.skills]
    named += [("area", n, [None]) for n in vocab.areas]
    people: dict[str, list[int | None]] = {}
    shown: dict[str, str] = {}
    for pid, name in vocab.people:
        key = " ".join(tokenize(name))
        people.setdefault(key, []).append(pid)
        shown[key] = name
    named += [("person", shown[key], ids) for key, ids in people.items()]
    named.sort(key=lambda item: -len(tokenize(item[1])))
    for kind, name, ids in named:
        parts = tokenize(name)
        if kind == "person" and len(parts) < 2:
            continue  # one-word names are handled with first and last names
        hit = _window(work, parts, known, loose=kind != "person")
        if hit is None:
            continue
        window, guessed = hit
        work.taken.update(window)
        if guessed:
            typed = " ".join(work.words[i].raw for i in window)
            work.notes.append(f"I read '{typed}' as {name}.")
        found = [Entity(kind, name, ident, at=window[0]) for ident in ids]
        (work.choices if len(found) > 1 else work.entities).extend(found)


def _window(
    work: Work, parts: list[str], known: set[str], loose: bool
) -> tuple[list[int], bool] | None:
    """Where the words of a name appear in a row among the unused words, and if guessed."""
    for start in range(len(work.words) - len(parts) + 1):
        window = list(range(start, start + len(parts)))
        if any(i in work.taken for i in window):
            continue
        results = [
            _same(work.texts[i], p, known, loose) for i, p in zip(window, parts, strict=True)
        ]
        if all(ok for ok, _ in results):
            return window, any(g for _, g in results)
    return None


def find_roles(work: Work, vocab: Vocabulary) -> None:
    """A role name typed exactly, usually as a plural: 'tutors', 'the drivers'.

    Only the exact word or its plural counts, so 'tutoring' stays the program and 'drive'
    stays the certificate.
    """
    longer = [tokenize(n) for n in (*vocab.certificates, *vocab.skills)]
    longer += [tokenize(n) for _, n in (*vocab.programs, *vocab.shifts)]
    longer = [parts for parts in longer if len(parts) > 1]
    for role in vocab.roles:
        low = role.lower()
        for i in work.free():
            ahead = [stem(w) for w in work.texts[i : i + 4]]
            if any(ahead[: len(parts)] == [stem(w) for w in parts] for parts in longer):
                continue  # 'driver certificate' is the certificate, not the role
            if work.texts[i] in (low, low + "s") and all(e.value != role for e in work.entities):
                work.taken.add(i)
                work.entities.append(Entity("role", role, at=i))


# ----- step 4: a single skill or certificate word
def find_skill_words(work: Work, vocab: Vocabulary, known: set[str]) -> None:
    """'drive' finds Driver certificate and 'lifting' finds Lifting training."""
    kinds = [("certificate", n) for n in vocab.certificates] + [("skill", n) for n in vocab.skills]
    for kind, name in kinds:
        telling = [w for w in tokenize(name) if w not in _GENERIC | COMMON_WORDS | STOP_WORDS]
        for i in work.free():
            if not any(_same(work.texts[i], w, known, loose=True)[0] for w in telling):
                continue
            work.taken.add(i)
            if all(e.value != name for e in work.entities):
                work.entities.append(Entity(kind, name, at=i))
                if not any(_same(work.texts[i], w, set(), loose=True)[0] for w in telling):
                    work.notes.append(f"I read '{work.words[i].raw}' as {name}.")


# ----- steps 5 and 6: first or last names
def _name_fits(work: Work, i: int) -> bool:
    """A name fits after 'for', 'did', 'does' ... or when the word had 's (Grace's)."""
    before = work.texts[i - 1] if i > 0 else ""
    return work.words[i].possessive or before in NAME_SLOT_WORDS


def find_single_names(work: Work, vocab: Vocabulary, known: set[str]) -> None:
    """Exact first or last names, then spelling guesses where a name fits."""
    owners: dict[str, list[tuple[int, str]]] = {}
    for pid, name in vocab.people:
        for part in tokenize(name):
            owners.setdefault(part, []).append((pid, name))
    already = {e.id for e in work.entities if e.kind == "person"}
    plain = known - {w for _, n in vocab.people for w in tokenize(n)}  # known, not as a name
    for i in work.free():
        word = work.texts[i]
        if word in owners and (word not in plain or _name_fits(work, i)):
            _add_people(work, i, owners[word], already, "")
    for i in work.free():
        word = work.texts[i]
        if word in known or not word.isalpha() or not _name_fits(work, i):
            continue
        scored = [(SequenceMatcher(None, word, part).ratio(), part) for part in owners
                  if close(word, part, 0.75)]  # fmt: skip
        if scored:
            best = max(r for r, _ in scored)
            matches = [hit for r, part in scored if r == best for hit in owners[part]]
            _add_people(work, i, matches, already, work.words[i].raw)


def _add_people(
    work: Work, i: int, matches: list[tuple[int, str]], already: set[int | None], typed: str
) -> None:
    """One person found, or a choice between several. `typed` is set for a spelling guess."""
    work.taken.add(i)
    people = {pid: name for pid, name in matches if pid not in already}
    if len(people) == 1:
        ((pid, name),) = people.items()
        work.entities.append(Entity("person", name, pid, at=i))
        already.add(pid)
        if typed:
            work.notes.append(f"I read '{typed}' as {name}.")
    elif people:
        work.choices.extend(Entity("person", n, pid, at=i) for pid, n in people.items())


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

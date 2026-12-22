"""Ask: turn a typed question into a Reading, and account for every word in it.

It uses rules, not a cloud model, so it works offline and gives the same answer every time.
The steps, in order (each one marks the words it used; see question_names.py for 1 to 6):

1. Split into words, spelling out "can't" and noting "Maya's".
2. Whole names, longest first: shifts, programs, certificates, skills, areas, full names.
3. The time ("Saturday morning", "Saturday or Sunday", "last quarter"); impossible dates
   become problems.
4. A single skill or certificate word ("drive" for Driver certificate).
5. First or last names; an ordinary word is a name only where a name fits ("Grace's").
6. Spelling guesses for names only where a name fits ("hours for Danl"), said out loud.
7. Ages ("under 18"), a plain number ("until 40"), and what each "not" applies to.
8. Pick the kind of question: an order ("book Daniel") or a how-to ("how do I ...") first;
   otherwise score every intent. A name or time on its own ("Saturday") is a lookup.
9. Account for every word. Anything left over, contradictory, invalid, or a "not" the intent
   cannot handle is reported, and the Reading is not `understood`.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from difflib import SequenceMatcher

from turnout.domain.question_details import (
    find_age,
    find_number,
    find_rank,
    find_self,
    is_greeting,
    scope_negations,
    tense_of,
)
from turnout.domain.question_help import TITLE_IGNORE, HelpTopic, as_question, pick_topic
from turnout.domain.question_intents import INTENTS, INVERT, NO_NOT, PHRASE, Intent, IntentSpec
from turnout.domain.question_names import (
    Entity,
    Vocabulary,
    Work,
    asks_vocabulary,
    find_phrases,
    find_roles,
    find_single_names,
    find_skill_words,
    known_words,
    split_words,
    tokenize,
)
from turnout.domain.question_time import PART_HOURS, TimeFound, TimeSpec, find_time
from turnout.domain.question_words import (
    ACTION_LEAD,
    ACTION_WORDS,
    GROUP_WORDS,
    NEGATIONS,
    STOP_WORDS,
    UNSUPPORTED,
    stem,
)

__all__ = ["PART_HOURS", "Entity", "Reading", "TimeSpec", "Vocabulary", "read_question",
           "stem", "tokenize"]  # fmt: skip

MIN_SCORE = 4  # an intent needs at least this many points to be chosen
_HOW_TO = {"how": {"do", "to", "can", "should", "would", "does", "could"},
           "where": {"do", "can", "is", "are", "does"}, "help": {"me"}}  # fmt: skip
_CODE = re.compile(r";|--|=|[<>{}]")  # text that looks like code ("'; DELETE FROM ...")
# A name or a time on its own is a lookup: what kind of thing it is decides the answer.
_LOOKUP = {"shift": Intent.WHO_ON_SHIFT, "program": Intent.PROGRAM_SUMMARY,
           "person": Intent.PERSON_SUMMARY, "area": Intent.PEOPLE_IN_AREA,
           "age": Intent.PEOPLE_BY_AGE, "certificate": Intent.PEOPLE_BY_CERTIFICATE,
           "skill": Intent.PEOPLE_BY_SKILL, "role": Intent.ROLE_PEOPLE}  # fmt: skip


@dataclass(frozen=True)
class Reading:
    """How a question was understood.

    `understood` is True only when an intent was chosen and nothing is left over: no unused
    words, no problems (impossible date, two times, an unsupported "not") and no choice
    between two people.
    """

    text: str
    intent: Intent | None
    entities: tuple[Entity, ...]
    when: TimeSpec | None
    confidence: float
    closest: tuple[str, ...] = ()
    unused: tuple[str, ...] = ()  # words or names the answer could not use
    problems: tuple[str, ...] = ()  # sentences: "February 30 is not a real date in 2027."
    notes: tuple[str, ...] = ()  # spelling guesses: "I read 'Danl' as Daniel Okafor."
    choices: tuple[Entity, ...] = ()  # two or more people one name could mean
    negated: bool = False  # "who is NOT free": the time condition is turned around
    topic: HelpTopic | None = None  # the help topic for a how-to question
    unknown: tuple[str, ...] = ()  # unused words Ask does not know at all ("quit", "rain")
    age: tuple[int, int] | None = None  # youngest and oldest age asked about
    number: int | None = None  # a plain number ("hours until 40")
    periods: tuple[TimeSpec, ...] = ()  # the two times of a comparison
    action: str = ""  # for an order: "book", "remove", "edit" ...
    group: str = ""  # for "hours by ...": program, month, volunteer, skill or age_band
    rest: tuple[str, ...] = ()  # for an order: the other words, to pick the right screen
    tense: str = ""  # "past" ("did", "been") or "future" ("will"), from the words typed
    rank: tuple[str, str, str] = ("", "", "")  # ("most", "program", "hours") for a ranking

    @property
    def understood(self) -> bool:
        """True when Ask can answer exactly what was asked."""
        return self.intent is not None and not (self.unused or self.problems or self.choices)


def _how_to_positions(texts: list[str]) -> set[int]:
    """Positions of 'how do', 'how to', 'where can', 'help me' ... (a how-to question)."""
    for i, word in enumerate(texts[:-1]):
        if texts[i + 1] in _HOW_TO.get(word, set()):
            return {i, i + 1}
    return set()


def _action_position(work: Work) -> int | None:
    """Where an order's verb is: the first word after 'please', 'can you' ... ('book', 'delete')."""
    for i, word in enumerate(work.texts):
        if word in ACTION_LEAD:
            continue
        return i if word in ACTION_WORDS and i not in work.taken else None
    return None


def _not_allowed_here(spec: IntentSpec, work: Work, negations: list[int]) -> bool:
    """True when the question has a "not" this intent cannot handle."""
    if not negations or spec.negation == INVERT:
        return False
    if spec.negation == PHRASE:
        near = {stem(w) for i in negations for w in work.texts[i + 1 : i + 4]}
        return not near & {stem(w) for w in spec.not_with}
    return spec.negation == NO_NOT


def _unusable(spec: IntentSpec, work: Work, time: TimeFound, negations: list[int]) -> list[str]:
    """Things the question names that this intent cannot take into account."""
    out = [e.value for e in work.entities if e.kind not in spec.needs + spec.uses]
    people = [e for e in work.entities if e.kind == "person"]
    if "person" in spec.needs and spec.one_person:
        out += [p.value for p in people[1:]]
    if (time.when or time.several) and not spec.time:
        out.append("time")
    if time.several and (spec.intent is not Intent.COMPARE or len(time.several) != 2):
        out.append("times")
    if work.number is not None and not spec.number:
        out.append(str(work.number))
    when = time.when
    if when and work.today and spec.tense and spec.time:  # "who came" + a day still to come
        too_early = spec.tense == "future" and when.end < work.today
        if too_early or (spec.tense == "past" and when.start > work.today):
            out.append("tense")
    if _not_allowed_here(spec, work, negations):
        out.append("not")
    return out


def _score(spec: IntentSpec, work: Work, time: TimeFound, negations: list[int],
           leftover: list[int]) -> tuple[int, int]:  # fmt: skip
    """(points, net) for one intent.

    Points: its words' weights, 3 for each thing it needs, 2 for each thing it can also use and
    1 for a time it can use. Zero without what it needs. Net subtracts 3 for each thing it
    cannot use and 1 for each word it leaves unexplained: the intent that explains the most of
    the question wins, but only if its points reach MIN_SCORE.
    """
    kinds = {e.kind for e in work.entities} | ({"person"} if work.choices else set())
    words = {work.texts[i] for i in work.free()} | {work.texts[i] for i in negations}
    if any(k not in kinds for k in spec.needs):
        return 0, 0
    if words & set(spec.must_not) or (spec.must_have and not words & set(spec.must_have)):
        return 0, 0  # "expired" means already ended: not the same question as "expiring"
    if spec.tense and work.tense and spec.tense != work.tense:
        return 0, 0  # "has Uma been coming" is about the past: not about shifts to come
    stems = {stem(work.texts[i]) for i in work.free()}
    own = {stem(w) for w, _ in spec.words}
    best: dict[str, int] = {}  # each stem counts once ("worked" and "working" are one word)
    for word, w in spec.words:
        if stem(word) in stems:
            best[stem(word)] = max(best.get(stem(word), 0), w)
    points = sum(best.values())
    points += 3 * len(spec.needs)
    points += 2 * len({e.kind for e in work.entities if e.kind in spec.uses} - set(spec.needs))
    points += 1 if (time.when or time.several) and spec.time else 0
    loose = sum(1 for i in leftover if stem(work.texts[i]) not in own)
    return points, points - 3 * len(_unusable(spec, work, time, negations)) - loose


def closest_questions(text: str, count: int = 3, pool: tuple[str, ...] = ()) -> tuple[str, ...]:
    """The example questions (or those in `pool`) that look most like the typed text."""
    examples = pool or tuple(s.example for s in INTENTS if s.intent is not Intent.ACTION)
    ranked = sorted(examples, key=lambda q: -SequenceMatcher(None, text.lower(), q.lower()).ratio())
    return tuple(ranked[:count])


class _Builder:
    """Collects what was found and makes the Reading (one place, so every exit is the same)."""

    def __init__(self, text: str, vocab: Vocabulary, work: Work, time: TimeFound,
                 when: TimeSpec | None) -> None:  # fmt: skip
        self.text, self.vocab, self.work, self.time, self.when = text, vocab, work, time, when
        self.own_words = asks_vocabulary(vocab)
        self.reasons: list[str] = []  # why Ask does not answer this ("birthdays")

    def make(self, intent: Intent | None, confidence: float, unused: list[str],
             problems: list[str], **extra: object) -> Reading:  # fmt: skip
        problems = [*self.time.problems, *self.reasons, *problems]
        understood = intent is not None and not (unused or problems or self.work.choices)
        pool = (
            tuple(as_question(t) for t in self.vocab.help_topics) if intent is Intent.HELP else ()
        )
        unknown = [w for w in unused if w.lower() not in self.own_words and " " not in w]
        return Reading(
            self.text, intent, tuple(self.work.entities), self.when, confidence,
            () if understood else closest_questions(self.text, 3, pool),
            tuple(dict.fromkeys(unused)), tuple(problems), tuple(self.work.notes),
            tuple(self.work.choices), unknown=tuple(dict.fromkeys(unknown)), age=self.work.age,
            number=self.work.number, **extra,  # type: ignore[arg-type]
        )  # fmt: skip


def read_question(
    text: str, vocab: Vocabulary, today: date, removed: frozenset[str] = frozenset()
) -> Reading:
    """Understand a question. Entities listed in `removed` (by tag id) are ignored."""
    work = Work(split_words(text), today=today, tense="")
    work.tense = tense_of(work.texts)
    if is_greeting(work.texts):  # "hello", "thanks", "help", or nothing typed
        return _Builder(text, vocab, work, TimeFound(), None).make(Intent.GREETING, 1.0, [], [])
    known = known_words(vocab)
    find_roles(work, vocab)
    find_phrases(work, vocab, known)
    time = find_time(work.texts, today, work.taken, past=work.tense == "past")
    work.taken |= time.used
    if "when" in removed:
        time = TimeFound(used=time.used)
    find_skill_words(work, vocab, known)
    find_single_names(work, vocab, known)
    find_self(work, vocab)
    find_age(work)
    negations = [i for i in work.free() if work.texts[i] in NEGATIONS]
    work.taken |= set(negations)
    not_free = scope_negations(work, negations)
    work.entities = [e for e in work.entities if e.tag_id not in removed]
    build = _Builder(text, vocab, work, time, time.when)
    build.reasons = [UNSUPPORTED[w] for w in dict.fromkeys(work.texts) if w in UNSUPPORTED]
    how_to = _how_to_positions(work.texts)
    if (
        how_to
        and work.texts[min(how_to)] == "where"
        and any(e.kind in ("shift", "program", "person") for e in work.entities)
    ):
        how_to = set()  # "where is Homework help" asks about the shift, not how to use Turnout
    if how_to:
        return _how_to(work, vocab, how_to, negations, build)
    action = None if _CODE.search(text) else _action_position(work)  # code is never an order
    others = {work.texts[i] for i in work.free() if i != action}
    if action is not None and others <= build.own_words:  # "drop table" is not an order
        work.taken.add(action)
        rest = tuple(work.words[i].raw for i in work.free() if work.texts[i] not in STOP_WORDS)
        return build.make(Intent.ACTION, 1.0, [], [], action=ACTION_WORDS[work.texts[action]],
                          rest=rest)  # fmt: skip
    find_number(work)
    leftover = [i for i in work.free() if work.texts[i] not in STOP_WORDS]
    scored = [(*_score(s, work, time, negations, leftover), n, s) for n, s in enumerate(INTENTS)
              if s.intent not in (Intent.HELP, Intent.ACTION)]  # fmt: skip
    possible = [x for x in scored if x[0] >= MIN_SCORE]
    if not possible and work.tense and not negations:  # would the other tense fit? Say so.
        work.tense = ""
        retry = [(*_score(s, work, time, negations, leftover), n, s) for n, s in enumerate(INTENTS)
                 if s.intent not in (Intent.HELP, Intent.ACTION)]  # fmt: skip
        fits = [x for x in retry if x[0] >= MIN_SCORE and x[3].tense]
        if fits:
            spec = max(fits, key=lambda x: (x[1], x[0], -x[2]))[3]
            side = "what is still to come" if spec.tense == "future" else "what already happened"
            return build.make(spec.intent, 0.5, [], [f"This kind of question is about {side}, "
                              "so I can't answer it in that tense."])  # fmt: skip
    if not possible:
        return _lookup(work, time, negations, leftover, build)
    points, net, _, spec = max(possible, key=lambda x: (x[1], x[0], -x[2]))
    unused, problems = _account(work, spec, leftover, time, negations)
    top = sum(w for _, w in spec.words) + 3 * len(spec.needs)
    confidence = round(min(1.0, max(net, 1) / max(top * 0.5, 1)), 2)
    group = next((GROUP_WORDS[w] for w in work.texts if w in GROUP_WORDS), "program")
    return build.make(
        spec.intent, confidence, unused, problems,
        negated=not_free and bool(negations) and spec.negation == INVERT,
        periods=tuple(time.several) if spec.intent is Intent.COMPARE else (),
        group=group if spec.intent is Intent.HOURS_BY else "", tense=work.tense,
        rank=find_rank(work) if spec.intent is Intent.RANK else ("", "", ""),
    )  # fmt: skip


def _how_to(work: Work, vocab: Vocabulary, how_to: set[int], negations: list[int],
            build: _Builder) -> Reading:  # fmt: skip
    """'How do I ...': the best help topic for the words, or a plain "no how-to for that"."""
    asked = [work.texts[i] for i in work.free() if i not in how_to
             and work.texts[i] not in TITLE_IGNORE]  # fmt: skip
    topic, used = pick_topic(asked, vocab.help_topics)
    if topic is None:
        return build.make(Intent.HELP, 0.5, [], ["I have no how-to answer for that yet."])
    rest = [work.words[i].raw for i in work.free() if i not in how_to
            and work.texts[i] not in used | TITLE_IGNORE | STOP_WORDS]  # fmt: skip
    problems = ["I cannot answer a how-to question with 'not' in it."] if negations else []
    return build.make(Intent.HELP, 1.0, rest, problems, topic=topic)


def _lookup(work: Work, time: TimeFound, negations: list[int], leftover: list[int],
            build: _Builder) -> Reading:  # fmt: skip
    """A name or a time on its own ("Saturday", "Park cleanup", "drivers"): show that thing."""
    kinds = {e.kind for e in work.entities}
    if (
        not kinds and not time.when and leftover and not negations and "who" not in work.texts
    ):  # "what is reliability": a help topic?
        asked = [work.texts[i] for i in leftover]
        topic, used = pick_topic(asked, build.vocab.help_topics)
        if topic is not None and set(asked) <= used:
            return build.make(Intent.HELP, 0.8, [], [], topic=topic)
    words = [work.words[i].raw for i in leftover]
    if words or negations or work.choices or work.number is not None or time.several:
        problems = (
            ["I can't answer that kind of question with 'not' in it yet."] if negations else []
        )
        return build.make(None, 0.0, words, problems)
    if not kinds and time.when is not None:
        return build.make(Intent.SHIFT_LIST, 0.8, [], [])
    if len(kinds) == 1 or kinds <= {"certificate", "skill"} or kinds <= {"role", "area", "age"}:
        kind = ("certificate" if "certificate" in kinds else "role" if "role" in kinds
                else next(iter(kinds), ""))  # fmt: skip
        intent = _LOOKUP.get(kind)
        many = kind in ("shift", "program", "person") and len(work.entities) > 1
        if intent is not None and not many:
            timed = time.when is None or kind not in ("person", "area", "age")
            unused = [] if timed else ["time"]
            problems = [] if timed else ["This kind of question does not use a time."]
            return build.make(intent, 0.8, unused, problems)
    return build.make(None, 0.0, [e.value for e in work.entities], [])


def _account(work: Work, spec: IntentSpec, leftover: list[int], time: TimeFound,
             negations: list[int]) -> tuple[list[str], list[str]]:  # fmt: skip
    """Every leftover word must be one of the intent's words.

    Returns what was not used (words and names) and the problems (a time, a number or a "not"
    this intent cannot use).
    """
    own = {stem(w) for w, _ in spec.words}
    if spec.intent is Intent.HOURS_BY:
        own |= {stem(w) for w in GROUP_WORDS}
    unused = [work.words[i].raw for i in leftover if stem(work.texts[i]) not in own]
    problems: list[str] = []
    for thing in _unusable(spec, work, time, negations):
        if thing == "time":
            typed = " ".join(work.words[i].raw for i in sorted(time.used))
            problems.append(
                f"This kind of question does not use a time, so '{typed}' was not used."
            )
        elif thing == "times":
            problems.append(f"The question names more than one time: {time.several_words}.")
        elif thing == "tense":
            side = "in the past" if spec.tense == "future" else "still to come"
            problems.append(f"That time is {side}, which this kind of question cannot use.")
        elif spec.intent is Intent.RANK and any(
            e.value == thing and e.kind in ("role", "certificate", "skill") for e in work.entities
        ):
            problems.append("Ask can't say who is best at something. Open a shift's Who to ask "
                            "to see people ranked for a place.")  # fmt: skip
        elif thing == "not":
            problems.append("I cannot answer this kind of question with 'not' in it yet.")
        else:
            unused.append(thing)
    return unused, problems

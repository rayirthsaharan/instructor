"""Ask: what to say when a question is not answered, and the questions to try instead.

A declined answer always has the same shape:
* headline: "I can't answer that one yet." (or which person, or "volunteers can ask ...");
* notes: what was read ("I read: Driver certificate, Saturday."), the words Ask does not know
  at all ("I didn't recognize 'quit'."), and any problem ("February 30 is not a real date.");
* suggestions: up to three questions built from what was recognized, each one checked to be
  answerable by this person before it is offered.
"""

from __future__ import annotations

from collections.abc import Callable

from turnout.domain.formatting import WEEKDAYS, join_words
from turnout.domain.question_intents import SPECS, VOLUNTEER_INTENTS, Intent
from turnout.domain.questions import Reading
from turnout.services.ask_context import when_label

HEADLINE = "I can't answer that one yet."
NOT_ALLOWED = (
    "Volunteers can ask about their own hours and shifts, open shifts, and how to use Turnout."
)
VOLUNTEER_EXAMPLES = (
    "How many hours have I done?",
    "When is my next shift?",
    "What shifts are open?",
    "How do I print my service record?",
)
COORDINATOR_EXAMPLES = (
    "Who can drive on Saturday morning?",
    "Which shifts are short next week?",
    "How do I add a repeating shift?",
    "Who has gone quiet?",
)
# Questions about one recognized thing. {x} is its name; {when} is the time, if any.
_COORDINATOR_TEMPLATES = {
    "person": ("How many hours did {x} log?", "When is {x}'s next shift?", "Is {x} free {when}?"),
    "certificate": ("Who has a {x}?", "Which {x} certificates expire soon?"),
    "skill": ("Who has the skill {x}?",),
    "program": ("How is {x} doing?", "Which {x} shifts are short {when}?"),
    "shift": ("Who is on {x}?",),
    "area": ("Which volunteers live in {x}?",),
    "age": ("Who is {x}?",),
    "when": ("Which shifts are short {when}?", "Who is free {when}?", "Who is working {when}?"),
}
_VOLUNTEER_TEMPLATES = {
    "program": ("What {x} shifts are open?",),
    "when": ("What shifts are open {when}?",),
}


def _when_words(reading: Reading) -> str:
    """The time as it can be typed back: 'next week', 'on Saturday', or '' when there is none."""
    w = reading.when
    if w is None:
        return ""
    if w.label and not w.days:
        return w.label
    if w.start == w.end:
        return f"on {WEEKDAYS[w.start.weekday()]}"
    return ""


def read_as(reading: Reading, coordinator: bool) -> str:
    """'I read: Driver certificate, Saturday.' (names are not repeated back to a volunteer)."""
    parts = [e.value for e in reading.entities if coordinator or e.kind != "person"]
    if reading.when is not None:
        parts.append(when_label(reading.when))
    if reading.intent is not None and reading.intent is not Intent.HELP:
        parts.insert(0, f"a question like '{SPECS[reading.intent].example}'")
    return f"I read: {join_words(parts)}." if parts else ""


def declined_notes(reading: Reading, coordinator: bool) -> tuple[str, ...]:
    """What was read, which words are unknown, and any problem, as short sentences."""
    notes = [read_as(reading, coordinator), *reading.notes]
    if reading.unknown:
        words = join_words([f"'{w}'" for w in reading.unknown])
        notes.append(f"I didn't recognize {words}.")
    notes += reading.problems
    if not reading.unknown and not reading.problems and reading.unused:
        notes.append("I know those words, but not as one question I can answer.")
    return tuple(n for n in notes if n)


def _allowed(intent: Intent | None, coordinator: bool) -> bool:
    if intent is None:
        return False
    if coordinator:
        return intent not in (Intent.MY_HOURS, Intent.MY_NEXT_SHIFT, Intent.ACTION)
    return intent in VOLUNTEER_INTENTS and intent is not Intent.ACTION


def candidates(reading: Reading, coordinator: bool) -> list[str]:
    """Questions related to what was recognized, then the closest examples, then the defaults."""
    templates = _COORDINATOR_TEMPLATES if coordinator else _VOLUNTEER_TEMPLATES
    when = _when_words(reading)
    out: list[str] = []
    if _allowed(reading.intent, coordinator) and reading.intent is not Intent.HELP:
        out.append(SPECS[reading.intent].example)  # type: ignore[index]
    things = [(e.kind, e.value) for e in reading.entities] + ([("when", "")] if when else [])
    for kind, value in things:
        for t in templates.get(kind, ()):
            if "{when}" in t and not when:
                continue
            out.append(t.format(x=value, when=when).replace("  ", " "))
    if reading.intent is not None or reading.entities:  # only when something was recognized
        out += [q for q in reading.closest if not q.lower().startswith("how do i")
                or reading.intent is Intent.HELP]  # fmt: skip
    out += list(COORDINATOR_EXAMPLES if coordinator else VOLUNTEER_EXAMPLES)
    return list(dict.fromkeys(out))


def suggestions(reading: Reading, coordinator: bool, answers: Callable[[str], bool],
                count: int = 3) -> tuple[str, ...]:  # fmt: skip
    """Up to `count` questions this person can ask that Ask fully answers (`answers` checks)."""
    picked: list[str] = []
    for q in candidates(reading, coordinator):
        if q.lower() != reading.text.lower() and answers(q):
            picked.append(q)
        if len(picked) == count:
            break
    return tuple(picked)

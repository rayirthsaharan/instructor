"""Records Ask returns: the answer, how the question was read, and where to go next."""

from __future__ import annotations

from dataclasses import dataclass

from turnout.services.report_views import ReportSpec


@dataclass(frozen=True)
class Target:
    """A screen the answer came from.

    screen is one of: coverage, people, person, programs, reports, help, settings,
    find_a_shift, my_schedule, my_hours; item_id picks a shift or person.
    """

    screen: str
    item_id: int | None = None
    label: str = ""  # "Open this shift in Coverage"
    report: ReportSpec | None = None  # for screen "reports": the choices to open it with


@dataclass(frozen=True)
class ReadingTag:
    """One part of how the question was read. The UI shows it with a remove button."""

    tag_id: str  # Pass it back in `removed` to ask again without it.
    label: str
    removable: bool


@dataclass(frozen=True)
class AnswerRow:
    """One line of an answer."""

    title: str
    detail: str = ""
    target: Target | None = None


@dataclass(frozen=True)
class Answer:
    """What Ask shows.

    When understood is False, headline says what was read and what could not be used, and
    suggestions has up to 3 questions to try. `notes` holds spelling guesses ("I read 'Danl'
    as Daniel Okafor."); they also start the headline so they are always seen.
    """

    question: str
    understood: bool
    intent: str
    headline: str
    rows: tuple[AnswerRow, ...]
    tags: tuple[ReadingTag, ...]
    target: Target | None
    suggestions: tuple[str, ...]
    notes: tuple[str, ...] = ()

"""Short how-to answers Ask can give when a question is about using Turnout."""

from __future__ import annotations

from dataclasses import dataclass

from turnout.domain.questions import stem, tokenize


@dataclass(frozen=True)
class HelpTopic:
    """One how-to answer and the screen it points to."""

    title: str
    keywords: str
    answer: str
    screen: str


TOPICS: tuple[HelpTopic, ...] = (
    HelpTopic(
        "Add a repeating shift",
        "add create repeat repeating weekly shift series every week",
        "In Programs, choose New shift, fill in the details and set Repeats to a last date. "
        "Turnout shows how many shifts it will create before you save.",
        "programs",
    ),
    HelpTopic(
        "Fill an open place",
        "fill book ask who to ask open place driver short find someone",
        "Choose a short shift on Coverage. Who to ask lists people in order with the reasons. "
        "Choose Book and use Undo if you change your mind.",
        "coverage",
    ),
    HelpTopic(
        "Fill a whole shift at once",
        "fill this shift all places best set automatically",
        "On Coverage, choose a shift, then Fill this shift. Turnout drafts a plan for every open "
        "place and you approve it.",
        "coverage",
    ),
    HelpTopic(
        "Check people in on the day",
        "check in checking arrive arrived event laptop",
        "Choose the shift on Coverage, then Open check-in. Volunteers tap their names. "
        "You need the coordinator password to leave the check-in screen.",
        "coverage",
    ),
    HelpTopic(
        "Close a shift and record hours",
        "close finish record hours attended no show excused",
        "Choose the shift on Coverage, then Close shift. Mark each person attended, no-show "
        "or excused. Hours default to the shift length and can be changed in quarter hours.",
        "coverage",
    ),
    HelpTopic(
        "Add or import volunteers",
        "add import csv volunteer volunteers people spreadsheet sign up sheet",
        "In People, choose Add person, or Import to read a CSV file. Turnout shows a preview "
        "and imports only the rows that are ready.",
        "people",
    ),
    HelpTopic(
        "Archive a volunteer",
        "archive remove delete volunteer person restore",
        "On the person's page, choose Archive. Their hours are kept. Find them under Archived "
        "to restore them.",
        "people",
    ),
    HelpTopic(
        "Build and export a report",
        "report reports export pdf csv chart board funders save",
        "In Reports, choose what to measure, how to group it and the dates. Then use Save report, "
        "Export PDF or Export CSV.",
        "reports",
    ),
    HelpTopic(
        "Change text size or theme",
        "text size bigger larger theme contrast motion accessibility settings",
        "Choose your name at the bottom of the menu to open Settings. Text size, the high "
        "contrast theme and reduced motion are in the Accessibility panel.",
        "settings",
    ),
    HelpTopic(
        "Back up or restore data",
        "backup back up restore copy data safe",
        "Turnout makes a daily backup and keeps the last seven. In Settings, choose Backup "
        "and restore to make one now or go back to an earlier copy.",
        "settings",
    ),
    HelpTopic(
        "Find and sign up for a shift",
        "find sign up shift volunteer suits me schedule",
        "On Find a shift, each suggestion says why it suits you. Choose Sign up. "
        "Your coming shifts are on My schedule.",
        "find_a_shift",
    ),
    HelpTopic(
        "Print your service record",
        "service record print hours proof school certificate",
        "On My hours, choose Service record to make a PDF of your verified hours with a "
        "signature line.",
        "my_hours",
    ),
    HelpTopic(
        "Change the match weights",
        "weights score matching points change reliability skills",
        "In Settings, change the points for skills, reliability, interests, rest and area. "
        "They must total 100.",
        "settings",
    ),
    HelpTopic(
        "Use Ask and keyboard shortcuts",
        "ask question shortcut keyboard ctrl help",
        "Press Ctrl+K anywhere to Ask. F1 opens Help. Ctrl+1 to Ctrl+5 jump between menu "
        "items and Esc closes a panel.",
        "help",
    ),
)


def best_topics(text: str, count: int = 3) -> list[HelpTopic]:
    """Topics that share the most word stems with the question, best first."""
    asked = {stem(w) for w in tokenize(text)}
    scored = []
    for topic in TOPICS:
        words = {stem(w) for w in tokenize(topic.keywords + " " + topic.title)}
        overlap = len(asked & words)
        if overlap:
            scored.append((overlap, topic))
    scored.sort(key=lambda pair: -pair[0])
    return [t for _, t in scored[:count]]

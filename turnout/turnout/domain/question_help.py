"""Ask: short how-to answers, and how a how-to question picks one.

Each topic has a title, extra keywords, the answer, the screen it points to and who may see it.
`pick_topic` scores every topic: 3 points for each word of the question that is in the title and
1 point for each word that is only in the keywords. The best topic needs at least MIN_SCORE
points; below that Ask says it has no how-to for the question instead of guessing.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from turnout.domain.question_words import stem

MIN_SCORE = 3
# Small words that say nothing about which topic is meant (in titles or in the question).
TITLE_IGNORE = frozenset({"a", "an", "the", "or", "and", "to", "for", "your", "my", "on", "at",
                          "of", "in", "up", "i", "how", "do", "does", "can", "where", "is",
                          "me"})  # fmt: skip
COORDINATOR, VOLUNTEER, EVERYONE = "coordinator", "volunteer", "everyone"


@dataclass(frozen=True)
class HelpTopic:
    """One how-to answer and the screen it points to."""

    title: str
    keywords: str
    answer: str
    screen: str
    audience: str = COORDINATOR  # coordinator, volunteer or everyone


TOPICS: tuple[HelpTopic, ...] = (
    HelpTopic(
        "Add a shift or a repeating shift",
        "new create make schedule repeat repeats repeating weekly series every week program",
        "Choose New shift on Programs or Coverage and fill in the program, place, date, times "
        "and roles. To repeat it, set Repeats to a last date; Turnout counts the shifts first.",
        "programs",
    ),
    HelpTopic(
        "Change or cancel a shift",
        "edit change cancel cancelled delete remove move reschedule time place",
        "Choose the shift on Coverage, then Edit this shift to change it, or Cancel this shift.",
        "coverage",
    ),
    HelpTopic(
        "Fill an open place",
        "book booking ask who to ask open place places driver short someone find assign shift "
        "shifts",
        "Choose a short shift on Coverage. Who to ask lists people in order with the reasons. "
        "Choose Book and use Undo if you change your mind.",
        "coverage",
    ),
    HelpTopic(
        "Fill a whole shift at once",
        "fill this all every places best set automatically plan approve",
        "On Coverage, choose a shift, then Fill this shift. Turnout drafts a plan for every open "
        "place and you approve it.",
        "coverage",
    ),
    HelpTopic(
        "Check people in on the day",
        "check checking arrive arrived arrival door laptop kiosk tap names attendance",
        "Choose the shift on Coverage, then Open check-in. Volunteers tap their names. "
        "You need the coordinator password to leave the check-in screen.",
        "coverage",
    ),
    HelpTopic(
        "Close a shift and record hours",
        "finish finished record log hours attended no show excused end fix wrong correct "
        "correction mistake closed change",
        "Choose the shift on Coverage, then Close shift. Mark each person attended, no-show "
        "or excused. Hours default to the shift length and can be changed in quarter hours. "
        "To fix hours later, choose Correct attendance on the closed shift.",
        "coverage",
    ),
    HelpTopic(
        "Add a person or import volunteers",
        "add new create import csv volunteer volunteers people spreadsheet sheet file list upload",
        "In People, choose Add person, or Import to read a CSV file. Turnout shows a preview "
        "and imports only the rows that are ready.",
        "people",
    ),
    HelpTopic(
        "Edit or archive a person",
        "edit change update archive remove delete volunteer restore details phone email unarchive",
        "Choose the person in People, then Edit profile, or Archive to remove them. Their hours "
        "are kept, and archived people can be restored from Archived.",
        "people",
    ),
    HelpTopic(
        "Move applicants forward",
        "applicant applicants approve approved screening interview orientation background "
        "steps stage active",
        "Open People and choose Applicants. Complete each step: application, interview, "
        "orientation and background check. When all four are done, move them to active.",
        "people",
    ),
    HelpTopic(
        "Check on volunteers who went quiet",
        "risk quiet stopped coming lost message regulars",
        "Open People and choose At risk. Each person says why they are listed; Copy message "
        "puts a note on the clipboard to paste into your email.",
        "people",
    ),
    HelpTopic(
        "Build and export a report",
        "report reports export print pdf csv chart board funders save saved numbers",
        "In Reports, choose what to measure, how to group it and the dates. Then use Save report, "
        "Export PDF or Export CSV.",
        "reports",
    ),
    HelpTopic(
        "Back up or restore data",
        "backup back up restore copy data safe lost make",
        "Turnout backs up once a day and keeps the last seven copies. In Settings, choose Back "
        "up now to make a copy, or Restore to go back to an earlier one.",
        "settings",
    ),
    HelpTopic(
        "Change the match weights",
        "weights weight score scores matching points reliability skills interests rest area",
        "In Settings, change the points for skills, reliability, interests, rest and area. "
        "They must total 100.",
        "settings",
    ),
    HelpTopic(
        "Change the coordinator password",
        "password passwords new reset update secure",
        "In Settings, use the Password panel: type the current password, then the new one twice.",
        "settings",
    ),
    HelpTopic(
        "Change text size or theme",
        "text size bigger larger font theme contrast motion accessibility read see dark make "
        "setting settings",
        "Choose your name at the bottom of the menu to open Settings. Text size, the high "
        "contrast theme and reduced motion are in the Accessibility panel.",
        "settings",
        EVERYONE,
    ),
    HelpTopic(
        "How the match score and reliability work",
        "score scores points reliable calculated calculate weights ranking match explain read",
        "Who to ask scores people out of 100: skills 35, reliability 25, interests 15, rest 15, "
        "area 10. Reliability is (attended + 4) / (attended + missed + 5). Daniel Okafor scores "
        "91 for the Saturday Driver place. The Help article has the worked example.",
        "coverage",
        COORDINATOR,
    ),
    HelpTopic(
        "Undo a change",
        "undo undone mistake back revert wrong accident accidentally made did",
        "After a change, a bar with an Undo button shows for about 10 seconds. Press Undo, or "
        "Ctrl+Z while the bar is showing. It stays while your pointer is on it.",
        "help",
        EVERYONE,
    ),
    HelpTopic(
        "Use Ask and keyboard shortcuts",
        "ask question questions shortcut shortcuts keyboard keys ctrl mouse",
        "Press Ctrl+K anywhere to Ask. F1 opens Help. Ctrl+1 to Ctrl+5 jump between menu "
        "items and Esc closes a panel.",
        "help",
        EVERYONE,
    ),
    HelpTopic(
        "Change your PIN",
        "pin change reset forgot forgotten new sign code",
        "Only the coordinator can set or change your PIN. Ask them: they do it on your page "
        "in People, with Set PIN.",
        "help",
        VOLUNTEER,
    ),
    HelpTopic(
        "Find and sign up for a shift",
        "find sign signup join book volunteer suits open shifts",
        "On Find a shift, each suggestion says why it suits you. Choose Sign up. "
        "Your coming shifts are on My schedule.",
        "find_a_shift",
        VOLUNTEER,
    ),
    HelpTopic(
        "See or cancel your shifts",
        "cancel drop leave remove coming booked my schedule shifts",
        "My schedule lists every shift you have booked. To cancel one, choose Can't make it; "
        "Undo keeps your place.",
        "my_schedule",
        VOLUNTEER,
    ),
    HelpTopic(
        "Print your service record",
        "service record print hours proof school certificate pdf copy get download",
        "On My hours, choose Print service record to save a PDF of your hours with a "
        "signature line.",
        "my_hours",
        VOLUNTEER,
    ),
)


def topic_words(text: str) -> list[str]:
    """Lowercase words of a title or keyword list."""
    return re.findall(r"[a-z0-9]+", text.lower())


def as_question(topic: HelpTopic) -> str:
    """The topic as a question Ask understands: "How do I add a shift or a repeating shift?"."""
    title = topic.title[0].lower() + topic.title[1:]
    return f"How do I {title.replace('your ', 'my ')}?"


def visible_topics(role: str) -> tuple[HelpTopic, ...]:
    """Topics a coordinator or a volunteer may be given."""
    return tuple(t for t in TOPICS if t.audience in (EVERYONE, role))


def score_topic(topic: HelpTopic, words: list[str]) -> tuple[int, set[str]]:
    """Points for one topic, and which of the question's words it used."""
    words_in_title = topic_words(topic.title)
    title = {stem(w) for w in words_in_title if w not in TITLE_IGNORE}
    title |= {stem(a + b) for a, b in zip(words_in_title, words_in_title[1:], strict=False)}
    # (a joined pair counts too: "Back up" also matches "backup")
    keys = {stem(w) for w in topic_words(topic.keywords)}
    points, used = 0, set[str]()
    for word in set(words):
        if stem(word) in title:
            points, used = points + 3, used | {word}
        elif stem(word) in keys:
            points, used = points + 1, used | {word}
    return points, used


def pick_topic(
    words: list[str], topics: tuple[HelpTopic, ...]
) -> tuple[HelpTopic | None, set[str]]:
    """The best-scoring topic if it reaches MIN_SCORE, and the question words it used."""
    best: tuple[int, HelpTopic | None, set[str]] = (0, None, set())
    for topic in topics:
        points, used = score_topic(topic, words)
        # More points wins; on a tie, the topic that explains more of the words wins.
        if (points, len(used)) > (best[0], len(best[2])):
            best = (points, topic, used)
    return (best[1], best[2]) if best[0] >= MIN_SCORE else (None, set())


def ranked_topics(words: list[str], topics: tuple[HelpTopic, ...]) -> list[HelpTopic]:
    """Topics with any points, best first."""
    scored = [(score_topic(t, words)[0], n, t) for n, t in enumerate(topics)]
    return [t for points, _, t in sorted(scored, key=lambda x: (-x[0], x[1])) if points]

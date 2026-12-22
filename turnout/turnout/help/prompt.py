"""How Turnout meets the FBLA prompt: each phrase, one sentence and the screen that answers it."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class PromptRow:
    """One phrase of the topic, how Turnout meets it, and where to see it."""

    group: str
    phrase: str
    answer: str
    screen: str
    button: str


PROMPT_INTRO = (
    "The FBLA topic asks for software that helps a nonprofit recruit, organize and manage "
    "volunteers; coordinate volunteers, manage service opportunities, maintain records and "
    "monitor participation; while supporting the needs of both volunteers and organization "
    "leaders. Each phrase is below, with the screen that answers it."
)

PROMPT_ROWS: tuple[PromptRow, ...] = (
    PromptRow(
        "Recruit, organize and manage volunteers",
        "Recruit volunteers",
        "An applicant board moves people from applied to screening to active, and a skills gap "
        "list names the skill to recruit for.",
        "people",
        "Open People",
    ),
    PromptRow(
        "Recruit, organize and manage volunteers",
        "Organize volunteers",
        "Every profile holds skills, certificates with expiry dates, free times and interests, "
        "and search narrows the list as you type.",
        "people",
        "Open People",
    ),
    PromptRow(
        "Recruit, organize and manage volunteers",
        "Manage volunteers",
        "Add, edit, archive and restore people, and see who has gone quiet before they leave.",
        "people",
        "Open People",
    ),
    PromptRow(
        "Coordinate volunteers, manage opportunities, keep records, monitor participation",
        "Coordinate volunteers",
        "Coverage shows every open place, and Who to ask ranks people with the reasons.",
        "coverage",
        "Open Coverage",
    ),
    PromptRow(
        "Coordinate volunteers, manage opportunities, keep records, monitor participation",
        "Manage service opportunities",
        "Programs, shifts and roles, including a shift that repeats every week for a term.",
        "programs",
        "Open Programs",
    ),
    PromptRow(
        "Coordinate volunteers, manage opportunities, keep records, monitor participation",
        "Maintain records",
        "Every change is logged, hours are never deleted, and Settings makes backups and "
        "restores them.",
        "settings",
        "Open Settings",
    ),
    PromptRow(
        "Coordinate volunteers, manage opportunities, keep records, monitor participation",
        "Monitor participation",
        "Check-in and closing a shift record who came, and Reports turn it into attendance "
        "and hours.",
        "reports",
        "Open Reports",
    ),
    PromptRow(
        "Support volunteers and organization leaders",
        "Supporting the needs of volunteers",
        "Volunteers sign in with a PIN to find shifts that suit them, see their schedule and "
        "print a service record.",
        "volunteer_sign_in",
        "Go to volunteer sign-in",
    ),
    PromptRow(
        "Support volunteers and organization leaders",
        "Supporting the needs of organization leaders",
        "The report builder answers board questions in three choices or fewer, as a PDF or "
        "a CSV file.",
        "reports",
        "Open Reports",
    ),
)

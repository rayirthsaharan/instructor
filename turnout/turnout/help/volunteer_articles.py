"""Help articles for volunteers. A volunteer sees these and the shared articles only."""

from __future__ import annotations

from turnout.help.model import Article, Step

VOLUNTEER = "volunteer"

VOLUNTEER_ARTICLES: tuple[Article, ...] = (
    Article(
        "find_a_shift",
        "Find and sign up for a shift",
        VOLUNTEER,
        "Find a shift lists open shifts that suit you, and says why each one does.",
        (
            Step("Open Find a shift.", "find_a_shift"),
            Step("Read the reason under each shift, such as a skill you have."),
            Step("Choose Sign up. Turnout checks the rules before it saves."),
            Step("Choose Undo straight away if you change your mind."),
            Step("Use the arrows beside the dates to look at another week."),
        ),
        (
            "Shifts you are not allowed to take are not listed. A line at the bottom says how "
            "many were left out and why, so nothing seems to be missing.",
        ),
        "find sign up shift suits me suggest reason hidden week arrows book",
        "find_a_shift",
    ),
    Article(
        "my_schedule",
        "See your coming shifts or cancel one",
        VOLUNTEER,
        "My schedule lists every shift you have booked.",
        (
            Step("Open My schedule.", "my_schedule"),
            Step("Find the shift. The day, time and place are listed."),
            Step("To cancel, choose Can't make it. Choose Undo to keep your place."),
        ),
        ("Please cancel early so the coordinator can ask someone else.",),
        "schedule coming shifts cancel can't make it booked upcoming",
        "my_schedule",
    ),
    Article(
        "my_hours",
        "Check your hours and print your service record",
        VOLUNTEER,
        "My hours shows your progress toward your goal and every shift that counted.",
        (
            Step("Open My hours.", "my_hours"),
            Step("The bar shows your hours so far and your goal."),
            Step("Choose Print service record to save a PDF with a signature line."),
            Step("Ask your coordinator to sign it, then hand it in."),
        ),
        ("Hours come from the attendance the coordinator recorded when each shift closed.",),
        "hours goal progress history service record print pdf school proof signature",
        "my_hours",
    ),
)

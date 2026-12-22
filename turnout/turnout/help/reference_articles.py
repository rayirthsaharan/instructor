"""Help articles for everyone: Ask, keyboard shortcuts, using Help and credits."""

from __future__ import annotations

from turnout.help.model import Article, Step

EVERYONE = "everyone"

SHORTCUTS: tuple[tuple[str, str], ...] = (
    ("Ctrl+K", "Open Ask, from any screen"),
    ("F1", "Open the help article for the screen you are on"),
    ("Ctrl+1 to Ctrl+5", "Jump to a menu item (Ctrl+1 to Ctrl+4 for volunteers)"),
    ("Alt+Left", "Go back to the screen you came from"),
    ("Ctrl+Z", "Undo the last booking, removal, archive or close"),
    ("Esc", "Close a panel, or clear the search box"),
    ("Tab and Shift+Tab", "Move forward and back through buttons and fields"),
    ("Space", "Press a button, tick a box or choose a chip"),
    ("Enter", "Press a button, open a row or sort a table by the heading in focus"),
    ("Arrow keys", "Move between chips, tabs and table headings"),
)

CREDITS: tuple[tuple[str, str], ...] = (
    ("Python", "Python Software Foundation License"),
    ("PySide6 and Qt", "LGPL 3.0; the app's windows and controls"),
    ("SQLite", "Public domain; where your data is kept"),
    ("Atkinson Hyperlegible Next", "SIL Open Font License 1.1; by the Braille Institute"),
    ("Value of a volunteer hour", "Independent Sector, 2025; you can change it in Settings"),
)

REFERENCE_ARTICLES: tuple[Article, ...] = (
    Article(
        "ask",
        "Ask a question",
        EVERYONE,
        "Ask answers questions about your data and about how to use Turnout, in plain English.",
        (
            Step("Press Ctrl+K, or choose the box at the top of any screen."),
            Step("Type a question, such as who can drive on Saturday."),
            Step("Read how Turnout understood it. Remove a tag to change the answer."),
            Step("Choose the button under the answer to open the screen it came from."),
        ),
        (
            "Ask works offline. If it does not understand, it says so and offers the three "
            "closest questions. Volunteers can ask about their own shifts and hours.",
        ),
        "ask question box search natural language plain english ctrl k",
    ),
    Article(
        "keyboard",
        "Keyboard shortcuts",
        EVERYONE,
        "Everything in Turnout can be done without a mouse. The focus ring shows where you are.",
        (),
        (
            "Main buttons are 40 pixels tall, every target is at least 24 pixels, "
            "and every control has a spoken name.",
        ),
        "keyboard shortcuts keys ctrl tab focus accessibility narrator screen reader",
        table=SHORTCUTS,
    ),
    Article(
        "using_help",
        "Use Help",
        EVERYONE,
        "Help has a short article for every task. Search by a word, or press F1 on any screen.",
        (
            Step("Open Help from the menu.", "help"),
            Step(
                "Type a word in the search box, such as keyboard, or pick an article from the list."
            ),
            Step("Choose Show me beside a step to open the screen it describes."),
        ),
        ("Every screen also has a How this works link at the top.",),
        "help how this works search articles f1 guide",
        "help",
    ),
    Article(
        "credits",
        "Credits and licenses",
        EVERYONE,
        "Turnout is built with free software. Thank you to the people who make it.",
        (),
        (
            "All sample people, places and numbers are invented. Turnout uses no internet "
            "connection and sends no data anywhere.",
        ),
        "credits licenses license open source fonts libraries thanks about",
        table=CREDITS,
    ),
)

"""The shape of a help article, and the lookups the Help screen uses.

Articles are plain data (see ``coordinator_articles`` and ``volunteer_articles``). A step may
name a screen; the Help screen then shows a "Show me" button that opens it.
"""

from __future__ import annotations

from turnout.domain.questions import stem, tokenize
from turnout.help.coordinator_articles import COORDINATOR_ARTICLES
from turnout.help.model import Article
from turnout.help.reference_articles import REFERENCE_ARTICLES
from turnout.help.volunteer_articles import VOLUNTEER_ARTICLES

COORDINATOR = "coordinator"
VOLUNTEER = "volunteer"
EVERYONE = "everyone"

ALL_ARTICLES: tuple[Article, ...] = (
    *COORDINATOR_ARTICLES,
    *VOLUNTEER_ARTICLES,
    *REFERENCE_ARTICLES,
)

# Screen help topics that have no article of their own point at the closest one.
TOPIC_ALIASES: dict[str, str] = {
    "shift_form": "new_shift",
    "program_form": "programs",
    "person_form": "add_people",
    "import_people": "add_people",
    "person": "people",
    "start": "getting_started",
    "sign_in": "signing_in",
    "applicants": "people",
    "help": "using_help",
}


def visible_to(role: str) -> tuple[Article, ...]:
    """Articles a person with this role may read. Volunteers never see coordinator articles."""
    allowed = {EVERYONE, role}
    return tuple(a for a in ALL_ARTICLES if a.audience in allowed)


def find_article(key: str, role: str) -> Article | None:
    """The article for a help topic or key, or None when this role may not read it."""
    key = key.replace("-", "_")  # screens write topics like "new-shift"
    key = TOPIC_ALIASES.get(key, key)
    return next((a for a in visible_to(role) if a.key == key), None)


def search(text: str, role: str) -> tuple[Article, ...]:
    """Articles whose title, summary, steps or keywords match every word typed, best first."""
    words = {stem(w) for w in tokenize(text)}
    if not words:
        return visible_to(role)
    scored: list[tuple[int, int, Article]] = []
    for order, article in enumerate(visible_to(role)):
        title_words = {stem(w) for w in tokenize(article.title + " " + article.keywords)}
        body = " ".join([article.summary, *[s.text for s in article.steps], *article.notes])
        body_words = {stem(w) for w in tokenize(body)}
        if not words <= (title_words | body_words):
            continue
        scored.append((-len(words & title_words), order, article))
    return tuple(a for _, _, a in sorted(scored, key=lambda item: item[:2]))

"""Short how-to answers Ask can give when a question is about using Turnout.

The topics and the scoring live in `turnout.domain.question_help` (plain data and a pure
function, so the reading step can use them); this module gives services and screens one place
to find them, filtered by who is asking.
"""

from __future__ import annotations

from turnout.domain.question_help import (
    COORDINATOR,
    EVERYONE,
    MIN_SCORE,
    TOPICS,
    VOLUNTEER,
    HelpTopic,
    pick_topic,
    ranked_topics,
    visible_topics,
)
from turnout.domain.questions import tokenize

__all__ = ["COORDINATOR", "EVERYONE", "MIN_SCORE", "TOPICS", "VOLUNTEER", "HelpTopic",
           "best_topics", "pick_topic", "visible_topics"]  # fmt: skip


def best_topics(text: str, role: str = COORDINATOR, count: int = 3) -> list[HelpTopic]:
    """Topics this role may see that share words with the question, best first."""
    return ranked_topics(tokenize(text), visible_topics(role))[:count]

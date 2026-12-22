"""The Issue record every validator returns, so screens show all problems the same way."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class Level(StrEnum):
    """Errors stop a save; warnings ask the user once."""

    ERROR = "error"
    WARNING = "warning"


class Kind(StrEnum):
    """Syntactic checks look at one input; semantic checks compare it to other records."""

    SYNTAX = "syntax"
    SEMANTIC = "semantic"


@dataclass(frozen=True)
class Issue:
    """One problem with one field, with a message that says how to fix it."""

    field: str
    level: Level
    message: str
    code: str
    kind: Kind = Kind.SYNTAX
    # Another record the issue is about (the person who already has this email), so a screen
    # can open it without reading the message text.
    related_id: int | None = None


def error(
    field: str, code: str, message: str, kind: Kind = Kind.SYNTAX, related_id: int | None = None
) -> Issue:
    """Make an error issue. related_id names another record the screen can open."""
    return Issue(field, Level.ERROR, message, code, kind, related_id)


def warning(field: str, code: str, message: str, kind: Kind = Kind.SEMANTIC) -> Issue:
    """Make a warning issue."""
    return Issue(field, Level.WARNING, message, code, kind)


def errors_of(issues: list[Issue] | tuple[Issue, ...]) -> list[Issue]:
    """Keep only the issues that block a save."""
    return [i for i in issues if i.level is Level.ERROR]


def warnings_of(issues: list[Issue] | tuple[Issue, ...]) -> list[Issue]:
    """Keep only the issues that ask the user first."""
    return [i for i in issues if i.level is Level.WARNING]

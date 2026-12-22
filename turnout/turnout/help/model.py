"""The two plain records every help article is made of."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Step:
    """One numbered instruction. ``screen`` adds a "Show me" button that opens that screen."""

    text: str
    screen: str = ""


@dataclass(frozen=True)
class Article:
    """One help article. ``audience`` is coordinator, volunteer or everyone."""

    key: str
    title: str
    audience: str
    summary: str
    steps: tuple[Step, ...] = ()
    notes: tuple[str, ...] = ()
    keywords: str = ""
    screen: str = ""  # the screen the article is about; shown as an "Open ..." button
    table: tuple[tuple[str, str], ...] = ()  # two-column reference, such as shortcuts

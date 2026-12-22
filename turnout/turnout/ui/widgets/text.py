"""Label: the one way to show text, so every size, weight and color comes from the theme."""

from __future__ import annotations

from html import escape

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import bind_font, restyle


def rich_text(*parts: tuple[str, bool]) -> str:
    """Join ``(text, bold)`` parts into safe markup for ``Label(..., rich=True)``.

    Text is escaped, so names or notes from the database can never inject markup.
    """
    return "".join(f"<b>{escape(text)}</b>" if bold else escape(text) for text, bold in parts)


class Label(QLabel):
    """Themed text. ``role`` is a type scale name; ``tone`` is quiet, red, green, blue or white.

    ``line`` borrows another role's line height (the mockups space small text on 16 px lines).

    Plain text by default. Pass ``rich=True`` only with markup from ``rich_text``.
    """

    def __init__(
        self,
        text: str = "",
        role: str = "body",
        tone: str | None = None,
        *,
        wrap: bool = False,
        rich: bool = False,
        line: str | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        self.setTextFormat(Qt.TextFormat.RichText if rich else Qt.TextFormat.PlainText)
        self.setWordWrap(wrap)
        self.setProperty("role", role)
        self._role = role
        self._line_role = line or role  # which role's line height spaces this label
        bind_font(self, role)
        if tone:
            self.setProperty("tone", tone)
        self.setTextInteractionFlags(Qt.TextInteractionFlag.NoTextInteraction)

    def set_tone(self, tone: str | None) -> None:
        """Change the color family of the text."""
        self.setProperty("tone", tone)
        restyle(self)

    def sizeHint(self) -> QSize:
        """One-line labels take the mockup's line height instead of the font's own."""
        hint = super().sizeHint()
        if self.wordWrap():
            return hint
        return QSize(hint.width(), self._line_h())

    def minimumSizeHint(self) -> QSize:
        """Same as the size hint for one-line labels."""
        hint = super().minimumSizeHint()
        if self.wordWrap():
            return hint
        return QSize(hint.width(), self._line_h())

    def _line_h(self) -> int:
        margins = self.contentsMargins()
        return theme.current().line_height(self._line_role) + margins.top() + margins.bottom()

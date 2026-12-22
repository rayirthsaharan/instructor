"""SearchBox: a text input with a magnifier and a clear button, filtering as you type."""

from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QKeyEvent, QPainter, QPaintEvent, QResizeEvent
from PySide6.QtWidgets import QWidget

from turnout.ui import theme
from turnout.ui.widgets.buttons import IconButton
from turnout.ui.widgets.icons import draw_search
from turnout.ui.widgets.inputs import TextInput


class SearchBox(TextInput):
    """A TextInput for filtering lists. Escape clears it. ``name`` is the accessible name.

    Connect to ``textChanged`` to filter as the person types.
    """

    def __init__(self, placeholder: str, name: str, parent: QWidget | None = None) -> None:
        super().__init__(placeholder, parent)
        self.setAccessibleName(name)
        self._clear = IconButton("close", "Clear search", self)
        self._clear.clicked.connect(self._clear_and_focus)
        self._clear.hide()
        self.textChanged.connect(lambda text: self._clear.setVisible(bool(text)))
        theme.manager().changed.connect(self._place_children)
        self._place_children()

    def _clear_and_focus(self) -> None:
        self.clear()
        self.setFocus()

    def _place_children(self) -> None:
        t = theme.current()
        side = t.s(28)
        self._clear.setFixedSize(side, side)
        self._clear.move(self.width() - side - t.space(2), (self.height() - side) // 2)
        self.setTextMargins(t.s(24) + t.space(1), 0, side + t.space(1), 0)

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Keep the clear button at the right edge."""
        super().resizeEvent(event)
        self._place_children()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Escape clears the text when there is some."""
        if event.key() == Qt.Key.Key_Escape and self.text():
            self.clear()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the input, then the magnifier."""
        super().paintEvent(event)
        t = theme.current()
        painter = QPainter(self)
        side = t.s(20)
        box = QRectF(t.space(3), (self.height() - side) / 2, side, side)
        draw_search(painter, box, t.color("quiet"))
        painter.end()

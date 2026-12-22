"""UndoBar: the bar that offers "Undo" after booking, removing, archiving or closing."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPaintEvent, QShortcut
from PySide6.QtWidgets import QHBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import announce, has_focus_within
from turnout.ui.widgets.buttons import Button, IconButton
from turnout.ui.widgets.text import Label

UNDO_SECONDS = 10


class UndoBar(QWidget):
    """A dark bar with a message, an Undo button and a dismiss button.

    ``offer(message, undo)`` shows it; pressing Undo (or Ctrl+Z while it is visible) calls
    ``undo`` once and hides the bar. It hides itself after 10 seconds, but stays while the
    pointer or keyboard focus is inside it so a slow reader is never rushed.
    """

    undone = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = theme.current()
        self._undo: Callable[[], None] | None = None
        row = QHBoxLayout(self)
        row.setContentsMargins(t.space(5), t.space(2), t.space(3), t.space(2))
        row.setSpacing(t.space(3))
        self.message_label = Label("", "body_strong", "white", wrap=True)
        row.addWidget(self.message_label, 1)
        self.undo_button = Button("Undo", "inverse")
        self.undo_button.clicked.connect(self.trigger_undo)
        row.addWidget(self.undo_button)
        self.dismiss_button = IconButton("close", "Dismiss")
        self.dismiss_button.set_on_dark(True)
        self.dismiss_button.clicked.connect(self.hide)
        row.addWidget(self.dismiss_button)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._expire)
        self._shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self._shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
        self._shortcut.activated.connect(self._on_shortcut)
        self.setAccessibleName("Undo")
        self.hide()

    def offer(self, message: str, undo: Callable[[], None], seconds: int = UNDO_SECONDS) -> None:
        """Show ``message`` with an Undo button that calls ``undo``."""
        self._undo = undo
        self.undo_button.show()
        self.message_label.setText(message)
        self.setAccessibleDescription(message)
        self.show()
        self.raise_()
        announce(self, f"{message}. Press Control Z to undo.")
        self._timer.start(seconds * 1000)

    def tell(self, message: str, seconds: int = UNDO_SECONDS) -> None:
        """Show ``message`` with no Undo button (for a refusal or a short notice)."""
        self.offer(message, lambda: None, seconds)
        self.undo_button.hide()

    def clear(self) -> None:
        """Forget any pending undo and hide the bar (at sign-out)."""
        self._undo = None
        self._timer.stop()
        self.hide()

    def trigger_undo(self) -> None:
        """Run the undo callback once and hide the bar."""
        undo, self._undo = self._undo, None
        self._timer.stop()
        self.hide()
        if undo is not None:
            undo()
            self.undone.emit()

    def _on_shortcut(self) -> None:
        if self.isVisible():
            self.trigger_undo()

    def _expire(self) -> None:
        if self.underMouse() or has_focus_within(self):
            self._timer.start(2000)
            return
        self.hide()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the ink background with rounded corners."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.color("ink"))
        p.drawRoundedRect(self.rect(), t.radius_card, t.radius_card)
        p.end()

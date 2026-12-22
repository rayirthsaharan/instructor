"""BrandPanel: the ink side of the Start and Sign in screens, with one open place that fills."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QHideEvent, QPainter, QPaintEvent, QShowEvent
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets import Label, PlaceStrip

PLACES = 12
FILL_AFTER_MS = 700


class BrandPanel(QWidget):
    """The Turnout name, one line about it and a big strip whose last open place fills once.

    The fill happens every time the screen opens. With reduced motion it is instant, but the
    last place still goes from open to filled.
    """

    def __init__(self) -> None:
        super().__init__()
        t = theme.current()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        column = QVBoxLayout(self)
        column.setContentsMargins(t.space(8), t.space(8), t.space(8), t.space(8))
        column.setSpacing(t.space(3))
        column.addWidget(Label("Turnout", "h1", "white"))
        column.addWidget(
            Label(
                "See which volunteer shifts are short, and who to ask to fill them.",
                "body",
                "white",
                wrap=True,
            )
        )
        column.addSpacing(t.space(4))
        self.strip = PlaceStrip("Open places", PLACES - 1, PLACES, on_dark=True, scale=1.7)
        self.strip.setAccessibleName("Open places on a shift: the last one fills in")
        column.addWidget(self.strip)
        column.addStretch(1)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.strip.set_filled(PLACES))
        self.setMinimumWidth(t.s(260))
        self.setMaximumWidth(t.s(380))

    def showEvent(self, event: QShowEvent) -> None:
        """Start with one place open, then fill it."""
        super().showEvent(event)
        self.strip.set_filled(PLACES - 1)
        self._timer.start(FILL_AFTER_MS)

    def hideEvent(self, event: QHideEvent) -> None:
        """Stop a pending fill when the screen goes away."""
        self._timer.stop()
        super().hideEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Ink background."""
        painter = QPainter(self)
        painter.fillRect(self.rect(), theme.current().color("ink"))
        painter.end()

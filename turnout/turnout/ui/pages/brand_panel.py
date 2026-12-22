"""BrandPanel: the ink side of the Start and Sign in screens, with one open place that fills."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtGui import QHideEvent, QPainter, QPaintEvent, QResizeEvent, QShowEvent
from PySide6.QtWidgets import QSizePolicy, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets import Label, PlaceStrip
from turnout.ui.widgets.places import block_size

TIPS = (
    "Open Coverage to see which shifts are short this week.",
    "Pick Saturday distribution to see who to ask for its open places.",
    "Press Ctrl K and ask a question, such as who is free on Saturday afternoon.",
)
PLACES = 12
FILL_AFTER_MS = 700


class BrandPanel(QWidget):
    """The Turnout name, one line about it and a big strip whose last open place fills once.

    The fill happens every time the screen opens. With reduced motion it is instant, but the
    last place still goes from open to filled.
    """

    def __init__(self, tips: bool = False) -> None:
        super().__init__()
        t = theme.current()
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        column = QVBoxLayout(self)
        column.setContentsMargins(t.space(8), t.space(8), t.space(8), t.space(8))
        column.setSpacing(t.space(3))
        column.addStretch(1)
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
        if tips and t.text_scale <= 1.25:  # at large text the tips would not fit
            column.addSpacing(t.space(6))
            column.addWidget(Label("Try this first", "h2", "white"))
            for line in TIPS:
                column.addWidget(Label(line, "body", "white", wrap=True))
                column.addSpacing(t.space(1))
        column.addStretch(2)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(lambda: self.strip.set_filled(PLACES))
        self.setMinimumWidth(240)  # plain pixels: it does not grow with the text size
        self.setMaximumWidth(330)

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Size the blocks so all of them fit on one row."""
        super().resizeEvent(event)
        t = theme.current()
        room = self.width() - 2 * t.space(8) - (PLACES - 1) * t.space(1)
        base = block_size(t).width()
        self.strip.set_scale(max(0.6, min(2.0, room / PLACES / base)))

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

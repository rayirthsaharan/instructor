"""ShiftRow: one shift in the Coverage list, with a PlaceStrip per role and an open/covered tag."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QRectF, Qt, Signal
from PySide6.QtGui import QFocusEvent, QFontMetrics, QKeyEvent, QMouseEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import paint_focus_ring, shows_ring
from turnout.ui.widgets.places import PlaceStrip, StatusTag
from turnout.ui.widgets.text import Label


class ShiftRow(QWidget):
    """Date and time on the left, name, place and role strips in the middle, status on the right.

    ``roles`` are ``(role name, filled, total)``. The row is one Tab stop; Enter, Space or a
    click fires ``selected``. The selected row is ground colored with an ink bar on its left.
    """

    selected = Signal()

    def __init__(
        self,
        day: str,
        time_range: str,
        name: str,
        place: str,
        roles: Sequence[tuple[str, int, int]],
        status: str = "",
        parent: QWidget | None = None,
        *,
        widest_time: str = "",
        widest_role: str = "",
    ) -> None:
        super().__init__(parent)
        t = theme.current()
        self._widest_time = widest_time or time_range
        self._widest_role = widest_role or max((r[0] for r in roles), key=len, default="")
        self._is_selected = False
        self._ring = False
        self.strips: list[PlaceStrip] = []
        self._role_labels: list[Label] = []
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        grid = QGridLayout(self)
        grid.setContentsMargins(t.space(4), t.space(2.25), t.space(4), t.space(2.25))
        grid.setHorizontalSpacing(t.space(2.5))
        grid.setVerticalSpacing(0)
        when = QVBoxLayout()
        when.setSpacing(0)
        when.addWidget(Label(day, "body_strong"))
        when.addWidget(Label(time_range, "small", "quiet", line="body"))
        when.addStretch(1)
        self._when = QWidget()  # a fixed-width column so every row lines up
        self._when.setLayout(when)
        when.setContentsMargins(0, 0, 0, 0)
        grid.addWidget(self._when, 0, 0)
        self._grid = grid
        middle = QVBoxLayout()
        middle.setSpacing(0)
        middle.addWidget(Label(name, "h2", elide=True))
        middle.addWidget(Label(place, "small", "quiet", elide=True))
        for role, filled, total in roles:
            row = QHBoxLayout()
            row.setContentsMargins(0, t.space(1.25), 0, 0)
            row.setSpacing(t.space(2))
            label = Label(role, "small", elide=True)
            self._role_labels.append(label)
            strip = PlaceStrip(role, filled, total)
            self.strips.append(strip)
            row.addWidget(label)
            row.addWidget(strip, 1)
            middle.addLayout(row)
        grid.addLayout(middle, 0, 1)
        open_places = sum(total - filled for _, filled, total in roles)
        if status:
            self.tag = StatusTag.muted(status)  # "Closed" or "Cancelled": no longer open
        else:
            self.tag = StatusTag.open(open_places) if open_places else StatusTag.covered()
        grid.addWidget(self.tag, 0, 2, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(1, 1)
        words = status.lower() or (f"{open_places} places open" if open_places else "covered")
        self.setAccessibleName(f"{name}, {day}, {time_range}, {words}")
        self.setAccessibleDescription(place)
        theme.manager().changed.connect(self._apply_metrics)
        self._apply_metrics()

    def _apply_metrics(self) -> None:
        """Column widths grow with the text size, so labels never clip when it changes."""
        t = theme.current()
        small = QFontMetrics(t.font("small"))
        when = small.horizontalAdvance(self._widest_time) + t.s(6)
        self._when.setFixedWidth(max(t.s(112), when))  # the widest time text sets the column
        role = min(small.horizontalAdvance(self._widest_role) + t.s(6), t.s(120))
        for label in self._role_labels:
            label.setFixedWidth(max(t.s(62), role))

    @property
    def is_selected(self) -> bool:
        """True while this row is the one being worked on."""
        return self._is_selected

    def set_selected(self, selected: bool) -> None:
        """Highlight the row."""
        self._is_selected = selected
        self.update()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Select on click."""
        self.selected.emit()

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter or Space selects the row."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.selected.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the rule above, and the selected background and bar."""
        t = theme.current()
        p = QPainter(self)
        if self._is_selected:
            p.fillRect(self.rect(), t.color("ground"))
            p.fillRect(0, 0, t.space(1.25), self.height(), t.color("ink"))
        p.fillRect(0, 0, self.width(), 1, t.color("ink" if t.high_contrast else "line"))
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, QRectF(self.rect()).adjusted(2, 2, -2, -2), t.radius)
        p.end()

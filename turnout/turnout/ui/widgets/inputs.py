"""Text, combo, date, time and number inputs with one shared frame, focus ring and error state.

Each is a thin subclass of the Qt widget so Qt's keyboard handling and screen reader
support stay intact. The frame is painted on top, so the width of a border never shifts
the layout.
"""

from __future__ import annotations

import datetime as dt
from collections.abc import Iterable

from PySide6.QtCore import QDate, QEvent, QObject, QPointF, QRectF, QSize, Qt, QTime
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPaintEvent,
    QPen,
    QPixmap,
    QTextCharFormat,
    QWheelEvent,
)
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QCalendarWidget,
    QComboBox,
    QDateEdit,
    QLineEdit,
    QListView,
    QSpinBox,
    QTimeEdit,
    QToolButton,
    QWidget,
)

from turnout.ui import theme
from turnout.ui.widgets.base import has_focus_within, paint_input_frame
from turnout.ui.widgets.icons import draw_chevron

DATE_FORMAT = "ddd, MMMM d, yyyy"  # Wed, April 21, 2027
TIME_FORMAT = "h:mm ap"  # 3:30 pm
STATES = ("normal", "error", "warning")


def _paint_frame(widget: QWidget, state: str, *, chevron: bool = False) -> None:
    painter = QPainter(widget)
    paint_input_frame(painter, widget, state, has_focus_within(widget))
    if chevron:
        t = theme.current()
        arrow = QRectF(widget.width() - t.space(9), 0, t.space(9), widget.height())
        color = t.color("ink" if widget.isEnabled() else "disabled_text")
        draw_chevron(painter, arrow, color)
    painter.end()


def _arrow_icon(color: QColor, left: bool) -> QIcon:
    """A white chevron pointing left or right, drawn instead of the style's black arrow."""
    pixmap = QPixmap(48, 48)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    pen = QPen(color, 6)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    x1, x2 = (30, 18) if left else (18, 30)
    painter.drawPolyline([QPointF(x1, 12), QPointF(x2, 24), QPointF(x1, 36)])
    painter.end()
    return QIcon(pixmap)


class _FocusRepaint(QObject):
    """Repaints a composite input when its inner editor gains or loses focus."""

    def __init__(self, owner: QWidget, editor: QWidget) -> None:
        super().__init__(owner)
        self._owner = owner
        editor.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        """Update the owner on focus changes; never swallow the event."""
        if event.type() in (QEvent.Type.FocusIn, QEvent.Type.FocusOut):
            self._owner.update()
        return False


class TextInput(QLineEdit):
    """Single-line text input. Use ``set_state("error")`` to show the red frame."""

    def __init__(self, placeholder: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self._state = "normal"

    def set_state(self, state: str) -> None:
        """Set the frame to "normal", "error" or "warning"."""
        if state not in STATES:
            raise ValueError(f"Unknown input state {state!r}")
        self._state = state
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the text, then the frame."""
        super().paintEvent(event)
        _paint_frame(self, self._state)


class ComboBox(QComboBox):
    """A choice list with a visible chevron. Add items with ``addItem(label, data)``."""

    def __init__(self, items: Iterable[str] = (), parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setView(QListView())  # a plain list view so the style sheet reaches the popup
        self.addItems(list(items))
        self._state = "normal"

    def set_state(self, state: str) -> None:
        """Set the frame to "normal", "error" or "warning"."""
        self._state = state
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Ignore the wheel unless focused, so scrolling a page never changes an answer."""
        if self.hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the selected text, then the frame and chevron."""
        super().paintEvent(event)
        _paint_frame(self, self._state, chevron=True)


class DateInput(QDateEdit):
    """A date field with a calendar popup. ``value()`` returns a ``datetime.date``."""

    def __init__(self, value: dt.date, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setDisplayFormat(DATE_FORMAT)
        self.setCalendarPopup(True)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._state = "normal"
        _FocusRepaint(self, self.lineEdit())
        self.set_value(value)  # required: only the injected Clock may say what today is
        self._style_calendar()
        theme.manager().changed.connect(self._style_calendar)

    def _style_calendar(self) -> None:
        """Replace the calendar's built-in red weekends and black arrows with Turnout's look."""
        t = theme.current()
        calendar = self.calendarWidget()
        text = QTextCharFormat()
        text.setForeground(t.color("ink"))
        for day in Qt.DayOfWeek:
            calendar.setWeekdayTextFormat(day, text)
        head = QTextCharFormat(text)
        head.setFontWeight(QFont.Weight.Bold)
        calendar.setHeaderTextFormat(head)
        calendar.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        calendar.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        calendar.setGridVisible(False)
        for name, flip in (("qt_calendar_prevmonth", True), ("qt_calendar_nextmonth", False)):
            button = calendar.findChild(QToolButton, name)
            if button is not None:
                button.setIcon(_arrow_icon(t.color("surface"), flip))
                button.setIconSize(QSize(t.s(22), t.s(22)))
                button.setAccessibleName("Previous month" if flip else "Next month")

    def value(self) -> dt.date:
        """Return the chosen date."""
        value = self.date().toPython()
        assert isinstance(value, dt.date)
        return value

    def set_value(self, value: dt.date) -> None:
        """Show ``value``."""
        self.setDate(QDate(value.year, value.month, value.day))

    def set_state(self, state: str) -> None:
        """Set the frame to "normal", "error" or "warning"."""
        self._state = state
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the field, then the frame and chevron."""
        super().paintEvent(event)
        _paint_frame(self, self._state, chevron=True)


class TimeInput(QTimeEdit):
    """A time field shown as ``3:30 pm``. ``value()`` returns a ``datetime.time``."""

    def __init__(self, value: dt.time | None = None, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setDisplayFormat(TIME_FORMAT)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._state = "normal"
        _FocusRepaint(self, self.lineEdit())
        self.set_value(value or dt.time(9, 0))

    def value(self) -> dt.time:
        """Return the chosen time."""
        value = self.time().toPython()
        assert isinstance(value, dt.time)
        return value

    def set_value(self, value: dt.time) -> None:
        """Show ``value``."""
        self.setTime(QTime(value.hour, value.minute))

    def set_state(self, state: str) -> None:
        """Set the frame to "normal", "error" or "warning"."""
        self._state = state
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the field, then the frame."""
        super().paintEvent(event)
        _paint_frame(self, self._state)


class NumberInput(QSpinBox):
    """A whole-number field with no spin buttons; arrow keys still step it."""

    def __init__(
        self, minimum: int = 0, maximum: int = 999, value: int = 0, parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self.setRange(minimum, maximum)
        self.setValue(value)
        self.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._state = "normal"
        _FocusRepaint(self, self.lineEdit())

    def set_state(self, state: str) -> None:
        """Set the frame to "normal", "error" or "warning"."""
        self._state = state
        self.update()

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Ignore the wheel unless focused, so scrolling a page never changes a number."""
        if self.hasFocus() or self.lineEdit().hasFocus():
            super().wheelEvent(event)
        else:
            event.ignore()

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the field, then the frame."""
        super().paintEvent(event)
        _paint_frame(self, self._state)

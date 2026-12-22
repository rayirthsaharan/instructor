"""Building blocks shared by the People, Programs and applicant screens.

Holds the page frame (heading, scrolling body), thin rules, action rows, the clipboard and
file-dialog helpers, and the people list that only paints the rows you can see.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from typing import Any

from PySide6.QtCore import (
    QAbstractListModel,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QFontMetrics, QPainter
from PySide6.QtWidgets import (
    QApplication,
    QFileDialog,
    QHBoxLayout,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QVBoxLayout,
    QWidget,
)

from turnout.services.people_views import PersonRow
from turnout.services.results import Result
from turnout.ui import theme
from turnout.ui.pages.base import Screen
from turnout.ui.widgets import FlowLayout, Label, Notice, ScrollPage
from turnout.ui.widgets.base import paint_focus_ring

_PERSON = Qt.ItemDataRole.UserRole


def first_name(name: str) -> str:
    """The first word of a name, for button text such as "Book Daniel"."""
    return name.split(" ")[0] if name else name


def copy_text(text: str) -> None:
    """Put text on the clipboard so it can be pasted into an email or text message."""
    QApplication.clipboard().setText(text)


def ask_save_path(parent: QWidget, title: str, suggested: str, pattern: str) -> str:
    """Show the save dialog and return the chosen path, or an empty string if cancelled."""
    path, _ = QFileDialog.getSaveFileName(parent, title, suggested, pattern)
    return path


def ask_open_path(parent: QWidget, title: str, pattern: str) -> str:
    """Show the open dialog and return the chosen path, or an empty string if cancelled."""
    path, _ = QFileDialog.getOpenFileName(parent, title, "", pattern)
    return path


def undo_then(screen: Screen, result: Result[Any], refresh: Callable[[], None]) -> None:
    """Offer Undo for a saved result; after it runs, ``refresh`` redraws what is on screen."""
    undo = result.undo
    shell = screen.app.shell
    if undo is None or shell is None:
        return

    def run() -> None:
        undo()
        refresh()

    shell.offer_undo(result.message or undo.label, run)


def refresh_current(screen: Screen) -> None:
    """Redraw whichever page is showing (after an Undo that came from another page)."""
    page = screen.app.shell.current_page()
    if page is not None:
        page.on_show(page.snapshot())


class Rule(QWidget):
    """A thin line across the page, the way rows are separated in the mockups."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def sizeHint(self) -> QSize:
        """One line thick (two in high contrast)."""
        return QSize(0, 2 if theme.current().high_contrast else 1)

    def minimumSizeHint(self) -> QSize:
        """Same as the size hint."""
        return self.sizeHint()

    def paintEvent(self, event: Any) -> None:
        """Draw the line."""
        t = theme.current()
        painter = QPainter(self)
        painter.fillRect(self.rect(), t.color("ink" if t.high_contrast else "line"))
        painter.end()


def actions_row(*buttons: QWidget) -> QWidget:
    """Buttons side by side that wrap onto a second line instead of being cut off."""
    holder = QWidget()
    flow = FlowLayout(holder, theme.current().space(3))
    for button in buttons:
        flow.addWidget(button)
    return holder


def clear_layout(layout: QVBoxLayout | QHBoxLayout) -> None:
    """Remove and delete every widget in a layout."""
    while layout.count():
        item = layout.takeAt(0)
        widget = item.widget() if item is not None else None
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()


class PageFrame:
    """The common page skeleton: heading, How this works, notices and a scrolling body.

    ``body`` is the layout to add content to. ``fresh`` returns a new empty section below
    everything added so far, and throws away the previous one, so a screen can redraw the
    part that changes without losing the controls above it.
    """

    def __init__(self, screen: Screen, title: str, subtitle: str = "") -> None:
        outer = QVBoxLayout(screen)
        outer.setContentsMargins(0, 0, 0, 0)
        self.scroll = ScrollPage()
        outer.addWidget(self.scroll)
        self.body: QVBoxLayout = self.scroll.content
        head = QHBoxLayout()
        head.setSpacing(theme.current().space(4))
        words = QVBoxLayout()
        words.setSpacing(0)
        self.title = Label(title, "h1", wrap=True)
        self.subtitle = Label(subtitle, "body", "quiet", wrap=True)
        self.subtitle.setVisible(bool(subtitle))
        words.addWidget(self.title)
        words.addWidget(self.subtitle)
        head.addLayout(words, 1)
        head.addWidget(screen.how_this_works_button(), 0, Qt.AlignmentFlag.AlignTop)
        self.body.addLayout(head)
        self.body.addLayout(screen.notice_box)
        self.body.addStretch(1)  # always last, so content added later sits above it
        self._section: QWidget | None = None
        self._screen = screen

    def add(self, widget: QWidget) -> None:
        """Add a widget below everything so far (and above the closing stretch)."""
        self.body.insertWidget(self.body.count() - 1, widget)

    def add_layout(self, layout: QVBoxLayout | QHBoxLayout) -> None:
        """Add a layout below everything so far."""
        self.body.insertLayout(self.body.count() - 1, layout)

    def set_heading(self, title: str, subtitle: str = "") -> None:
        """Change the heading and the quiet line under it."""
        self.title.setText(title)
        self.subtitle.setText(subtitle)
        self.subtitle.setVisible(bool(subtitle))
        self._screen.set_title(title)

    def fresh(self) -> QVBoxLayout:
        """Start a new section at the bottom of the page and return its layout."""
        if self._section is not None:
            self.body.removeWidget(self._section)
            self._section.setParent(None)
            self._section.deleteLater()
        self._section = QWidget()
        layout = QVBoxLayout(self._section)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.current().space(3))
        self.add(self._section)
        return layout

    def notice(self, kind: str, text: str) -> None:
        """Show one message at the top of the page, replacing the last one."""
        self._screen.clear_notices()
        self._screen.notice_box.addWidget(Notice(kind, text))


def section(layout: QVBoxLayout, title: str) -> QVBoxLayout:
    """Add a rule and a heading to ``layout``; return a layout for the section's content."""
    t = theme.current()
    layout.addSpacing(t.space(2))
    layout.addWidget(Rule())
    layout.addWidget(Label(title, "h2", wrap=True))
    inner = QVBoxLayout()
    inner.setSpacing(t.space(2))
    inner.setContentsMargins(0, 0, 0, 0)
    layout.addLayout(inner)
    return inner


# ----- the people list: one painted row per person, only for rows that are on screen


class _RowsModel(QAbstractListModel):
    """The rows behind the list view."""

    def __init__(self) -> None:
        super().__init__()
        self.rows: list[PersonRow] = []

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:
        """Number of people."""
        return len(self.rows)

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = 0) -> Any:
        """Name for display, a full sentence for screen readers, the row itself for painting."""
        if not index.isValid():
            return None
        row = self.rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return row.name
        if role == _PERSON:
            return row
        if role in (Qt.ItemDataRole.AccessibleTextRole, Qt.ItemDataRole.ToolTipRole):
            return spoken_row(row)
        return None

    def reset(self, rows: Sequence[PersonRow]) -> None:
        """Replace every row."""
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()


def spoken_row(row: PersonRow) -> str:
    """The sentence a screen reader says for one row."""
    parts = [row.name, row.status_label, row.hours_label]
    if row.area:
        parts.append(row.area)
    if row.skills:
        parts.append("Skills: " + ", ".join(row.skills))
    parts.append(f"Next shift: {row.next_shift}" if row.next_shift else "Nothing booked")
    parts.extend(row.flags)
    return ". ".join(parts)


def _detail_line(row: PersonRow) -> str:
    """Second line: status when it is not the usual one, area and skills."""
    bits = [] if row.status_label == "Active" else [row.status_label]
    if row.area:
        bits.append(row.area)
    if row.skills:
        bits.append(", ".join(row.skills))
    return " · ".join(bits) if bits else "No skills listed"


class _RowDelegate(QStyledItemDelegate):
    """Paints a person in three lines with a thin rule above, like the Coverage rows."""

    def _pad(self) -> int:
        return theme.current().space(2.5)

    def row_height(self) -> int:
        """Height of every row (they are all the same, which keeps long lists fast)."""
        t = theme.current()
        return (
            2 * self._pad() + t.line_height("body_strong") + 2 * t.line_height("small") + t.space(1)
        )

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        """Full width, fixed height."""
        return QSize(option.rect.width(), self.row_height())

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        """Draw the background, the rule and the three lines."""
        row = index.data(_PERSON)
        if not isinstance(row, PersonRow):
            return
        t = theme.current()
        rect = option.rect
        painter.save()
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        if selected:
            painter.fillRect(rect, t.color("ground"))
        painter.fillRect(rect.x(), rect.y(), rect.width(), 1, t.color("line"))
        pad = self._pad()
        left, right = rect.x() + pad, rect.right() - pad
        y = rect.y() + pad
        y = self._line(painter, "body_strong", "ink", row.name, left, right, y, row.hours_label)
        flags = ", ".join(row.flags)
        y = self._line(painter, "small", "quiet", _detail_line(row), left, right, y, flags, True)
        nxt = f"Next shift: {row.next_shift}" if row.next_shift else "Nothing booked"
        self._line(painter, "small", "quiet", nxt, left, right, y)
        if option.state & QStyle.StateFlag.State_HasFocus:
            paint_focus_ring(painter, QRectF(rect), 0)
        painter.restore()

    def _line(
        self,
        painter: QPainter,
        role: str,
        tone: str,
        text: str,
        left: int,
        right: int,
        y: int,
        side: str = "",
        side_red: bool = False,
    ) -> int:
        """Draw one line (text on the left, optional words on the right); return the next y."""
        t = theme.current()
        height = t.line_height(role)
        gap = t.space(3)
        side_w = 0
        if side:
            painter.setFont(t.font("small_strong" if side_red else "body"))
            side_w = QFontMetrics(painter.font()).horizontalAdvance(side) + 2
            side_w = min(side_w, (right - left) * 2 // 3)
            painter.setPen(t.color("red" if side_red else "quiet"))
            side_rect = QRect(right - side_w, y, side_w, height)
            painter.drawText(
                side_rect,
                int(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter),
                QFontMetrics(painter.font()).elidedText(side, Qt.TextElideMode.ElideRight, side_w),
            )
        painter.setFont(t.font(role))
        painter.setPen(t.color(tone))
        room = right - left - (side_w + gap if side else 0)
        shown = QFontMetrics(painter.font()).elidedText(text, Qt.TextElideMode.ElideRight, room)
        painter.drawText(
            QRect(left, y, max(room, 1), height),
            int(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter),
            shown,
        )
        return y + height + (t.space(1) if role == "body_strong" else 0)


class PeopleListView(QListView):
    """A list of people that paints only what is visible, so 500 people stay quick.

    It is as tall as all its rows, so the page scrolls rather than the list. A click or
    Enter on a row emits ``opened`` with the person's id.
    """

    opened = Signal(int)

    def __init__(self, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._model = _RowsModel()
        self._delegate = _RowDelegate(self)
        self.setModel(self._model)
        self.setItemDelegate(self._delegate)
        self.setUniformItemSizes(True)
        self.setFrameShape(QListView.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSelectionMode(QListView.SelectionMode.SingleSelection)
        self.setAccessibleName(name)
        self.clicked.connect(self._open)
        self.activated.connect(self._open)
        theme.manager().changed.connect(self._fit)

    def set_rows(self, rows: Sequence[PersonRow]) -> None:
        """Show these people."""
        self._model.reset(rows)
        self._fit()
        self.clearSelection()

    def row_count(self) -> int:
        """How many people are listed."""
        return self._model.rowCount()

    def _fit(self) -> None:
        self.setFixedHeight(self._delegate.row_height() * self._model.rowCount() + 2)
        self.updateGeometry()

    def _open(self, index: QModelIndex) -> None:
        row = index.data(_PERSON)
        if isinstance(row, PersonRow):
            self.opened.emit(row.volunteer_id)

    def keyPressEvent(self, event: Any) -> None:
        """Enter opens the chosen person."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentIndex().isValid():
            self._open(self.currentIndex())
            return
        super().keyPressEvent(event)


class LinkRow(QWidget):
    """A calm clickable row: date on the left, title in the middle, a status tag on the right.

    One Tab stop; Enter, Space or a click fires ``activated``. ``spoken`` is what a screen
    reader says.
    """

    activated = Signal()

    def __init__(self, when: str, title: str, tag: QWidget, spoken: str) -> None:
        super().__init__()
        t = theme.current()
        self._ring = False
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(t.space(2), t.space(1.5), t.space(2), t.space(1.5))
        row.setSpacing(t.space(3))
        row.addWidget(Label(when, "small", "quiet", wrap=True), 3)
        row.addWidget(Label(title, "body_strong", wrap=True), 3)
        row.addWidget(tag, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setAccessibleName(spoken)
        for child in self.findChildren(Label):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def mousePressEvent(self, event: Any) -> None:
        """A click opens the row."""
        self.activated.emit()

    def focusInEvent(self, event: Any) -> None:
        """Show the ring for keyboard focus only."""
        self._ring = event.reason() != Qt.FocusReason.MouseFocusReason
        super().focusInEvent(event)
        self.update()

    def focusOutEvent(self, event: Any) -> None:
        """Hide the ring."""
        super().focusOutEvent(event)
        self.update()

    def keyPressEvent(self, event: Any) -> None:
        """Enter or Space opens the row."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: Any) -> None:
        """Hover tint, a thin rule under the row and the focus ring."""
        t = theme.current()
        painter = QPainter(self)
        if self.underMouse():
            painter.fillRect(self.rect(), t.color("ground"))
        painter.fillRect(0, self.height() - 1, self.width(), 1, t.color("line"))
        painter.end()
        if self.hasFocus() and self._ring:
            ring = QPainter(self)
            paint_focus_ring(ring, QRectF(self.rect()), t.radius)
            ring.end()

    def enterEvent(self, event: Any) -> None:
        """Repaint for the hover tint."""
        self.update()

    def leaveEvent(self, event: Any) -> None:
        """Repaint without the hover tint."""
        self.update()

"""DataTable: a sortable, keyboard-friendly table with right-aligned numbers.

Rows are separated by thin lines, never boxes. The header is a tab stop: Left/Right move
between headings and Enter sorts, so sorting works without a mouse.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Any

from PySide6.QtCore import (
    QAbstractTableModel,
    QModelIndex,
    QPersistentModelIndex,
    QRect,
    QRectF,
    QSize,
    QSortFilterProxyModel,
    Qt,
    Signal,
)
from PySide6.QtGui import QFocusEvent, QFontMetrics, QKeyEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTableView,
    QWidget,
)

from turnout.ui import theme
from turnout.ui.widgets.base import paint_focus_ring, shows_ring
from turnout.ui.widgets.icons import draw_sort_arrow


@dataclass(frozen=True)
class Column:
    """One column: its heading, whether it holds numbers and how to show a value."""

    title: str
    numeric: bool = False
    format: Callable[[Any], str] = str
    stretch: bool = False


class _Model(QAbstractTableModel):
    def __init__(self, columns: Sequence[Column]) -> None:
        super().__init__()
        self.columns = list(columns)
        self.rows: list[Sequence[Any]] = []

    def rowCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self.rows)

    def columnCount(self, parent: QModelIndex | QPersistentModelIndex | None = None) -> int:
        return 0 if parent is not None and parent.isValid() else len(self.columns)

    def data(self, index: QModelIndex | QPersistentModelIndex, role: int = 0) -> Any:
        if not index.isValid():
            return None
        column, value = self.columns[index.column()], self.rows[index.row()][index.column()]
        if role in (Qt.ItemDataRole.DisplayRole, Qt.ItemDataRole.AccessibleTextRole):
            return column.format(value)
        if role == Qt.ItemDataRole.UserRole:
            return value
        if role == Qt.ItemDataRole.TextAlignmentRole:
            align = Qt.AlignmentFlag.AlignRight if column.numeric else Qt.AlignmentFlag.AlignLeft
            return int(align | Qt.AlignmentFlag.AlignVCenter)
        return None

    def headerData(self, section: int, orientation: Qt.Orientation, role: int = 0) -> Any:
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.DisplayRole:
            return self.columns[section].title
        if orientation == Qt.Orientation.Horizontal and role == Qt.ItemDataRole.TextAlignmentRole:
            align = (
                Qt.AlignmentFlag.AlignRight
                if self.columns[section].numeric
                else Qt.AlignmentFlag.AlignLeft
            )
            return int(align | Qt.AlignmentFlag.AlignVCenter)
        return None

    def reset_rows(self, rows: Sequence[Sequence[Any]]) -> None:
        self.beginResetModel()
        self.rows = list(rows)
        self.endResetModel()


class _Delegate(QStyledItemDelegate):
    """Paints a line under each row, an ink bar on the chosen row and a ring when focused."""

    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        t = theme.current()
        rect = option.rect
        selected = bool(option.state & QStyle.StateFlag.State_Selected)
        focused = bool(option.state & QStyle.StateFlag.State_HasFocus)
        painter.save()
        if selected:
            painter.fillRect(rect, t.color("ground"))
        if selected and index.column() == 0:
            painter.fillRect(
                QRect(rect.x(), rect.y(), t.space(1.25), rect.height()), t.color("ink")
            )
        painter.fillRect(QRect(rect.x(), rect.bottom(), rect.width(), 1), t.color("line"))
        painter.setFont(t.font("table"))
        painter.setPen(t.color("ink"))
        align = int(index.data(Qt.ItemDataRole.TextAlignmentRole))
        pad = t.space(1.5)
        text_rect = rect.adjusted(pad + (t.space(1.5) if index.column() == 0 else 0), 0, -pad, 0)
        text = painter.fontMetrics().elidedText(
            str(index.data(Qt.ItemDataRole.DisplayRole)),
            Qt.TextElideMode.ElideRight,
            text_rect.width(),
        )
        painter.drawText(text_rect, align, text)
        if selected and focused:
            self._ring(painter, rect, index, t.focus_w)
        painter.restore()

    def _ring(
        self, painter: QPainter, rect: QRect, index: QModelIndex | QPersistentModelIndex, w: float
    ) -> None:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.current().color("blue"))
        width = int(w)
        painter.drawRect(QRect(rect.x(), rect.y(), rect.width(), width))
        painter.drawRect(QRect(rect.x(), rect.bottom() - width + 1, rect.width(), width))
        if index.column() == 0:
            painter.drawRect(QRect(rect.x(), rect.y(), width, rect.height()))
        if index.column() == index.model().columnCount() - 1:
            painter.drawRect(QRect(rect.right() - width + 1, rect.y(), width, rect.height()))

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        t = theme.current()
        hint = super().sizeHint(option, index)
        return QSize(hint.width() + t.space(4), t.s(34))


class _Header(QHeaderView):
    """Header with bold titles, a rule underneath, sort arrows and its own keyboard focus."""

    def __init__(self, parent: QWidget) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setSectionsClickable(True)
        self.setHighlightSections(False)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.focus_section = 0
        self._ring = False

    def sizeHint(self) -> QSize:
        """Header tall enough for the bold titles at the current text size."""
        return QSize(super().sizeHint().width(), theme.current().s(38))

    def sectionSizeFromContents(self, logicalIndex: int) -> QSize:  # noqa: N803
        """Wide enough for the bold title, the sort arrow and the padding.

        The default measures the regular font, which cut bold titles short.
        """
        t = theme.current()
        title = str(
            self.model().headerData(
                logicalIndex, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole
            )
        )
        width = QFontMetrics(t.font("table_head")).horizontalAdvance(title)
        width += t.space(3) + t.s(9) + t.space(3) + (t.space(1.5) if logicalIndex == 0 else 0)
        return QSize(width, t.s(38))

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)
        self.viewport().update()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        """Repaint without the ring."""
        super().focusOutEvent(event)
        self.viewport().update()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Left/Right choose a heading; Enter or Space sorts by it."""
        key = event.key()
        if key == Qt.Key.Key_Left:
            self.focus_section = max(0, self.focus_section - 1)
        elif key == Qt.Key.Key_Right:
            self.focus_section = min(self.count() - 1, self.focus_section + 1)
        elif key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.sectionClicked.emit(self.focus_section)
        else:
            super().keyPressEvent(event)
            return
        self.viewport().update()

    def paintSection(self, painter: QPainter, rect: QRect, logicalIndex: int) -> None:  # noqa: N803
        """Paint one heading."""
        t = theme.current()
        model = self.model()
        numeric = bool(
            int(
                model.headerData(
                    logicalIndex, Qt.Orientation.Horizontal, Qt.ItemDataRole.TextAlignmentRole
                )
                or 0
            )
            & Qt.AlignmentFlag.AlignRight
        )
        painter.save()
        painter.fillRect(rect, t.color("surface"))
        painter.fillRect(
            QRect(rect.x(), rect.bottom(), rect.width(), 2 if t.high_contrast else 1),
            t.color("ink" if t.high_contrast else "line"),
        )
        painter.setFont(t.font("table_head"))
        painter.setPen(t.color("ink"))
        pad = t.space(1.5) + (t.space(1.5) if logicalIndex == 0 else 0)
        text_rect = rect.adjusted(pad, 0, -t.space(1.5), 0)
        align = Qt.AlignmentFlag.AlignVCenter | (
            Qt.AlignmentFlag.AlignRight if numeric else Qt.AlignmentFlag.AlignLeft
        )
        title = str(
            model.headerData(logicalIndex, Qt.Orientation.Horizontal, Qt.ItemDataRole.DisplayRole)
        )
        metrics = painter.fontMetrics()
        if self.sortIndicatorSection() == logicalIndex and self.isSortIndicatorShown():
            arrow = t.s(9)
            ascending = self.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder
            if numeric:
                x = text_rect.right() - metrics.horizontalAdvance(title) - arrow - t.space(1.5)
            else:
                x = text_rect.left() + metrics.horizontalAdvance(title) + t.space(1.5)
            draw_sort_arrow(
                painter,
                QRectF(x, rect.center().y() - arrow / 2, arrow, arrow),
                t.color("ink"),
                ascending,
            )
        painter.drawText(
            text_rect,
            int(align),
            metrics.elidedText(title, Qt.TextElideMode.ElideRight, text_rect.width()),
        )
        if self.hasFocus() and self._ring and logicalIndex == self.focus_section:
            paint_focus_ring(painter, QRectF(rect.adjusted(0, 0, 0, 1)), 2)
        painter.restore()


class DataTable(QTableView):
    """Read-only table. ``set_rows`` takes raw values; each column formats and sorts them.

    ``fit_contents=True`` (default) grows the table to show every row so the page scrolls
    instead of the table. ``row_activated`` fires on Enter or double-click with the row's
    id (or its index when no ids were given).
    """

    row_activated = Signal(object)

    def __init__(
        self,
        columns: Sequence[Column],
        name: str,
        *,
        fit_contents: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._model = _Model(columns)
        self._proxy = QSortFilterProxyModel(self)
        self._proxy.setSourceModel(self._model)
        self._proxy.setSortRole(Qt.ItemDataRole.UserRole)
        self._proxy.setSortCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.setModel(self._proxy)
        self._ids: list[object] = []
        self._fit = fit_contents
        self._name = name
        self.setAccessibleName(name)
        self.setItemDelegate(_Delegate(self))
        self._header = _Header(self)
        self.setHorizontalHeader(self._header)
        self.verticalHeader().hide()
        self.setShowGrid(False)
        self.setFrameShape(QTableView.Shape.NoFrame)
        self.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.setTabKeyNavigation(False)  # Tab leaves the table; arrows move inside it
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWordWrap(False)
        self._header.sectionClicked.connect(self._sort_by)
        self.doubleClicked.connect(self._activate)
        for i, column in enumerate(columns):
            mode = (
                QHeaderView.ResizeMode.Stretch
                if column.stretch or i == 0
                else QHeaderView.ResizeMode.ResizeToContents
            )
            self._header.setSectionResizeMode(i, mode)
        theme.manager().changed.connect(self._apply_metrics)
        self._apply_metrics()
        if fit_contents:
            self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def set_rows(
        self, rows: Sequence[Sequence[Any]], row_ids: Sequence[object] | None = None
    ) -> None:
        """Replace the rows. Each row is a sequence of raw values, one per column."""
        self._model.reset_rows(rows)
        self._ids = list(row_ids) if row_ids is not None else list(range(len(rows)))
        self.updateGeometry()

    def row_count(self) -> int:
        """Number of rows."""
        return self._model.rowCount()

    def cell_text(self, row: int, column: int) -> str:
        """The text shown in a cell, in the order currently displayed."""
        return str(self._proxy.index(row, column).data(Qt.ItemDataRole.DisplayRole))

    def sort_by(self, column: int, ascending: bool = True) -> None:
        """Sort by a column, as if its heading had been chosen."""
        order = Qt.SortOrder.AscendingOrder if ascending else Qt.SortOrder.DescendingOrder
        self._header.setSortIndicatorShown(True)
        self._header.setSortIndicator(column, order)
        self._proxy.sort(column, order)
        title = self._model.columns[column].title
        direction = "ascending" if ascending else "descending"
        self.setAccessibleDescription(f"Sorted by {title}, {direction}")

    def _sort_by(self, column: int) -> None:
        same = self._header.isSortIndicatorShown() and self._header.sortIndicatorSection() == column
        ascending = not (same and self._header.sortIndicatorOrder() == Qt.SortOrder.AscendingOrder)
        self.sort_by(column, ascending)

    def _activate(self, index: QModelIndex) -> None:
        source = self._proxy.mapToSource(index).row()
        self.row_activated.emit(self._ids[source])

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter opens the chosen row."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and self.currentIndex().isValid():
            self._activate(self.currentIndex())
            return
        if event.key() == Qt.Key.Key_Escape:
            event.ignore()  # let the window close an overlay or go back
            return
        super().keyPressEvent(event)

    def _apply_metrics(self) -> None:
        self.verticalHeader().setDefaultSectionSize(theme.current().s(34))
        self._header.setMinimumSectionSize(theme.current().s(60))
        self.updateGeometry()

    def sizeHint(self) -> QSize:
        """Header plus all rows when fitting contents."""
        base = super().sizeHint()
        if not self._fit:
            return base
        t = theme.current()
        return QSize(
            base.width(), self._header.sizeHint().height() + t.s(34) * self._model.rowCount() + 2
        )

    def minimumSizeHint(self) -> QSize:
        """Same height as the size hint when fitting, so the page decides scrolling."""
        hint = self.sizeHint()
        return QSize(theme.current().s(240), hint.height() if self._fit else theme.current().s(120))

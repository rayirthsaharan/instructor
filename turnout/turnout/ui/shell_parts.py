"""Pieces of the main window: menu buttons, the identity block, the Ask field and overlay."""

from __future__ import annotations

from PySide6.QtCore import QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QFocusEvent,
    QFontMetrics,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QFrame,
    QLineEdit,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from turnout.ui import theme
from turnout.ui.widgets.base import paint_focus_ring, shows_ring

_MENU_PAD = 12  # menu side padding, from the mockup
_TEXT_PAD = 10  # gap between a menu item's edge and its words


class NavButton(QAbstractButton):
    """One menu item. The current page's item is a white pill with ink text."""

    def __init__(self, key: str, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.key = key
        self.setText(label)
        self.setCheckable(True)
        self.setAutoExclusive(False)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName(label)
        self._ring = False

    def _text_width(self) -> int:
        return max(40, theme.current().nav_w - 2 * _MENU_PAD - 2 * _TEXT_PAD)

    def sizeHint(self) -> QSize:
        """One line normally; two lines when a long label meets a large text size."""
        t = theme.current()
        metrics = QFontMetrics(t.font("nav"))
        rect = metrics.boundingRect(
            QRect(0, 0, self._text_width(), 1000), Qt.TextFlag.TextWordWrap, self.text()
        )
        return QSize(t.nav_w - 2 * _MENU_PAD, max(t.control_h, rect.height() + t.space(5)))

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter and Space both choose the item."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the pill and the label."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        active = self.isChecked()
        if active or self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.color("surface" if active else "ink_hover"))
            p.drawRoundedRect(rect, t.radius, t.radius)
        p.setPen(t.color("ink" if active else "nav_text"))
        p.setFont(t.font("nav"))
        text_rect = rect.adjusted(_TEXT_PAD, 0, -_TEXT_PAD, 0)
        p.drawText(
            text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap), self.text()
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, rect, t.radius, on_dark=True)
        p.end()


class IdentityBlock(QAbstractButton):
    """Name and role at the bottom of the menu (Rosa Delgado, Coordinator). Opens Settings."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._name = ""
        self._role = ""
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._ring = False

    def set_identity(self, name: str, role: str, action: str) -> None:
        """Set the two lines; ``action`` is spoken ("Open settings")."""
        self._name, self._role = name, role
        self.setAccessibleName(f"{name}, {role}. {action}")
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        """Two lines of text."""
        t = theme.current()
        return QSize(t.nav_w - 2 * _MENU_PAD, t.line_height("caption") * 2 + t.space(2))

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter and Space both activate."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw name and role in quiet white, underlined on hover."""
        t = theme.current()
        p = QPainter(self)
        font = t.font("caption")
        font.setUnderline(self.underMouse())
        p.setFont(font)
        p.setPen(t.color("nav_quiet"))
        line = t.line_height("caption")
        x, y = _TEXT_PAD, t.space(1)  # inset, so the focus ring never touches the words
        p.drawText(QRectF(x, y, self.width() - x, line), self._name)
        p.drawText(QRectF(x, y + line, self.width() - x, line), self._role)
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, QRectF(self.rect()), t.radius, on_dark=True)
        p.end()


class AskField(QWidget):
    """The Ask box in the top bar. Click, Enter or typing opens the Ask overlay.

    It looks like an input but is one Tab stop that hands over to the overlay, so Ask can
    show answers right below the question on every screen.
    """

    activated = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._placeholder = ""
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        policy = QSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        policy.setHeightForWidth(True)  # large text wraps the prompt onto a second line
        self.setSizePolicy(policy)
        self._ring = False

    def _text_width(self, width: int) -> int:
        t = theme.current()
        hint = QFontMetrics(t.font("caption")).horizontalAdvance("Ctrl K")
        return max(40, width - hint - 3 * t.space(3))

    def hasHeightForWidth(self) -> bool:
        """The prompt may wrap, so height depends on width."""
        return True

    def heightForWidth(self, width: int) -> int:
        """Tall enough for every line of the prompt."""
        t = theme.current()
        rect = QFontMetrics(t.font("body")).boundingRect(
            QRect(0, 0, self._text_width(width), 10000), Qt.TextFlag.TextWordWrap, self._placeholder
        )
        return max(t.control_h, rect.height() + t.space(4))

    def set_placeholder(self, text: str) -> None:
        """Set the grey prompt, for example "Ask about your volunteers, or how to do something"."""
        self._placeholder = text
        self.setAccessibleName(f"Ask. {text}. Press Control K")
        self.updateGeometry()
        self.update()

    def sizeHint(self) -> QSize:
        """Full input height."""
        return QSize(theme.current().s(300), theme.current().control_h)

    def minimumSizeHint(self) -> QSize:
        """Narrow enough for 1024 px windows at 150% text."""
        return QSize(theme.current().s(160), theme.current().control_h)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Open Ask."""
        self.activated.emit("")

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter or typing opens Ask, carrying the typed letter with it."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit("")
        elif (
            event.text().isprintable()
            and event.text()
            and not event.modifiers() & Qt.KeyboardModifier.ControlModifier
        ):
            self.activated.emit(event.text())
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the frame, the prompt and the "Ctrl K" hint."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        p.setBrush(t.color("surface"))
        p.setPen(QPen(t.color("quiet"), t.frame))
        half = t.frame / 2
        p.drawRoundedRect(rect.adjusted(half, half, -half, -half), t.radius, t.radius)
        pad = t.space(3)
        hint_font = t.font("caption")
        hint_w = QFontMetrics(hint_font).horizontalAdvance("Ctrl K")
        p.setPen(t.color("quiet"))
        p.setFont(hint_font)
        p.drawText(
            QRectF(rect.width() - hint_w - pad, 0, hint_w, t.control_h),
            int(Qt.AlignmentFlag.AlignVCenter),
            "Ctrl K",
        )
        p.setFont(t.font("body"))
        p.drawText(
            QRectF(pad, 0, rect.width() - hint_w - 3 * pad, rect.height()),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.TextFlag.TextWordWrap),
            self._placeholder,
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, rect, t.radius)
        p.end()


class _AskInput(QLineEdit):
    """The question box inside the Ask panel: large text, a rule below instead of a frame."""

    def paintEvent(self, event: QPaintEvent) -> None:
        """Paint the text, then the rule (thick and blue while typing)."""
        super().paintEvent(event)
        t = theme.current()
        p = QPainter(self)
        height = int(t.focus_w) if self.hasFocus() else 1
        p.fillRect(
            0,
            self.height() - height,
            self.width(),
            height,
            t.color("blue" if self.hasFocus() else "line"),
        )
        p.end()


class AskOverlay(QWidget):
    """The Ask panel over a pale scrim. Type a question; the screen adds answers below.

    The Ask service is wired by the caller: connect ``submitted`` and call
    ``set_results`` with a widget. Escape or a click outside closes it.
    """

    submitted = Signal(str)
    closed = Signal()
    text_changed = Signal(str)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        self.hide()
        self._previous_focus: QWidget | None = None
        self.panel = QFrame(self)
        self.panel.setObjectName("askpanel")
        column = QVBoxLayout(self.panel)
        column.setContentsMargins(2, 2, 2, 2)  # room for the 2 px border drawn by the style sheet
        column.setSpacing(0)
        self.input = _AskInput()
        self.input.setObjectName("askinput")
        self.input.setPlaceholderText("Type a question")
        self.input.setAccessibleName("Ask a question")
        self.input.returnPressed.connect(lambda: self.submitted.emit(self.input.text()))
        self.input.textChanged.connect(self.text_changed)
        column.addWidget(self.input)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setFrameShape(QFrame.Shape.NoFrame)
        self._results = QWidget()
        QVBoxLayout(self._results).setContentsMargins(0, 0, 0, 0)
        self._scroll.setWidget(self._results)
        self._scroll.hide()
        column.addWidget(self._scroll)
        self.setAccessibleName("Ask")

    def open(self, initial_text: str = "") -> None:
        """Show the overlay with the cursor in the question box."""
        focus = QApplication.focusWidget()
        if not self.isVisible():
            self._previous_focus = focus
        parent = self.parentWidget()
        if parent is not None:
            self.setGeometry(parent.rect())
        self._layout_panel()
        self.show()
        self.raise_()
        if initial_text:
            self.input.setText(initial_text)
        self.input.setFocus(Qt.FocusReason.ShortcutFocusReason)
        if initial_text:
            self.input.setCursorPosition(len(self.input.text()))
        else:
            self.input.selectAll()  # typing replaces the old question

    def close_overlay(self) -> None:
        """Hide the overlay and give focus back to where it was."""
        if not self.isVisible():
            return
        self.hide()
        self.closed.emit()
        if self._previous_focus is not None:
            self._previous_focus.setFocus(Qt.FocusReason.OtherFocusReason)

    def set_results(self, widget: QWidget | None) -> None:
        """Replace the answers shown under the question (None hides the area)."""
        old = self._scroll.takeWidget()
        if old is not None:
            old.deleteLater()
        if widget is None:
            self._scroll.hide()
        else:
            self._scroll.setWidget(widget)
            self._scroll.show()
        self._layout_panel()

    def _layout_panel(self) -> None:
        t = theme.current()
        left = t.nav_w + t.space(6)
        width = min(t.s(640), max(200, self.width() - left - t.space(6)))
        results_h = 0
        if not self._scroll.isHidden():
            widget = self._scroll.widget()
            inner = widget.sizeHint().height() if widget is not None else 0
            results_h = min(inner + 4, max(0, self.height() - t.space(14) - t.s(70)))
            self._scroll.setFixedHeight(results_h)
        self.panel.setFixedWidth(width)
        self.panel.move(left, t.space(3.5))
        self.panel.adjustSize()

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Keep the panel placed when the window changes size."""
        super().resizeEvent(event)
        self._layout_panel()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """A click on the scrim closes Ask."""
        if not self.panel.geometry().contains(event.position().toPoint()):
            self.close_overlay()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Escape closes Ask."""
        if event.key() == Qt.Key.Key_Escape:
            self.close_overlay()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the scrim and the panel's shadow and outline."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.fillRect(QRectF(t.nav_w, 0, self.width() - t.nav_w, self.height()), t.color("scrim"))
        geo = QRectF(self.panel.geometry())
        for i in range(8, 0, -1):  # a soft shadow made of a few stacked translucent rounds
            c = t.color("shadow")
            c.setAlpha(max(2, c.alpha() // (i + 2)))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(c)
            grow = i * 2.0
            p.drawRoundedRect(
                geo.adjusted(-grow, -grow + 12, grow, grow + 12),
                t.radius_card + grow,
                t.radius_card + grow,
            )
        p.end()

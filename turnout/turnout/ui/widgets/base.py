"""Shared drawing and accessibility helpers used by several widgets.

Covers the keyboard focus ring, the frame of text-like inputs and announcing text to
screen readers.
"""

from __future__ import annotations

from PySide6.QtCore import QObject, QRectF, Qt
from PySide6.QtGui import QAccessible, QAccessibleEvent, QPainter, QPen
from PySide6.QtWidgets import QApplication, QWidget

from turnout.ui import theme


def paint_focus_ring(
    painter: QPainter, rect: QRectF, radius: float, *, on_dark: bool = False, error: bool = False
) -> None:
    """Draw the keyboard focus ring just inside ``rect``.

    The ring is blue with a white inner line, so it shows on a white page and on ink
    buttons. On the dark menu it is white with a blue inner line. With ``error`` the
    inner line is red, so a field with a problem keeps showing it while it has focus.
    """
    t = theme.current()
    outer, inner = ("surface", "blue") if on_dark else ("blue", "red" if error else "surface")
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    width = t.focus_w
    painter.setPen(QPen(t.color(outer), width))
    painter.drawRoundedRect(
        rect.adjusted(width / 2, width / 2, -width / 2, -width / 2), radius, radius
    )
    painter.setPen(QPen(t.color(inner), width * 0.6))
    gap = width * 1.3
    painter.drawRoundedRect(rect.adjusted(gap, gap, -gap, -gap), radius - 1, radius - 1)
    painter.restore()


def paint_input_frame(painter: QPainter, widget: QWidget, state: str, focused: bool) -> None:
    """Draw the border of a text-like input. ``state`` is "normal", "error" or "warning"."""
    t = theme.current()
    rect = QRectF(widget.rect())
    if focused:
        paint_focus_ring(painter, rect, t.radius, error=state == "error")
        return
    if not widget.isEnabled():
        color, width = t.color("line"), t.frame
    elif state == "error":
        color, width = t.color("red"), t.frame_error
    else:
        color, width = t.color("quiet"), t.frame
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.setPen(QPen(color, width))
    half = width / 2
    painter.drawRoundedRect(rect.adjusted(half, half, -half, -half), t.radius, t.radius)
    painter.restore()


def has_focus_within(widget: QWidget) -> bool:
    """True when the widget, or a child such as a spin box's editor, has keyboard focus."""
    focused = QApplication.focusWidget()
    return focused is not None and (focused is widget or widget.isAncestorOf(focused))


def announce(widget: QWidget, text: str) -> None:
    """Ask screen readers to read ``text`` aloud now (used for errors and undo offers)."""
    widget.setAccessibleDescription(text)
    if QAccessible.isActive():
        QAccessible.updateAccessibility(QAccessibleEvent(widget, QAccessible.Event.Alert))


def restyle(widget: QWidget) -> None:
    """Re-apply the style sheet after a dynamic property such as ``variant`` changed."""
    style = widget.style()
    style.unpolish(widget)
    style.polish(widget)
    widget.update()


class _FontBinder(QObject):
    """Keeps a widget's font in step with the theme (text size changes apply live)."""

    def __init__(self, widget: QWidget, role: str) -> None:
        super().__init__(widget)
        self._widget = widget
        self.role = role
        theme.manager().changed.connect(self.apply)
        self.apply()

    def apply(self) -> None:
        """Set the font for the current theme."""
        self._widget.setFont(theme.current().font(self.role))
        self._widget.updateGeometry()


def bind_font(widget: QWidget, role: str) -> None:
    """Give ``widget`` the font of type role ``role`` now and whenever the theme changes."""
    for child in widget.findChildren(
        _FontBinder, options=Qt.FindChildOption.FindDirectChildrenOnly
    ):
        if child.parent() is widget:
            child.role = role
            child.apply()
            return
    _FontBinder(widget, role)


def shows_ring(reason: Qt.FocusReason) -> bool:
    """True when focus came from the keyboard (Tab, a shortcut), not a click or a page opening."""
    return reason not in (
        Qt.FocusReason.MouseFocusReason,
        Qt.FocusReason.OtherFocusReason,
        Qt.FocusReason.ActiveWindowFocusReason,
        Qt.FocusReason.PopupFocusReason,
    )

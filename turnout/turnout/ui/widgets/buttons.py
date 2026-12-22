"""Button and IconButton: the only clickable controls apart from menu items and chips."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFocusEvent, QKeyEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import QAbstractButton, QPushButton, QSizePolicy, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import paint_focus_ring, restyle, shows_ring
from turnout.ui.widgets.icons import draw_close, draw_next, draw_prev, draw_search

VARIANTS = ("primary", "outline", "link", "linkdark", "danger", "inverse")


class Button(QPushButton):
    """A button whose label says what will happen, such as "Book Daniel".

    Variants: ``primary`` (the one main action), ``outline`` (secondary), ``link`` (looks
    like a link, for navigation), ``danger`` (red outline for actions that remove or
    discard; the words must name the consequence, color is never the only signal) and
    ``linkdark`` (a white underlined link on ink) and ``inverse`` (white on ink, for dark
    bars). ``kiosk=True`` makes it 56 px high.
    """

    def __init__(
        self,
        text: str,
        variant: str = "primary",
        *,
        kiosk: bool = False,
        on_click: Callable[[], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(text, parent)
        if variant not in VARIANTS:
            raise ValueError(f"Unknown button variant {variant!r}")
        self.setProperty("variant", variant)
        self.setProperty("kiosk", kiosk)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(False)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)  # natural width
        self._ring = False
        self._variant = variant
        if on_click is not None:
            self.clicked.connect(on_click)

    def set_variant(self, variant: str) -> None:
        """Switch look at run time, for example primary once a form is valid."""
        self._variant = variant
        self.setProperty("variant", variant)
        restyle(self)

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Show the ring only for keyboard focus, not after a mouse click."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Let Enter press the button as well as Space."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the button, then the focus ring on top when focused by keyboard."""
        super().paintEvent(event)
        if self.hasFocus() and self._ring:
            painter = QPainter(self)
            rect = QRectF(self.rect())
            if self._variant in ("link", "linkdark"):
                paint_focus_ring(
                    painter, rect.adjusted(-4, -2, 4, 2), 3, on_dark=self._variant == "linkdark"
                )
            else:
                paint_focus_ring(painter, rect, theme.current().radius, on_dark=False)
            painter.end()


class IconButton(QAbstractButton):
    """A small square button with a drawn glyph ("close", "search", "prev" or "next").

    ``name`` becomes the accessible name, which is required because there is no text.
    """

    def __init__(self, glyph: str, name: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        if glyph not in ("close", "search", "prev", "next"):
            raise ValueError(f"Unknown glyph {glyph!r}")
        self._glyph = glyph
        self.setAccessibleName(name)
        self.setToolTip(name)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._ring = False
        self._on_dark = False

    def set_on_dark(self, on_dark: bool) -> None:
        """Draw in white for use on an ink background."""
        self._on_dark = on_dark
        self.update()

    def sizeHint(self) -> QSize:
        """Square, as tall as the type is."""
        side = theme.current().s(28)
        return QSize(side, side)

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Enter and Space both press."""
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the glyph, with a ground circle on hover and a ring on keyboard focus."""
        t = theme.current()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        if self.underMouse():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(t.color("ink_hover" if self._on_dark else "ground"))
            painter.drawRoundedRect(rect, t.radius, t.radius)
        color = t.color("surface" if self._on_dark else "ink")
        draw = {"close": draw_close, "search": draw_search, "prev": draw_prev, "next": draw_next}[
            self._glyph
        ]
        draw(painter, rect, color)
        if self.hasFocus() and self._ring:
            paint_focus_ring(painter, rect, t.radius, on_dark=self._on_dark)
        painter.end()

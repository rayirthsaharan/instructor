"""Checkbox, Toggle and ChipSelect: controls for yes/no and pick-several answers.

All three are drawn by us so the checked state is shown by shape (a check mark or a
knob position) and never by color alone.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QFocusEvent, QFontMetrics, QKeyEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QCheckBox, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import paint_focus_ring, shows_ring
from turnout.ui.widgets.icons import draw_check
from turnout.ui.widgets.layouts import FlowLayout


def _text_color(widget: QWidget) -> str:
    return "ink" if widget.isEnabled() else "disabled_text"


class Checkbox(QCheckBox):
    """A labelled check box with a large target and a visible check mark."""

    def __init__(self, text: str, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._ring = False

    def _box(self) -> int:
        return theme.current().s(22)

    def sizeHint(self) -> QSize:
        """Box plus label, at least as tall as the 24 px target size."""
        t = theme.current()
        metrics = QFontMetrics(t.font("body"))
        width = self._box() + t.space(2.5) + metrics.horizontalAdvance(self.text())
        return QSize(width, max(self._box() + t.space(2), metrics.height() + t.space(2)))

    def minimumSizeHint(self) -> QSize:
        """Same as the size hint, so the label never clips."""
        return self.sizeHint()

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the box, check mark and label."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        side = self._box()
        box = QRectF(1, (self.height() - side) / 2, side, side)
        color = t.color("ink" if self.isEnabled() else "disabled_text")
        p.setBrush(color if self.isChecked() else t.color("surface"))
        p.setPen(QPen(color, t.border))
        half = t.border / 2
        p.drawRoundedRect(box.adjusted(half, half, -half, -half), t.radius_tag, t.radius_tag)
        if self.isChecked():
            draw_check(p, box, t.color("surface"), 2.5)
        p.setPen(t.color(_text_color(self)))
        p.setFont(t.font("body"))
        text_rect = QRectF(
            box.right() + t.space(2.5), 0, self.width() - box.right() - t.space(2.5), self.height()
        )
        p.drawText(
            text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text()
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, QRectF(self.rect()), t.radius_tag + 2)
        p.end()


class Toggle(QAbstractButton):
    """An on/off switch with a label. The knob side and a check mark show "on"."""

    def __init__(self, text: str, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self._ring = False

    def _track(self) -> QSize:
        s = theme.current().s
        return QSize(s(44), s(24))

    def sizeHint(self) -> QSize:
        """Switch plus label."""
        t = theme.current()
        metrics = QFontMetrics(t.font("body"))
        track = self._track()
        return QSize(
            track.width() + t.space(3) + metrics.horizontalAdvance(self.text()),
            max(track.height() + t.space(2), metrics.height() + t.space(2)),
        )

    def minimumSizeHint(self) -> QSize:
        """Same as the size hint."""
        return self.sizeHint()

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the track, knob and label."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        size = self._track()
        track = QRectF(1, (self.height() - size.height()) / 2, size.width(), size.height())
        ink = t.color("ink" if self.isEnabled() else "disabled_text")
        on = self.isChecked()
        p.setPen(QPen(ink, t.border))
        p.setBrush(ink if on else t.color("surface"))
        half = t.border / 2
        radius = track.height() / 2
        p.drawRoundedRect(track.adjusted(half, half, -half, -half), radius, radius)
        knob_d = track.height() - 2 * (t.border + 2)
        x = track.right() - t.border - 2 - knob_d if on else track.left() + t.border + 2
        knob = QRectF(x, track.top() + t.border + 2, knob_d, knob_d)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.color("surface" if on else "ink"))
        p.drawEllipse(knob)
        if on:
            draw_check(p, knob, ink, 2.0)
        p.setPen(t.color(_text_color(self)))
        p.setFont(t.font("body"))
        text_rect = QRectF(
            track.right() + t.space(3), 0, self.width() - track.right() - t.space(3), self.height()
        )
        p.drawText(
            text_rect, int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft), self.text()
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, QRectF(self.rect()), radius)
        p.end()


class Chip(QAbstractButton):
    """One choice inside a ChipSelect: an outlined pill that fills with ink when chosen."""

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setText(text)
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # the group decides which chip is a tab stop
        self._ring = False

    def sizeHint(self) -> QSize:
        """Text plus room for the check mark."""
        t = theme.current()
        metrics = QFontMetrics(t.font("small"))
        text = min(metrics.horizontalAdvance(self.text()), t.s(180))  # a long name is cut, below
        return QSize(
            text + t.space(5) + t.s(18),
            max(t.s(34), metrics.height() + t.space(3)),
        )

    def minimumSizeHint(self) -> QSize:
        """Same as the size hint."""
        return self.sizeHint()

    def focusInEvent(self, event: QFocusEvent) -> None:
        """Remember whether focus came from the keyboard."""
        self._ring = shows_ring(event.reason())
        super().focusInEvent(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Arrow keys move between chips; Space and Enter toggle."""
        group = self.parent()
        key = event.key()
        if isinstance(group, ChipSelect) and key in (
            Qt.Key.Key_Left,
            Qt.Key.Key_Right,
            Qt.Key.Key_Up,
            Qt.Key.Key_Down,
            Qt.Key.Key_Home,
            Qt.Key.Key_End,
        ):
            group.move_focus(key)
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.click()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the pill, check mark when chosen, and the label."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        on = self.isChecked()
        fg = t.color("surface" if on else "ink")
        p.setBrush(t.color("ink") if on else t.color("surface"))
        p.setPen(QPen(t.color("ink" if on else "quiet"), t.frame))
        half = t.frame / 2
        p.drawRoundedRect(rect.adjusted(half, half, -half, -half), t.radius, t.radius)
        left = t.space(3)
        if on:
            side = t.s(14)
            draw_check(p, QRectF(left, (rect.height() - side) / 2, side, side), fg, 2.0)
            left += side + t.space(1.5)
        p.setPen(fg)
        p.setFont(t.font("small"))
        room = int(rect.width() - left)
        shown = p.fontMetrics().elidedText(self.text(), Qt.TextElideMode.ElideRight, room)
        p.drawText(
            QRectF(left, 0, rect.width() - left, rect.height()),
            int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft),
            shown,
        )
        if self.hasFocus() and self._ring:
            paint_focus_ring(p, rect, t.radius)
        p.end()


class ChipSelect(QWidget):
    """Pick any number of options shown as chips; ``exclusive=True`` allows only one.

    The whole group is one Tab stop. Left/Right/Up/Down/Home/End move between chips and
    Space toggles the one in focus.
    """

    changed = Signal()

    def __init__(
        self,
        options: Sequence[tuple[str, str]],
        *,
        exclusive: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._exclusive = exclusive
        self._chips: dict[str, Chip] = {}
        layout = FlowLayout(self, theme.current().space(2))
        for key, label in options:
            chip = Chip(label, self)
            chip.toggled.connect(lambda checked, k=key: self._on_toggled(k, checked))
            self._chips[key] = chip
            layout.addWidget(chip)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._current = next(iter(self._chips), "")
        self._set_current(self._current)

    def selected(self) -> list[str]:
        """Keys of the chosen options, in the order they were given."""
        return [key for key, chip in self._chips.items() if chip.isChecked()]

    def set_selected(self, keys: Sequence[str]) -> None:
        """Choose exactly the given options."""
        for key, chip in self._chips.items():
            chip.blockSignals(True)
            chip.setChecked(key in keys)
            chip.blockSignals(False)
            chip.update()
        self.changed.emit()

    def chip(self, key: str) -> Chip:
        """Return the chip for ``key`` (tests and screens use it for focus)."""
        return self._chips[key]

    def move_focus(self, key: int) -> None:
        """Move keyboard focus for an arrow, Home or End key."""
        keys = list(self._chips)
        i = keys.index(self._current)
        if key in (Qt.Key.Key_Right, Qt.Key.Key_Down):
            i = min(i + 1, len(keys) - 1)
        elif key in (Qt.Key.Key_Left, Qt.Key.Key_Up):
            i = max(i - 1, 0)
        elif key == Qt.Key.Key_Home:
            i = 0
        else:
            i = len(keys) - 1
        self._set_current(keys[i])
        self._chips[keys[i]].setFocus(Qt.FocusReason.TabFocusReason)

    def _set_current(self, key: str) -> None:
        for k, chip in self._chips.items():
            chip.setFocusPolicy(Qt.FocusPolicy.StrongFocus if k == key else Qt.FocusPolicy.NoFocus)
        self._current = key
        if key:
            self.setFocusProxy(self._chips[key])

    def _on_toggled(self, key: str, checked: bool) -> None:
        self._set_current(key)
        if checked and self._exclusive:
            for other, chip in self._chips.items():
                if other != key and chip.isChecked():
                    chip.blockSignals(True)
                    chip.setChecked(False)
                    chip.blockSignals(False)
                    chip.update()
        self.changed.emit()

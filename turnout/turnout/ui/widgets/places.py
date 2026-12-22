"""PlaceStrip (the signature widget), ScoreBars and StatusTag.

A PlaceStrip draws one block per place on a shift: solid ink when filled, high-vis with
an ink outline when open. High-vis is used for nothing else in the app.
"""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, QVariantAnimation
from PySide6.QtGui import QFontMetrics, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QLabel, QSizePolicy, QWidget

from turnout.ui import theme
from turnout.ui.theme import Theme
from turnout.ui.widgets.base import bind_font, restyle


def block_size(t: Theme, scale: float = 1.0) -> QSize:
    """Size of one place block (``scale`` makes the big strips on the Start screen)."""
    return QSize(round(t.s(13) * scale), round(t.s(18) * scale))


def paint_block(
    painter: QPainter,
    rect: QRectF,
    t: Theme,
    *,
    filled: bool,
    progress: float = 1.0,
    on_dark: bool = False,
) -> None:
    """Draw one place. ``progress`` below 1 shows an open place being filled with ink."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    radius = t.s(3)
    outline = t.border
    solid = t.color("surface" if on_dark else "ink")  # filled places; edges of open ones
    edge = t.color("surface" if on_dark else "ink")
    if filled and progress >= 1:
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(solid)
        painter.drawRoundedRect(rect, radius, radius)
    else:
        half = outline / 2
        painter.setBrush(t.color("high_vis"))
        painter.setPen(QPen(edge, outline))
        painter.drawRoundedRect(rect.adjusted(half, half, -half, -half), radius, radius)
        if filled and progress > 0:  # the 200 ms fill: ink rises from the bottom
            clip = QPainterPath()
            clip.addRoundedRect(rect, radius, radius)
            painter.setClipPath(clip)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(solid)
            painter.drawRect(
                QRectF(
                    rect.x(),
                    rect.bottom() - rect.height() * progress,
                    rect.width(),
                    rect.height() * progress,
                )
            )
    painter.restore()


class PlaceStrip(QWidget):
    """One block per place on a shift role. Wraps onto more lines for very large crews.

    ``set_filled`` animates newly filled places with a 200 ms ink fill unless reduced
    motion is on. The accessible name reads, for example, "Driver, 1 of 2 places filled".
    """

    def __init__(
        self,
        role: str,
        filled: int,
        total: int,
        parent: QWidget | None = None,
        *,
        on_dark: bool = False,
        scale: float = 1.0,
    ) -> None:
        super().__init__(parent)
        self._on_dark = on_dark
        self._scale = scale
        self._role = role
        self._filled = filled
        self._total = total
        self._from = filled
        self._progress = 1.0
        self._anim = QVariantAnimation(self)
        self._anim.setStartValue(0.0)
        self._anim.setEndValue(1.0)
        self._anim.valueChanged.connect(self._on_progress)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        policy.setHeightForWidth(True)  # large crews wrap onto more lines
        self.setSizePolicy(policy)
        self._describe()

    def set_scale(self, scale: float) -> None:
        """Make the blocks bigger or smaller (the Start screen fits 12 on one row)."""
        if scale != self._scale:
            self._scale = scale
            self.updateGeometry()
            self.update()

    @property
    def filled(self) -> int:
        """Places filled right now."""
        return self._filled

    @property
    def total(self) -> int:
        """Places on the shift."""
        return self._total

    @property
    def animating(self) -> bool:
        """True while the ink fill is running."""
        return self._anim.state() == QVariantAnimation.State.Running

    def set_filled(self, filled: int, total: int | None = None) -> None:
        """Update the count; more filled places than before animate in."""
        filled = max(0, min(filled, total if total is not None else self._total))
        if total is not None:
            self._total = total
        t = theme.current()
        grew = filled > self._filled
        self._from = self._filled if grew else filled
        self._filled = filled
        self._describe()
        self.updateGeometry()
        self._anim.stop()
        duration = t.duration()
        if grew and duration:
            self._progress = 0.0
            self._anim.setDuration(duration)
            self._anim.start()
        else:
            self._progress = 1.0
        self.update()

    def _describe(self) -> None:
        self.setAccessibleName(f"{self._role}, {self._filled} of {self._total} places filled")

    def _on_progress(self, value: object) -> None:
        self._progress = float(value) if isinstance(value, int | float) else 1.0
        self.update()

    def _per_line(self, width: int) -> int:
        t = theme.current()
        step = block_size(t, self._scale).width() + t.space(1)
        return max(1, (width + t.space(1)) // step)

    def _lines(self, width: int) -> int:
        return -(-self._total // self._per_line(width)) if self._total else 1

    def sizeHint(self) -> QSize:
        """All blocks on one line."""
        t = theme.current()
        b = block_size(t, self._scale)
        return QSize(self._total * (b.width() + t.space(1)) - t.space(1), b.height())

    def hasHeightForWidth(self) -> bool:
        """Tall strips wrap, so height depends on width."""
        return True

    def heightForWidth(self, width: int) -> int:
        """Height needed to wrap all blocks into ``width`` pixels."""
        t = theme.current()
        lines = self._lines(width)
        return lines * block_size(t, self._scale).height() + (lines - 1) * t.space(1)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw every block."""
        t = theme.current()
        b = block_size(t, self._scale)
        gap = t.space(1)
        per_line = self._per_line(self.width())
        painter = QPainter(self)
        for i in range(self._total):
            row, col = divmod(i, per_line)
            rect = QRectF(
                QPointF(col * (b.width() + gap), row * (b.height() + gap)),
                QSize(b.width(), b.height()),
            )
            is_filled = i < self._filled
            fading = is_filled and i >= self._from and self._progress < 1
            paint_block(
                painter,
                rect,
                t,
                filled=is_filled,
                progress=self._progress if fading else 1.0,
                on_dark=self._on_dark,
            )
        painter.end()


class ScoreBars(QWidget):
    """Rows of "Skills ▬▬▬ 35/35" that show where a score's points came from.

    ``rows`` are ``(label, points, maximum)``. The same numbers are in the accessible
    description, so nothing depends on seeing the bars.
    """

    def __init__(
        self, rows: Sequence[tuple[str, float, float]], parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        self._rows = list(rows)
        self.setAccessibleName("Score breakdown")
        self.setAccessibleDescription(
            ", ".join(f"{n} {_num(p)} of {_num(m)}" for n, p, m in self._rows)
        )
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

    def _row_h(self) -> int:
        return theme.current().s(23)

    def sizeHint(self) -> QSize:
        """Wide enough for labels and numbers, one row per factor."""
        return QSize(theme.current().s(240), self._row_h() * len(self._rows))

    def minimumSizeHint(self) -> QSize:
        """Minimum height so no row is cut."""
        return QSize(theme.current().s(200), self._row_h() * len(self._rows))

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw label, bar and value for each row."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        font = t.font("caption")
        p.setFont(font)
        metrics = QFontMetrics(font)
        label_w = max(
            [t.s(72)] + [metrics.horizontalAdvance(n) + t.space(2) for n, _, _ in self._rows]
        )
        value_w = max(
            [t.s(44)]
            + [metrics.horizontalAdvance(f"{_num(m)}/{_num(m)}") for _, _, m in self._rows]
        )
        gap = t.space(2)
        bar_h = t.s(8)
        bar_x = label_w + gap
        bar_w = max(1, self.width() - bar_x - gap - value_w)
        for i, (name, points, maximum) in enumerate(self._rows):
            top = i * self._row_h()
            row = QRectF(0, top, self.width(), self._row_h())
            p.setPen(t.color("ink"))
            p.drawText(
                QRectF(0, top, label_w, row.height()), int(Qt.AlignmentFlag.AlignVCenter), name
            )
            track = QRectF(bar_x, top + (row.height() - bar_h) / 2, bar_w, bar_h)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(t.color("track"))
            p.drawRoundedRect(track, 2, 2)
            share = 0.0 if maximum <= 0 else max(0.0, min(1.0, points / maximum))
            p.setBrush(t.color("blue"))
            p.drawRoundedRect(QRectF(track.x(), track.y(), track.width() * share, bar_h), 2, 2)
            p.setPen(t.color("ink"))
            value_rect = QRectF(self.width() - value_w, top, value_w, row.height())
            p.drawText(
                value_rect,
                int(Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight),
                f"{_num(points)}/{_num(maximum)}",
            )
        p.end()


def _num(value: float) -> str:
    return str(int(value)) if float(value).is_integer() else f"{value:.1f}"


class StatusTag(QLabel):
    """A short status in words: "2 open" on high-vis, "Covered" in green, and so on.

    Use the constructors ``open``, ``covered``, ``done`` and ``muted``. The words carry the
    meaning; color only supports them.
    """

    def __init__(self, text: str, kind: str, parent: QWidget | None = None) -> None:
        super().__init__(text, parent)
        self.setProperty("tag", kind)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setSizePolicy(QSizePolicy.Policy.Maximum, QSizePolicy.Policy.Fixed)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        bind_font(self, "small_strong")

    @classmethod
    def open(cls, count: int, parent: QWidget | None = None) -> StatusTag:
        """Return "N open" on high-vis, the one tag that may use that color."""
        return cls(f"{count} open", "open", parent)

    @classmethod
    def covered(cls, parent: QWidget | None = None) -> StatusTag:
        """Return "Covered" in green."""
        return cls("Covered", "covered", parent)

    @classmethod
    def done(cls, text: str, parent: QWidget | None = None) -> StatusTag:
        """A green confirmation such as "Checked in"."""
        return cls(text, "covered", parent)

    @classmethod
    def muted(cls, text: str, parent: QWidget | None = None) -> StatusTag:
        """A quiet status such as "Archived"."""
        return cls(text, "muted", parent)

    def set_kind(self, kind: str) -> None:
        """Change the look, for example from open to covered after a booking."""
        self.setProperty("tag", kind)
        restyle(self)

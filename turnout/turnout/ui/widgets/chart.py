"""Bar charts painted with QPainter, on screen and in the PDF export.

``paint_bar_chart`` takes any QPainter, so the report PDF draws exactly what the screen
shows. Values are always printed next to the bars, and the report screen puts the same
numbers in a table below, so the chart never carries meaning by color alone.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QFont, QFontMetricsF, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from turnout.ui import theme
from turnout.ui.theme import Theme


def _whole(value: float) -> str:
    return f"{value:,.0f}"


@dataclass(frozen=True)
class ChartSeries:
    """One set of values, one per category. The second series is the comparison."""

    name: str
    values: Sequence[float]


@dataclass(frozen=True)
class ChartSpec:
    """What to draw: category names, one or two series and the orientation."""

    categories: Sequence[str]
    series: Sequence[ChartSeries]
    orientation: str = "horizontal"  # or "vertical"
    value_format: Callable[[float], str] = field(default=_whole)
    title: str = "Chart"

    def describe(self) -> str:
        """Plain-text version of the numbers, for screen readers."""
        parts = []
        for i, name in enumerate(self.categories):
            values = ", ".join(f"{s.name} {self.value_format(s.values[i])}" for s in self.series)
            parts.append(f"{name}: {values}")
        return "; ".join(parts)


@dataclass(frozen=True)
class ChartStyle:
    """Theme plus sizes, so the same painter code works on screen and on paper."""

    theme: Theme
    bar: float = 24.0
    gap: float = 9.0
    plot_height: float = 220.0  # vertical charts only
    paper: bool = False  # True when drawing into a PDF: whole pixel font sizes

    def font(self, role: str) -> QFont:
        """Font for a type role, in the right size units for screen or paper."""
        return self.theme.font(role, whole_pixels=self.paper)

    @classmethod
    def for_screen(cls) -> ChartStyle:
        """Style that follows the live theme and text size."""
        t = theme.current()
        return cls(t, t.s(24), 9.0, t.s(220))


def _bar_path(rect: QRectF, radius: float, horizontal: bool) -> QPainterPath:
    """A bar with only its far end rounded (right for horizontal, top for vertical)."""
    path = QPainterPath()
    r = min(radius, rect.width() / 2, rect.height() / 2)
    if horizontal:
        path.moveTo(rect.left(), rect.top())
        path.lineTo(rect.right() - r, rect.top())
        path.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + r)
        path.lineTo(rect.right(), rect.bottom() - r)
        path.quadTo(rect.right(), rect.bottom(), rect.right() - r, rect.bottom())
        path.lineTo(rect.left(), rect.bottom())
    else:
        path.moveTo(rect.left(), rect.bottom())
        path.lineTo(rect.left(), rect.top() + r)
        path.quadTo(rect.left(), rect.top(), rect.left() + r, rect.top())
        path.lineTo(rect.right() - r, rect.top())
        path.quadTo(rect.right(), rect.top(), rect.right(), rect.top() + r)
        path.lineTo(rect.right(), rect.bottom())
    path.closeSubpath()
    return path


def _fill(painter: QPainter, t: Theme, comparison: bool) -> None:
    """Set the brush: solid blue, or grey-blue for the comparison series (see ``_hatch``)."""
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(t.color("compare" if comparison else "blue"))


def _hatch(painter: QPainter, path: QPainterPath, t: Theme) -> None:
    """Draw white diagonal stripes over a comparison bar, so it differs by pattern too."""
    bounds = path.boundingRect()
    painter.save()
    painter.setClipPath(path)
    painter.setPen(QPen(t.color("surface"), 2))
    step = 7.0
    x = bounds.left() - bounds.height()
    while x < bounds.right():
        painter.drawLine(QPointF(x, bounds.bottom()), QPointF(x + bounds.height(), bounds.top()))
        x += step
    painter.restore()


def _legend_height(spec: ChartSpec, style: ChartStyle) -> float:
    if len(spec.series) < 2:
        return 0.0
    return QFontMetricsF(style.font("small")).height() + style.gap * 2


def chart_height(spec: ChartSpec, style: ChartStyle) -> float:
    """Height the chart needs; horizontal charts grow with the number of categories."""
    legend = _legend_height(spec, style)
    if spec.orientation == "vertical":
        label_h = QFontMetricsF(style.font("small")).height()
        return legend + style.plot_height + label_h + style.gap * 2
    row = style.bar * len(spec.series) + style.gap
    return legend + row * len(spec.categories)


def _paint_legend(painter: QPainter, rect: QRectF, spec: ChartSpec, style: ChartStyle) -> None:
    t = style.theme
    font = style.font("small")
    painter.setFont(font)
    metrics = QFontMetricsF(font)
    x = rect.left()
    swatch = metrics.height() * 0.8
    for i, series in enumerate(spec.series):
        box = QRectF(x, rect.top() + (metrics.height() - swatch) / 2, swatch, swatch)
        painter.save()
        _fill(painter, t, comparison=i > 0)
        painter.drawRect(box)
        if i > 0:
            swatch_path = QPainterPath()
            swatch_path.addRect(box)
            _hatch(painter, swatch_path, t)
        painter.restore()
        painter.setPen(t.color("ink"))
        painter.drawText(QRectF(box.right() + 6, rect.top(), 400, metrics.height()), series.name)
        x = box.right() + 6 + metrics.horizontalAdvance(series.name) + style.gap * 3


def paint_bar_chart(painter: QPainter, rect: QRectF, spec: ChartSpec, style: ChartStyle) -> None:
    """Draw ``spec`` inside ``rect`` using any painter (screen widget or PDF page)."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    legend = _legend_height(spec, style)
    if legend:
        _paint_legend(painter, rect, spec, style)
    body = rect.adjusted(0, legend, 0, 0)
    if spec.orientation == "vertical":
        _paint_vertical(painter, body, spec, style)
    else:
        _paint_horizontal(painter, body, spec, style)
    painter.restore()


def _peak(spec: ChartSpec) -> float:
    return max((v for s in spec.series for v in s.values), default=0.0) or 1.0


def _paint_horizontal(painter: QPainter, rect: QRectF, spec: ChartSpec, style: ChartStyle) -> None:
    t = style.theme
    label_font, value_font = style.font("body"), style.font("body_strong")
    label_m, value_m = QFontMetricsF(label_font), QFontMetricsF(value_font)
    label_w = max(
        [104.0 * t.text_scale] + [label_m.horizontalAdvance(c) + 12 for c in spec.categories]
    )
    value_w = (
        max(
            (
                value_m.horizontalAdvance(spec.value_format(v))
                for s in spec.series
                for v in s.values
            ),
            default=0.0,
        )
        + 10
    )
    max_len = max(1.0, rect.width() - label_w - value_w)
    peak = _peak(spec)
    row_h = style.bar * len(spec.series) + style.gap
    for i, name in enumerate(spec.categories):
        top = rect.top() + i * row_h
        painter.setFont(label_font)
        painter.setPen(t.color("ink"))
        painter.drawText(
            QRectF(rect.left(), top, label_w, style.bar * len(spec.series)),
            int(Qt.AlignmentFlag.AlignVCenter),
            name,
        )
        for j, series in enumerate(spec.series):
            value = series.values[i]
            y = top + j * style.bar
            bar = QRectF(
                rect.left() + label_w, y + 1, max(1.0, max_len * value / peak), style.bar - 2
            )
            painter.save()
            _fill(painter, t, comparison=j > 0)
            shape = _bar_path(bar, 3, horizontal=True)
            painter.drawPath(shape)
            if j > 0:
                _hatch(painter, shape, t)
            painter.restore()
            painter.setFont(value_font)
            painter.setPen(t.color("ink"))
            painter.drawText(
                QRectF(bar.right() + 8, y, value_w, style.bar),
                int(Qt.AlignmentFlag.AlignVCenter),
                spec.value_format(value),
            )


def _paint_vertical(painter: QPainter, rect: QRectF, spec: ChartSpec, style: ChartStyle) -> None:
    t = style.theme
    value_font, label_font = style.font("small_strong"), style.font("small")
    label_m, value_m = QFontMetricsF(label_font), QFontMetricsF(value_font)
    top_room = value_m.height() + 4
    base_y = rect.top() + style.plot_height
    peak = _peak(spec)
    slot = rect.width() / max(1, len(spec.categories))
    group_w = slot * 0.8
    bar_w = group_w / len(spec.series)
    painter.setPen(t.color("quiet"))
    painter.drawLine(QPointF(rect.left(), base_y), QPointF(rect.right(), base_y))
    for i, name in enumerate(spec.categories):
        left = rect.left() + i * slot + (slot - group_w) / 2
        for j, series in enumerate(spec.series):
            value = series.values[i]
            h = (style.plot_height - top_room) * value / peak
            bar = QRectF(left + j * bar_w + 2, base_y - h, bar_w - 4, h)
            painter.save()
            _fill(painter, t, comparison=j > 0)
            shape = _bar_path(bar, 3, horizontal=False)
            painter.drawPath(shape)
            if j > 0:
                _hatch(painter, shape, t)
            painter.restore()
            painter.setFont(value_font)
            painter.setPen(t.color("ink"))
            painter.drawText(
                QRectF(bar.left() - 10, bar.top() - top_room, bar.width() + 20, top_room),
                int(Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom),
                spec.value_format(value),
            )
        painter.setFont(label_font)
        painter.setPen(t.color("ink"))
        elided = label_m.elidedText(name, Qt.TextElideMode.ElideRight, slot - 4)
        painter.drawText(
            QRectF(rect.left() + i * slot, base_y + 6, slot, label_m.height()),
            int(Qt.AlignmentFlag.AlignHCenter),
            elided,
        )


class BarChart(QWidget):
    """Screen widget around ``paint_bar_chart``. Call ``set_spec`` with new data."""

    def __init__(self, spec: ChartSpec, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._spec = spec
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self._describe()

    @property
    def spec(self) -> ChartSpec:
        """The data being shown."""
        return self._spec

    def set_spec(self, spec: ChartSpec) -> None:
        """Show new data."""
        self._spec = spec
        self._describe()
        self.updateGeometry()
        self.update()

    def _describe(self) -> None:
        self.setAccessibleName(self._spec.title)
        self.setAccessibleDescription(self._spec.describe())

    def sizeHint(self) -> QSize:
        """Natural size at the current text size."""
        return QSize(
            theme.current().s(480), round(chart_height(self._spec, ChartStyle.for_screen()))
        )

    def minimumSizeHint(self) -> QSize:
        """Height is fixed by the data; width can shrink."""
        return QSize(theme.current().s(240), self.sizeHint().height())

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the chart."""
        painter = QPainter(self)
        paint_bar_chart(painter, QRectF(self.rect()), self._spec, ChartStyle.for_screen())
        painter.end()

"""Small vector glyphs (chevron, check, close, search, sort arrow) drawn with QPainter.

Drawing them ourselves means they take the theme's colors, stay sharp at any text size
and need no image files.
"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen


def _stroke(painter: QPainter, color: QColor, width: float) -> None:
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    painter.setPen(pen)
    painter.setBrush(Qt.BrushStyle.NoBrush)


def draw_chevron(painter: QPainter, box: QRectF, color: QColor, width: float = 2.5) -> None:
    """Draw a down-pointing chevron that fills about half of ``box``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _stroke(painter, color, width)
    c = box.center()
    half = box.width() * 0.19
    painter.drawPolyline(
        [
            QPointF(c.x() - half, c.y() - half / 2),
            QPointF(c.x(), c.y() + half / 2),
            QPointF(c.x() + half, c.y() - half / 2),
        ]
    )
    painter.restore()


def draw_check(painter: QPainter, box: QRectF, color: QColor, width: float = 2.5) -> None:
    """Draw a check mark inside ``box``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _stroke(painter, color, width)
    x, y, w, h = box.x(), box.y(), box.width(), box.height()
    painter.drawPolyline(
        [
            QPointF(x + w * 0.2, y + h * 0.54),
            QPointF(x + w * 0.42, y + h * 0.76),
            QPointF(x + w * 0.8, y + h * 0.28),
        ]
    )
    painter.restore()


def draw_close(painter: QPainter, box: QRectF, color: QColor, width: float = 2.0) -> None:
    """Draw a multiplication-sign cross inside ``box``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _stroke(painter, color, width)
    inset = box.width() * 0.28
    r = box.adjusted(inset, inset, -inset, -inset)
    painter.drawLine(r.topLeft(), r.bottomRight())
    painter.drawLine(r.topRight(), r.bottomLeft())
    painter.restore()


def draw_search(painter: QPainter, box: QRectF, color: QColor, width: float = 2.0) -> None:
    """Draw a magnifying glass inside ``box``."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _stroke(painter, color, width)
    size = box.width() * 0.6
    lens = QRectF(box.x() + box.width() * 0.12, box.y() + box.height() * 0.12, size, size)
    painter.drawEllipse(lens)
    painter.drawLine(
        QPointF(lens.right() - size * 0.12, lens.bottom() - size * 0.12),
        QPointF(box.right() - box.width() * 0.12, box.bottom() - box.height() * 0.12),
    )
    painter.restore()


def draw_sort_arrow(painter: QPainter, box: QRectF, color: QColor, ascending: bool) -> None:
    """Draw a small filled triangle; points up for ascending order."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    path = QPainterPath()
    c = box.center()
    half = box.width() / 2
    if ascending:
        path.addPolygon(
            [
                QPointF(c.x(), c.y() - half * 0.7),
                QPointF(c.x() - half, c.y() + half * 0.7),
                QPointF(c.x() + half, c.y() + half * 0.7),
            ]
        )
    else:
        path.addPolygon(
            [
                QPointF(c.x(), c.y() + half * 0.7),
                QPointF(c.x() - half, c.y() - half * 0.7),
                QPointF(c.x() + half, c.y() - half * 0.7),
            ]
        )
    painter.drawPath(path)
    painter.restore()


def _arrow(painter: QPainter, box: QRectF, color: QColor, direction: int) -> None:
    """Draw a left (-1) or right (+1) pointing chevron."""
    painter.save()
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    _stroke(painter, color, 2.5)
    c = box.center()
    half = box.width() * 0.19
    painter.drawPolyline(
        [
            QPointF(c.x() - direction * half / 2, c.y() - half),
            QPointF(c.x() + direction * half / 2, c.y()),
            QPointF(c.x() - direction * half / 2, c.y() + half),
        ]
    )
    painter.restore()


def draw_prev(painter: QPainter, box: QRectF, color: QColor, width: float = 2.5) -> None:
    """Draw a left-pointing chevron (previous)."""
    _arrow(painter, box, color, -1)


def draw_next(painter: QPainter, box: QRectF, color: QColor, width: float = 2.5) -> None:
    """Draw a right-pointing chevron (next)."""
    _arrow(painter, box, color, 1)

"""Layout building blocks: progress, person rows, cards, notices, panels and scroll pages."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QKeyEvent, QPainter, QPaintEvent, QPen, QResizeEvent, QShowEvent
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QProgressBar,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from turnout.ui import theme
from turnout.ui.widgets.base import announce, restyle
from turnout.ui.widgets.buttons import Button, IconButton
from turnout.ui.widgets.text import Label, rich_text

_RESOLUTION = 1000  # QProgressBar only takes whole numbers; this keeps decimals like 26.5


class ProgressBar(QProgressBar):
    """A thin blue bar. ``set_progress(26.5, 40, "26.5 of 40 hours")`` also sets the spoken text."""

    def __init__(self, name: str = "Progress", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setRange(0, _RESOLUTION)
        self.setTextVisible(False)
        self.setAccessibleName(name)

    def set_progress(self, value: float, goal: float, spoken: str) -> None:
        """Show ``value`` out of ``goal``; ``spoken`` is the sentence a screen reader says."""
        share = 0.0 if goal <= 0 else max(0.0, min(1.0, value / goal))
        self.setValue(round(share * _RESOLUTION))
        self.setAccessibleDescription(spoken)
        self.setToolTip(spoken)


class PersonRow(QWidget):
    """A person in a list: name on the left, score or detail on the right, rule above.

    ``compact=True`` is the one-line form used in Ask answers. Otherwise the detail sits
    under the name and ``add_widget`` appends more content (score bars, a Book button).
    """

    def __init__(
        self,
        name: str,
        detail: str = "",
        *,
        score: int | None = None,
        compact: bool = False,
        rule: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._rule = rule
        t = theme.current()
        outer = QVBoxLayout(self)
        pad = t.space(2.25) if compact else t.space(3)
        outer.setContentsMargins(0, pad, 0, pad)
        outer.setSpacing(1)
        head = QHBoxLayout()
        head.setSpacing(t.space(3))
        self.name_label = Label(name, "body_strong" if compact else "h2", elide=True)
        head.addWidget(self.name_label, 1)
        if score is not None:
            head.addWidget(Label(str(score), "score"), 0, Qt.AlignmentFlag.AlignRight)
        elif compact and detail:
            head.addWidget(Label(detail, "body", "quiet"), 0, Qt.AlignmentFlag.AlignRight)
        outer.addLayout(head)
        if detail and not compact:
            outer.addWidget(Label(detail, "small", wrap=True))
        spoken = f"{name}, score {score}" if score is not None else name
        self.setAccessibleName(spoken)
        self.setAccessibleDescription(detail)

    def add_widget(self, widget: QWidget, before: int = 0) -> None:
        """Append content under the header; ``before`` adds that many pixels of space first.

        Buttons keep their natural width and sit on the left.
        """
        layout = self.layout()
        if isinstance(layout, QVBoxLayout):
            if before:
                layout.addSpacing(before)
            align = (
                Qt.AlignmentFlag.AlignLeft if isinstance(widget, Button) else Qt.AlignmentFlag(0)
            )
            layout.addWidget(widget, 0, align)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the thin rule above the row."""
        if self._rule:
            painter = QPainter(self)
            painter.fillRect(0, 0, self.width(), 1, theme.current().color("line"))
            painter.end()


class SectionCard(QFrame):
    """A ground-colored card with an optional heading, such as "Before you create it"."""

    def __init__(self, title: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = theme.current()
        self.body = QVBoxLayout(self)
        pad = t.space(4.5)
        self.body.setContentsMargins(pad, pad, pad, pad)
        self.body.setSpacing(t.space(3))
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Maximum)
        if title:
            self.title_label = Label(title, "h2", wrap=True)
            self.body.addWidget(self.title_label)
            self.setAccessibleName(title)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the rounded ground background (and an ink outline in high contrast)."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(t.color("ground"))
        if t.high_contrast:
            p.setPen(QPen(t.color("ink"), t.border))
        else:
            p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), t.radius_card, t.radius_card)
        p.end()


class EmptyState(QWidget):
    """What to show instead of an empty list: a plain sentence and the next step.

    ``action_clicked`` fires when the optional button is pressed.
    """

    action_clicked = Signal()

    def __init__(
        self, title: str, message: str, action_text: str = "", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        t = theme.current()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, t.space(6), 0, t.space(6))
        layout.setSpacing(t.space(2))
        self.title_label = Label(title, "h2", wrap=True)
        self.message_label = Label(message, "body", "quiet", wrap=True)
        layout.addWidget(self.title_label)
        layout.addWidget(self.message_label)
        self.button: Button | None = None
        if action_text:
            self.button = Button(action_text, "outline")
            self.button.clicked.connect(self.action_clicked)
            layout.addSpacing(t.space(2))
            layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignLeft)
        layout.addStretch(1)
        self.setAccessibleName(title)
        self.setAccessibleDescription(message)

    def set_text(self, title: str, message: str) -> None:
        """Change the words (the screen reuses one empty state for different reasons)."""
        self.title_label.setText(title)
        self.message_label.setText(message)
        self.setAccessibleName(title)
        self.setAccessibleDescription(message)


_NOTICE = {  # kind: (lead word, tint, bar color)
    "info": ("Note", "ground", "quiet"),
    "warning": ("Check this", "warning_bg", "ink"),
    "error": ("Problem", "red_bg", "red"),
    "success": ("Done", "green_bg", "green"),
}


class Notice(QFrame):
    """An inline message with a bold lead word (so color is never the only signal).

    Kinds: info, warning, error, success. An optional button (``action_text``) fires
    ``action_clicked``; warnings use it for "Create anyway" so the form asks only once.
    """

    action_clicked = Signal()

    def __init__(
        self, kind: str, text: str, action_text: str = "", parent: QWidget | None = None
    ) -> None:
        super().__init__(parent)
        if kind not in _NOTICE:
            raise ValueError(f"Unknown notice kind {kind!r}")
        self._kind = kind
        t = theme.current()
        lead = _NOTICE[kind][0]
        layout = QHBoxLayout(self)
        layout.setContentsMargins(t.space(5), t.space(3), t.space(4), t.space(3))
        layout.setSpacing(t.space(3))
        self.text_label = Label(
            rich_text((f"{lead}: ", True), (text, False)), "body", wrap=True, rich=True
        )
        layout.addWidget(self.text_label, 1)
        self.button: Button | None = None
        if action_text:
            self.button = Button(action_text, "outline")
            self.button.clicked.connect(self.action_clicked)
            layout.addWidget(self.button, 0, Qt.AlignmentFlag.AlignVCenter)
        self.setAccessibleName(f"{lead}: {text}")

    @property
    def kind(self) -> str:
        """info, warning, error or success."""
        return self._kind

    def showEvent(self, event: QShowEvent) -> None:
        """Announce errors and warnings to screen readers as they appear."""
        super().showEvent(event)
        if self._kind in ("warning", "error"):
            announce(self, self.accessibleName())

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the tinted background and the bar on the left."""
        t = theme.current()
        _, tint, bar = _NOTICE[self._kind]
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect())
        p.setBrush(t.color(tint))
        p.setPen(QPen(t.color("ink"), t.border) if t.high_contrast else Qt.PenStyle.NoPen)
        p.drawRoundedRect(rect.adjusted(1, 1, -1, -1), t.radius, t.radius)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(t.color(bar))
        p.drawRoundedRect(QRectF(rect.x() + 1, rect.y() + 1, t.space(1.5), rect.height() - 2), 2, 2)
        p.end()


class RemovableTag(QFrame):
    """A small outlined tag with a remove button, used under "I read this as".

    ``removed`` fires when the button is pressed. The button's accessible name is
    "Remove <text>".
    """

    removed = Signal()

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = theme.current()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(t.space(2.5), t.space(0.5), t.space(1), t.space(0.5))
        layout.setSpacing(t.space(1))
        self.text = text
        layout.addWidget(Label(text, "small"))
        self.remove_button = IconButton("close", f"Remove {text}")
        keep = self.remove_button.sizePolicy()
        keep.setRetainSizeWhenHidden(True)  # a tag without a button is as tall as the others
        self.remove_button.setSizePolicy(keep)
        self.remove_button.clicked.connect(self.removed)
        layout.addWidget(self.remove_button)
        self.setAccessibleName(text)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the outline."""
        t = theme.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setBrush(t.color("surface"))
        p.setPen(QPen(t.color("quiet"), t.frame))
        half = t.frame / 2
        p.drawRoundedRect(QRectF(self.rect()).adjusted(half, half, -half, -half), 5, 5)
        p.end()


class SidePanel(QFrame):
    """A right-hand panel (338 px wide) with a title, close button and scrolling body.

    Escape closes it and ``closed`` fires. Put content in ``body``.
    """

    closed = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        t = theme.current()
        self.setObjectName("sidepanel")
        self.floating = False  # True when the panel sits over the page instead of beside it
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Expanding)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(t.space(4.5), t.space(3.5), t.space(4.5), 0)
        outer.setSpacing(1)
        head = QHBoxLayout()
        self.title_label = Label(title, "h2", wrap=True)
        head.addWidget(self.title_label, 1)
        self.close_button = IconButton("close", "Close panel")
        self.close_button.clicked.connect(self.close_panel)
        head.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        outer.addLayout(head)
        self.subtitle_label = Label("", "small", "quiet", wrap=True)
        self.subtitle_label.hide()
        outer.addWidget(self.subtitle_label)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        holder = QWidget()
        self.body = QVBoxLayout(holder)
        self.body.setContentsMargins(0, t.space(2), t.space(2.5), t.space(3))
        self.body.setSpacing(0)
        self._scroll.setWidget(holder)
        outer.addWidget(self._scroll, 1)
        self.setAccessibleName(title)

    def set_title(self, title: str, subtitle: str = "") -> None:
        """Change the heading and the quiet line under it."""
        self.title_label.setText(title)
        self.subtitle_label.setText(subtitle)
        self.subtitle_label.setVisible(bool(subtitle))
        self.setAccessibleName(title)

    def sizeHint(self) -> QSize:
        """The standard panel width."""
        return QSize(theme.current().panel_w, 400)

    def minimumSizeHint(self) -> QSize:
        """Fixed width, small height."""
        return QSize(theme.current().panel_w, 100)

    def close_panel(self) -> None:
        """Hide the panel and tell the page."""
        self.hide()
        self.closed.emit()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Escape closes the panel."""
        if event.key() == Qt.Key.Key_Escape:
            self.close_panel()
            return
        super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        """Draw the white background and the rule on the left."""
        t = theme.current()
        p = QPainter(self)
        p.fillRect(self.rect(), t.color("surface"))
        thick = 2 if t.high_contrast or self.floating else 1
        p.fillRect(0, 0, thick, self.height(), t.color("ink" if thick == 2 else "line"))
        p.end()


class ScrollPage(QScrollArea):
    """A vertically scrolling page body with the standard 24 / 20 px padding.

    Add content to ``content`` (a QVBoxLayout). Wide content wraps; nothing scrolls
    sideways, so large text sizes simply make the page longer.
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWidgetResizable(True)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        holder = QWidget()
        holder.setObjectName("scrollholder")
        t = theme.current()
        self.content = QVBoxLayout(holder)
        self.content.setContentsMargins(t.space(6), t.space(5), t.space(6), t.space(5))
        self.content.setSpacing(t.space(3))
        self.setWidget(holder)
        restyle(self)


class PanelHost(QWidget):
    """Puts a SidePanel beside the main content, or over it when the window is too narrow.

    At 100% text on a 1024 px window the panel sits beside the list. When larger text
    would squeeze the list below ``MIN_CONTENT`` pixels, the panel floats over the right
    side instead, so nothing is cut off. ``open_panel`` and ``close_panel`` show and hide
    it; Escape (handled by the panel) closes it and focus returns to where it came from.
    """

    MIN_CONTENT = 500

    def __init__(self, content: QWidget, panel: SidePanel, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.content = content
        self.panel = panel
        content.setParent(self)
        panel.setParent(self)
        self._return_focus: QWidget | None = None
        panel.closed.connect(self._on_closed)
        panel.hide()

    @property
    def docked(self) -> bool:
        """True when the panel has its own column; False when it floats over the content."""
        return self.width() - self.panel.sizeHint().width() >= self.MIN_CONTENT

    def open_panel(self, focus_panel: bool = False) -> None:
        """Show the panel. ``focus_panel=True`` moves the keyboard into it."""
        from PySide6.QtWidgets import QApplication

        if self.panel.isHidden():
            self._return_focus = QApplication.focusWidget()
        self.panel.show()
        self.panel.raise_()
        self._arrange()
        if focus_panel:
            self.panel.close_button.setFocus(Qt.FocusReason.TabFocusReason)

    def close_panel(self) -> None:
        """Hide the panel."""
        self.panel.close_panel()

    def _on_closed(self) -> None:
        self._arrange()
        if self._return_focus is not None:
            self._return_focus.setFocus(Qt.FocusReason.OtherFocusReason)

    def _arrange(self) -> None:
        width = self.panel.sizeHint().width()
        if not self.panel.isHidden() and self.docked:
            self.content.setGeometry(0, 0, self.width() - width, self.height())
        else:
            self.content.setGeometry(0, 0, self.width(), self.height())
        self.panel.floating = not self.docked
        self.panel.update()
        self.panel.setGeometry(self.width() - width, 0, width, self.height())

    def resizeEvent(self, event: QResizeEvent) -> None:
        """Re-place content and panel."""
        super().resizeEvent(event)
        self._arrange()

    def sizeHint(self) -> QSize:
        """The content's size hint."""
        return self.content.sizeHint()

    def minimumSizeHint(self) -> QSize:
        """The content's minimum size (the panel never adds to it)."""
        return self.content.minimumSizeHint()

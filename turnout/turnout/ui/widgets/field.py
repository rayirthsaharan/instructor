"""Field: a label, an input and the messages under it, linked for screen readers.

Every form uses this wrapper so errors always sit under the field, in the same words
and color, and are announced when they appear.
"""

from __future__ import annotations

from collections.abc import Iterable

from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets.base import announce
from turnout.ui.widgets.text import Label


class SharedMessage(Label):
    """One message line under a row of fields (date, start and end share one)."""

    def __init__(self, fields: Iterable[Field]) -> None:
        super().__init__("", "small_strong", wrap=True)
        self._fields = list(fields)
        self.hide()
        for field in self._fields:
            field.share_message(self)

    def refresh(self) -> None:
        """Show the first error, else the first warning, of the fields in the row."""
        error = next((f.error() for f in self._fields if f.error()), "")
        warning = next((f.warning() for f in self._fields if f.warning()), "")
        self.setText(error or (f"Check this: {warning}" if warning else ""))
        self.setProperty("tone", "red" if error else None)
        self.setVisible(bool(error or warning))
        self.style().unpolish(self)
        self.style().polish(self)


class Field(QWidget):
    """Label above, input in the middle, hint / warning / error below.

    The label is the input's accessible name. The visible message under the input is its
    accessible description, so a screen reader reads both.
    """

    def __init__(
        self,
        label: str,
        widget: QWidget,
        *,
        optional: bool = False,
        hint: str = "",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.input = widget
        self._hint = hint
        self._error = ""
        self._warning = ""
        self._shared: SharedMessage | None = None
        text = f"{label} (optional)" if optional else label
        self._label = Label(text, "label")
        self._label.setBuddy(widget)
        self._message = Label("", "small_strong", wrap=True)
        self._message.hide()
        self._hint_label = Label(hint, "small", "quiet", wrap=True)
        self._hint_label.setVisible(bool(hint))
        widget.setAccessibleName(text)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(theme.current().space(1))
        for part in (self._label, widget, self._message, self._hint_label):
            layout.addWidget(part)
        self._refresh()

    def text(self) -> str:
        """The typed text, when the input is a single-line text field."""
        widget = self.input
        return widget.text() if isinstance(widget, QLineEdit) else ""

    def clear_text(self) -> None:
        """Empty a text input."""
        if isinstance(self.input, QLineEdit):
            self.input.clear()

    @property
    def label_text(self) -> str:
        """The visible label, including "(optional)"."""
        return self._label.text()

    def error(self) -> str:
        """The current error message, or an empty string."""
        return self._error

    def warning(self) -> str:
        """The current warning message, or an empty string."""
        return self._warning

    def set_error(self, message: str) -> None:
        """Show an error in red under the input. An empty string clears it."""
        self._error = message
        self._refresh()
        if message:
            announce(self.input, f"Error: {message}")

    def set_warning(self, message: str) -> None:
        """Show a warning under the input. Warnings never block; the form asks once."""
        self._warning = message
        self._refresh()
        if message and not self._error:
            announce(self.input, f"Warning: {message}")

    def clear_messages(self) -> None:
        """Remove both error and warning."""
        self._error = self._warning = ""
        self._refresh()

    def share_message(self, shared: SharedMessage) -> None:
        """Show this field's messages in a line shared with its neighbors instead of under it."""
        self._shared = shared
        self._refresh()

    def _refresh(self) -> None:
        state = "error" if self._error else "warning" if self._warning else "normal"
        setter = getattr(self.input, "set_state", None)
        if callable(setter):
            setter(state)
        if self._error:
            self._message.setText(self._error)
            self._message.setProperty("tone", "red")
            self.input.setAccessibleDescription(f"Error: {self._error}")
        elif self._warning:
            self._message.setText(f"Check this: {self._warning}")
            self._message.setProperty("tone", None)
            self.input.setAccessibleDescription(f"Warning: {self._warning}")
        else:
            self._message.setText("")
            self.input.setAccessibleDescription(self._hint)
        self._message.setVisible(bool(self._error or self._warning) and self._shared is None)
        if self._shared is not None:
            self._shared.refresh()
        self._message.style().unpolish(self._message)
        self._message.style().polish(self._message)


def focus_first_error(fields: Iterable[Field]) -> bool:
    """Move keyboard focus to the first field that has an error; return True if one did."""
    for field in fields:
        if field.error():
            field.input.setFocus()
            return True
    return False

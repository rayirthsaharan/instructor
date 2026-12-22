"""Row editors for the person form: certificates and weekly free times, add and remove rows."""

from __future__ import annotations

from collections.abc import Callable, Sequence

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QHBoxLayout, QVBoxLayout, QWidget

from turnout.domain.validation import AvailabilityDraft, CertificateDraft
from turnout.ui import theme
from turnout.ui.widgets import Button, ComboBox, Label, TextInput

WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
NO_TYPE = "Choose a type"


class RowsEditor(QWidget):
    """A list of identical rows with column headings, an Add button and a Remove per row.

    Subclasses say what a row holds (``_make_row``). The editor's focus goes to the Add
    button, so a form can send the keyboard here when the section has an error.
    """

    def __init__(
        self,
        noun: str,
        headings: Sequence[tuple[str, int]],
        make_row: Callable[[], list[QWidget]],
        add_text: str,
    ) -> None:
        super().__init__()
        self.noun = noun
        self._make_row = make_row
        t = theme.current()
        self._rows: list[tuple[QWidget, list[QWidget], Button]] = []
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(t.space(2))
        self._heads = QWidget()
        head = QHBoxLayout(self._heads)
        head.setContentsMargins(0, 0, 0, 0)
        head.setSpacing(t.space(2))
        for text, stretch in headings:
            head.addWidget(Label(text, "small_strong"), stretch)
        head.addSpacing(t.s(96))  # the width of the Remove button
        column.addWidget(self._heads)
        self._list = QVBoxLayout()
        self._list.setSpacing(t.space(2))
        column.addLayout(self._list)
        self._empty = Label(f"No {noun}s added.", "body", "quiet")
        column.addWidget(self._empty)
        self.add_button = Button(add_text, "outline", on_click=self._add_clicked)
        column.addWidget(self.add_button, 0, Qt.AlignmentFlag.AlignLeft)
        self.setFocusProxy(self.add_button)
        self._stretches = [s for _, s in headings]
        self._sync()

    def _add_clicked(self) -> None:
        self.add_row()

    def add_row(self) -> list[QWidget]:
        """Append an empty row and focus its first input."""
        widgets = self._make_row()
        holder = QWidget()
        row = QHBoxLayout(holder)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(theme.current().space(2))
        for widget, stretch in zip(widgets, self._stretches, strict=True):
            row.addWidget(widget, stretch)
        remove = Button("Remove", "link")
        remove.clicked.connect(lambda: self._remove(holder))
        row.addWidget(remove)
        self._list.addWidget(holder)
        self._rows.append((holder, widgets, remove))
        self._sync()
        widgets[0].setFocus()
        return widgets

    def _remove(self, holder: QWidget) -> None:
        index = next(i for i, (h, _, _) in enumerate(self._rows) if h is holder)
        self._rows.pop(index)
        holder.setParent(None)
        holder.deleteLater()
        self._sync()
        self.add_button.setFocus()

    def clear(self) -> None:
        """Remove every row."""
        for holder, _, _ in self._rows:
            holder.setParent(None)
            holder.deleteLater()
        self._rows.clear()
        self._sync()

    def rows(self) -> list[list[QWidget]]:
        """The input widgets of each row, top to bottom."""
        return [widgets for _, widgets, _ in self._rows]

    def _sync(self) -> None:
        """Number the accessible names and show the empty line or the headings."""
        for n, (_, widgets, remove) in enumerate(self._rows, start=1):
            remove.setAccessibleName(f"Remove {self.noun} {n}")
            for widget, heading in zip(widgets, self._heading_names(), strict=False):
                widget.setAccessibleName(f"{self.noun.capitalize()} {n} {heading}")
        self._heads.setVisible(bool(self._rows))
        self._empty.setVisible(not self._rows)

    def _heading_names(self) -> list[str]:
        return [
            label.text().lower()
            for label in self._heads.findChildren(Label)
            if isinstance(label, Label)
        ]


def _text(placeholder: str) -> TextInput:
    return TextInput(placeholder)


class CertificateRows(RowsEditor):
    """Certificates: type, issue date and end date (dates are typed, the service checks them)."""

    def __init__(self, types: Sequence[str]) -> None:
        self.types = tuple(types)
        super().__init__(
            "certificate",
            [("Type", 3), ("Issued", 2), ("Ends", 2)],
            self._new_row,
            "Add a certificate",
        )

    def _new_row(self) -> list[QWidget]:
        kind = ComboBox([NO_TYPE, *self.types])
        return [kind, _text("4/17/2026"), _text("4/17/2028")]

    def set_drafts(self, drafts: Sequence[CertificateDraft]) -> None:
        """Show these certificates."""
        self.clear()
        for d in drafts:
            kind, issued, ends = self.add_row()
            assert isinstance(kind, ComboBox)
            assert isinstance(issued, TextInput)
            assert isinstance(ends, TextInput)
            if kind.findText(d.type) < 0 and d.type:
                kind.addItem(d.type)
            kind.setCurrentText(d.type or NO_TYPE)
            issued.setText(d.issued_on)
            ends.setText(d.expires_on)

    def drafts(self) -> tuple[CertificateDraft, ...]:
        """What is typed, as the service wants it."""
        out = []
        for kind, issued, ends in self.rows():
            assert isinstance(kind, ComboBox)
            assert isinstance(issued, TextInput)
            assert isinstance(ends, TextInput)
            name = kind.currentText()
            out.append(
                CertificateDraft("" if name == NO_TYPE else name, issued.text(), ends.text())
            )
        return tuple(out)


class AvailabilityRows(RowsEditor):
    """Weekly free times: weekday, start and end (typed like 3:00 pm)."""

    def __init__(self) -> None:
        super().__init__(
            "free time",
            [("Day", 3), ("From", 2), ("To", 2)],
            self._new_row,
            "Add a free time",
        )

    @staticmethod
    def _new_row() -> list[QWidget]:
        return [ComboBox(WEEKDAYS), _text("3:00 pm"), _text("6:00 pm")]

    def set_drafts(self, drafts: Sequence[AvailabilityDraft]) -> None:
        """Show these free times."""
        self.clear()
        for d in drafts:
            day, start, end = self.add_row()
            assert isinstance(day, ComboBox)
            assert isinstance(start, TextInput)
            assert isinstance(end, TextInput)
            day.setCurrentIndex(max(0, min(6, d.weekday)))
            start.setText(d.start)
            end.setText(d.end)

    def drafts(self) -> tuple[AvailabilityDraft, ...]:
        """What is typed, as the service wants it."""
        out = []
        for day, start, end in self.rows():
            assert isinstance(day, ComboBox)
            assert isinstance(start, TextInput)
            assert isinstance(end, TextInput)
            out.append(AvailabilityDraft(day.currentIndex(), start.text(), end.text()))
        return tuple(out)

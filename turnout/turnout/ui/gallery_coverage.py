"""A static Coverage page built only from the kit, to prove the kit reproduces the mockup."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QScrollArea, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.shell import Page
from turnout.ui.widgets import (
    Button,
    Label,
    PanelHost,
    PersonRow,
    ScoreBars,
    ShiftRow,
    SidePanel,
)

SHIFTS = [
    ("Mon 12", "4:00 to 6:00", "Shelf restock", "Riverbend Pantry", [("Stocker", 4, 4)]),
    ("Wed 14", "3:30 to 6:00", "Homework help", "Eastside Library", [("Tutor", 3, 4)]),
    ("Thu 15", "5:00 to 7:00", "Food sorting", "Riverbend Pantry", [("Packer", 8, 8)]),
    (
        "Sat 17",
        "8:00 to 11:00",
        "Saturday distribution",
        "Riverbend Pantry",
        [("Driver", 1, 2), ("Packer", 6, 6), ("Greeter", 1, 2)],
    ),
    ("Sat 17", "1:00 to 3:00", "Park cleanup", "Mill Creek Park", [("Crew", 5, 12)]),
]


class CoveragePage(Page):
    """Mockup content with fixed sample numbers; the real screen replaces this."""

    title = "Coverage"
    help_topic = "coverage"

    def __init__(self) -> None:
        super().__init__()
        t = theme.current()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        left_side = QWidget()
        left = QVBoxLayout(left_side)
        left.setContentsMargins(0, 0, 0, 0)
        left.setSpacing(0)
        head = QVBoxLayout()
        head.setContentsMargins(t.space(6), t.space(4.5), t.space(6), t.space(3.5))
        head.setSpacing(0)
        head.addWidget(Label("10 places to fill this week", "h1", wrap=True))
        head.addWidget(
            Label("April 12 to 18. 28 of 38 places are covered.", "body", "quiet", wrap=True)
        )
        left.addLayout(head)
        holder = QWidget()
        holder.setObjectName("scrollholder")
        rows = QVBoxLayout(holder)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(0)
        self.rows: list[ShiftRow] = []
        for shift in SHIFTS:
            row = ShiftRow(*shift)
            row.selected.connect(lambda r=row: self._select(r))
            self.rows.append(row)
            rows.addWidget(row)
        rows.addStretch(1)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(holder)
        left.addWidget(scroll, 1)
        self.panel = _who_to_ask()
        self.host = PanelHost(left_side, self.panel)
        outer.addWidget(self.host)
        self.host.open_panel()
        self._select(self.rows[3])

    def _select(self, chosen: ShiftRow) -> None:
        for row in self.rows:
            row.set_selected(row is chosen)

    def top_actions(self) -> list[QWidget]:
        """The New shift button."""
        return [Button("New shift", "primary")]


def _who_to_ask() -> SidePanel:
    panel = SidePanel("Who to ask: Driver")
    panel.set_title("Who to ask: Driver", "Sat April 17, 8:00 to 11:00. 1 place open.")
    daniel = PersonRow("Daniel Okafor", score=91)
    bars = [
        ("Skills", 35, 35),
        ("Reliability", 22, 25),
        ("Interests", 15, 15),
        ("Rest", 9, 15),
        ("Area", 10, 10),
    ]
    daniel.add_widget(ScoreBars(bars), before=5)
    daniel.add_widget(
        Label(
            "Attended 11 of 12 shifts. Driver certificate valid to Nov 2027.", "small", wrap=True
        ),
        before=7,
    )
    daniel.add_widget(Button("Book Daniel", "primary"), before=10)
    panel.body.addWidget(daniel)
    panel.body.addWidget(PersonRow("Priya Raman", "New, no shifts yet. Has every skill.", score=85))
    panel.body.addWidget(
        PersonRow("Luis Ortega", "Attended 19 of 20. No lifting training.", score=77)
    )
    hidden = PersonRow("")
    hidden.name_label.hide()
    hidden.add_widget(Label("50 people not shown", "small_strong"))
    hidden.add_widget(
        Label(
            "38 have no driver certificate, 12 aren't free.",
            "small",
            wrap=True,
        )
    )
    panel.body.addWidget(hidden)
    panel.body.addStretch(1)
    return panel

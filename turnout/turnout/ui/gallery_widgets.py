"""The widget showcase: every kit widget in every state, in two columns."""

from __future__ import annotations

import datetime as dt

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPaintEvent
from PySide6.QtWidgets import QGridLayout, QHBoxLayout, QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets import (
    BarChart,
    Button,
    ChartSeries,
    ChartSpec,
    Checkbox,
    CheckInCard,
    ChipSelect,
    Column,
    ComboBox,
    DataTable,
    DateInput,
    EmptyState,
    Field,
    FlowLayout,
    Label,
    Notice,
    NumberInput,
    PersonRow,
    PlaceStrip,
    ProgressBar,
    RemovableTag,
    ScoreBars,
    SearchBox,
    SectionCard,
    SidePanel,
    StatusTag,
    TextInput,
    TimeInput,
    Toggle,
    UndoBar,
)

PROGRAMS = ["Food pantry", "Tutoring", "Park care", "Senior visits"]


class _DarkBar(QWidget):
    """An ink bar like the Undo bar, to show the inverse button on its real background."""

    def paintEvent(self, event: QPaintEvent) -> None:
        """Fill with ink."""
        painter = QPainter(self)
        painter.setBrush(theme.current().color("ink"))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(
            self.rect(), theme.current().radius_card, theme.current().radius_card
        )
        painter.end()


def _row(*widgets: QWidget) -> QWidget:
    holder = QWidget()
    row = FlowLayout(holder, theme.current().space(3))
    for widget in widgets:
        row.addWidget(widget)
    return holder


def _section(title: str, *items: QWidget) -> QWidget:
    holder = QWidget()
    column = QVBoxLayout(holder)
    column.setContentsMargins(0, 0, 0, 0)
    column.setSpacing(theme.current().space(2.5))
    column.addWidget(Label(title, "h2"))
    for item in items:
        column.addWidget(item)
    return holder


def _buttons() -> QWidget:
    disabled = [Button("Disabled", "primary"), Button("Disabled", "outline")]
    for button in disabled:
        button.setEnabled(False)
    dark = _DarkBar()
    inner = QHBoxLayout(dark)
    inner.addWidget(Button("Undo", "inverse"), 0, Qt.AlignmentFlag.AlignLeft)
    return _section(
        "Buttons",
        _row(
            Button("Book Daniel", "primary"),
            Button("Cancel", "outline"),
            Button("See who needs a check", "link"),
        ),
        _row(Button("Remove Ana from this shift", "danger"), *disabled),
        _row(
            Button("Check in", "primary", kiosk=True),
            Button("Coordinator sign-in", "outline", kiosk=True),
        ),
        dark,
    )


def _inputs() -> QWidget:
    plain = Field("Name", TextInput("Full name"), hint="As it should appear on records.")
    filled = TextInput()
    filled.setText("Priya Raman")
    bad = Field("Email", TextInput("name@example.com"))
    bad.input.setText("priya@")  # type: ignore[attr-defined]
    bad.set_error("That email is missing a domain. Add something like @example.com.")
    warn = Field("Ends", TimeInput(dt.time(23, 30)))
    warn.set_warning("This shift ends late. Most volunteers are free before 9:00 pm.")
    off = TextInput("Disabled")
    off.setEnabled(False)
    combo = ComboBox(PROGRAMS)
    combo.setCurrentIndex(1)
    grid = QWidget()
    g = QGridLayout(grid)
    g.setContentsMargins(0, 0, 0, 0)
    g.setHorizontalSpacing(theme.current().space(3))
    g.addWidget(Field("Date", DateInput(dt.date(2027, 4, 21))), 0, 0)
    g.addWidget(Field("Starts", TimeInput(dt.time(15, 30))), 0, 1)
    g.addWidget(Field("People needed", NumberInput(1, 200, 4)), 0, 2)
    return _section(
        "Fields and inputs",
        plain,
        Field("Filled", filled),
        bad,
        warn,
        Field("Program", combo),
        Field(
            "Certificate required",
            ComboBox(["Background check", "Driver certificate"]),
            optional=True,
        ),
        grid,
        Field("Disabled", off),
    )


def _toggles() -> QWidget:
    off_box = Checkbox("Remember me on this computer")
    on_box = Checkbox("Send a reminder the day before", True)
    dead = Checkbox("Not available", False)
    dead.setEnabled(False)
    chips = ChipSelect(
        [("sat", "Saturday"), ("sun", "Sunday"), ("wed", "Wednesday"), ("eve", "Evenings")]
    )
    chips.set_selected(["sat", "wed"])
    skills = ChipSelect([("d", "Driver"), ("t", "Tutor"), ("s", "Spanish")], exclusive=True)
    search = SearchBox("Search people", "Search people")
    search.setText("Okafor")
    return _section(
        "Checkbox, toggle, chips, search",
        _row(off_box, on_box, dead),
        _row(Toggle("Reduced motion", False), Toggle("High contrast", True)),
        Field("Free on", chips),
        Field("Skill (one only)", skills),
        search,
        SearchBox("Search people", "Search people"),
    )


def _places() -> QWidget:
    strips = QWidget()
    g = QGridLayout(strips)
    g.setContentsMargins(0, 0, 0, 0)
    for i, (name, filled, total) in enumerate(
        [
            ("Stocker", 4, 4),
            ("Tutor", 3, 4),
            ("Driver", 0, 2),
            ("Crew", 5, 12),
            ("Everyone", 30, 70),
        ]
    ):
        g.addWidget(Label(name, "small"), i, 0)
        g.addWidget(PlaceStrip(name, filled, total), i, 1)
    g.setColumnStretch(1, 1)
    tags = QWidget()
    flow = FlowLayout(tags, 8)
    for tag in (
        StatusTag.open(2),
        StatusTag.covered(),
        StatusTag.done("Checked in"),
        StatusTag.muted("Archived"),
    ):
        flow.addWidget(tag)
    removable = QWidget()
    flow2 = FlowLayout(removable, 8)
    for text in ("Volunteers", "Driver certificate", "Sat April 17, 8:00 to 11:00"):
        flow2.addWidget(RemovableTag(text))
    bars = ScoreBars([("Skills", 35, 35), ("Reliability", 22, 25), ("Rest", 9, 15)])
    return _section("Places, scores, tags", strips, tags, removable, bars)


def _charts() -> QWidget:
    cats = PROGRAMS
    one = ChartSpec(cats, [ChartSeries("Hours", [412, 188, 96, 64])], title="Hours by program")
    two = ChartSpec(
        cats,
        [
            ChartSeries("January to March 2027", [412, 188, 96, 64]),
            ChartSeries("Previous period", [380, 210, 70, 58]),
        ],
        title="Hours by program compared",
    )
    vertical = ChartSpec(
        cats,
        [
            ChartSeries("This year", [412, 188, 96, 64]),
            ChartSeries("Last year", [380, 210, 70, 58]),
        ],
        orientation="vertical",
        title="Hours by program, vertical",
    )
    return _section("Charts", BarChart(one), BarChart(two), BarChart(vertical))


def _table() -> QWidget:
    cols = [
        Column("Program", stretch=True),
        Column("Volunteers", True),
        Column("Shifts", True),
        Column("Hours", True),
        Column("Attended", True, lambda v: f"{v}%"),
    ]
    table = DataTable(cols, "Hours by program")
    table.set_rows(
        [
            ("Food pantry", 31, 46, 412, 94),
            ("Tutoring", 14, 30, 188, 89),
            ("Park care", 22, 8, 96, 81),
            ("Senior visits", 9, 16, 64, 97),
        ]
    )
    table.sort_by(3, ascending=False)
    return _section("Data table (sorted by Hours, high to low)", table)


def _blocks() -> QWidget:
    progress = ProgressBar("Hours toward goal")
    progress.set_progress(26.5, 40, "26.5 of 40 hours toward your school goal")
    card = SectionCard("Before you create it")
    card.body.addWidget(
        Label("12 volunteers can tutor and are free on Wednesdays at 3:30.", "small", wrap=True)
    )
    card.body.addWidget(Button("See who needs a check", "link"))
    people = QWidget()
    p = QVBoxLayout(people)
    p.setContentsMargins(0, 0, 0, 0)
    p.setSpacing(0)
    p.addWidget(PersonRow("Daniel Okafor", "91, attended 11 of 12", compact=True))
    p.addWidget(PersonRow("Priya Raman", "New, no shifts yet. Has every skill.", score=85))
    kiosk = QWidget()
    k = QVBoxLayout(kiosk)
    k.setContentsMargins(0, 0, 0, 0)
    k.addWidget(CheckInCard("Chloe Nguyen", "Packer", False))
    k.addWidget(CheckInCard("Ana Flores", "Packer", True))
    panel = SidePanel("Who to ask: Driver")
    panel.set_title("Who to ask: Driver", "Sat April 17. 1 place open.")
    panel.body.addWidget(Label("Panel content scrolls inside the panel.", "small", wrap=True))
    panel.setFixedHeight(180)
    undo = UndoBar()
    undo.offer("Booked Daniel for Saturday distribution.", lambda: None, seconds=600)
    return _section(
        "Progress, cards, rows, notices",
        progress,
        card,
        people,
        Notice("info", "Hours come from check-in, so nobody types them twice."),
        Notice("warning", "Only 5 of the 12 tutors have a background check.", "Create anyway"),
        Notice("error", "Choose a program before you continue."),
        Notice("success", "8 shifts created, April 21 to June 9."),
        EmptyState(
            "No one matches.", "Clear the Saturday filter to see 14 people.", "Clear the filter"
        ),
        kiosk,
        panel,
        undo,
    )


def build_widget_gallery() -> QWidget:
    """All sections, laid out two columns wide at 1024 px."""
    root = QWidget()
    root.setObjectName("scrollholder")
    t = theme.current()
    grid = QGridLayout(root)
    grid.setContentsMargins(t.space(6), t.space(5), t.space(6), t.space(5))
    grid.setHorizontalSpacing(t.space(8))
    grid.setVerticalSpacing(t.space(6))
    left = QVBoxLayout()
    right = QVBoxLayout()
    left.setSpacing(t.space(8))
    right.setSpacing(t.space(8))
    for section in (_buttons(), _inputs(), _toggles()):
        left.addWidget(section)
    left.addStretch(1)
    for section in (_places(), _charts(), _blocks()):
        right.addWidget(section)
    right.addStretch(1)
    grid.addLayout(left, 0, 0)
    grid.addLayout(right, 0, 1)
    grid.addWidget(_table(), 1, 0, 1, 2)
    grid.setColumnStretch(0, 1)
    grid.setColumnStretch(1, 1)
    root.setFixedWidth(1024)
    root.resize(
        1024,
        grid.totalHeightForWidth(1024) if grid.hasHeightForWidth() else root.sizeHint().height(),
    )
    return root

"""Behaviour, keyboard use and accessible names of the widget kit."""

from __future__ import annotations

import datetime as dt

from PySide6.QtCore import QPoint, QRectF, Qt
from PySide6.QtGui import QImage, QPainter
from PySide6.QtWidgets import QVBoxLayout, QWidget

from turnout.ui import theme
from turnout.ui.widgets import (
    BarChart,
    Button,
    ChartSeries,
    ChartSpec,
    ChartStyle,
    Checkbox,
    CheckInCard,
    ChipSelect,
    Column,
    ComboBox,
    DataTable,
    DateInput,
    EmptyState,
    Field,
    Label,
    Notice,
    NumberInput,
    PersonRow,
    PlaceStrip,
    ProgressBar,
    RemovableTag,
    ScoreBars,
    SearchBox,
    SidePanel,
    StatusTag,
    TextInput,
    TimeInput,
    Toggle,
    UndoBar,
    focus_first_error,
    paint_bar_chart,
    rich_text,
)
from turnout.ui.widgets.base import paint_focus_ring
from turnout.ui.widgets.blocks import PanelHost


def shown(qtbot, widget: QWidget) -> QWidget:  # type: ignore[no-untyped-def]
    qtbot.addWidget(widget)
    widget.show()
    widget.activateWindow()  # focus only counts in the active window
    qtbot.waitUntil(widget.isActiveWindow, timeout=2000)
    return widget


def pixel_colors(widget: QWidget) -> set[str]:
    image = widget.grab().toImage()
    return {
        image.pixelColor(x, y).name().upper()
        for x in range(0, image.width(), 2)
        for y in range(0, image.height(), 2)
    }


# ----- buttons and text
def test_button_variants_and_enter_key(qtbot) -> None:  # type: ignore[no-untyped-def]
    clicks: list[int] = []
    button = shown(qtbot, Button("Book Daniel", on_click=lambda: clicks.append(1)))
    assert isinstance(button, Button)
    button.setFocus()
    qtbot.keyClick(button, Qt.Key.Key_Return)
    qtbot.keyClick(button, Qt.Key.Key_Space)
    assert len(clicks) == 2
    assert button.property("variant") == "primary"
    assert button.sizeHint().height() >= 40
    for variant in ("outline", "link", "danger", "inverse"):
        shown(qtbot, Button("Go", variant))


def test_unknown_variant_is_rejected() -> None:
    try:
        Button("x", "fancy")
    except ValueError as error:
        assert "fancy" in str(error)
    else:
        raise AssertionError("expected ValueError")


def test_kiosk_button_is_56_high() -> None:
    assert Button("Check in", kiosk=True).sizeHint().height() >= 56


def test_label_is_plain_text_so_markup_cannot_leak(qtbot) -> None:  # type: ignore[no-untyped-def]
    label = shown(qtbot, Label("<b>Ana</b>"))
    assert isinstance(label, Label)
    assert label.textFormat() == Qt.TextFormat.PlainText
    assert rich_text(("<i>x</i>", True)) == "<b>&lt;i&gt;x&lt;/i&gt;</b>"


def test_label_uses_the_mockup_line_height(qtbot) -> None:  # type: ignore[no-untyped-def]
    label = shown(qtbot, Label("Skills", "body"))
    assert label.sizeHint().height() == round(16 * 1.4)


# ----- fields and inputs
def test_field_links_label_input_and_error(qtbot) -> None:  # type: ignore[no-untyped-def]
    field = shown(qtbot, Field("Email", TextInput(), hint="Used for reminders."))
    assert isinstance(field, Field)
    assert field.input.accessibleName() == "Email"
    assert field.input.accessibleDescription() == "Used for reminders."
    field.set_error("That email is missing a domain.")
    assert field.error() == "That email is missing a domain."
    assert field.input.accessibleDescription() == "Error: That email is missing a domain."
    assert field.input._state == "error"  # type: ignore[attr-defined]
    field.clear_messages()
    assert field.input.accessibleDescription() == "Used for reminders."
    assert field.input._state == "normal"  # type: ignore[attr-defined]


def test_optional_tag_and_warning(qtbot) -> None:  # type: ignore[no-untyped-def]
    field = shown(qtbot, Field("Certificate required", ComboBox(["None"]), optional=True))
    assert isinstance(field, Field)
    assert field.label_text == "Certificate required (optional)"
    assert field.input.accessibleName() == "Certificate required (optional)"
    field.set_warning("Only 5 tutors have one.")
    assert field.input.accessibleDescription().startswith("Warning:")
    assert field.error() == ""


def test_focus_first_error_and_keeps_typed_text(qtbot) -> None:  # type: ignore[no-untyped-def]
    holder = shown(qtbot, QWidget())
    layout = QVBoxLayout(holder)
    a, b = Field("A", TextInput()), Field("B", TextInput())
    layout.addWidget(a)
    layout.addWidget(b)
    b.input.setText("typed")  # type: ignore[attr-defined]
    b.set_error("Fix this.")
    assert focus_first_error([a, b]) is True
    qtbot.waitUntil(lambda: b.input.hasFocus())
    assert b.input.text() == "typed"  # type: ignore[attr-defined]
    assert focus_first_error([a]) is False


def test_error_frame_is_red_and_focus_ring_is_blue(qtbot) -> None:  # type: ignore[no-untyped-def]
    box = shown(qtbot, TextInput())
    box.resize(240, 44)
    box.clearFocus()
    box.set_state("error")  # type: ignore[attr-defined]
    assert theme.current().hex("red") in pixel_colors(box)
    box.set_state("normal")  # type: ignore[attr-defined]
    box.setFocus()
    assert theme.current().hex("blue") in pixel_colors(box)
    box.set_state("error")  # type: ignore[attr-defined]
    colors = pixel_colors(box)  # an error field keeps showing red while it has focus
    assert theme.current().hex("blue") in colors and theme.current().hex("red") in colors


def test_combo_box_draws_a_chevron_and_ignores_wheel(qtbot) -> None:  # type: ignore[no-untyped-def]
    combo = shown(qtbot, ComboBox(["Food pantry", "Tutoring"]))
    assert isinstance(combo, ComboBox)
    combo.resize(300, 44)
    combo.clearFocus()
    image = combo.grab().toImage()
    right = [image.pixelColor(x, y) for x in range(250, 295) for y in range(10, 34)]
    assert any(c.name().upper() == theme.current().hex("ink") for c in right)  # the chevron
    combo.clearFocus()
    before = combo.currentIndex()
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QWheelEvent

    event = QWheelEvent(
        QPointF(5, 5),
        QPointF(5, 5),
        QPoint(0, 0),
        QPoint(0, -120),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    combo.wheelEvent(event)
    assert combo.currentIndex() == before


def test_combo_popup_is_styled(qtbot) -> None:  # type: ignore[no-untyped-def]
    combo = shown(qtbot, ComboBox(["Food pantry", "Tutoring", "Park care"]))
    assert isinstance(combo, ComboBox)
    combo.showPopup()
    popup = combo.view().window()
    qtbot.waitUntil(popup.isVisible)
    assert theme.current().hex("ink") in pixel_colors(popup)
    assert "#FFFFFF" in pixel_colors(popup)
    combo.hidePopup()


def test_date_time_number_values(qtbot) -> None:  # type: ignore[no-untyped-def]
    date = shown(qtbot, DateInput(dt.date(2027, 4, 21)))
    clock = shown(qtbot, TimeInput(dt.time(15, 30)))
    number = shown(qtbot, NumberInput(1, 200, 4))
    assert (
        isinstance(date, DateInput)
        and isinstance(clock, TimeInput)
        and isinstance(number, NumberInput)
    )
    assert date.value() == dt.date(2027, 4, 21)
    assert date.text() == "Wed, April 21, 2027"
    assert clock.value() == dt.time(15, 30)
    assert clock.text() == "3:30 pm"
    number.setFocus()
    qtbot.keyClick(number, Qt.Key.Key_Up)
    assert number.value() == 5
    date.set_value(dt.date(2027, 6, 9))
    assert date.text() == "Wed, June 9, 2027"


def test_calendar_popup_has_no_default_red_weekends(qtbot) -> None:  # type: ignore[no-untyped-def]
    date = shown(qtbot, DateInput(dt.date(2027, 4, 21)))
    assert isinstance(date, DateInput)
    calendar = date.calendarWidget()
    saturday = calendar.weekdayTextFormat(Qt.DayOfWeek.Saturday).foreground().color()
    assert saturday.name().upper() == theme.current().hex("ink")


def test_checkbox_and_toggle_use_keyboard(qtbot) -> None:  # type: ignore[no-untyped-def]
    box = shown(qtbot, Checkbox("Send a reminder"))
    switch = shown(qtbot, Toggle("Reduced motion"))
    assert isinstance(box, Checkbox) and isinstance(switch, Toggle)
    box.setFocus()
    qtbot.keyClick(box, Qt.Key.Key_Space)
    assert box.isChecked()
    switch.setFocus()
    qtbot.keyClick(switch, Qt.Key.Key_Space)
    assert switch.isChecked()
    assert box.accessibleName() in ("", "Send a reminder") and box.text() == "Send a reminder"
    assert box.sizeHint().width() > 100


def test_chip_select_is_one_tab_stop_with_arrow_keys(qtbot) -> None:  # type: ignore[no-untyped-def]
    chips = shown(qtbot, ChipSelect([("sat", "Saturday"), ("sun", "Sunday"), ("wed", "Wednesday")]))
    assert isinstance(chips, ChipSelect)
    focusable = [
        k
        for k in ("sat", "sun", "wed")
        if chips.chip(k).focusPolicy() == Qt.FocusPolicy.StrongFocus
    ]
    assert focusable == ["sat"]
    chips.chip("sat").setFocus()
    qtbot.keyClick(chips.chip("sat"), Qt.Key.Key_Right)
    assert chips.chip("sun").hasFocus()
    qtbot.keyClick(chips.chip("sun"), Qt.Key.Key_Space)
    assert chips.selected() == ["sun"]
    qtbot.keyClick(chips.chip("sun"), Qt.Key.Key_End)
    assert chips.chip("wed").hasFocus()
    qtbot.keyClick(chips.chip("wed"), Qt.Key.Key_Return)
    assert chips.selected() == ["sun", "wed"]
    qtbot.keyClick(chips.chip("wed"), Qt.Key.Key_Home)
    assert chips.chip("sat").hasFocus()
    assert chips.chip("sun").isCheckable() and chips.chip("sun").accessibleName() == ""
    assert chips.chip("sun").text() == "Sunday"


def test_exclusive_chips_allow_one(qtbot) -> None:  # type: ignore[no-untyped-def]
    chips = shown(qtbot, ChipSelect([("a", "A"), ("b", "B")], exclusive=True))
    assert isinstance(chips, ChipSelect)
    chips.chip("a").click()
    chips.chip("b").click()
    assert chips.selected() == ["b"]


def test_search_box_clear_button_and_escape(qtbot) -> None:  # type: ignore[no-untyped-def]
    search = shown(qtbot, SearchBox("Search people", "Search people"))
    assert isinstance(search, SearchBox)
    assert search.accessibleName() == "Search people"
    search.resize(300, 44)
    assert search._clear.isHidden()
    qtbot.keyClicks(search, "Oka")
    assert not search._clear.isHidden()
    assert search._clear.accessibleName() == "Clear search"
    qtbot.keyClick(search, Qt.Key.Key_Escape)
    assert search.text() == ""
    search.setText("x")
    search._clear.click()
    assert search.text() == ""


# ----- places, scores, tags
def test_place_strip_accessible_name_and_counts(qtbot) -> None:  # type: ignore[no-untyped-def]
    strip = shown(qtbot, PlaceStrip("Driver", 1, 2))
    assert isinstance(strip, PlaceStrip)
    assert strip.accessibleName() == "Driver, 1 of 2 places filled"
    strip.set_filled(2)
    assert strip.accessibleName() == "Driver, 2 of 2 places filled"


def test_place_strip_filling_animates_over_200ms(qtbot) -> None:  # type: ignore[no-untyped-def]
    strip = shown(qtbot, PlaceStrip("Driver", 1, 2))
    assert isinstance(strip, PlaceStrip)
    strip.set_filled(2)
    assert strip.animating
    assert strip._anim.duration() == 200
    qtbot.waitUntil(lambda: not strip.animating, timeout=2000)
    assert strip._progress == 1.0


def test_place_strip_is_instant_with_reduced_motion(qtbot) -> None:  # type: ignore[no-untyped-def]
    theme.manager().configure(reduced_motion=True)
    strip = shown(qtbot, PlaceStrip("Driver", 1, 2))
    assert isinstance(strip, PlaceStrip)
    strip.set_filled(2)
    assert not strip.animating and strip._progress == 1.0


def test_place_strip_colors_filled_ink_and_open_high_vis(qtbot) -> None:  # type: ignore[no-untyped-def]
    strip = shown(qtbot, PlaceStrip("Driver", 1, 2))
    assert isinstance(strip, PlaceStrip)
    strip.resize(strip.sizeHint())
    colors = pixel_colors(strip)
    assert theme.current().hex("ink") in colors
    assert theme.current().hex("high_vis") in colors
    full = shown(qtbot, PlaceStrip("Packer", 3, 3))
    full.resize(full.sizeHint())
    assert theme.current().hex("high_vis") not in pixel_colors(
        full
    )  # high-vis only for open places


def test_place_strip_wraps_large_crews(qtbot) -> None:  # type: ignore[no-untyped-def]
    strip = shown(qtbot, PlaceStrip("Everyone", 0, 70))
    assert isinstance(strip, PlaceStrip)
    assert strip.heightForWidth(200) > strip.heightForWidth(2000)


def test_score_bars_expose_numbers_in_words(qtbot) -> None:  # type: ignore[no-untyped-def]
    bars = shown(qtbot, ScoreBars([("Skills", 35, 35), ("Rest", 9, 15)]))
    assert isinstance(bars, ScoreBars)
    assert bars.accessibleDescription() == "Skills 35 of 35, Rest 9 of 15"
    assert theme.current().hex("blue") in pixel_colors(bars)


def test_status_tags_say_it_in_words(qtbot) -> None:  # type: ignore[no-untyped-def]
    open_tag = shown(qtbot, StatusTag.open(2))
    covered = shown(qtbot, StatusTag.covered())
    assert isinstance(open_tag, StatusTag) and isinstance(covered, StatusTag)
    assert open_tag.text() == "2 open" and covered.text() == "Covered"
    assert theme.current().hex("high_vis") in pixel_colors(open_tag)
    covered.set_kind("muted")
    assert covered.property("tag") == "muted"


def test_removable_tag_button_has_a_name_and_signal(qtbot) -> None:  # type: ignore[no-untyped-def]
    tag = shown(qtbot, RemovableTag("Driver certificate"))
    assert isinstance(tag, RemovableTag)
    assert tag.remove_button.accessibleName() == "Remove Driver certificate"
    with qtbot.waitSignal(tag.removed):
        qtbot.keyClick(tag.remove_button, Qt.Key.Key_Return)


# ----- charts
def spec(orientation: str = "horizontal", compare: bool = False) -> ChartSpec:
    series = [ChartSeries("Hours", [412, 188, 96, 64])]
    if compare:
        series.append(ChartSeries("Before", [380, 210, 70, 58]))
    return ChartSpec(
        ["Food pantry", "Tutoring", "Park care", "Senior visits"],
        series,
        orientation,
        title="Hours",
    )


def test_chart_paints_with_any_painter_for_all_layouts() -> None:
    for orientation in ("horizontal", "vertical"):
        for compare in (False, True):
            image = QImage(600, 400, QImage.Format.Format_RGB32)
            image.fill(Qt.GlobalColor.white)
            painter = QPainter(image)
            paint_bar_chart(
                painter, QRectF(0, 0, 600, 400), spec(orientation, compare), ChartStyle.for_screen()
            )
            painter.end()
            colors = {
                image.pixelColor(x, y).name().upper()
                for x in range(0, 600, 3)
                for y in range(0, 400, 3)
            }
            assert theme.current().hex("blue") in colors
            assert (theme.current().hex("compare") in colors) is compare


def test_chart_widget_describes_numbers_for_screen_readers(qtbot) -> None:  # type: ignore[no-untyped-def]
    chart = shown(qtbot, BarChart(spec(compare=True)))
    assert isinstance(chart, BarChart)
    assert chart.accessibleName() == "Hours"
    assert "Food pantry: Hours 412, Before 380" in chart.accessibleDescription()
    assert chart.sizeHint().height() > 200
    chart.set_spec(spec())
    assert "Before" not in chart.accessibleDescription()


# ----- table
def make_table(qtbot) -> DataTable:  # type: ignore[no-untyped-def]
    cols = [
        Column("Program", stretch=True),
        Column("Hours", True),
        Column("Attended", True, lambda v: f"{v}%"),
    ]
    table = DataTable(cols, "Hours by program")
    qtbot.addWidget(table)
    table.set_rows(
        [("Tutoring", 188, 89), ("Food pantry", 412, 94), ("Park care", 96, 81)], ["t", "f", "p"]
    )
    table.resize(500, 260)
    table.show()
    return table


def test_table_sorts_numbers_not_strings_and_flips(qtbot) -> None:  # type: ignore[no-untyped-def]
    table = make_table(qtbot)
    table.sort_by(1, ascending=True)
    assert [table.cell_text(r, 0) for r in range(3)] == ["Park care", "Tutoring", "Food pantry"]
    table._sort_by(1)  # a second click on the same heading reverses it
    assert [table.cell_text(r, 1) for r in range(3)] == ["412", "188", "96"]
    assert "descending" in table.accessibleDescription()
    assert table.cell_text(0, 2) == "94%"


def test_table_right_aligns_numbers(qtbot) -> None:  # type: ignore[no-untyped-def]
    table = make_table(qtbot)
    index = table.model().index(0, 1)
    assert int(index.data(Qt.ItemDataRole.TextAlignmentRole)) & Qt.AlignmentFlag.AlignRight
    first = table.model().index(0, 0)
    assert int(first.data(Qt.ItemDataRole.TextAlignmentRole)) & Qt.AlignmentFlag.AlignLeft


def test_table_header_is_keyboard_sortable(qtbot) -> None:  # type: ignore[no-untyped-def]
    table = make_table(qtbot)
    header = table._header
    header.setFocus()
    qtbot.keyClick(header, Qt.Key.Key_Right)
    qtbot.keyClick(header, Qt.Key.Key_Return)
    assert header.sortIndicatorSection() == 1
    assert [table.cell_text(r, 1) for r in range(3)] == ["96", "188", "412"]


def test_table_enter_activates_row_with_its_id(qtbot) -> None:  # type: ignore[no-untyped-def]
    table = make_table(qtbot)
    table.sort_by(1, ascending=False)
    table.selectRow(0)
    table.setCurrentIndex(table.model().index(0, 0))
    table.setFocus()
    with qtbot.waitSignal(table.row_activated) as blocker:
        qtbot.keyClick(table, Qt.Key.Key_Return)
    assert blocker.args == ["f"]


def test_table_fits_contents_and_exposes_name(qtbot) -> None:  # type: ignore[no-untyped-def]
    table = make_table(qtbot)
    assert table.accessibleName() == "Hours by program"
    assert table.sizeHint().height() >= 34 * 3
    assert table.row_count() == 3


# ----- blocks
def test_progress_bar_speaks_the_sentence(qtbot) -> None:  # type: ignore[no-untyped-def]
    bar = shown(qtbot, ProgressBar("Hours toward goal"))
    assert isinstance(bar, ProgressBar)
    bar.set_progress(26.5, 40, "26.5 of 40 hours")
    assert bar.value() == 662  # 26.5 / 40 of 1000 steps, rounded to even
    assert bar.accessibleDescription() == "26.5 of 40 hours"
    bar.set_progress(50, 40, "Over goal")
    assert bar.value() == 1000


def test_person_row_names_score_and_detail(qtbot) -> None:  # type: ignore[no-untyped-def]
    row = shown(qtbot, PersonRow("Daniel Okafor", "Attended 11 of 12 shifts.", score=91))
    assert isinstance(row, PersonRow)
    assert row.accessibleName() == "Daniel Okafor, score 91"
    assert row.accessibleDescription() == "Attended 11 of 12 shifts."
    row.add_widget(Button("Book Daniel"), before=8)


def test_empty_state_action(qtbot) -> None:  # type: ignore[no-untyped-def]
    empty = shown(qtbot, EmptyState("No one matches.", "Clear the filter.", "Clear the filter"))
    assert isinstance(empty, EmptyState)
    with qtbot.waitSignal(empty.action_clicked):
        empty.button.click()  # type: ignore[union-attr]
    assert empty.accessibleName() == "No one matches."


def test_notice_kinds_use_words_not_just_color(qtbot) -> None:  # type: ignore[no-untyped-def]
    for kind, lead in (
        ("info", "Note"),
        ("warning", "Check this"),
        ("error", "Problem"),
        ("success", "Done"),
    ):
        notice = shown(qtbot, Notice(kind, "Something happened."))
        assert isinstance(notice, Notice)
        assert notice.accessibleName() == f"{lead}: Something happened."
    warning = shown(qtbot, Notice("warning", "Few tutors.", "Create anyway"))
    assert isinstance(warning, Notice)
    with qtbot.waitSignal(warning.action_clicked):
        warning.button.click()  # type: ignore[union-attr]


def test_check_in_card_swaps_button_for_words(qtbot) -> None:  # type: ignore[no-untyped-def]
    card = shown(qtbot, CheckInCard("Chloe Nguyen", "Packer"))
    assert isinstance(card, CheckInCard)
    assert card.button.accessibleName() == "Check in Chloe Nguyen, Packer"
    assert card.button.sizeHint().height() >= 56
    with qtbot.waitSignal(card.check_in_requested):
        card.button.click()
    card.set_checked(True)
    assert card.done_label.isVisible() and not card.button.isVisible()
    assert card.accessibleName().endswith("checked in")


def test_side_panel_escape_closes_and_signals(qtbot) -> None:  # type: ignore[no-untyped-def]
    panel = shown(qtbot, SidePanel("Who to ask: Driver"))
    assert isinstance(panel, SidePanel)
    panel.close_button.setFocus()
    with qtbot.waitSignal(panel.closed):
        qtbot.keyClick(panel.close_button, Qt.Key.Key_Escape)
    assert panel.isHidden()
    assert panel.close_button.accessibleName() == "Close panel"
    assert panel.sizeHint().width() == 316


def test_panel_host_docks_when_wide_and_floats_when_narrow(qtbot) -> None:  # type: ignore[no-untyped-def]
    host = PanelHost(QWidget(), SidePanel("Panel"))
    qtbot.addWidget(host)
    host.resize(848, 600)
    host.show()
    host.open_panel()
    assert host.docked and host.content.width() == 848 - 316
    assert not host.panel.floating
    host.resize(700, 600)
    assert not host.docked and host.content.width() == 700 and host.panel.floating
    host.close_panel()
    assert host.panel.isHidden()


def test_undo_bar_offer_button_shortcut_and_expiry(qtbot) -> None:  # type: ignore[no-untyped-def]
    parent = shown(qtbot, QWidget())
    parent.resize(700, 200)
    bar = UndoBar(parent)
    bar.move(300, 120)  # away from the idle pointer, which would pause the timer
    undone: list[str] = []
    bar.offer("Booked Daniel for Saturday distribution.", lambda: undone.append("daniel"))
    assert bar.isVisible() and bar.undo_button.text() == "Undo"
    assert bar.accessibleDescription().startswith("Booked Daniel")
    bar.undo_button.click()
    bar.undo_button.click()
    assert undone == ["daniel"] and bar.isHidden()
    bar.offer("Removed Ana.", lambda: undone.append("ana"))
    bar._on_shortcut()  # what Ctrl+Z triggers
    assert undone == ["daniel", "ana"]
    bar.offer("Archived Sam.", lambda: undone.append("sam"), seconds=0)
    qtbot.waitUntil(bar.isHidden, timeout=3000)
    assert undone == ["daniel", "ana"]


def test_focus_ring_helper_draws_a_ring_in_blue() -> None:
    image = QImage(100, 40, QImage.Format.Format_RGB32)
    image.fill(Qt.GlobalColor.white)
    painter = QPainter(image)
    paint_focus_ring(painter, QRectF(0, 0, 100, 40), 6)
    painter.end()
    assert image.pixelColor(50, 1).name().upper() == theme.current().hex("blue")

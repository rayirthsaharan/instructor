# Turnout UI kit

Everything a screen needs is in `turnout.ui`. Build screens from these parts and do not use raw Qt widgets for anything the kit covers. Look at it first: `python -m turnout.ui.gallery` (options `--page widgets|coverage|ask`, `--theme high_contrast`, `--text 125|150`, `--reduced-motion`).

## Start-up

```python
app = QApplication(sys.argv)
theme.manager().install(app)  # fonts, Fusion style, palette, QSS
theme.manager().configure("standard", 1.25, False)  # name, text scale (1/1.25/1.5), reduced motion
install_excepthook(log_path)  # ui/errors.py: log, plain message, stays open
shell = Shell()
shell.set_menu([MenuItem("coverage", "Coverage"), ...], "Rosa Delgado", "Coordinator")
shell.register("coverage", CoveragePage())  # Page subclasses
shell.go("coverage")
```

`configure(...)` restyles every open window at once (call it from Settings). Text size, theme and motion are saved by the settings service; the UI only calls `configure`.

## Rules

- No hex colors or pixel sizes in screens. Ask the theme: `t = theme.current()`; `t.color("ink")`, `t.hex("red")`, `t.space(3)` (= 12 px), `t.s(px)` (scales with text size), `t.font("h2")`, `t.control_h`. Palette names: ink, high_vis, blue, quiet, line, ground, red, green, surface, plus tints (see `theme.Palette`).
- Type roles: `h1 h2 body body_strong small small_strong caption label button nav brand score key_number table table_head kiosk_*`. Nothing is below 14 px.
- **High-vis only marks an open place** (`PlaceStrip`, `StatusTag.open`). Never use it for anything else.
- Color is never the only signal: errors, warnings and success always carry words (`Notice` adds a lead word, `Field` adds "Error:"/"Check this:").
- Never use `datetime.now()`; the UI gets "today" from the services' Clock. `DateInput` therefore requires a value.
- Text from the database is shown as plain text (`Label` is plain by default). For bold fragments use `Label(rich_text(("12 volunteers", True), (" can tutor", False)), rich=True)`.
- Layouts must wrap, not clip. Use `wrap=True` on labels that can be long, `FlowLayout` for rows of chips/tags/buttons, and `ScrollPage` for page bodies. After editing a screen, look at it at 150% and in high contrast (gallery or `tests/ui/shots.py`).

## Widgets (`from turnout.ui.widgets import ...`)

| Widget | Use |
|---|---|
| `Label(text, role="body", tone=None, wrap=False, rich=False, line=None)` | All text. Tones: quiet, red, green, blue, white. |
| `Button(text, variant, kiosk=False, on_click=None)` | `primary` (one per screen), `outline`, `link`, `danger` (red outline; the words must name the consequence, e.g. "Remove Ana from this shift"), `inverse` (on ink). Name what happens: "Book Daniel". |
| `IconButton("close"/"search", name)` | Glyph-only button; `name` is the accessible name. |
| `Field(label, input, optional=False, hint="")` | Wraps any input. `set_error(msg)`, `set_warning(msg)`, `clear_messages()`, `error()`. `focus_first_error(fields)` after a failed submit; keep typed text. Errors are announced. |
| `TextInput(placeholder)`, `NumberInput(min,max,value)`, `DateInput(date)`, `TimeInput(time)`, `ComboBox(items)` | Take `set_state("error")` (Field does this). Date/Time use `value()` / `set_value()` with `datetime.date`/`time`. Shown as `Wed, April 21, 2027` and `3:30 pm`. |
| `Checkbox(text, checked)`, `Toggle(text, checked)` | Space toggles. |
| `ChipSelect([(key, label), ...], exclusive=False)` | `selected()`, `set_selected()`, `changed`. One Tab stop; arrows/Home/End move; Space toggles. |
| `SearchBox(placeholder, accessible_name)` | Filters as you type (`textChanged`); Escape clears. |
| `PlaceStrip(role, filled, total)` | The signature. `set_filled(n)` animates the new block (200 ms ink fill, instant under reduced motion). Accessible name "Driver, 1 of 2 places filled". |
| `ShiftRow(day, time, name, place, [(role, filled, total)])` | One Coverage row; `selected` signal; `set_selected(bool)`. |
| `ScoreBars([(label, points, max)])` | "Skills 35/35" bars; numbers also in the accessible description. |
| `StatusTag.open(n)` / `.covered()` / `.done(text)` / `.muted(text)` | Short status in words. |
| `BarChart(ChartSpec(categories, [ChartSeries(name, values), comparison?], orientation))` | Horizontal or vertical, optional second (hatched) series. Always put the same numbers in a `DataTable` below. |
| `paint_bar_chart(painter, rect, spec, ChartStyle)` | Same drawing on any QPainter. `ChartStyle.for_screen()`; the PDF uses `paper=True`. |
| `DataTable([Column(title, numeric, format, stretch)], accessible_name)` | `set_rows(rows, row_ids)`; sorting by header click or Left/Right + Enter on the header; `row_activated(row_id)` on Enter/double-click; numbers right-aligned and sorted as numbers. Grows to show all rows (put it in a `ScrollPage`). |
| `ProgressBar(name)` | `set_progress(value, goal, "26.5 of 40 hours")`. |
| `PersonRow(name, detail, score=None, compact=False)` | `add_widget(w, before=px)` for bars and buttons. |
| `CheckInCard(name, role, checked)` | Kiosk tile; `check_in_requested`, `set_checked()`. |
| `SectionCard(title)` | Ground card; fill `.body`. |
| `EmptyState(title, message, action_text="")` | Say what is missing and what to do; `action_clicked`. |
| `Notice(kind, text, action_text="")` | kinds info/warning/error/success. A warning with "Create anyway" is how forms "ask once". |
| `RemovableTag(text)` | "I read this as" tags; `removed`. |
| `SidePanel(title)` + `PanelHost(content, panel)` | Panel body in `.body`; `set_title(title, subtitle)`; Esc or X closes (`closed`). `PanelHost.open_panel()` docks the panel beside the content, or floats it over the page when large text leaves under 500 px. |
| `ScrollPage` | Page body with 24/20 px padding; add to `.content`. |
| `UndoBar` | Owned by the Shell. Use `shell.offer_undo("Booked Daniel.", undo_fn)` after book, remove, archive, close. Ctrl+Z also undoes. Never write "Are you sure?". |

## Shell and pages

```python
class PeoplePage(Page):
    title = "People"  # window title + spoken page name
    help_topic = "people"  # F1 and "How this works"
    menu_key = None  # set to e.g. "programs" for New shift
    show_chrome = True  # False hides menu and Ask (check-in)

    def on_show(self, params): ...  # load data every time
    def top_actions(self):
        return [Button("Add person")]  # top-bar buttons

    def snapshot(self):
        return {**super().snapshot(), "selected": self.selected}  # restored by Back
```

- `shell.go("person", person_id=3)`, `page.go(...)`, `shell.back()` (Alt+Left). Back calls `on_show(snapshot)` so lists reopen where they were. Going to the page you are already on with the same params is ignored.
- Shortcuts are built in: Ctrl+1..9 menu items, Ctrl+K Ask, F1 help (`help_requested(topic)`, and opens a registered `"help"` page with `topic=`), Alt+Left back, Esc closes Ask and panels, Ctrl+Z undo.
- Identity block click emits `identity_clicked` (open Settings). `shell.set_sample_line("Sample data, Mon April 12")` or `set_sample_widget(w)` fills the menu slot above it; `set_ask_placeholder(text)` changes the Ask prompt for volunteers.
- Ask: connect `shell.ask.submitted(text)` / `text_changed`; call `shell.ask.set_results(widget)` (give the widget `objectName("askresults")`); `shell.open_ask("text")`.
- `Page.how_this_works_button()` returns the "How this works" link button; put one on every screen.
- Minimum window 1024 x 680. `shell.set_menu(...)` can be called again after sign-in; `shell.clear_history()` after sign-out.

## Forms (pattern)

1. Build `Field`s. 2. On submit call the service; for each `Issue` call `field.set_error(issue.message)` (ERROR) or `set_warning` (WARNING). 3. `focus_first_error(fields)`. 4. A warning shows a `Notice("warning", text, "Create anyway")`; the second press saves. Inputs keep what was typed.

## PDF (`ui/pdf.py`)

```python
doc = PdfDocument(
    "Hours by program", footer_text="Riverbend Community Services. Made with Turnout."
)
doc.add_title(headline, subtitle)
doc.add_key_numbers([("760", "hours served")])
doc.add_chart(spec)
doc.add_heading("By program")
doc.add_table([PdfColumn("Program"), PdfColumn("Hours", True)], rows_of_strings)
doc.add_paragraph(text)
doc.add_note(footnote)
pages = doc.write(path)  # Letter, tables break with a repeated header, "Page x of y"
```

Paper always uses the standard palette at 100% text. A single paragraph line or table row is never split.

## Checking your work

- `QT_QPA_PLATFORM=offscreen python tests/ui/shots.py [coverage coverage-150 coverage-hc ask widgets ...]` writes 2x PNGs to `turnout/screenshots/` (gitignored).
- `tests/ui/test_ui_gallery.py::clipped_labels(root)` finds labels whose text does not fit; reuse it in screen tests at `(theme, scale)` in `{standard, high_contrast} x {1, 1.25, 1.5}`.
- Tests: `QT_QPA_PLATFORM=offscreen pytest tests/ui`. In tests call `theme.manager().install(qapp)` (the `tests/ui/conftest.py` fixture does it) and `activateWindow()` before checking focus.

## App layer (added with the scheduling screens)
- `TurnoutApp` (`ui/app.py`): `ctx`, `session`, `shell`; `sign_in`, `sign_out`, `replace_context`, `reset_sample`, `apply_appearance`, `refresh_sample_line`, `rebuild_pages`, `run`, `close`. A change of text size, contrast or motion rebuilds the built pages (Settings rebuilds itself).
- `Screen(app)` (`ui/pages/base.py`): `notice_box`, `say`, `offer`, `show_result`, `how_this_works_button`, `inline_help_button(text)` for screens without a menu.
- `Button` variant `linkdark`: white underlined link for ink backgrounds. `IconButton` glyphs: close, search, prev, next.
- `PlaceStrip(..., on_dark=, scale=)`; `SharedMessage` (one error line across several Fields); `EmptyState.set_text`; `ShiftRow(status=)` with a fixed-width date column; `shows_ring(reason)` in `widgets/base.py`.
- `FlowLayout` centers items vertically on each line. `DataTable` headers measure the bold font.
- Tests: `tests/ui/conftest.py` deletes every top-level widget after each test (`release`); without that, theme changes restyled thousands of dead widgets and the suite took 20 minutes.
